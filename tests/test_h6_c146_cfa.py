"""C146 CFA: class-conditional centroid-free backbone anchor.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_c146_centroid_free_anchor),
      honours GLIA_H6_CFA=0, default/None/legacy are False;
  T2  mastery_dose: g(D) = min(1, (D/20)^2), 0 in the dead zone, 1 for D >= 20,
      finite guard for non-finite inputs;
  T3  class_decomposition is the exact orthogonal split: L_cc + L_within equals
      the parent mean squared residual; centroid term matches the manual
      per-class mean residual; degenerate label inputs return None;
  T4  anchor_loss: dose 0 returns the exact parent MSE; dose 1 keeps the
      distiller's full anchor gradient while the backbone gradient equals the
      within-class-only gradient (the centroid component no longer reaches
      z_new); 0 < dose < 1 interpolates linearly; stats are numeric;
  T5  accumulate + telemetry_record: numeric fields, guard counters
      (cfa_active, cfa_batches_delta) non-zero, accumulator resets;
  T6  source wiring: imports and hook sites in bicyc_lebt / bicyc_apg /
      bicyc_lebt_apg, the H6-AR config entry, the dataclass field.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c146_cfa as C  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _Lin(nn.Module):
    def __init__(self, S, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.w = nn.Parameter(torch.randn(S, S, generator=g) * 0.3)
        self.b = nn.Parameter(torch.randn(S, generator=g) * 0.1)

    def forward(self, x):
        return x @ self.w + self.b


class _Owner:
    pass


class TestC146Cfa(unittest.TestCase):
    # ---------------------------------------------------------------- T1
    def test_t1_flag_only_on_h6ar(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(cfg, "use_c146_centroid_free_anchor", False)))
        self.assertTrue(C.flag_enabled(cfg))
        legacy = H6InvariantConfig()
        self.assertFalse(bool(getattr(legacy, "use_c146_centroid_free_anchor", True)))
        self.assertFalse(C.flag_enabled(legacy))
        self.assertFalse(C.flag_enabled(None))
        for name in ("C001", "C015", "C020", "C023", "QMC-GC", "QMC-GC-C003"):
            other = candidate_h6_config(name)
            if other is not None:
                self.assertFalse(
                    bool(getattr(other, "use_c146_centroid_free_anchor", False)),
                    f"{name} unexpectedly carries the CFA flag")
        os.environ[C.ENV_FLAG] = "0"
        try:
            self.assertFalse(C.flag_enabled(cfg))
        finally:
            os.environ.pop(C.ENV_FLAG, None)
        self.assertTrue(C.flag_enabled(cfg))

    # ---------------------------------------------------------------- T2
    def test_t2_mastery_dose(self):
        self.assertEqual(C.mastery_dose(0.0), 0.0)
        self.assertEqual(C.mastery_dose(-3.0), 0.0)
        self.assertAlmostEqual(C.mastery_dose(1.0), 0.0025, places=12)
        self.assertAlmostEqual(C.mastery_dose(10.0), 0.25, places=12)
        self.assertAlmostEqual(C.mastery_dose(15.0), 0.5625, places=12)
        self.assertEqual(C.mastery_dose(20.0), 1.0)
        self.assertEqual(C.mastery_dose(180.0), 1.0)
        self.assertEqual(C.mastery_dose(float("nan")), 0.0)
        vals = [C.mastery_dose(k) for k in range(0, 21)]
        self.assertTrue(all(b >= a for a, b in zip(vals, vals[1:])))

    # ---------------------------------------------------------------- T3
    def test_t3_class_decomposition_exact(self):
        torch.manual_seed(0)
        B, S = 12, 5
        res = torch.randn(B, S)
        targets = torch.tensor([0, 1, 2] * 4)
        l_cc, l_within = C.class_decomposition(res, targets)
        total = float((res ** 2).sum(dim=1).mean())
        self.assertAlmostEqual(float(l_cc + l_within), total, places=5)
        # manual centroid term
        ref = 0.0
        for c in (0, 1, 2):
            m = res[targets == c].mean(0)
            ref += float((m ** 2).sum()) * float((targets == c).sum())
        self.assertAlmostEqual(float(l_cc), ref / B, places=5)
        # degenerate inputs
        self.assertIsNone(C.class_decomposition(res, None))
        self.assertIsNone(C.class_decomposition(res, torch.zeros(B - 1, dtype=torch.long)))
        self.assertIsNone(C.class_decomposition(res[0], targets))
        # non-contiguous label ids are remapped safely
        l2 = C.class_decomposition(res, targets + 7)
        self.assertAlmostEqual(float(l2[0]), float(l_cc), places=6)

    # ---------------------------------------------------------------- T4
    def test_t4_anchor_loss_gradients(self):
        torch.manual_seed(1)
        B, S = 12, 5
        targets = torch.tensor([0, 1, 2] * 4)
        D_g = _Lin(S, seed=3)
        z_old = torch.randn(B, S) * 2.0
        z_new = torch.randn(B, S, requires_grad=True)

        # dose 0: exact parent MSE, identical gradients
        z1 = z_new.detach().clone().requires_grad_(True)
        z2 = z_new.detach().clone().requires_grad_(True)
        hat1 = D_g(z1)
        parent = F.mse_loss(hat1, z_old)
        parent.backward()
        g_parent = z1.grad.clone()
        D_g.zero_grad()
        z1.grad = None
        hat2 = D_g(z2)
        l0, st0 = C.anchor_loss(z2, z_old, hat2, D_g, targets, 0.0)
        l0.backward()
        self.assertTrue(torch.allclose(l0.detach(), parent.detach(), atol=1e-7))
        self.assertTrue(torch.allclose(z2.grad, g_parent, atol=1e-6))
        self.assertEqual(st0["ok"], 0)

        # dose 1: backbone gradient == gradient of L_within only
        D_g.zero_grad()
        z3 = z_new.detach().clone().requires_grad_(True)
        hat3 = D_g(z3)
        l1, st1 = C.anchor_loss(z3, z_old, hat3, D_g, targets, 1.0)
        self.assertEqual(st1["ok"], 1)
        self.assertAlmostEqual(st1["removed_share"], st1["centroid_share"], places=6)
        # manual within-class-only gradient
        D_g.zero_grad()
        z4 = z_new.detach().clone().requires_grad_(True)
        hat4 = D_g(z4)
        res = hat4 - z_old
        l_cc, l_within = C.class_decomposition(res, targets)
        (l_within / S).backward()
        g_within = z4.grad.clone()
        D_g.zero_grad()
        z3.grad = None
        l1b, _ = C.anchor_loss(z3, z_old, D_g(z3), D_g, targets, 1.0)
        l1b.backward()
        self.assertTrue(torch.allclose(z3.grad, g_within, atol=1e-6))

        # dose 1: distiller parameter gradient equals the full-anchor gradient
        D_g.zero_grad()
        z5 = z_new.detach().clone().requires_grad_(True)
        F.mse_loss(D_g(z5), z_old).backward()
        g_w_parent = D_g.w.grad.clone()
        g_b_parent = D_g.b.grad.clone()
        D_g.zero_grad()
        z6 = z_new.detach().clone().requires_grad_(True)
        l6, _ = C.anchor_loss(z6, z_old, D_g(z6), D_g, targets, 1.0)
        l6.backward()
        self.assertTrue(torch.allclose(D_g.w.grad, g_w_parent, atol=1e-6))
        self.assertTrue(torch.allclose(D_g.b.grad, g_b_parent, atol=1e-6))

        # intermediate dose interpolates linearly between the two component losses
        D_g.zero_grad()
        z7 = z_new.detach().clone().requires_grad_(True)
        hat7 = D_g(z7)
        lmid, stm = C.anchor_loss(z7, z_old, hat7, D_g, targets, 0.5)
        self.assertAlmostEqual(stm["dose"], 0.5)
        self.assertAlmostEqual(stm["removed_share"], 0.5 * stm["centroid_share"], places=6)
        self.assertAlmostEqual(stm["centroid_share"] + (1.0 - stm["centroid_share"]), 1.0, places=6)
        self.assertGreater(stm["l_inst"], 0.0)
        # missing targets -> parent MSE
        D_g.zero_grad()
        z8 = z_new.detach().clone().requires_grad_(True)
        lp, stp = C.anchor_loss(z8, z_old, D_g(z8), D_g, None, 1.0)
        self.assertEqual(stp["ok"], 0)
        self.assertAlmostEqual(float(lp.detach()), float(F.mse_loss(D_g(z8), z_old).detach()), places=6)

    # ---------------------------------------------------------------- T5
    def test_t5_telemetry(self):
        owner = _Owner()
        C.reset_task(owner)
        for _ in range(3):
            C.accumulate(owner, {"ok": 1, "dose": 0.5, "centroid_share": 0.4,
                                 "removed_share": 0.2, "l_inst": 1.0, "l_cc": 0.4,
                                 "l_within": 0.6})
        rec = C.telemetry_record(owner, 4, 12.0)
        self.assertEqual(rec["event"], "h6_c146_cfa")
        self.assertEqual(rec["task"], 4)
        for k, v in rec.items():
            if k in ("event", "phase"):
                continue
            self.assertIsInstance(v, (int, float), k)
        self.assertEqual(rec["cfa_active"], 1.0)
        self.assertEqual(rec["cfa_batches_delta"], 3.0)
        self.assertEqual(rec["cfa_decomposed_batches_delta"], 3.0)
        self.assertAlmostEqual(rec["cfa_centroid_share_delta"], 0.4, places=6)
        self.assertAlmostEqual(rec["cfa_removed_share_delta"], 0.2, places=6)
        # accumulator reset after emission
        rec2 = C.telemetry_record(owner, 5, 12.0)
        self.assertEqual(rec2["cfa_batches_delta"], 0.0)

    # ---------------------------------------------------------------- T6
    def test_t6_source_wiring(self):
        root = ROOT
        lebt = (root / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        apg = (root / "src" / "approach" / "bicyc_apg.py").read_text(encoding="utf-8")
        lapg = (root / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c146_cfa", lebt)
        self.assertIn("h6_c146_cfa.flag_enabled(_cfa_cfg)", lebt)
        self.assertIn("h6_c146_cfa.anchor_loss(", lebt)
        self.assertIn("h6_c146_cfa.accumulate(self, _cfa_st)", lebt)
        self.assertIn("from approach import h6_c146_cfa", apg)
        self.assertIn("self._h6_cur_targets = targets", apg)
        self.assertIn("from approach import h6_c146_cfa", lapg)
        self.assertIn("h6_c146_cfa.reset_task(self)", lapg)
        self.assertIn("h6_c146_cfa.telemetry_record(", lapg)
        cfg_src = (root / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_c146_centroid_free_anchor=True", cfg_src)
        ops = (root / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_c146_centroid_free_anchor: bool = False", ops)


if __name__ == "__main__":
    unittest.main()
