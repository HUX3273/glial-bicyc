"""C015: relative-confidence calibration of APG's old-class projector (P_old).

Builds on C014's dispatch-validated support prior.  C014 uses the absolute
directional Fisher confidence c_j = b_j/(b_j+w_j) for both APG free-gain
contraction and P_old.  C015 keeps the raw c_j for the free-gain contraction
and normalizes only the P_old weights by max_j c_j, so the best-supported old
direction receives full protection while the remaining directions keep their
relative ordering.  CPU tests cover the calibration map, bounded contraction,
legacy parity, wiring into `_current_operator`, and H6-AR-only enablement.
"""
import sys
import types
import unittest
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.apg_geometry import APG  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import (  # noqa: E402
    H6InvariantConfig, apg_support_confidence, apg_pold_protection_weights,
)


class TestC015SupportPoldCalibration(unittest.TestCase):
    def _fixture(self):
        means = torch.tensor([[-2.0, 0.0, 0.0], [2.0, 0.0, 0.0]], dtype=torch.float32)
        covs = torch.diag(torch.tensor([0.25, 4.0, 9.0])).unsqueeze(0).repeat(2, 1, 1)
        basis = torch.eye(3)[:, :2].numpy()
        return means, covs, basis

    def test_pold_weights_are_max_calibrated_and_order_preserving(self):
        raw = torch.tensor([0.16, 0.04, 0.08], dtype=torch.float32)
        w = apg_pold_protection_weights(raw)
        self.assertTrue(bool(torch.allclose(w, torch.tensor([1.0, 0.25, 0.5]))))
        self.assertAlmostEqual(float(w.max()), 1.0, places=6)
        self.assertGreater(float(w[0]), float(w[2]))
        self.assertGreater(float(w[2]), float(w[1]))
        self.assertEqual(apg_pold_protection_weights(torch.zeros(3)).tolist(),
                         [0.0, 0.0, 0.0])
        self.assertEqual(apg_pold_protection_weights(torch.zeros(0)).numel(), 0)
        bad = torch.tensor([0.2, float("nan")])
        self.assertEqual(apg_pold_protection_weights(bad).numel(), 0)
        if torch.cuda.is_available():
            self.assertEqual(apg_pold_protection_weights(raw.cuda()).device.type, "cuda")

    def test_support_confidence_separates_well_determined_directions(self):
        means, covs, basis = self._fixture()
        conf = apg_support_confidence(means, covs, basis)
        self.assertEqual(tuple(conf.shape), (2,))
        self.assertTrue(bool((conf >= 0.0).all() and (conf <= 1.0).all()))
        self.assertGreater(float(conf[0]), 0.8)
        self.assertLess(float(conf[1]), 1e-6)
        conf_t = apg_support_confidence(means + 7.0, covs, basis)
        self.assertTrue(bool(torch.allclose(conf, conf_t, atol=1e-6)))

    def test_support_confidence_colocates_numpy_basis_with_training_device(self):
        means, covs, basis = self._fixture()
        conf_ref = apg_support_confidence(means, covs, basis)
        if torch.cuda.is_available():
            conf_gpu = apg_support_confidence(means.cuda(), covs.cuda(), basis)
            self.assertEqual(conf_gpu.device.type, "cuda")
            self.assertTrue(bool(torch.allclose(conf_gpu.cpu(), conf_ref, atol=1e-6)))

    def test_degenerate_or_nonfinite_support_inputs_are_empty(self):
        self.assertEqual(apg_support_confidence(
            torch.zeros(0, 4), torch.zeros(0, 4, 4), torch.eye(4)).numel(), 0)
        self.assertEqual(apg_support_confidence(
            torch.zeros(2, 4), torch.zeros(2, 4, 4), np.zeros((4, 0))).numel(), 0)
        self.assertEqual(apg_support_confidence(
            torch.zeros(2, 4), torch.zeros(3, 4, 4), torch.eye(4)).numel(), 0)
        bad = torch.zeros(2, 4)
        bad[0, 0] = float("nan")
        self.assertEqual(apg_support_confidence(
            bad, torch.eye(4).unsqueeze(0).repeat(2, 1, 1), torch.eye(4)).numel(), 0)

    def test_apg_refresh_still_uses_raw_support_confidence_and_is_legacy_inert(self):
        apg = APG(4, rho=0.5, alpha=0.2, beta=2.0, refresh=1,
                  top_k=1, free_gain=0.5)
        apg.k_norm = False
        apg.K = np.diag([4.0, 3.0, 2.0, 1.0])
        apg.refresh_operator()
        P_base = apg.operator().copy()
        self.assertEqual(apg.support_events, 0)

        basis = np.eye(4)[:, [1, 2]]
        conf = np.array([1.0, 0.25], dtype=np.float64)
        apg.set_support_prior(basis, conf)
        apg.refresh_operator()
        P_sup = apg.operator().copy()
        self.assertEqual(apg.support_events, 1)
        self.assertTrue(np.allclose(P_sup, P_sup.T, atol=1e-12))
        self.assertGreater(float(np.linalg.eigvalsh(P_sup).min()), 0.0)
        self.assertAlmostEqual(apg.support_free_gain_removed_last,
                               0.5 * 1.4375, places=8)
        self.assertAlmostEqual(float(np.trace(P_base) - np.trace(P_sup)),
                               0.5 * 1.4375, places=8)
        self.assertGreater(apg.support_free_gain_removed_total, 0.0)
        self.assertGreater(apg.support_trace_fraction_last, 0.0)

        apg.set_support_prior(None, None)
        apg.refresh_operator()
        self.assertTrue(np.allclose(apg.operator(), P_base, atol=1e-12))

    def test_support_prior_rejects_malformed_or_nonfinite_inputs(self):
        apg = APG(3, rho=0.5, alpha=0.2, beta=1.0, refresh=1, top_k=1)
        with self.assertRaises(ValueError):
            apg.set_support_prior(np.eye(3)[:, :2], np.array([1.0]))
        bad = np.array([0.5, float("nan")])
        with self.assertRaises(ValueError):
            apg.set_support_prior(np.eye(3)[:, :2], bad)

    def test_current_operator_uses_calibrated_pold_weights_not_raw_conf(self):
        from approach.bicyc_lebt_apg import Appr

        class _DummyAPG:
            def operator(self):
                return np.eye(4, dtype=np.float64)

        obj = Appr.__new__(Appr)
        obj._apg = _DummyAPG()
        obj.apg_mode = "plastic"
        obj.apg_subspace = -1
        obj.fusion_arm = "lebt_apg_transport_aware"
        obj.task_proj = 0.0
        obj._task_p = None
        obj._glia_action = None
        obj.apg_blend = 1.0
        obj.apg_frac_mode = "off"
        obj.apg_frac_kappa = 0.0
        obj.apg_old_proj = 0.5
        obj.apg_old_mix = 0.75
        obj.means = None
        obj.classes_in_tasks = []
        obj._apg_old_q = np.eye(4, dtype=np.float64)[:, :2]
        obj._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_amap_separability_apg=False))
        obj._h6_apg_exposure_gain = 1.0
        raw = np.array([0.2, 0.1], dtype=np.float64)
        obj._h6_apg_support_conf = raw
        obj._h6_apg_pold_weights = np.array([1.0, 0.5], dtype=np.float64)

        P = obj._current_operator()
        P_pold = np.eye(4) - 0.5 * (obj._apg_old_q * obj._h6_apg_pold_weights) @ obj._apg_old_q.T
        expected = 0.25 * np.eye(4) + 0.75 * P_pold
        self.assertTrue(np.allclose(P, expected, atol=1e-12))
        # The old C014 raw-confidence projector is materially different.
        P_raw_old = np.eye(4) - 0.5 * (obj._apg_old_q * raw) @ obj._apg_old_q.T
        self.assertFalse(np.allclose(P, 0.25 * np.eye(4) + 0.75 * P_raw_old, atol=1e-6))

    def test_install_wiring_emits_calibrated_pold_weights_and_fails_closed(self):
        from approach.bicyc_lebt_apg import Appr

        class _DummyAPG:
            def __init__(self):
                self.prior = None
                self.refresh_count = 4

            def set_support_prior(self, basis, confidence):
                self.prior = (basis, confidence)

        means, covs, basis = self._fixture()
        obj = Appr.__new__(Appr)
        obj._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_apg_support_refresh=True))
        obj._apg = _DummyAPG()
        obj._h6_apg_support_install_attempts = 0
        obj._h6_apg_support_install_events = 0
        obj._apg_old_q = basis
        obj.means = means
        obj.covs = covs
        obj._h6_apg_support_conf = None
        obj._h6_apg_pold_weights = None
        records = []
        obj._apg_emit = records.append

        obj._install_apg_support_prior(1)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["support_installed"], 1)
        self.assertAlmostEqual(rec["pold_weight_max"], 1.0, places=6)
        self.assertGreater(rec["pold_weight_mean"], rec["support_conf_mean"])
        self.assertGreater(rec["pold_weight_std"], 0.0)
        self.assertAlmostEqual(rec["support_conf_mean"],
                               float(np.mean(obj._apg.prior[1])), places=8)
        self.assertTrue(np.allclose(obj._apg.prior[1], obj._h6_apg_support_conf))
        self.assertTrue(np.allclose(obj._h6_apg_pold_weights,
                                    np.array([1.0, 0.0]), atol=1e-6))

        obj._apg_old_q = None
        with self.assertRaises(RuntimeError):
            obj._install_apg_support_prior(2)

    def test_config_enables_support_refresh_for_h6_ar_only(self):
        self.assertFalse(H6InvariantConfig().use_apg_support_refresh)
        self.assertFalse(candidate_h6_config("QMC-GC").use_apg_support_refresh)
        self.assertTrue(candidate_h6_config("H6-AR").use_apg_support_refresh)


if __name__ == "__main__":
    unittest.main()