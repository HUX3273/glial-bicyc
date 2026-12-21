import unittest

import torch

from approach.h6_readout_moment import readout_moment_transport_loss
from approach.glia61.config import candidate_h6_config
from approach.pgq_state import validate_quadrature_config


class ReadoutMomentTransportTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(17)

    def test_candidate_is_qmc_fisher_rmt_with_native_apg(self):
        cfg = candidate_h6_config("QMC-GC-C016-RMT")
        self.assertEqual(cfg.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertEqual(cfg.spectral_basis_mode, "mahalanobis_predictive_fisher")
        self.assertTrue(cfg.use_adaptive_rank)
        self.assertTrue(cfg.use_soft_spectral_mask)
        self.assertTrue(cfg.use_readout_moment_transport)
        self.assertFalse(cfg.disable_apg_routing)
        self.assertFalse(getattr(cfg, "use_sgcp", False))

    def test_qmc_gc_candidate_seed_identity_is_registered(self):
        ident = validate_quadrature_config(
            "QMC-GC-C016-RMT", "qmc_gaussian_closure", 10000, 64,
            "full", "2", "0")
        self.assertEqual(ident["run_seed"], 2)
        self.assertEqual(ident["mode"], "qmc_gaussian_closure")

    def test_exact_coordinate_mse_decomposition_reference(self):
        x = torch.randn(32, 64)
        y = x + 0.2 * torch.randn_like(x)
        _, stats = readout_moment_transport_loss(x, y)
        self.assertAlmostEqual(
            stats["r375_ang_ref"] + stats["r375_rad_ref"],
            stats["r375_mse_ref"], places=6)

    def test_finite_nonzero_gradients_to_mapped_features(self):
        x = torch.randn(24, 64)
        y = (x + 0.3 * torch.randn_like(x)).requires_grad_(True)
        loss, stats = readout_moment_transport_loss(x, y)
        loss.backward()
        self.assertTrue(torch.isfinite(loss))
        self.assertIsNotNone(y.grad)
        self.assertTrue(torch.isfinite(y.grad).all())
        self.assertGreater(float(y.grad.norm()), 0.0)
        self.assertTrue(stats["r375_active"])

    def test_teacher_target_is_detached(self):
        x = torch.randn(20, 64, requires_grad=True)
        y = (x.detach() + 0.2 * torch.randn_like(x)).requires_grad_(True)
        loss, _ = readout_moment_transport_loss(x, y)
        loss.backward()
        self.assertIsNone(x.grad)
        self.assertIsNotNone(y.grad)
        self.assertTrue(torch.isfinite(y.grad).all())

    def test_radial_moment_objective_is_permutation_invariant(self):
        x = torch.randn(32, 64)
        radii = torch.linalg.vector_norm(x, dim=1)
        directions = torch.nn.functional.normalize(x, dim=1)
        perm = torch.arange(x.shape[0] - 1, -1, -1)
        y = directions * radii[perm].unsqueeze(1)
        _, stats = readout_moment_transport_loss(x, y)
        self.assertLess(stats["r375_rad_raw"], 1e-10)
        self.assertGreater(stats["r375_rad_ref"], 0.0)

    def test_rotation_changes_angle_and_has_finite_gradient(self):
        x = torch.randn(16, 64)
        y = torch.roll(x, shifts=1, dims=1).requires_grad_(True)
        loss, stats = readout_moment_transport_loss(x, y)
        loss.backward()
        self.assertGreater(stats["r375_ang_raw"], 0.0)
        self.assertTrue(torch.isfinite(y.grad).all())

    def test_rejects_bad_shapes_and_nonfinite_values(self):
        with self.assertRaises(ValueError):
            readout_moment_transport_loss(torch.randn(4, 8), torch.randn(4, 7))
        bad = torch.randn(4, 8)
        bad[0, 0] = float("nan")
        with self.assertRaises(RuntimeError):
            readout_moment_transport_loss(torch.randn(4, 8), bad)

    def test_detached_dose_state_and_bounded_scale(self):
        x = torch.randn(16, 64)
        y = (x + 0.1 * torch.randn_like(x)).requires_grad_(True)
        state = {"angular": {}, "radial": {}}
        loss1, s1 = readout_moment_transport_loss(x, y, state)
        loss2, s2 = readout_moment_transport_loss(x, y * 1.01, state)
        self.assertTrue(torch.isfinite(loss1) and torch.isfinite(loss2))
        self.assertLessEqual(s1["r375_ang_scale"], 1e4)
        self.assertLessEqual(s2["r375_rad_scale"], 1e4)
        self.assertIn("value", state["angular"])
        self.assertIn("reference", state["radial"])


if __name__ == "__main__":
    unittest.main()
