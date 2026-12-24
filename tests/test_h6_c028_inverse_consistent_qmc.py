"""C028 frozen-D inverse-consistent QMC state-closure regressions.

These tests establish numerical and dispatch correctness only.  Experimental
benefit remains Controller-owned v3_strict 10ep/30ep/200ep evidence.
"""
import inspect
import unittest

import torch

from approach.bicyc_lebt import Appr as LEBTAppr
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import H6InvariantConfig, inverse_consistent_qmc_cloud
from approach.pgq_state import QuadratureState, tensor_sha256


class TestH6C028InverseConsistentQMC(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(28)
        self.x = torch.randn(12, 3)
        self.y = torch.randn(12, 3)
        self.distiller = torch.nn.Linear(3, 3, bias=False)
        with torch.no_grad():
            self.distiller.weight.copy_(torch.tensor([
                [1.0, 0.2, 0.0], [0.0, 0.8, 0.1], [0.1, 0.0, 1.2]
            ]))
        # A non-diagonal routed cycle metric, with nonnegative mode weights.
        self.basis = torch.tensor([
            [1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]
        ])
        self.weights = torch.tensor([0.5, 1.0, 2.0])

    def weighted_mse(self, y):
        B = self.basis * self.weights.sqrt().unsqueeze(0)
        with torch.no_grad():
            return float(((self.distiller(y) - self.x) @ B).pow(2).mean())

    def test_config_scope_default_off_h6_ar_on(self):
        self.assertTrue(candidate_h6_config("H6-AR").use_inverse_consistent_qmc)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_inverse_consistent_qmc)
        self.assertFalse(candidate_h6_config("C015").use_inverse_consistent_qmc)
        self.assertFalse(H6InvariantConfig().use_inverse_consistent_qmc)
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_linear_gauss_newton_step_reduces_real_weighted_residual(self):
        before = self.weighted_mse(self.y)
        corrected, rec = inverse_consistent_qmc_cloud(
            self.x, self.y, self.distiller, self.basis, self.weights)
        after = self.weighted_mse(corrected)
        self.assertEqual(rec["accepted"], 1)
        self.assertEqual(rec["backtracks"], 0)
        self.assertGreater(rec["step"], 0.0)
        self.assertGreater(rec["correction_rms"], 0.0)
        self.assertLess(after, before)
        self.assertAlmostEqual(rec["initial_mse"], before, places=6)
        self.assertAlmostEqual(rec["final_mse"], after, places=6)
        self.assertIsNone(self.distiller.weight.grad)

    def test_zero_residual_is_parent_identical(self):
        identity = torch.nn.Linear(3, 3, bias=False)
        with torch.no_grad():
            identity.weight.copy_(torch.eye(3))
        corrected, rec = inverse_consistent_qmc_cloud(self.x, self.x, identity)
        self.assertTrue(torch.equal(corrected, self.x))
        self.assertEqual(rec["zero_residual"], 1)
        self.assertEqual(rec["accepted"], 0)
        self.assertEqual(rec["final_mse"], 0.0)

    def test_zero_jacobian_fails_closed_without_model_update(self):
        zero = torch.nn.Linear(3, 3, bias=False)
        with torch.no_grad():
            zero.weight.zero_()
        before = zero.weight.detach().clone()
        corrected, rec = inverse_consistent_qmc_cloud(self.x, self.y, zero)
        self.assertTrue(torch.equal(corrected, self.y))
        self.assertTrue(torch.equal(zero.weight, before))
        self.assertEqual(rec["accepted"], 0)
        self.assertEqual(rec["rejected"], 1)

    def test_nonlinear_acceptance_uses_actual_not_linearised_residual(self):
        net = torch.nn.Sequential(
            torch.nn.Linear(3, 5), torch.nn.GELU(), torch.nn.Linear(5, 3))
        with torch.no_grad():
            for p in net.parameters():
                p.mul_(0.15)
        initial = ((net(self.y) - self.x) @ self.basis).pow(2).mean()
        corrected, rec = inverse_consistent_qmc_cloud(
            self.x, self.y, net, basis=self.basis, weights=self.weights)
        with torch.no_grad():
            final = ((net(corrected) - self.x) @ self.basis).pow(2).mean()
        self.assertLessEqual(rec["final_mse"], rec["initial_mse"])
        self.assertLessEqual(float(final), float(initial))
        self.assertTrue(all(p.grad is None for p in net.parameters()))
        self.assertEqual(rec["accepted"] + rec["rejected"], 1)

    def test_invalid_shapes_and_negative_weights_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "shape mismatch"):
            inverse_consistent_qmc_cloud(self.x[:-1], self.y, self.distiller)
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            inverse_consistent_qmc_cloud(
                self.x, self.y, self.distiller, self.basis,
                torch.tensor([1.0, -1.0, 1.0]))

    def test_real_adaptation_dispatch_precedes_state_write(self):
        source = inspect.getsource(LEBTAppr._adapt_routed)
        self.assertIn("inverse_consistent_qmc_cloud(", source)
        self.assertIn("basis=ctl.U_old, weights=ctl.W_cyc", source)
        self.assertIn("post_map=_post_map", source)
        self.assertIn('_pgq_extra["inverse_qmc"]', source)
        self.assertLess(source.index("post_map=_post_map"),
                        source.index("self.means[c] = mu_new"))

    def test_qmc_callback_uses_actual_source_and_precedes_hash(self):
        state = QuadratureState(
            "qmc_gaussian_closure", N=16, S=3, run_seed=0, device="cpu")
        mu = torch.zeros(3)
        cov = torch.eye(3)
        adapter = torch.nn.Identity()
        seen = {}

        def shift(X, Y):
            seen["X"] = X.detach().clone()
            return Y + 0.25, {"test_shift": 1}

        corrected, meta = state.map_class(
            0, mu, cov, adapter, "cpu", post_map=shift)
        expected_X, _ = state.cloud_from_gaussian(mu, cov)
        self.assertTrue(torch.equal(seen["X"], expected_X))
        self.assertTrue(torch.allclose(corrected, expected_X + 0.25))
        self.assertEqual(meta["post_map"], {"test_shift": 1})
        self.assertEqual(meta["mapped_hash"], tensor_sha256(corrected))
        self.assertEqual(state.last_meta[0]["mapped_hash"], meta["mapped_hash"])

        plain_state = QuadratureState(
            "qmc_gaussian_closure", N=16, S=3, run_seed=0, device="cpu")
        plain, plain_meta = plain_state.map_class(0, mu, cov, adapter, "cpu")
        self.assertTrue(torch.equal(plain, expected_X))
        self.assertNotIn("post_map", plain_meta)


if __name__ == "__main__":
    unittest.main()
