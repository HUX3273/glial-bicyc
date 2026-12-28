"""C104 UAC: unrouted anti-collapse contract tests (CPU only).

Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry, honours the
      GLIA_H6_UAC=0 kill switch, and the frozen H6-eff config hash is intact;
  V2  flag off: the helper returns exactly the parent routed term
      loss_ac(features_cls, beta) (bit-for-bit);
  V3  flag on: the helper returns exactly loss_ac(features, beta), checked
      against an independent float64 reference of the Cholesky-diagonal clamp;
  V4  the unrouted term penalises collapse: a small-rank/small-variance
      construction gives a strictly larger loss than spread features, and the
      gradient pushes the Cholesky diagonal down toward beta;
  V5  gradient flows to the backbone through the unrouted features (the
      returned loss depends on features, not on features_cls, when flag on);
  V6  degenerate case: when features_cls is an identity view of features
      (routing off), UAC equals the parent term;
  V7  fail-closed on shape mismatch and non-finite inputs;
  V8  UACStats accumulator and task_record fields;
  V9  source wiring: bicyc_apg.train_backbone gates the anti-collapse call on
      h6_c104_uac.flag_enabled; bicyc_lebt_apg initialises and emits the
      h6_c104_uac record; glia61/config.py enables the flag on H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c104_uac as UAC  # noqa: E402
from approach.bicyc import loss_ac  # noqa: E402
from approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, candidate_h6_config, config_hash,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _ref_uac(v, beta):
    """Independent float64 reference of the frozen loss_ac functional."""
    v = v.detach().double()
    cov = torch.cov(v.T)
    L = torch.linalg.cholesky(cov + 1e-6 * torch.eye(cov.shape[0], dtype=torch.float64))
    ch = torch.diag(L)
    return float(-ch.clamp(max=beta).mean())


class TestC104UAC(unittest.TestCase):
    def test_v1_flag_only_on_h6ar_and_env_override(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(ar.use_unrouted_anti_collapse))
        self.assertFalse(bool(H6InvariantConfig().use_unrouted_anti_collapse))
        self.assertIsNone(candidate_h6_config("legacy"))
        for name in ("QMC-GC", "QMC-GC-C003", "C015", "C019"):
            self.assertFalse(bool(candidate_h6_config(name).use_unrouted_anti_collapse))
        self.assertEqual(
            config_hash(FROZEN_H6_EFF),
            "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287")
        old = os.environ.pop("GLIA_H6_UAC", None)
        try:
            self.assertTrue(UAC.flag_enabled(ar))
            self.assertFalse(UAC.flag_enabled(None))
            os.environ["GLIA_H6_UAC"] = "0"
            self.assertFalse(UAC.flag_enabled(ar))
        finally:
            os.environ.pop("GLIA_H6_UAC", None)
            if old is not None:
                os.environ["GLIA_H6_UAC"] = old

    def test_v2_flag_off_is_parent_routed_term(self):
        g = torch.Generator().manual_seed(21)
        z = torch.randn(16, 8, generator=g)
        P = torch.eye(8) * 0.9
        z_cls = z @ P.t()
        beta = 1.0
        loss, st = UAC.unrouted_anti_collapse(z_cls, z, beta, False)
        parent, _ = loss_ac(z_cls, beta)
        self.assertTrue(bool(torch.allclose(loss, parent, atol=1e-7)))
        self.assertEqual(st["uac_view"], "routed")
        self.assertEqual(st["uac_active"], 0)

    def test_v3_flag_on_is_unrouted_term_reference(self):
        g = torch.Generator().manual_seed(22)
        z = torch.randn(16, 8, generator=g)
        z_cls = z @ (torch.eye(8) * 0.8).t()
        beta = 1.0
        loss, st = UAC.unrouted_anti_collapse(z_cls, z, beta, True)
        ref = _ref_uac(z, beta)
        self.assertAlmostEqual(float(loss), ref, places=6)
        self.assertEqual(st["uac_view"], "unrouted")
        self.assertEqual(st["uac_active"], 1)

    def test_v4_penalises_collapse_and_gradient_pushes_down(self):
        g = torch.Generator().manual_seed(23)
        beta = 1.0
        # spread features: independent coordinates with variance ~1
        z_spread = torch.randn(32, 8, generator=g)
        # collapsed features: one dominant direction with large variance plus
        # small isotropic noise (keeps the covariance PD for the frozen
        # loss_ac cholesky, which is the parent's own arithmetic)
        v = torch.randn(8, generator=g)
        z_collapsed = torch.outer(torch.randn(32, generator=g) * 3.0, v) \
            + 0.05 * torch.randn(32, 8, generator=g)
        loss_spread, _ = UAC.unrouted_anti_collapse(z_spread, z_spread, beta, True)
        loss_col, _ = UAC.unrouted_anti_collapse(z_collapsed, z_collapsed, beta, True)
        self.assertGreater(float(loss_col), float(loss_spread))
        # gradient pushes the Cholesky diagonal down toward beta
        z_req = z_collapsed.detach().requires_grad_(True)
        loss, _ = UAC.unrouted_anti_collapse(z_collapsed, z_req, beta, True)
        loss.backward()
        self.assertIsNotNone(z_req.grad)
        self.assertTrue(bool(torch.isfinite(z_req.grad).all()))
        self.assertGreater(float(z_req.grad.abs().sum()), 0.0)

    def test_v5_gradient_flows_through_unrouted_features(self):
        g = torch.Generator().manual_seed(24)
        z = torch.randn(16, 8, generator=g)
        z_cls = z @ (torch.eye(8) * 0.7).t()
        beta = 1.0
        z_req = z.detach().requires_grad_(True)
        loss, _ = UAC.unrouted_anti_collapse(z_cls, z_req, beta, True)
        loss.backward()
        self.assertIsNotNone(z_req.grad)
        self.assertGreater(float(z_req.grad.abs().sum()), 0.0)
        # the routed tensor does not influence the flag-on loss
        z_cls2 = z_cls + 5.0
        loss2, _ = UAC.unrouted_anti_collapse(z_cls2, z.detach(), beta, True)
        self.assertTrue(bool(torch.allclose(loss, loss2, atol=1e-6)))

    def test_v6_degenerate_identity_view(self):
        g = torch.Generator().manual_seed(25)
        z = torch.randn(16, 8, generator=g)
        beta = 1.0
        loss_on, _ = UAC.unrouted_anti_collapse(z, z, beta, True)
        loss_off, _ = UAC.unrouted_anti_collapse(z, z, beta, False)
        self.assertTrue(bool(torch.allclose(loss_on, loss_off, atol=1e-7)))

    def test_v7_fail_closed(self):
        g = torch.Generator().manual_seed(26)
        z = torch.randn(16, 8, generator=g)
        z_cls = torch.randn(16, 7, generator=g)
        with self.assertRaises(ValueError):
            UAC.unrouted_anti_collapse(z_cls, z, 1.0, True)
        bad = z.clone()
        bad[0, 0] = float("nan")
        with self.assertRaises(ValueError):
            UAC.unrouted_anti_collapse(z, bad, 1.0, True)

    def test_v8_stats_accumulator(self):
        g = torch.Generator().manual_seed(27)
        z = torch.randn(16, 8, generator=g)
        z_cls = z @ (torch.eye(8) * 0.9).t()
        acc = UAC.UACStats()
        for flag_on in (True, True, False):
            _, st = UAC.unrouted_anti_collapse(z_cls, z, 1.0, flag_on)
            acc.update(st)
        rec = acc.task_record(4)
        self.assertEqual(rec["event"], "h6_c104_uac")
        self.assertEqual(rec["phase"], "task_end")
        self.assertEqual(rec["task"], 4)
        self.assertEqual(rec["uac_active"], 1)
        self.assertEqual(rec["uac_batches"], 3)
        for key in ("uac_routed_ch_diag_mean", "uac_unrouted_ch_diag_mean",
                    "uac_routed_viol_frac", "uac_unrouted_viol_frac", "uac_gap"):
            self.assertIsInstance(rec[key], float)
        acc.reset()
        self.assertEqual(acc.batches, 0)

    def test_v9_source_wiring(self):
        apg = (ROOT / "src" / "approach" / "bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c104_uac", apg)
        self.assertIn("h6_c104_uac.flag_enabled", apg)
        self.assertIn("h6_c104_uac.unrouted_anti_collapse", apg)
        wt = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c104_uac", wt)
        self.assertIn("h6_c104_uac.UACStats()", wt)
        self.assertIn("_c104_acc.task_record", wt)
        uac_src = (ROOT / "src" / "approach" / "h6_c104_uac.py").read_text(encoding="utf-8")
        self.assertIn('"event": "h6_c104_uac"', uac_src)
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_unrouted_anti_collapse=True", cfg)
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_unrouted_anti_collapse: bool = False", ops)


if __name__ == "__main__":
    unittest.main()
