"""C145 AGO: mastery-gated opening of the boundary adapter gate P_A.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_c145_boundary_adapter_gate_opening),
      honours GLIA_H6_AGO=0, default/None/legacy are False;
  T2  open_fraction: exact 0 in the dead zone (D <= D0 = 10), quadratic ramp
      (D = 15 -> 0.0625, D = 20 -> 0.25, D = 25 -> 0.5625), exact 1 for
      D >= D0 + W = 30, monotone;
  T3  current_mastery reads the task's MGO mastery state (_mgo_D): missing /
      None / dead-zone -> 0, 200ep-like D -> 1;
  T4  GateOpenedAdapter: forward equals x + (net(x)-x) @ ((1-m)P + mI),
      equals the parent routed map at m = 0, equals the bare adapter at m = 1;
      gradients reach the adapter parameters with the right chain rule;
  T5  open_adapter_map selection (parent ctl.wrap for m == 0 or P_A missing,
      gate-opened wrapper for m > 0) and trace identities
      tr(P_m) - tr(P) = m tr(I - P);
  T6  telemetry_record fields are numeric and carry the declared guard
      counters (ago_active, ago_boundaries_delta);
  T7  source wiring: hook sites in bicyc_lebt (open_adapter_map + telemetry in
      _adapt_routed), the H6-AR config entry, the dataclass field.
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

from approach import h6_c145_ago as A  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _Owner:
    def __init__(self, D=None):
        if D is not None:
            self._mgo_D = float(D)


class _Lin(nn.Module):
    def __init__(self, S, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.w = nn.Parameter(torch.randn(S, S, generator=g) * 0.2)
        self.b = nn.Parameter(torch.randn(S, generator=g) * 0.05)

    def forward(self, x):
        return x @ self.w + self.b


def _psd_mask(S=6, seed=1):
    g = torch.Generator().manual_seed(seed)
    Q, _ = torch.linalg.qr(torch.randn(S, S, generator=g))
    lam = torch.rand(S, generator=g) * 0.85 + 0.15
    P = (Q * lam) @ Q.t()
    return 0.5 * (P + P.t())


class _ParentRouted(nn.Module):
    def __init__(self, net, P):
        super().__init__()
        self.net = net
        self.register_buffer("P", P.detach().float().clone(), persistent=False)

    def forward(self, x):
        return x + (self.net(x) - x) @ self.P


class _Ctl:
    def __init__(self, P):
        self.P_A = P
        self.wrapped = None

    def wrap(self, net, which):
        self.wrapped = ("wrap", which, net)
        if self.P_A is None:
            return net
        return _ParentRouted(net, self.P_A)


class TestC145Ago(unittest.TestCase):
    # ---------------------------------------------------------------- T1
    def test_t1_flag_only_on_h6ar(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(cfg, "use_c145_boundary_adapter_gate_opening", False)))
        self.assertTrue(A.flag_enabled(cfg))
        legacy = H6InvariantConfig()
        self.assertFalse(bool(getattr(legacy, "use_c145_boundary_adapter_gate_opening", True)))
        self.assertFalse(A.flag_enabled(legacy))
        self.assertFalse(A.flag_enabled(None))
        # other registered variants do not carry the flag
        for name in ("C001", "C015", "C020", "C023", "QMC-GC", "QMC-GC-C003"):
            other = candidate_h6_config(name)
            if other is not None:
                self.assertFalse(
                    bool(getattr(other, "use_c145_boundary_adapter_gate_opening", False)),
                    f"{name} unexpectedly carries the AGO flag")
        os.environ[A.ENV_FLAG] = "0"
        try:
            self.assertFalse(A.flag_enabled(cfg))
        finally:
            os.environ.pop(A.ENV_FLAG, None)
        self.assertTrue(A.flag_enabled(cfg))

    # ---------------------------------------------------------------- T2
    def test_t2_open_fraction(self):
        self.assertEqual(A.open_fraction(0.0), 0.0)
        self.assertEqual(A.open_fraction(3.0), 0.0)
        self.assertEqual(A.open_fraction(10.0), 0.0)
        self.assertAlmostEqual(A.open_fraction(15.0), 0.0625, places=12)
        self.assertAlmostEqual(A.open_fraction(20.0), 0.25, places=12)
        self.assertAlmostEqual(A.open_fraction(25.0), 0.5625, places=12)
        self.assertEqual(A.open_fraction(30.0), 1.0)
        self.assertEqual(A.open_fraction(171.0), 1.0)
        self.assertEqual(A.open_fraction(float("nan")), 0.0)
        vals = [A.open_fraction(10.0 + k) for k in range(0, 21)]
        self.assertTrue(all(b >= a for a, b in zip(vals, vals[1:])))

    # ---------------------------------------------------------------- T3
    def test_t3_current_mastery_reads_mgo_state(self):
        self.assertEqual(A.current_mastery(_Owner()), 0.0)
        self.assertEqual(A.current_mastery(_Owner(0.0)), 0.0)
        self.assertEqual(A.current_mastery(_Owner(3.07)), 0.0)
        self.assertAlmostEqual(A.current_mastery(_Owner(20.0)), 0.25, places=12)
        self.assertEqual(A.current_mastery(_Owner(171.0)), 1.0)

    # ---------------------------------------------------------------- T4
    def test_t4_gate_opened_adapter_forward_and_grad(self):
        torch.manual_seed(0)
        S = 6
        net = _Lin(S)
        P = _psd_mask(S)
        x = torch.randn(4, S, requires_grad=True)
        for m in (0.0, 0.3, 1.0):
            wrapped = A.GateOpenedAdapter(net, P, m)
            out = wrapped(x)
            Pm = (1.0 - m) * P + m * torch.eye(S)
            ref = x + (net(x) - x) @ Pm
            self.assertTrue(torch.allclose(out, ref, atol=1e-6))
            self.assertTrue(torch.allclose(out.detach(), x.detach() + (net(x).detach() - x.detach()) @ Pm, atol=1e-6))
        # m=0 equals parent routed map; m=1 equals bare adapter
        self.assertTrue(torch.allclose(A.GateOpenedAdapter(net, P, 0.0)(x), _ParentRouted(net, P)(x), atol=1e-6))
        self.assertTrue(torch.allclose(A.GateOpenedAdapter(net, P, 1.0)(x), net(x), atol=1e-6))
        # gradient reaches adapter parameters through P_m
        w0 = net.w.detach().clone()
        wrapped = A.GateOpenedAdapter(net, P, 0.5)
        loss = (wrapped(x) ** 2).sum()
        loss.backward()
        self.assertIsNotNone(net.w.grad)
        self.assertGreater(float(net.w.grad.abs().sum()), 0.0)
        self.assertTrue(torch.allclose(net.w.detach(), w0))  # no in-place mutation

    # ---------------------------------------------------------------- T5
    def test_t5_open_adapter_map_selection_and_trace(self):
        S = 6
        net = _Lin(S)
        P = _psd_mask(S)
        ctl = _Ctl(P)
        parent = A.open_adapter_map(ctl, net, 0.0)
        self.assertIsInstance(parent, _ParentRouted)
        self.assertEqual(ctl.wrapped[1], "A")
        ctl2 = _Ctl(P)
        opened = A.open_adapter_map(ctl2, net, 0.6)
        self.assertIsInstance(opened, A.GateOpenedAdapter)
        self.assertIsNone(ctl2.wrapped)
        expected = 0.4 * P + 0.6 * torch.eye(S)
        self.assertTrue(torch.allclose(opened.P, expected, atol=1e-6))
        # missing P_A falls back to the parent wrapper (no-op)
        ctl3 = _Ctl(None)
        self.assertIs(A.open_adapter_map(ctl3, net, 0.9), net)
        # trace identities
        tr = float(torch.diagonal(P).sum())
        self.assertAlmostEqual(A.bypass_dimension(P), S - tr, places=5)
        for m in (0.0, 0.25, 0.5, 1.0):
            self.assertAlmostEqual(A.gate_trace_delta(P, m), m * (S - tr), places=5)
        self.assertEqual(A.bypass_dimension(None), 0.0)
        self.assertEqual(A.gate_trace_delta(None, 0.5), 0.0)

    # ---------------------------------------------------------------- T6
    def test_t6_telemetry_record(self):
        S = 6
        P = _psd_mask(S)
        owner = _Owner(25.0)
        rec = A.telemetry_record(owner, 7, 0.5, P)
        self.assertEqual(rec["event"], "h6_c145_ago")
        self.assertEqual(rec["task"], 7)
        for k, v in rec.items():
            if k in ("event", "phase"):
                continue
            self.assertIsInstance(v, (int, float), k)
        self.assertEqual(rec["ago_active"], 1.0)
        self.assertEqual(rec["ago_boundaries_delta"], 1.0)
        self.assertAlmostEqual(rec["ago_m_last_delta"], 0.5)
        self.assertEqual(rec["ago_opened_delta"], 1.0)
        self.assertAlmostEqual(rec["ago_gate_trace_delta"], 0.5 * (S - float(torch.diagonal(P).sum())), places=5)
        rec0 = A.telemetry_record(owner, 1, 0.0, None)
        self.assertEqual(rec0["ago_opened_delta"], 0.0)
        self.assertEqual(rec0["ago_boundaries_delta"], 1.0)

    # ---------------------------------------------------------------- T7
    def test_t7_source_wiring(self):
        root = ROOT
        src = (root / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c145_ago", src)
        self.assertIn("h6_c145_ago.flag_enabled(_ago_cfg)", src)
        self.assertIn("h6_c145_ago.open_adapter_map(ctl, adapter, _ago_m)", src)
        self.assertIn("h6_c145_ago.telemetry_record(self, int(t), _ago_m, ctl.P_A)", src)
        # the opened map must be built in _adapt_routed, before the refit loop
        idx = src.index("def _adapt_routed")
        j = src.index("h6_c145_ago.open_adapter_map(ctl, adapter, _ago_m)", idx)
        self.assertLess(j, src.index("for epoch in range(self.nepochs // 2)", idx))
        cfg_src = (root / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_c145_boundary_adapter_gate_opening=True", cfg_src)
        ops = (root / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_c145_boundary_adapter_gate_opening: bool = False", ops)


if __name__ == "__main__":
    unittest.main()
