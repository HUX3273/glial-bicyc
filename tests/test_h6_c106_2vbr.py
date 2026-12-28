# -*- coding: utf-8 -*-
"""C106 2VBR unit tests (CPU, no GPU, no training).

Contract coverage:
  V1  flag exists only on the H6-AR H6InvariantConfig entry and honours the
      GLIA_H6_C106=0 environment override;
  V2  two_view_pooled is exact: z == 0.5 (f(x) + f(flip x)), gap equals the
      relative mean flip displacement; a flip-invariant model gives z == f(x)
      and gap == 0;
  V3  refit_pair_features(enabled=False) is the parent single-view pair and
      performs no flip forward (forward-count proof);
  V4  refit_pair_features(enabled=True) returns the two-view pooled pair for
      both models and equals the parent pair exactly for flip-invariant
      models; a linear model satisfies the pooled-mean identity;
  V5  RefitPairStats aggregates batches/samples/view gaps exactly and emits an
      h6_c106_2vbr record with finite numeric activation fields;
  V6  source wiring: both boundary-refit loops and the paired affine teacher
      route through h6_c106_2vbr; config enables the flag on H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c106_2vbr as TVBR  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _FlipSensitiveModel(nn.Module):
    def __init__(self, dim=6, img=8, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.w = nn.Parameter(torch.randn(dim, 3 * img * img, generator=g),
                              requires_grad=False)
        self.calls = 0

    def forward(self, x):
        self.calls += 1
        return x.reshape(x.shape[0], -1) @ self.w.t()


class _FlipInvariantModel(nn.Module):
    def __init__(self, dim=4, img=8, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        w = torch.randn(dim, 3, img, img, generator=g)
        self.w = nn.Parameter(0.5 * (w + torch.flip(w, dims=(3,))),
                              requires_grad=False)
        self.calls = 0

    def forward(self, x):
        self.calls += 1
        return torch.einsum("bchw,dchw->bd", x, self.w)


class _LinearModel(nn.Module):
    """Exact linear map: pooled features equal the average of the two views."""

    def __init__(self, dim=5, img=4, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.lin = nn.Linear(3 * img * img, dim, bias=False)
        with torch.no_grad():
            self.lin.weight.copy_(torch.randn(dim, 3 * img * img, generator=g))

    def forward(self, x):
        return self.lin(x.reshape(x.shape[0], -1))


class TestC106TVBR(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        self.assertTrue(bool(candidate_h6_config("H6-AR").use_boundary_refit_two_view_pairs))
        self.assertFalse(bool(H6InvariantConfig().use_boundary_refit_two_view_pairs))
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_flag_enabled_respects_env_override(self):
        cfg = candidate_h6_config("H6-AR")
        old = os.environ.pop("GLIA_H6_C106", None)
        try:
            self.assertTrue(TVBR.flag_enabled(cfg))
            self.assertFalse(TVBR.flag_enabled(None))
            self.assertFalse(TVBR.flag_enabled(H6InvariantConfig()))
            os.environ["GLIA_H6_C106"] = "0"
            self.assertFalse(TVBR.flag_enabled(cfg))
        finally:
            os.environ.pop("GLIA_H6_C106", None)
            if old is not None:
                os.environ["GLIA_H6_C106"] = old

    def test_two_view_pooled_exact(self):
        g = torch.Generator().manual_seed(3)
        x = torch.randn(7, 3, 8, 8, generator=g)
        m = _FlipSensitiveModel(dim=6, img=8, seed=4)
        z, gap = TVBR.two_view_pooled(m, x)
        zp = m(x)
        zn = m(torch.flip(x, dims=(3,)))
        self.assertTrue(bool(torch.allclose(z, 0.5 * (zp + zn), atol=1e-6)))
        ref_gap = float((zp - zn).norm(dim=1).mean()) / (float(zp.norm(dim=1).mean()) + 1e-8)
        self.assertAlmostEqual(gap, ref_gap, places=6)
        self.assertGreater(gap, 1e-3)
        inv = _FlipInvariantModel(dim=4, img=8, seed=5)
        zi, gi = TVBR.two_view_pooled(inv, x)
        self.assertTrue(bool(torch.allclose(zi, inv(x), atol=1e-5)))
        self.assertLess(gi, 1e-5)

    def test_refit_pair_disabled_is_parent_and_no_flip(self):
        g = torch.Generator().manual_seed(6)
        x = torch.randn(5, 3, 8, 8, generator=g)
        new = _FlipSensitiveModel(dim=6, img=8, seed=7)
        old = _FlipSensitiveModel(dim=6, img=8, seed=8)
        z_new, z_old, extra = TVBR.refit_pair_features(new, old, x, False)
        self.assertIsNone(extra)
        self.assertEqual(new.calls, 1)
        self.assertEqual(old.calls, 1)
        self.assertTrue(bool(torch.equal(z_new, new(x))))
        self.assertTrue(bool(torch.equal(z_old, old(x))))
        # enabled consumes the two views of each model
        n_new, n_old = new.calls, old.calls
        z_new2, z_old2, gaps = TVBR.refit_pair_features(new, old, x, True)
        self.assertEqual(new.calls - n_new, 2)
        self.assertEqual(old.calls - n_old, 2)
        self.assertIsNotNone(gaps)
        self.assertFalse(bool(torch.allclose(z_new2, z_new)))

    def test_refit_pair_enabled_flip_invariant_identity_and_linear_identity(self):
        g = torch.Generator().manual_seed(9)
        x = torch.randn(6, 3, 8, 8, generator=g)
        new = _FlipInvariantModel(dim=4, img=8, seed=10)
        old = _FlipInvariantModel(dim=4, img=8, seed=11)
        z_new, z_old, _ = TVBR.refit_pair_features(new, old, x, False)
        z_new2, z_old2, gaps = TVBR.refit_pair_features(new, old, x, True)
        self.assertTrue(bool(torch.allclose(z_new2, z_new, atol=1e-5)))
        self.assertTrue(bool(torch.allclose(z_old2, z_old, atol=1e-5)))
        self.assertLess(gaps[0], 1e-5)
        self.assertLess(gaps[1], 1e-5)
        lin = _LinearModel(dim=5, img=4, seed=12)
        xl = torch.randn(5, 3, 4, 4, generator=g)
        zl, _ = TVBR.two_view_pooled(lin, xl)
        zp = lin(xl)
        zn = lin(torch.flip(xl, dims=(3,)))
        self.assertTrue(bool(torch.allclose(zl, 0.5 * (zp + zn), atol=1e-6)))
        self.assertTrue(bool(torch.allclose(zl, lin(0.5 * (xl + torch.flip(xl, dims=(3,)))),
                                           atol=1e-5)))

    def test_stats_aggregation_and_record(self):
        st = TVBR.RefitPairStats()
        self.assertEqual(st.record(3, 5)["c106_pooled_batches"], 0)
        st.update(8, 0.2, 0.4)
        st.update(4, 0.4, 0.2)
        rec = st.record(3, 5)
        self.assertEqual(rec["event"], "h6_c106_2vbr")
        self.assertEqual(rec["task"], 3)
        self.assertEqual(rec["c106_refit_epochs"], 5)
        self.assertEqual(rec["c106_pooled_batches"], 2)
        self.assertEqual(rec["c106_pooled_samples"], 12)
        self.assertAlmostEqual(rec["c106_view_gap_old"], 0.3, places=7)
        self.assertAlmostEqual(rec["c106_view_gap_new"], 0.3, places=7)
        for k, v in rec.items():
            if k.startswith("c106_"):
                self.assertTrue(float(v) == float(v))

    def test_source_wiring(self):
        bc = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("h6_c106_2vbr.flag_enabled", bc)
        self.assertIn("h6_c106_2vbr.refit_pair_features", bc)
        self.assertEqual(bc.count("h6_c106_2vbr.refit_pair_features"), 2)
        self.assertIn("h6_c106_2vbr.two_view_pooled", bc)
        self.assertIn("_c106_stats.record", bc)
        self.assertIn('"event": "h6_c106_2vbr"', (ROOT / "src" / "approach" / "h6_c106_2vbr.py").read_text(encoding="utf-8"))
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_boundary_refit_two_view_pairs=True", cfg)
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_boundary_refit_two_view_pairs: bool = False", ops)


if __name__ == "__main__":
    unittest.main()
