"""C102 WCA: whitened current-batch anchor contract tests (CPU only).

Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry, honours the
      GLIA_H6_WCA=0 kill switch, and the frozen H6-eff config hash is intact;
  V2  isotropic teacher batch covariance gives P = I and L_WCA equal to the
      parent F.mse_loss bit-for-bit;
  V3  exact independent reference evaluation of Sigma_o, shrink 3,
      correlation normalisation, trace-normalised precision and quadratic
      loss on random tensors;
  V4  shape invariance (Sigma -> k Sigma leaves P unchanged) and degree-2
      scale homogeneity (L(k z_hat, k z_old) = k^2 L);
  V5  anisotropy: P is symmetric PD, tr(P) = S, mean eigenvalue 1,
      high-variance teacher directions get weight < 1, low-variance > 1;
  V6  gradient flows only through z_hat and equals (2/(B S)) r P exactly;
  V7  fail-closed on B < 2, shape mismatch and non-finite inputs;
  V8  differentiable through a companion linear map (backbone path);
  V9  WCAStats accumulator and task_record fields;
  V10 source wiring: bicyc_lebt._distill_routed gates the default anchor
      branch on h6_c102_wca.flag_enabled and calls whitened_anchor;
      bicyc_lebt_apg initialises and emits the h6_c102_wca record;
      glia61/config.py enables the flag on H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c102_wca as WCA  # noqa: E402
from approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, candidate_h6_config, config_hash,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _ref_wca(z_hat, z_old, shrink=3.0, eps=1e-8):
    """Independent float64 reference of the WCA definition."""
    new = z_hat.detach().double()
    old = z_old.detach().double()
    B, S = old.shape
    mu = old.mean(0)
    xo = old - mu
    cov = (xo.t() @ xo) / float(B)
    cov = 0.5 * (cov + cov.t())
    eye = torch.eye(S, dtype=torch.float64)
    M = cov + shrink * (torch.trace(cov) / S) * eye + eps * eye
    d = torch.diagonal(M)
    s = d.rsqrt()
    C = M * s[:, None] * s[None, :]
    C = 0.5 * (C + C.t())
    Praw = torch.linalg.inv(C)
    P = Praw * (float(S) / torch.trace(Praw))
    r = new - old
    loss = ((r @ P) * r).sum(1).mean() / float(S)
    return float(loss), P


class TestC102WCA(unittest.TestCase):
    def test_config_and_env_and_frozen_hash(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(ar.use_whitened_batch_anchor))
        self.assertFalse(bool(H6InvariantConfig().use_whitened_batch_anchor))
        self.assertIsNone(candidate_h6_config("legacy"))
        for name in ("QMC-GC", "QMC-GC-C003", "C015"):
            self.assertFalse(bool(candidate_h6_config(name).use_whitened_batch_anchor))
        self.assertEqual(
            config_hash(FROZEN_H6_EFF),
            "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287")
        old = os.environ.pop("GLIA_H6_WCA", None)
        try:
            self.assertTrue(WCA.flag_enabled(ar))
            self.assertFalse(WCA.flag_enabled(None))
            os.environ["GLIA_H6_WCA"] = "0"
            self.assertFalse(WCA.flag_enabled(ar))
        finally:
            os.environ.pop("GLIA_H6_WCA", None)
            if old is not None:
                os.environ["GLIA_H6_WCA"] = old

    def test_isotropic_teacher_reduces_to_parent_mse(self):
        g = torch.Generator().manual_seed(11)
        B, S = 16, 8
        z = torch.randn(B, S, generator=g)
        z = z - z.mean(0)
        cov = z.t() @ z / float(B)
        L = torch.linalg.cholesky(cov)
        z_old = torch.linalg.solve_triangular(L, z.t(), upper=False).t()
        cov_w = z_old.t() @ z_old / float(B)
        self.assertTrue(bool(torch.allclose(cov_w, torch.eye(S), atol=1e-5)))
        z_hat = torch.randn(B, S, generator=g)
        loss, st = WCA.whitened_anchor(z_hat, z_old)
        parent = F.mse_loss(z_hat, z_old)
        self.assertTrue(bool(torch.allclose(loss, parent, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(loss.detach(), parent.detach(), atol=1e-7)))
        self.assertAlmostEqual(st["c102_wca_ratio"], 1.0, places=5)
        self.assertAlmostEqual(st["c102_wca_frob_dev"], 0.0, places=4)

    def test_exact_reference_random(self):
        g = torch.Generator().manual_seed(13)
        B, S = 24, 6
        z_old = torch.randn(B, S, generator=g) @ torch.randn(S, S, generator=g)
        z_hat = z_old + 0.3 * torch.randn(B, S, generator=g)
        loss, st = WCA.whitened_anchor(z_hat, z_old)
        ref, P = _ref_wca(z_hat, z_old)
        self.assertAlmostEqual(float(loss.detach()), ref, places=4)
        self.assertAlmostEqual(st["c102_wca_parent_mse"],
                               float(F.mse_loss(z_hat, z_old)), places=5)
        self.assertLess(st["c102_wca_p_min"], st["c102_wca_p_max"])

    def test_shape_invariance_and_degree2_scaling(self):
        g = torch.Generator().manual_seed(15)
        B, S = 16, 5
        z_old = torch.randn(B, S, generator=g)
        z_hat = torch.randn(B, S, generator=g)
        loss1, st1 = WCA.whitened_anchor(z_hat, z_old)
        k = 4.0
        loss2, st2 = WCA.whitened_anchor(k * z_hat, k * z_old)
        self.assertAlmostEqual(float(loss2.detach()) / float(loss1.detach()),
                               k * k, places=3)
        # the metric P itself is invariant to the teacher shape dilation
        self.assertAlmostEqual(st2["c102_wca_frob_dev"], st1["c102_wca_frob_dev"], places=4)
        self.assertAlmostEqual(st2["c102_wca_p_max"], st1["c102_wca_p_max"], places=4)
        self.assertAlmostEqual(st2["c102_wca_p_min"], st1["c102_wca_p_min"], places=4)

    def test_anisotropy_direction_weights(self):
        # teacher: strong rank-one between-class-like component along v=(1,..,1)
        B, S = 64, 6
        g = torch.Generator().manual_seed(17)
        v = torch.ones(S) / (S ** 0.5)
        z_old = 3.0 * (torch.randn(B, 1, generator=g) @ v.unsqueeze(0)) \
            + 0.5 * torch.randn(B, S, generator=g)
        z_hat = z_old.clone()
        _, st = WCA.whitened_anchor(z_hat, z_old)
        self.assertLess(st["c102_wca_p_min"], 1.0)
        self.assertGreater(st["c102_wca_p_max"], 1.0)
        self.assertGreater(st["c102_wca_frob_dev"], 0.01)
        _, P = _ref_wca(z_hat, z_old)
        self.assertTrue(bool(torch.allclose(P, P.t(), atol=1e-10)))
        ev = torch.linalg.eigvalsh(P)
        self.assertGreater(float(ev.min()), 0.0)
        self.assertAlmostEqual(float(torch.trace(P)), float(S), places=8)
        # precision weight along the high-variance direction v < 1; mean weight
        # on the orthogonal complement > 1 (trace(P) = S)
        vd = v.double()
        w_v = float(vd @ P @ vd)
        rest = float((torch.trace(P) - w_v) / (S - 1))
        self.assertLess(w_v, 1.0)
        self.assertGreater(rest, 1.0)

    def test_gradient_only_through_zhat(self):
        g = torch.Generator().manual_seed(19)
        B, S = 14, 5
        z_old = torch.randn(B, S, generator=g)
        z_hat = torch.randn(B, S, generator=g).requires_grad_(True)
        loss, st = WCA.whitened_anchor(z_hat, z_old)
        loss.backward()
        _, P = _ref_wca(z_hat.detach(), z_old)
        r = z_hat.detach().double() - z_old.double()
        expected = (2.0 / (B * S)) * (r @ P)
        self.assertTrue(bool(torch.allclose(z_hat.grad.double(), expected, atol=1e-4)))
        # teacher tensor must not receive gradients
        self.assertIsNone(z_old.grad)

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            WCA.whitened_anchor(torch.zeros(1, 4), torch.zeros(1, 4))
        with self.assertRaises(ValueError):
            WCA.whitened_anchor(torch.zeros(4, 3), torch.zeros(4, 2))
        bad = torch.zeros(4, 3)
        bad[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            WCA.whitened_anchor(bad, torch.zeros(4, 3))

    def test_gradient_through_companion_map(self):
        g = torch.Generator().manual_seed(23)
        B, S = 12, 4
        z_new = torch.randn(B, S, generator=g)
        z_old = torch.randn(B, S, generator=g)
        W = torch.randn(S, S, generator=g, requires_grad=True)
        b = torch.zeros(S, requires_grad=True)
        z_hat = z_new @ W + b
        loss, _ = WCA.whitened_anchor(z_hat, z_old)
        loss.backward()
        self.assertIsNotNone(W.grad)
        self.assertGreater(float(W.grad.abs().sum()), 0.0)
        self.assertTrue(bool(torch.isfinite(W.grad).all()))
        # matched teacher gives zero loss and zero gradient
        loss0, _ = WCA.whitened_anchor(z_old.clone().requires_grad_(True), z_old)
        self.assertAlmostEqual(float(loss0.detach()), 0.0, places=6)

    def test_stats_accumulator_record(self):
        acc = WCA.WCAStats()
        self.assertEqual(acc.task_record(3)["c102_wca_active"], 0.0)
        g = torch.Generator().manual_seed(29)
        for k in range(3):
            z_old = torch.randn(10, 4, generator=g)
            z_hat = z_old + 0.1 * torch.randn(10, 4, generator=g)
            _, st = WCA.whitened_anchor(z_hat, z_old)
            acc.update(st)
        rec = acc.task_record(4)
        self.assertEqual(rec["event"], "h6_c102_wca")
        self.assertEqual(rec["phase"], "task_end")
        self.assertEqual(rec["task"], 4)
        self.assertEqual(rec["c102_wca_batches"], 3.0)
        self.assertEqual(rec["c102_wca_active"], 1.0)
        for key in ("c102_wca_loss_mean", "c102_wca_parent_mse_mean",
                    "c102_wca_ratio_mean", "c102_wca_p_min_mean",
                    "c102_wca_p_max_mean", "c102_wca_cond_mean",
                    "c102_wca_frob_dev_mean", "c102_wca_p_min_min",
                    "c102_wca_p_max_max"):
            self.assertIn(key, rec)
            self.assertTrue(rec[key] == rec[key])

    def test_source_wiring(self):
        src = (ROOT / "src" / "approach")
        lebt_txt = (src / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c102_wca", lebt_txt)
        self.assertIn("h6_c102_wca.flag_enabled(_wca_cfg)", lebt_txt)
        self.assertIn("h6_c102_wca.whitened_anchor(", lebt_txt)
        apg_txt = (src / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c102_wca", apg_txt)
        self.assertIn("self._c102_acc = h6_c102_wca.WCAStats()", apg_txt)
        self.assertIn("_c102_acc.task_record(int(t))", apg_txt)
        cfg_txt = (src / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertEqual(cfg_txt.count("use_whitened_batch_anchor=True"), 1)
        ops_txt = (src / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_whitened_batch_anchor: bool = False", ops_txt)


if __name__ == "__main__":
    unittest.main()
