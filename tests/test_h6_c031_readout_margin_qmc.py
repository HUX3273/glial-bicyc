"""C031 readout-margin-consistent QMC state-closure regressions.

These tests establish numerical and dispatch correctness only.  Algorithmic
benefit remains Controller-owned v3_strict 10ep/30ep/200ep evidence.
"""
import inspect
import unittest

import torch

from approach.bicyc_lebt import Appr as LEBTAppr
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import H6InvariantConfig
from approach.lebt_controller import (
    LEBTController, readout_margin_consistent_qmc_cloud)
from approach.pgq_state import QuadratureState, tensor_sha256


class TestH6C031ReadoutMarginQMC(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(31)
        self.means = torch.tensor([
            [2.0, 0.0, 0.0], [0.0, 2.0, 0.0], [0.0, 0.0, 2.0]])
        self.precision = torch.eye(3).unsqueeze(0).repeat(3, 1, 1)
        centres = self.means[torch.arange(12) % 3]
        self.x = centres + 0.08 * torch.randn(12, 3)
        self.y = self.x + 0.04 * torch.randn(12, 3)
        self.distiller = torch.nn.Identity()

    def call(self, x=None, y=None, net=None, normalize=False):
        return readout_margin_consistent_qmc_cloud(
            self.x if x is None else x,
            self.y if y is None else y,
            self.distiller if net is None else net,
            self.means, self.precision, normalize=normalize)

    def test_config_scope_default_off_h6_ar_on(self):
        self.assertTrue(candidate_h6_config("H6-AR").use_readout_margin_qmc)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_readout_margin_qmc)
        self.assertFalse(candidate_h6_config("C015").use_readout_margin_qmc)
        self.assertFalse(H6InvariantConfig().use_readout_margin_qmc)
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_inverse_step_reduces_real_margin_without_coordinate_harm(self):
        corrected, rec = self.call()
        self.assertEqual(rec["accepted"], 1, rec)
        self.assertGreater(rec["step"], 0.0)
        self.assertGreater(rec["correction_rms"], 0.0)
        self.assertLess(rec["final_margin_mse"], rec["initial_margin_mse"])
        self.assertLessEqual(rec["final_coordinate_mse"], rec["initial_coordinate_mse"])
        self.assertGreater(rec["relative_decrease"], 0.0)

    def test_zero_residual_is_parent_identical(self):
        corrected, rec = self.call(y=self.x)
        self.assertTrue(torch.equal(corrected, self.x))
        self.assertEqual(rec["zero_residual"], 1)
        self.assertEqual(rec["accepted"], 0)
        self.assertEqual(rec["final_margin_mse"], 0.0)

    def test_normalized_readout_discards_positive_radial_change(self):
        corrected, rec = self.call(y=2.0 * self.x, normalize=True)
        self.assertTrue(torch.equal(corrected, 2.0 * self.x))
        self.assertEqual(rec["zero_residual"], 1)

    def test_zero_jacobian_rejects_without_model_update(self):
        zero = torch.nn.Linear(3, 3, bias=False)
        with torch.no_grad():
            zero.weight.zero_()
        before = zero.weight.detach().clone()
        corrected, rec = self.call(net=zero)
        self.assertTrue(torch.equal(corrected, self.y))
        self.assertTrue(torch.equal(zero.weight, before))
        self.assertIsNone(zero.weight.grad)
        self.assertEqual(rec["accepted"], 0)
        self.assertEqual(rec["rejected"], 1)

    def test_invalid_shapes_and_readout_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "shape mismatch"):
            self.call(x=self.x[:-1])
        with self.assertRaisesRegex(ValueError, ">=2"):
            readout_margin_consistent_qmc_cloud(
                self.x, self.y, self.distiller,
                self.means[:1], self.precision[:1])
        with self.assertRaisesRegex(ValueError, "precision shape"):
            readout_margin_consistent_qmc_cloud(
                self.x, self.y, self.distiller,
                self.means, self.precision[:2])

    def test_real_adaptation_dispatch_precedes_state_write(self):
        source = inspect.getsource(LEBTAppr._adapt_routed)
        self.assertIn("readout_margin_consistent_qmc_cloud(", source)
        self.assertIn("normalize=self.is_normalization", source)
        self.assertIn("post_map=_post_map", source)
        self.assertIn('_pgq_extra["readout_margin_qmc"]', source)
        self.assertLess(source.index("post_map=_post_map"),
                        source.index("self.means[c] = mu_new"))
        c031_setup = source.split("_margin_qmc_on =", 1)[1].split("# ---- R351", 1)[0]
        self.assertNotIn("requires_grad_(False)", c031_setup)

    def test_controller_serializes_and_validates_real_counters(self):
        source = inspect.getsource(LEBTController.glial_diag)
        self.assertIn('_h6_c031_margin_qmc_stats', source)
        self.assertIn('rec["c031_readout_margin_qmc"]', source)
        self.assertIn('rec["c031_diag_complete"] = True', source)
        self.assertIn("one QMC record per old class", source)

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
