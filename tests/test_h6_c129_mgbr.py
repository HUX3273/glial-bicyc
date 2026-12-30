"""C129 MGBR: mastery-gated release of the routed anchor's bypass Jacobian.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_mastery_gated_bypass_release),
      honours GLIA_H6_MGBR=0, default/None/legacy are False;
  T2  dose_from_mastery: exact 1 in the dead zone (D <= 8), monotone decay,
      quadratic law at D = 28 -> 0.5, floor M_MIN at long horizon;
  T3  update(): first-epoch reference capture over B batches, mastery
      integration D += mu / B, dose trajectory on a 10ep-like schedule stays
      exactly 1 (dead zone), on a 200ep-like schedule reaches the floor;
  T4  GatedBypassMap: forward value bit-identical to the parent routed map for
      m < 1; input Jacobian = m (I - P) + J_net P (autograd check); distiller
      parameter gradients identical to the parent; m == 1 returns the parent;
  T5  bypass_dimension = tr(I - P) and gate_map identity/selection;
  T6  telemetry_record fields are numeric and max-aggregation friendly;
  T7  source wiring: both hook sites in bicyc_lebt (reset in pre_train_process,
      gate in _distill_routed, emission in create_distributions), the H6-AR
      config entry, the dataclass field and the event name.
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

from approach import h6_c129_mgbr as M  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _Owner:
    """Minimal stand-in for the Appr instance (only the state attributes)."""

    def __init__(self, B=4):
        M.reset_task(self, B)


class _Routed(nn.Module):
    """Parent-style routed map: y = x + (net(x) - x) @ P (LEBTSpectralTransport)."""

    def __init__(self, net, P):
        super().__init__()
        self.net = net
        self.register_buffer("P", P.clone(), persistent=False)

    def forward(self, x):
        return x + (self.net(x) - x) @ self.P


class _Lin(nn.Module):
    def __init__(self, S, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.w = nn.Parameter(torch.randn(S, S, generator=g) * 0.2)

    def forward(self, x):
        return x @ self.w


def _psd_mask(S=6, seed=1):
    g = torch.Generator().manual_seed(seed)
    Q, _ = torch.linalg.qr(torch.randn(S, S, generator=g))
    lam = torch.rand(S, generator=g) * 0.85 + 0.15
    P = (Q * lam) @ Q.t()
    return 0.5 * (P + P.t())


class TestC129MGBR(unittest.TestCase):

    def test_t1_flag_h6ar_only(self):
        self.assertFalse(H6InvariantConfig().use_mastery_gated_bypass_release)
        self.assertTrue(candidate_h6_config("H6-AR").use_mastery_gated_bypass_release)
        self.assertFalse(candidate_h6_config("C015").use_mastery_gated_bypass_release)
        self.assertFalse(candidate_h6_config("QMC-GC").use_mastery_gated_bypass_release)
        cfg = H6InvariantConfig(use_mastery_gated_bypass_release=True)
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

    def test_t2_dose_law(self):
        self.assertEqual(M.dose_from_mastery(0.0), 1.0)
        self.assertEqual(M.dose_from_mastery(4.0), 1.0)
        self.assertEqual(M.dose_from_mastery(M.D_START), 1.0)
        self.assertAlmostEqual(M.dose_from_mastery(M.D_START + M.D_SCALE), 0.5, places=12)
        self.assertAlmostEqual(M.dose_from_mastery(M.D_START + 2 * M.D_SCALE), 0.2, places=12)
        self.assertEqual(M.dose_from_mastery(1e6), M.M_MIN)
        ds = [M.D_START + x for x in (0.0, 1.0, 5.0, 20.0, 50.0, 200.0)]
        ms = [M.dose_from_mastery(d) for d in ds]
        for a, b in zip(ms, ms[1:]):
            self.assertGreaterEqual(a, b)

    def test_t3_mastery_update_short_budget_noop(self):
        # 10ep-like: B = 17 batches/epoch, epoch-0 CE = 1.0, later CE = 0.05.
        owner = _Owner(B=17)
        loss = torch.tensor(1.0)
        ms = []
        for b in range(17 * 10):
            if b >= 17:
                loss = torch.tensor(0.05)
            ms.append(M.update(owner, loss, 50.0))
        self.assertEqual(max(ms), 1.0)
        self.assertEqual(min(ms), 1.0)  # dead zone: exactly 1.0 over 10 epochs
        self.assertLess(float(owner._mgbr_D), M.D_START)
        rec = M.telemetry_record(owner, 5)
        self.assertEqual(rec["event"], "h6_c129_mgbr")
        self.assertEqual(rec["mgbr_active"], 1)
        self.assertEqual(rec["mgbr_batches"], 170)
        self.assertEqual(rec["mgbr_release_frac_delta"], 0.0)

    def test_t3b_mastery_update_long_budget_releases(self):
        owner = _Owner(B=17)
        loss = torch.tensor(1.0)
        ms = []
        for b in range(17 * 200):
            if b >= 17:
                loss = torch.tensor(0.05)
            ms.append(M.update(owner, loss, 50.0))
        self.assertEqual(ms[0], 1.0)
        self.assertEqual(max(ms), 1.0)
        self.assertLess(ms[-1], 0.25)
        self.assertGreaterEqual(ms[-1], M.M_MIN - 1e-12)
        # monotone non-increasing after the reference is frozen
        for a, b in zip(ms[40:], ms[41:]):
            self.assertGreaterEqual(a + 1e-12, b)
        rec = M.telemetry_record(owner, 19)
        self.assertGreater(rec["mgbr_release_frac_delta"], 0.5)
        self.assertLess(rec["mgbr_dose_mean_delta"], 0.6)
        self.assertGreater(rec["mgbr_mastery_epochs_delta"], 100.0)

    def test_t4_gated_bypass_forward_and_jacobian(self):
        S = 6
        P = _psd_mask(S)
        net = _Lin(S)
        base = _Routed(net, P)
        g = torch.Generator().manual_seed(3)
        x = torch.randn(4, S, generator=g)
        y0 = base(x)
        for m in (0.75, 0.4, 0.2):
            gm = M.GatedBypassMap(base, P, m)
            y1 = gm(x)
            self.assertTrue(torch.equal(y0, y1))  # forward value bit-identical

        # input Jacobian: parent = (I - P) + W P ; gated = m (I - P) + W P
        m = 0.3
        gm = M.GatedBypassMap(base, P, m)
        W = net.w.detach()
        J_parent = torch.eye(S) - P + W @ P
        J_gated = m * (torch.eye(S) - P) + W @ P
        x1 = x[0].clone().requires_grad_(True)
        y1 = gm(x1.unsqueeze(0)).squeeze(0)
        r = torch.randn(S, generator=g)
        (y1 * r).sum().backward()
        self.assertTrue(torch.allclose(x1.grad, r @ J_gated.T, atol=1e-5, rtol=1e-5))
        x2 = x[0].clone().requires_grad_(True)
        (base(x2.unsqueeze(0)).squeeze(0) * r).sum().backward()
        self.assertTrue(torch.allclose(x2.grad, r @ J_parent.T, atol=1e-5, rtol=1e-5))
        # the bypass component is exactly scaled by m: difference = (1-m)(I-P)
        self.assertTrue(torch.allclose(x2.grad - x1.grad, (1.0 - m) * (r @ (torch.eye(S) - P).T),
                                       atol=1e-5, rtol=1e-5))

        # parameter gradients identical to the parent (same forward, same loss)
        net.zero_grad()
        (gm(x) * 2.0).sum().backward()
        g_gated = net.w.grad.clone()
        net.zero_grad()
        (base(x) * 2.0).sum().backward()
        g_parent = net.w.grad.clone()
        self.assertTrue(torch.equal(g_gated, g_parent))

    def test_t5_gate_map_and_dimension(self):
        S = 6
        P = _psd_mask(S)
        base = _Routed(_Lin(S), P)
        self.assertIs(M.gate_map(base, P, 1.0), base)
        self.assertIs(M.gate_map(base, P, 1.0 - 1e-13), base)
        wrapped = M.gate_map(base, P, 0.5)
        self.assertIsInstance(wrapped, M.GatedBypassMap)
        self.assertAlmostEqual(M.bypass_dimension(P), float(S - torch.trace(P)), places=6)
        self.assertEqual(M.bypass_dimension(None), 0.0)
        self.assertIs(M.gate_map(base, None, 0.5), base)

    def test_t6_telemetry_numeric(self):
        owner = _Owner(B=2)
        for i in range(40):
            M.update(owner, torch.tensor(0.5 if i < 2 else 0.05), 51.5)
        rec = M.telemetry_record(owner, 9)
        self.assertEqual(rec["event"], "h6_c129_mgbr")
        self.assertEqual(rec["phase"], "task_end")
        for k, v in rec.items():
            if k in ("event", "phase"):
                continue
            self.assertIsInstance(v, (int, float))
        self.assertGreater(rec["mgbr_bypass_dim"], 1.0)
        self.assertEqual(rec["mgbr_batches"], 40)
        self.assertGreater(rec["mgbr_ref_delta"], 0.0)
        rec2 = M.telemetry_record(owner, 9)
        self.assertEqual(rec2["mgbr_batches_delta"], 0.0)

    def test_t7_source_wiring(self):
        src = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c129_mgbr", src)
        self.assertIn("h6_c129_mgbr.reset_task(self, _mgbr_B)", src)
        self.assertIn("h6_c129_mgbr.update(", src)
        self.assertIn("h6_c129_mgbr.gate_map(D_g, ctl.P_D, _mgbr_m)", src)
        self.assertIn("h6_c129_mgbr.telemetry_record(self, int(t))", src)
        cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertIn("use_mastery_gated_bypass_release=True", cfg)
        ops = (ROOT / "src/approach/h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_mastery_gated_bypass_release: bool = False", ops)


if __name__ == "__main__":
    unittest.main()
