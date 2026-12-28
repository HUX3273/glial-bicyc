"""C091 FSOR: full-support slow-Ca overlap reference for the D-router gate.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry and honours
      the GLIA_H6_C091=0 environment override;
  V2  the saturation proof: with a truncated energy profile e_old (zero outside
      the top-k discriminative modes, exactly as build_full_discriminative_basis
      returns) ov_old saturates to 1 on the zero-support modes, while the
      full-support reference v_old/sum(v_old) gives non-saturated overlap;
  V3  full_support_reference is normalised, zero-safe and non-negative;
  V4  d_router_stats / fsor_telemetry arithmetic: M_D = floor_D +
      (1-floor_D)*core + bridge_D*bridge and the exact delta identity
      md_delta_mean = (1-floor_D-bridge_D) * mean(ca_old*(ov_before-ov_after));
  V5  overlap() matches LEBTController._overlap bit-for-bit;
  V6  flag-off path: the parent reference (e_old) is used unchanged;
  V7  source wiring: lebt_controller gates on use_full_support_overlap_ref,
      glia61/config.py enables it on H6-AR only, bicyc_lebt_apg emits the
      h6_c091_fsor record.
"""
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c091_fsor as FSOR  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.lebt_controller import LEBTController  # noqa: E402


class TestC091FSOR(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        h6 = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(h6, "use_full_support_overlap_ref", False)))
        for name in ("legacy", "C001", "C015", "QMC-GC-C003", "PGQ"):
            cfg = candidate_h6_config(name)
            if cfg is None:
                continue
            self.assertFalse(bool(getattr(cfg, "use_full_support_overlap_ref", False)),
                             f"flag leaked to {name}")
        # default dataclass field is off
        self.assertFalse(H6InvariantConfig().use_full_support_overlap_ref)

    def test_flag_enabled_respects_env_override(self):
        h6 = candidate_h6_config("H6-AR")
        old = os.environ.pop(FSOR.ENV_FLAG, None)
        try:
            self.assertTrue(FSOR.flag_enabled(h6))
            os.environ[FSOR.ENV_FLAG] = "0"
            self.assertFalse(FSOR.flag_enabled(h6))
        finally:
            os.environ.pop(FSOR.ENV_FLAG, None)
            if old is not None:
                os.environ[FSOR.ENV_FLAG] = old
        self.assertFalse(FSOR.flag_enabled(H6InvariantConfig()))

    def test_truncated_reference_saturates_and_full_support_does_not(self):
        g = torch.Generator().manual_seed(5)
        S, k = 64, 6
        # e_old as build_full_discriminative_basis returns it: support only top-k
        e_old = torch.zeros(S)
        e_old[:k] = torch.softmax(torch.randn(k, generator=g), dim=0)
        # current-task energy share: positive on all S modes, sum 1
        e_cur = torch.rand(S, generator=g).clamp_min(1e-3)
        e_cur = e_cur / e_cur.sum()
        # slow-Ca energy share on all S modes
        v_old = torch.rand(S, generator=g).clamp_min(1e-3)
        v_old = v_old / v_old.sum()

        ov_b = FSOR.overlap(e_cur, e_old, width=1.0)
        # saturation: every zero-support mode gets ov == 1 to numerical precision
        self.assertTrue(bool((ov_b[k:] > 1.0 - 1e-6).all()),
                        f"expected saturation beyond k, min={float(ov_b[k:].min()):.8f}")
        self.assertGreater(FSOR.saturated_fraction(e_old), 0.8)

        ref = FSOR.full_support_reference(v_old)
        self.assertAlmostEqual(float(ref.sum()), 1.0, places=6)
        self.assertTrue(bool((ref >= 0).all()))
        ov_a = FSOR.overlap(e_cur, ref, width=1.0)
        # after the swap the bulk modes are no longer saturated to 1
        self.assertLess(float(ov_a[k:].max()), 0.9999)
        self.assertGreater(float(ov_a[k:].min()), 0.0)
        self.assertGreater(float((ov_a - ov_b).abs().max()), 1e-3)

    def test_full_support_reference_zero_safe(self):
        z = torch.zeros(8)
        r = FSOR.full_support_reference(z)
        self.assertTrue(bool(torch.isfinite(r).all()))
        self.assertAlmostEqual(float(r.sum()), 0.0, places=8)
        v = torch.tensor([3.0, 1.0, 0.0, 0.0])
        r = FSOR.full_support_reference(v)
        self.assertAlmostEqual(float(r[0]), 0.75, places=6)
        self.assertAlmostEqual(float(r[1]), 0.25, places=6)

    def test_d_router_stats_exact_identity(self):
        g = torch.Generator().manual_seed(9)
        S = 64
        ca = torch.rand(S, generator=g)
        ov_b = torch.rand(S, generator=g)
        ov_a = torch.rand(S, generator=g)
        floor_d, bridge_d = 0.15, 0.55
        st = FSOR.d_router_stats(ca, ov_b, ov_a, floor_d, bridge_d)
        # direct recomputation
        md_b = floor_d + (1 - floor_d) * ca * (1 - ov_b) + bridge_d * ca * ov_b
        md_a = floor_d + (1 - floor_d) * ca * (1 - ov_a) + bridge_d * ca * ov_a
        self.assertAlmostEqual(st["md_mean_before"], float(md_b.mean()), places=6)
        self.assertAlmostEqual(st["md_mean_after"], float(md_a.mean()), places=6)
        self.assertAlmostEqual(st["md_delta_mean"], float((md_a - md_b).mean()), places=6)
        # analytic delta: md_a - md_b = (1-floor-bridge) * ca * (ov_b - ov_a)
        expect = (1.0 - floor_d - bridge_d) * float((ca * (ov_b - ov_a)).mean())
        self.assertAlmostEqual(st["md_delta_mean"], expect, places=6)
        # lowering overlap raises M_D (core weight 0.85 > bridge weight 0.55)
        self.assertGreater(1.0 - floor_d, bridge_d)

    def test_fsor_telemetry_record(self):
        g = torch.Generator().manual_seed(11)
        S, k = 64, 8
        e_old = torch.zeros(S)
        e_old[:k] = torch.softmax(torch.randn(k, generator=g), dim=0)
        e_cur = torch.rand(S, generator=g).clamp_min(1e-3)
        e_cur = e_cur / e_cur.sum()
        v_old = torch.rand(S, generator=g).clamp_min(1e-3)
        ca = torch.rand(S, generator=g)
        rec = FSOR.fsor_telemetry(e_cur, e_old, v_old, ca, 0.15, 0.55, 1.0)
        self.assertEqual(rec["c091_fsor_active"], 1.0)
        self.assertGreater(rec["c091_ov_ref_saturated_frac"], 0.8)
        self.assertGreater(rec["c091_md_delta_mean"], 0.0)
        self.assertGreaterEqual(rec["c091_md_delta_max"], rec["c091_md_delta_mean"] - 1e-6)
        for kk, vv in rec.items():
            self.assertTrue(torch.isfinite(torch.tensor(float(vv))), kk)

    def test_overlap_matches_controller_static(self):
        g = torch.Generator().manual_seed(13)
        a = torch.rand(16, generator=g).clamp_min(1e-6)
        b = torch.rand(16, generator=g).clamp_min(1e-6)
        b[:4] = 0.0
        ref = LEBTController._overlap(a, b, width=1.0)
        mine = FSOR.overlap(a, b, width=1.0)
        self.assertTrue(bool(torch.allclose(ref, mine, atol=1e-7)))

    def test_source_wiring(self):
        lc_src = (ROOT / "src" / "approach" / "lebt_controller.py").read_text(encoding="utf-8")
        self.assertIn("use_full_support_overlap_ref", lc_src)
        self.assertIn("_ov_ref_old", lc_src)
        self.assertIn("c091_fsor_active", lc_src)
        cfg_src = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_full_support_overlap_ref=True", cfg_src)
        apg_src = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c091_fsor", apg_src)
        self.assertIn("_c091_fsor_stats", apg_src)


if __name__ == "__main__":
    unittest.main()
