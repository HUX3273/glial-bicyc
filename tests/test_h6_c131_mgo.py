"""C131 MGO: mastery-gated opening of the routed distiller gate.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_mastery_gated_distiller_gate),
      honours GLIA_H6_MGO=0, default/None/legacy are False;
  T2  open_fraction: exact 0 in the dead zone (D <= D0 = 10), quadratic ramp
      (D = 15 -> 0.0625, D = 20 -> 0.25, D = 25 -> 0.5625), exact 1 for
      D >= D0 + W = 30, monotone;
  T3  update(): first-epoch reference capture over B batches, mastery
      integration D += mu / B; 10ep-like schedule stays exactly m = 0
      (gate closed, parent object); 200ep-like schedule reaches m = 1;
  T4  GateOpenedTransport: forward equals x + (net(x)-x) @ ((1-m)P + mI),
      equals the parent routed map at m = 0, equals the bare distiller at
      m = 1; autograd Jacobian equals (I - P_m) + J_net P_m; distiller
      parameter gradients identical to the parent (chain rule through P_m);
  T5  open_gate_map selection (parent wrapper for m == 0, gate-opened wrapper
      for m > 0) and trace identities tr(P_m) - tr(P) = m tr(I - P);
  T6  telemetry_record fields are numeric and delta-reset clean;
  T7  source wiring: hook sites in bicyc_lebt (reset in pre_train_process,
      update + open_gate_map in _distill_routed, emission in
      create_distributions), the H6-AR config entry, the dataclass field.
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

from approach import h6_c131_mgo as M  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _Owner:
    def __init__(self, B=4):
        M.reset_task(self, B)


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


class _Ctl:
    def __init__(self, P):
        self.P_D = P
        self._wrapped = None

    def wrap(self, net, which):
        self._wrapped = ("wrap", which, net)
        return _ParentRouted(net, self.P_D)


class _ParentRouted(nn.Module):
    def __init__(self, net, P):
        super().__init__()
        self.net = net
        self.register_buffer("P", P.detach().float().clone(), persistent=False)

    def forward(self, x):
        return x + (self.net(x) - x) @ self.P


class TestC131MGO(unittest.TestCase):

    def test_t1_flag_h6ar_only(self):
        self.assertFalse(H6InvariantConfig().use_mastery_gated_distiller_gate)
        self.assertTrue(candidate_h6_config("H6-AR").use_mastery_gated_distiller_gate)
        self.assertFalse(candidate_h6_config("C015").use_mastery_gated_distiller_gate)
        self.assertFalse(candidate_h6_config("QMC-GC").use_mastery_gated_distiller_gate)
        cfg = H6InvariantConfig(use_mastery_gated_distiller_gate=True)
        self.assertTrue(M.flag_enabled(cfg))
        self.assertFalse(M.flag_enabled(None))
        old = os.environ.get(M.ENV_FLAG)
        try:
            os.environ[M.ENV_FLAG] = "0"
            self.assertFalse(M.flag_enabled(cfg))
        finally:
            if old is None:
                os.environ.pop(M.ENV_FLAG, None)
            else:
                os.environ[M.ENV_FLAG] = old
        self.assertTrue(M.flag_enabled(cfg))

    def test_t2_open_fraction_law(self):
        self.assertEqual(M.open_fraction(0.0), 0.0)
        self.assertEqual(M.open_fraction(5.0), 0.0)
        self.assertEqual(M.open_fraction(M.D_START), 0.0)
        self.assertAlmostEqual(M.open_fraction(15.0), 0.0625, places=12)
        self.assertAlmostEqual(M.open_fraction(20.0), 0.25, places=12)
        self.assertAlmostEqual(M.open_fraction(25.0), 0.5625, places=12)
        self.assertEqual(M.open_fraction(M.D_START + M.D_RAMP), 1.0)
        self.assertEqual(M.open_fraction(1e6), 1.0)
        ds = [M.D_START - 1.0, M.D_START, 12.0, 20.0, 30.0, 60.0]
        ms = [M.open_fraction(d) for d in ds]
        for a, b in zip(ms, ms[1:]):
            self.assertLessEqual(a, b)
        self.assertAlmostEqual(M.open_fraction(float("nan")), 0.0, places=12)

    def test_t3_short_budget_exact_noop(self):
        # 10ep-like: B = 17 batches/epoch, epoch-0 CE = 1.0, later CE = 0.05.
        owner = _Owner(B=17)
        ms = []
        for b in range(17 * 10):
            loss = torch.tensor(1.0 if b < 17 else 0.05)
            ms.append(M.update(owner, loss, _psd_mask()))
        self.assertEqual(max(ms), 0.0)
        self.assertEqual(min(ms), 0.0)
        self.assertLess(float(owner._mgo_D), M.D_START)
        rec = M.telemetry_record(owner, 5)
        self.assertEqual(rec["event"], "h6_c131_mgo")
        self.assertEqual(rec["mgo_open_frac_delta"], 0.0)
        self.assertEqual(rec["mgo_m_last_delta"], 0.0)

    def test_t3b_long_budget_opens_gate(self):
        # 200ep-like: CE drops to ~0 after the first epoch.
        owner = _Owner(B=8)
        ms = []
        for b in range(8 * 200):
            loss = torch.tensor(2.0 if b < 8 else 0.01)
            ms.append(M.update(owner, loss, _psd_mask()))
        # first epoch is the reference only: m == 0 there
        self.assertTrue(all(x == 0.0 for x in ms[:8]))
        # dead zone: no opening until D > 10
        self.assertTrue(all(x == 0.0 for x in ms[:8 * 11]))
        self.assertTrue(any(x > 0.0 for x in ms[8 * 11:]))
        # full opening well before the task ends
        self.assertEqual(ms[-1], 1.0)
        rec = M.telemetry_record(owner, 9)
        self.assertGreater(rec["mgo_open_frac_delta"], 0.8)
        self.assertGreater(rec["mgo_m_mean_delta"], 0.8)
        self.assertEqual(rec["mgo_m_last_delta"], 1.0)
        self.assertGreater(rec["mgo_mastery_epochs_delta"], 150.0)
        self.assertGreater(rec["mgo_gate_trace_delta"], 0.0)

    def test_t4_gate_opened_transport_forward_and_jacobian(self):
        S = 6
        net = _Lin(S, seed=3)
        P = _psd_mask(S)
        x = torch.randn(4, S, generator=torch.Generator().manual_seed(9))
        parent = _ParentRouted(net, P)(x)
        m0 = M.GateOpenedTransport(net, P, 0.0)(x)
        self.assertTrue(torch.allclose(m0, parent, atol=1e-6, rtol=0))
        m1 = M.GateOpenedTransport(net, P, 1.0)(x)
        self.assertTrue(torch.allclose(m1, net(x), atol=1e-6, rtol=0))
        # forward of intermediate m is the parent map with P_m = (1-m)P + mI
        m = 0.35
        Pm = (1.0 - m) * P + m * torch.eye(S)
        expect = x + (net(x) - x) @ Pm
        got = M.GateOpenedTransport(net, P, m)(x)
        self.assertTrue(torch.allclose(got, expect, atol=1e-6, rtol=0))
        # autograd Jacobian: row-vector convention dy_i/dx_j
        xg = x[:1].clone().requires_grad_(True)
        dim = S
        rows = []
        for i in range(dim):
            g = torch.autograd.grad(M.GateOpenedTransport(net, P, m)(xg)[0, i], xg,
                                    retain_graph=True)[0][0]
            rows.append(g)
        J_fd = torch.stack(rows, 0)                      # J[i,j] = dy_i/dx_j
        W = net.w.detach()
        J_exact = torch.eye(S) - Pm + Pm @ W.T           # dy_i/dx_j = I - P_m + P_m J_net^T
        self.assertTrue(torch.allclose(J_fd, J_exact, atol=1e-5, rtol=1e-5))
        # distiller parameter gradients equal the parent map's with P_m
        net.zero_grad()
        loss = (M.GateOpenedTransport(net, P, m)(x) ** 2).sum()
        loss.backward()
        gw = net.w.grad.clone()
        gb = net.b.grad.clone()
        ref = (x + (net(x) - x) @ Pm)
        net.zero_grad()
        (ref ** 2).sum().backward()
        self.assertTrue(torch.allclose(gw, net.w.grad, atol=1e-6, rtol=0))
        self.assertTrue(torch.allclose(gb, net.b.grad, atol=1e-6, rtol=0))

    def test_t5_open_gate_map_and_trace(self):
        S = 6
        P = _psd_mask(S)
        net = _Lin(S, seed=5)
        ctl = _Ctl(P)
        x = torch.randn(2, S, generator=torch.Generator().manual_seed(2))
        g0 = M.open_gate_map(ctl, net, 0.0)
        self.assertEqual(ctl._wrapped[0], "wrap")
        self.assertTrue(isinstance(g0, _ParentRouted))
        g1 = M.open_gate_map(ctl, net, 0.5)
        self.assertTrue(isinstance(g1, M.GateOpenedTransport))
        self.assertTrue(torch.allclose(g0(x), x + (net(x) - x) @ P, atol=1e-6, rtol=0))
        # trace identity: tr(P_m) - tr(P) = m * (S - tr(P)) = m * bypass_dim
        bd = M.bypass_dimension(P)
        self.assertAlmostEqual(bd, float(S - torch.diagonal(P).sum()), places=5)
        self.assertEqual(M.gate_trace_delta(P, 0.0), 0.0)
        self.assertAlmostEqual(M.gate_trace_delta(P, 1.0), bd, places=5)
        self.assertAlmostEqual(M.gate_trace_delta(P, 0.5), 0.5 * bd, places=5)
        Pm1 = (1.0 - 1.0) * P + 1.0 * torch.eye(S)
        self.assertAlmostEqual(float(torch.diagonal(Pm1).sum()), float(S), places=5)
        self.assertEqual(M.bypass_dimension(None), 0.0)

    def test_t6_telemetry_numeric_and_delta_reset(self):
        owner = _Owner(B=4)
        for b in range(4 * 40):
            loss = torch.tensor(1.5 if b < 4 else 0.02)
            M.update(owner, loss, _psd_mask())
        rec1 = M.telemetry_record(owner, 5)
        for k, v in rec1.items():
            if k in ("event", "phase"):
                self.assertIsInstance(v, str)
            else:
                self.assertIsInstance(v, (int, float))
                self.assertTrue(v == v)
        self.assertGreater(rec1["mgo_batches_delta"], 0.0)
        self.assertEqual(rec1["mgo_active"], 1)
        # second emission with no new batches reports zero deltas
        rec2 = M.telemetry_record(owner, 5)
        self.assertEqual(rec2["mgo_batches_delta"], 0.0)
        self.assertEqual(rec2["mgo_open_frac_delta"], 0.0)
        self.assertEqual(rec2["mgo_gate_trace_delta"], 0.0)

    def test_t7_source_wiring(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c131_mgo", src)
        self.assertIn("h6_c131_mgo.reset_task(self, _mgo_B)", src)
        self.assertIn("h6_c131_mgo.update(self, base_loss, getattr(ctl, \"P_D\", None))", src)
        self.assertIn("h6_c131_mgo.open_gate_map(ctl, distiller, _mgo_m)", src)
        self.assertIn("h6_c131_mgo.telemetry_record(self, int(t))", src)
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_mastery_gated_distiller_gate=True", cfg)
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_mastery_gated_distiller_gate: bool = False", ops)
        self.assertIn('"event": "h6_c131_mgo"', (ROOT / "src" / "approach" / "h6_c131_mgo.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
