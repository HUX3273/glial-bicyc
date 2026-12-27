"""C069 TRD: affine-centroid-consistent transport write (unittest, CPU).

Covers the TRD Verification Contract: centroid-shift definition, pure-translation
drift (no spurious shift), constant-offset removal, centroid alignment after
debiasing, zero-grad/detach semantics, H6-AR-only flag gating with env override,
telemetry record/tracker contract, and source wiring in _adapt_routed.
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

from approach import h6_c069_trd  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_affine_support import fit_ridge_affine  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _OffsetNet(nn.Module):
    """Identity plus a fixed offset vector (pure translation test map)."""

    def __init__(self, offset):
        super().__init__()
        self.register_buffer("offset", offset.detach().clone().float())

    def forward(self, x):
        return x + self.offset


class _NonlinearAdapter(nn.Module):
    def __init__(self, s=8, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.l1 = nn.Linear(s, 16)
        self.l2 = nn.Linear(16, s)
        with torch.no_grad():
            for p in self.parameters():
                p.copy_(torch.randn(p.shape, generator=g) * 0.3)

    def forward(self, x):
        return self.l2(torch.nn.functional.gelu(self.l1(x)))


class TestC069TRD(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        self.assertTrue(bool(candidate_h6_config("H6-AR").use_trd_transport_debias))
        self.assertFalse(bool(H6InvariantConfig().use_trd_transport_debias))
        self.assertFalse(bool(getattr(candidate_h6_config("C015"), "use_trd_transport_debias", False)))
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_flag_enabled_respects_env_override(self):
        cfg = candidate_h6_config("H6-AR")
        old = os.environ.pop("GLIA_H6_TRD", None)
        try:
            self.assertTrue(h6_c069_trd.flag_enabled(cfg))
            self.assertFalse(h6_c069_trd.flag_enabled(None))
            self.assertFalse(h6_c069_trd.flag_enabled(H6InvariantConfig()))
            os.environ["GLIA_H6_TRD"] = "0"
            self.assertFalse(h6_c069_trd.flag_enabled(cfg))
        finally:
            os.environ.pop("GLIA_H6_TRD", None)
            if old is not None:
                os.environ["GLIA_H6_TRD"] = old

    def test_centroid_shift_matches_definition(self):
        g = torch.Generator().manual_seed(3)
        centres = torch.randn(6, 8, generator=g)
        net = _NonlinearAdapter(8, seed=7).eval()
        w = torch.eye(8) + 0.05 * torch.randn(8, 8, generator=g)
        b = 0.2 * torch.randn(8, generator=g)
        delta, per_class = h6_c069_trd.centroid_shift(net, centres, w, b)
        expect = net(centres) - (centres @ w + b)
        self.assertEqual(tuple(per_class.shape), (6, 8))
        self.assertTrue(bool(torch.allclose(per_class, expect, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(delta, expect.mean(dim=0), atol=1e-6)))
        self.assertEqual(delta.device, centres.device)

    def test_centroid_shift_rejects_bad_shapes(self):
        centres = torch.randn(4, 8)
        net = _OffsetNet(torch.zeros(8))
        with self.assertRaises(ValueError):
            h6_c069_trd.centroid_shift(net, centres, torch.eye(7), torch.zeros(8))
        with self.assertRaises(ValueError):
            h6_c069_trd.centroid_shift(net, centres, torch.eye(8), torch.zeros(7))

    def test_pure_translation_drift_gives_no_shift(self):
        g = torch.Generator().manual_seed(11)
        x = torch.randn(400, 8, generator=g)
        t = torch.tensor([0.7, -0.4, 0.2, 0.9, -0.6, 0.1, 0.3, -0.8])
        y = x + t
        w, b = fit_ridge_affine(x, y)
        centres = torch.randn(5, 8, generator=g) - 2.0
        delta, _ = h6_c069_trd.centroid_shift(_OffsetNet(t), centres, w, b)
        # The affine teacher recovers the pure translation -> no spurious shift.
        self.assertLess(float(delta.norm()), 1e-2)

    def test_constant_offset_error_is_removed_exactly(self):
        g = torch.Generator().manual_seed(13)
        x = torch.randn(400, 8, generator=g)
        t = torch.tensor([0.5, 0.25, -0.3, 0.1, -0.2, 0.4, -0.15, 0.3])
        y = x + t
        w, b = fit_ridge_affine(x, y)
        e = torch.tensor([-0.08, 0.04, 0.02, -0.05, 0.03, 0.06, -0.01, 0.02])
        centres = torch.randn(5, 8, generator=g)
        mapped_fn = _OffsetNet(t + e)
        delta, _ = h6_c069_trd.centroid_shift(mapped_fn, centres, w, b)
        self.assertTrue(bool(torch.allclose(delta, e, atol=1e-3)))
        mapped = mapped_fn(centres)
        teacher = centres @ w + b
        debiased = h6_c069_trd.apply_debias(mapped, delta, enabled=True)
        self.assertTrue(bool(torch.allclose(debiased.mean(dim=0), teacher.mean(dim=0), atol=2e-3)))

    def test_debias_aligns_centroids_for_nonlinear_map(self):
        g = torch.Generator().manual_seed(17)
        centres = torch.randn(7, 8, generator=g)
        net = _NonlinearAdapter(8, seed=21).eval()
        w = torch.eye(8) + 0.1 * torch.randn(8, 8, generator=g)
        b = torch.randn(8, generator=g)
        delta, _ = h6_c069_trd.centroid_shift(net, centres, w, b)
        mapped = net(centres)
        teacher = centres @ w + b
        debiased = h6_c069_trd.apply_debias(mapped, delta, enabled=True)
        self.assertTrue(bool(torch.allclose(
            debiased.mean(dim=0), teacher.mean(dim=0), atol=1e-5)))
        # And the shift equals the gap between the mapped and teacher centroids.
        gap = mapped.mean(0) - teacher.mean(0)
        self.assertTrue(bool(torch.allclose(gap, delta, atol=1e-6)))

    def test_apply_debias_disabled_is_identity(self):
        m = torch.randn(3, 8)
        d = torch.randn(8)
        out = h6_c069_trd.apply_debias(m, d, enabled=False)
        self.assertTrue(out is m)
        out_none = h6_c069_trd.apply_debias(m, None, enabled=True)
        self.assertTrue(out_none is m)
        out = h6_c069_trd.apply_debias(m, d, enabled=True)
        self.assertTrue(bool(torch.allclose(out, m - d)))

    def test_centroid_shift_is_detached_no_grad(self):
        centres = torch.randn(4, 8, requires_grad=True)
        net = _NonlinearAdapter(8, seed=5)
        for p in net.parameters():
            p.requires_grad_(True)
        delta, per_class = h6_c069_trd.centroid_shift(net, centres, torch.eye(8), torch.zeros(8))
        self.assertFalse(delta.requires_grad)
        self.assertFalse(per_class.requires_grad)
        self.assertTrue(delta.grad_fn is None)

    def test_record_and_tracker_contract(self):
        g = torch.Generator().manual_seed(23)
        centres = torch.randn(5, 8, generator=g) + 1.5
        net = _NonlinearAdapter(8, seed=9).eval()
        w, b = torch.eye(8), torch.zeros(8)
        delta, per_class = h6_c069_trd.centroid_shift(net, centres, w, b)
        with torch.no_grad():
            mapped = net(centres)
        rec = h6_c069_trd.make_record(3, delta, per_class, centres, mapped)
        self.assertEqual(rec["event"], h6_c069_trd.EVENT)
        self.assertEqual(rec["trd_calls"], 1)
        self.assertEqual(rec["trd_classes"], 5)
        for key in ("trd_shift_norm", "trd_shift_rel", "trd_shift_cos_disp",
                    "trd_resid_rms", "trd_resid_rms_rel"):
            self.assertTrue(torch.isfinite(torch.tensor(float(rec[key]))), key)
        self.assertGreaterEqual(rec["trd_shift_norm"], 0.0)
        self.assertLessEqual(rec["trd_shift_cos_disp"], 1.0 + 1e-6)
        trk = h6_c069_trd.TRDTracker()
        trk.on_boundary(rec)
        trk.on_boundary(rec)
        self.assertEqual(trk.boundaries, 2)
        self.assertEqual(trk.calls, 2)
        self.assertEqual(trk.classes_total, 10)
        self.assertEqual(trk.last["task"], 3)

    def test_source_wiring_in_adapt_routed(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c069_trd", src)
        self.assertIn("h6_c069_trd.centroid_shift", src)
        self.assertIn("h6_c069_trd.apply_debias(mu_new, _trd_shift", src)
        self.assertIn("h6_c069_trd.flag_enabled", src)


if __name__ == "__main__":
    unittest.main()
