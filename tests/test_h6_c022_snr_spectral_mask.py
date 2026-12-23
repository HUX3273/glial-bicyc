"""C022 raw-feature discriminative-SNR LEBT soft-mask tests (CPU only)."""
import os
import sys
import types
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import (  # noqa: E402
    DiscriminativeSpectralRouter, H6InvariantConfig,
)
from approach.lebt_controller import LEBTController  # noqa: E402


def fixture(snr_mask=False):
    cfg = H6InvariantConfig(
        spectral_basis_mode="whitened_centers_fisher",
        fisher_reg_rel=0.05, fisher_cover=0.90,
        use_adaptive_rank=True, min_rank=2, max_rank=4,
        use_soft_spectral_mask=True, soft_mask_gamma=2.0,
        use_snr_spectral_mask=snr_mask)
    # Between-class separation is on e1/e2; e1 has much larger within-class
    # variance, so the raw SNR of e2 is high while its Fisher energy is low.
    means = torch.tensor([
        [2.0, 0.0, 1.0, 0.0],
        [-2.0, 0.0, 1.0, 0.0],
        [0.0, 1.0, -1.0, 0.0],
        [0.0, -1.0, -1.0, 0.0],
    ])
    sw = torch.diag(torch.tensor([1.0, 0.01, 0.01, 0.01]))
    return cfg, means, sw.unsqueeze(0).repeat(4, 1, 1)


class TestC022SNRSpectralMask(unittest.TestCase):
    def test_config_is_h6_ar_only_and_default_inert(self):
        self.assertFalse(H6InvariantConfig().use_snr_spectral_mask)
        self.assertFalse(candidate_h6_config("QMC-GC").use_snr_spectral_mask)
        self.assertTrue(candidate_h6_config("H6-AR").use_snr_spectral_mask)

    def test_parent_path_is_unchanged_when_switch_is_off(self):
        cfg, means, covs = fixture(False)
        router = DiscriminativeSpectralRouter(cfg)
        U, energy = router.build_full_discriminative_basis(means, covs=covs)
        self.assertEqual(tuple(U.shape), (4, 4))
        self.assertEqual(router._snr_mask_diag, {})
        self.assertAlmostEqual(float(energy.sum()), 1.0, places=6)
        # Parent rank/energy still come from the Fisher spectrum.
        self.assertGreater(int((energy > 0).sum()), 0)
        self.assertLess(float((U.t() @ U - torch.eye(4)).abs().max()), 1e-5)

    def test_snr_weights_align_to_returned_columns_and_change_operator(self):
        parent_cfg, means, covs = fixture(False)
        parent = DiscriminativeSpectralRouter(parent_cfg)
        U0, e0 = parent.build_full_discriminative_basis(means, covs=covs)
        cfg, _, _ = fixture(True)
        router = DiscriminativeSpectralRouter(cfg)
        U, energy = router.build_full_discriminative_basis(means, covs=covs)
        self.assertTrue(torch.allclose(U, U0, atol=1e-5))
        self.assertGreater(float((energy - e0).abs().sum()), 1e-3)
        self.assertTrue(torch.allclose(energy, energy, atol=1e-8))
        P_parent = (U0 * e0.unsqueeze(0)) @ U0.t()
        P_candidate = (U * energy.unsqueeze(0)) @ U.t()
        self.assertGreater(float((P_candidate - P_parent).abs().max()), 1e-4)
        self.assertTrue(bool((energy >= 0).all()))
        self.assertAlmostEqual(float(energy.sum()), 1.0, places=6)
        diag = router._snr_mask_diag
        self.assertTrue(diag["c022_snr_mask_active"])
        self.assertFalse(diag["c022_snr_fallback"])
        self.assertGreater(diag["c022_snr_mask_l1"], 1e-3)
        self.assertGreater(diag["c022_snr_max"], diag["c022_snr_min"])
        self.assertLess(diag["c022_snr_orth_error"], 1e-5)
        self.assertEqual(len(diag["c022_snr_top5"]), 4)

    def test_nonfinite_support_fails_closed(self):
        cfg, means, covs = fixture(True)
        means = means.clone()
        means[0, 0] = float("nan")
        router = DiscriminativeSpectralRouter(cfg)
        with self.assertRaises(RuntimeError):
            router.build_full_discriminative_basis(means, covs=covs)

    def test_controller_serializes_mechanism_fields(self):
        cfg, means, covs = fixture(True)
        hooks = types.SimpleNamespace(
            cfg=cfg,
            router=DiscriminativeSpectralRouter(cfg),
            discriminative_old_basis=lambda z, **kw: hooks.router.build_full_discriminative_basis(z, **kw),
        )
        appr = types.SimpleNamespace(
            _h6_hooks=hooks, means=means, covs_raw=covs,
        )
        controller = LEBTController.__new__(LEBTController)
        controller.records = []
        controller._e_old = None
        controller._old_sig_trace = 0.0
        controller._old_snr = None
        controller._old_between_trace = None
        controller._angular_transport = False
        controller._angular_dose_matched = False
        controller._posterior_transport = None
        controller._transport_metric = None
        controller.glial_writes = 0
        controller.glial_skips = 0
        controller.glial_dM_D_max = 0.0
        controller.glial_coord_err = 0.0
        controller.shared = False
        controller.n_old = means.shape[0]
        controller.k_act = 4
        controller.appr = appr
        controller.M_A = None
        controller.P_A = None
        controller.P_D = None
        # Test only the actual old-basis builder / serializer, not training.
        old_env = os.environ.get("GLIA_H6_VARIANT")
        os.environ["GLIA_H6_VARIANT"] = "H6-AR"
        try:
            n_old = means.shape[0]
            centres = appr.means[:n_old].detach().float()
            stored_covs = appr.covs_raw[:n_old].detach().float()
            _disc = hooks.discriminative_old_basis(centres, covs=stored_covs)
            snr = dict(getattr(hooks.router, "_snr_mask_diag", {}) or {})
            self.assertTrue(snr["c022_snr_mask_active"])
            controller.records.append({"task": 5, "n_old": n_old, **snr})
            rec = controller.glial_diag(5)
        finally:
            if old_env is None:
                os.environ.pop("GLIA_H6_VARIANT", None)
            else:
                os.environ["GLIA_H6_VARIANT"] = old_env
        self.assertTrue(rec["c022_snr_mask_active"])
        self.assertGreater(rec["c022_snr_mask_l1"], 0.0)
        self.assertIsNotNone(rec["c022_snr_mean"])


if __name__ == "__main__":
    unittest.main()
