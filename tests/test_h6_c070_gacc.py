"""C070 GACC: gauge-fixed angular cycle closure (unittest, CPU).

Covers the GACC Verification Contract: exact scale invariance of the angular
cycle residual, orthogonality of its gradient to the output (no radial descent
direction -> the C058 crash path is closed identically), loss values at the
canonical angles, routed-cycle formula parity with LEBTSpectralTransport,
frozen-distiller gradient isolation + flag restore, H6-AR-only flag gating with
env override, telemetry record/tracker contract, and source wiring.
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

from approach import h6_c070_gacc  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _MLP(nn.Module):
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


class _ContractiveThenGelu(nn.Module):
    """Contractive residual distiller: v -> v + (0.3 v - v) @ I."""

    def forward(self, v):
        return 0.3 * v


class TestC070GACC(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        self.assertTrue(bool(candidate_h6_config("H6-AR").use_gacc_angular_cycle_closure))
        self.assertFalse(bool(H6InvariantConfig().use_gacc_angular_cycle_closure))
        self.assertFalse(bool(getattr(candidate_h6_config("C015"),
                                      "use_gacc_angular_cycle_closure", False)))
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_flag_enabled_respects_env_override(self):
        cfg = candidate_h6_config("H6-AR")
        old = os.environ.pop("GLIA_H6_GACC", None)
        try:
            self.assertTrue(h6_c070_gacc.flag_enabled(cfg))
            self.assertFalse(h6_c070_gacc.flag_enabled(None))
            self.assertFalse(h6_c070_gacc.flag_enabled(H6InvariantConfig()))
            os.environ["GLIA_H6_GACC"] = "0"
            self.assertFalse(h6_c070_gacc.flag_enabled(cfg))
        finally:
            os.environ.pop("GLIA_H6_GACC", None)
            if old is not None:
                os.environ["GLIA_H6_GACC"] = old

    def test_angular_loss_exact_scale_invariance(self):
        g = torch.Generator().manual_seed(5)
        u = torch.randn(6, 8, generator=g)
        v = torch.randn(6, 8, generator=g)
        net = _ContractiveThenGelu().eval()
        P = torch.eye(8)
        base, _ = h6_c070_gacc.angular_cycle_loss(v, net, P, u)
        for s in (0.05, 3.0, 25.0, 500.0):
            scaled, _ = h6_c070_gacc.angular_cycle_loss(s * v, net, P, u)
            self.assertAlmostEqual(float(base), float(scaled), places=6,
                                   msg=f"scale {s} changed the angular loss")

    def test_angular_grad_orthogonal_to_output(self):
        g = torch.Generator().manual_seed(7)
        u = torch.randn(5, 8, generator=g)
        v = torch.randn(5, 8, generator=g, requires_grad=True)
        net = nn.Identity()
        P = torch.eye(8)
        loss, _ = h6_c070_gacc.angular_cycle_loss(v, net, P, u)
        grad = torch.autograd.grad(loss, v)[0]
        inner = (grad * v.detach()).sum(dim=1)
        scale = grad.norm(dim=1) * v.detach().norm(dim=1)
        self.assertLess(float((inner.abs() / scale.clamp_min(1e-12)).max()), 1e-5)

    def test_angular_loss_canonical_values(self):
        u = torch.tensor([[1.0, 0.0], [1.0, 0.0], [1.0, 0.0]])
        w = torch.tensor([[2.0, 0.0], [-3.0, 0.0], [0.0, 4.0]])
        net = nn.Identity()
        P = torch.eye(2)
        per, cos = h6_c070_gacc.angular_cycle_loss(w, net, P, u)
        expect = torch.tensor([0.0, 2.0, 1.0])
        self.assertTrue(bool(torch.allclose(1.0 - cos, expect, atol=1e-6)))
        self.assertAlmostEqual(float(per), float(expect.mean()), places=6)

    def test_contractive_distiller_has_zero_radial_incentive(self):
        # Directly checks the C058 crash path is closed: for an affine
        # contractive D_g, L(s v) is exactly constant in s.
        g = torch.Generator().manual_seed(11)
        u = torch.randn(4, 8, generator=g)
        v = torch.randn(4, 8, generator=g)
        net = nn.Linear(8, 8, bias=False)
        with torch.no_grad():
            net.weight.copy_(0.3 * torch.eye(8))
        vals = []
        for s in (0.01, 0.1, 1.0, 10.0, 100.0):
            l, _ = h6_c070_gacc.angular_cycle_loss(s * v, net, torch.eye(8), u)
            vals.append(float(l))
        self.assertLess(max(vals) - min(vals), 1e-6)

    def test_route_cycle_matches_routed_transport_formula(self):
        g = torch.Generator().manual_seed(13)
        v = torch.randn(4, 8, generator=g)
        net = _MLP(8, seed=3).eval()
        a = torch.randn(8, 4, generator=g)
        P = a @ a.t()  # symmetric PSD mask-like operator
        out = h6_c070_gacc.route_cycle(v, net, P)
        expect = v + (net(v) - v) @ P
        self.assertTrue(bool(torch.allclose(out, expect, atol=1e-6)))

    def test_frozen_distiller_gets_no_grad_and_restore_works(self):
        g = torch.Generator().manual_seed(17)
        dnet = _MLP(8, seed=5)
        anet = _MLP(8, seed=9)
        self.assertTrue(all(p.requires_grad for p in dnet.parameters()))
        restore = h6_c070_gacc.freeze_parameters(dnet)
        self.assertTrue(all(not p.requires_grad for p in dnet.parameters()))
        old_means = torch.randn(5, 8, generator=g)
        P = torch.eye(8)
        loss, _ = h6_c070_gacc.angular_cycle_loss(anet(old_means), dnet, P, old_means)
        loss.backward()
        for p in dnet.parameters():
            self.assertTrue(p.grad is None or float(p.grad.abs().sum()) == 0.0)
        self.assertTrue(any(p.grad is not None and float(p.grad.abs().sum()) > 0.0
                            for p in anet.parameters()))
        restore()
        self.assertTrue(all(p.requires_grad for p in dnet.parameters()))

    def test_tracker_record_contract(self):
        before = {"ang_mean": 0.4, "cos_mean": 0.6, "cos_min": 0.2, "norm_ratio_mean": 1.0,
                  "n_classes": 5}
        after = {"ang_mean": 0.3, "cos_mean": 0.7, "cos_min": 0.3, "norm_ratio_mean": 0.95,
                 "n_classes": 5}
        trk = h6_c070_gacc.GACCTracker()
        rec = trk.on_boundary(task=4, before=before, after=after, calls=45,
                              weight=2.0 / 2.95, n_classes=25, trace_ratio=1.09)
        self.assertEqual(rec["event"], h6_c070_gacc.EVENT)
        self.assertEqual(rec["gacc_calls"], 45)
        self.assertEqual(rec["gacc_classes"], 25)
        self.assertAlmostEqual(rec["gacc_ang_before"], 0.4, places=6)
        self.assertAlmostEqual(rec["gacc_ang_after"], 0.3, places=6)
        self.assertGreaterEqual(rec["gacc_ang_improved_frac"], 0.0)
        self.assertAlmostEqual(rec["gacc_old_trace_ratio_mean"], 1.09, places=6)
        self.assertEqual(rec["gacc_boundaries"], 1)
        trk.on_boundary(task=5, before=before, after=after, calls=45,
                        weight=2.0 / 2.95, n_classes=30, trace_ratio=1.10)
        self.assertEqual(trk.boundaries, 2)
        self.assertEqual(trk.calls_total, 90)
        self.assertEqual(trk.classes_total, 55)

    def test_metrics_eval_only(self):
        g = torch.Generator().manual_seed(19)
        u = torch.randn(5, 8, generator=g)
        v = torch.randn(5, 8, generator=g) * 3.0
        net = _MLP(8, seed=3)
        m = h6_c070_gacc.angular_cycle_metrics(v, net, torch.eye(8), u)
        for key in ("ang_mean", "cos_mean", "cos_min", "norm_ratio_mean"):
            self.assertTrue(torch.isfinite(torch.tensor(float(m[key]))), key)
        self.assertEqual(m["n_classes"], 5)

    def test_source_wiring(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c070_gacc", src)
        self.assertIn("h6_c070_gacc.angular_cycle_loss", src)
        self.assertIn("h6_c070_gacc.freeze_parameters", src)
        self.assertIn("h6_c070_gacc.flag_enabled", src)
        self.assertIn("float(self.lambda_cycle) / max(float(self.lambda_bi), 1e-8)", src)


if __name__ == "__main__":
    unittest.main()
