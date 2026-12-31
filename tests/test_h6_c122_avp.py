"""C122 AVP: alternating variable projection of the boundary transport refit.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_alternating_varpro),
      honours GLIA_H6_AVP=0, default/None/legacy are False; rounds default 2;
  T2  accumulate_objective_equations + combine_equations match the explicit
      float64 normal equations of the ROUTED refit objective (pair MSE plus
      the routed support-anchor term with routed targets U* = x + (y-x) P^-1);
  T3  the routed ridge solution minimises the actual routed objective and is
      strictly better than the un-routed (C120) solution when P != I;
  T4  alternating closure: the trunk parameters move, every linear solve is
      the exact routed ridge solution for the current trunk, the pair MSE is
      non-increasing across trunk and solve phases, and the final adapter
      improves on the SGD endpoint;
  T5  determinism: identical adapters and data give identical trunk and last
      layer parameters;
  T6  fail-closed paths (unsupported arch, non-finite features, empty data)
      leave the adapter untouched and set fallback=1;
  T7  telemetry_record fields and source wiring (both refit loops, config,
      H6InvariantConfig declaration, event name).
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

from approach import h6_c122_avp as AVP  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _tiny_adapter(seed=0, s=4, h=16):
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(s, h), nn.GELU(), nn.Linear(h, s))


class _VecDataset(torch.utils.data.Dataset):
    def __init__(self, xs):
        self.xs = xs

    def __len__(self):
        return int(self.xs.shape[0])

    def __getitem__(self, i):
        return self.xs[i], 0


class _Lin(nn.Module):
    def __init__(self, w):
        super().__init__()
        self.w = w

    def forward(self, x):
        return x @ self.w


def _spd_mask(s, lo=0.15, seed=0):
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(s, s, generator=g)
    q, _ = torch.linalg.qr(a)
    m = torch.linspace(lo, 1.0, s)
    p = (q * m) @ q.t()
    return 0.5 * (p + p.t())


class TestFlag(unittest.TestCase):
    def test_t1_flag_h6ar_only(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg.use_alternating_varpro))
        self.assertEqual(int(cfg.varpro_alt_rounds), 2)
        self.assertTrue(AVP.flag_enabled(cfg))
        self.assertEqual(AVP.rounds_of(cfg), 2)
        self.assertEqual(AVP.rounds_of(None), 2)
        for name in ("legacy", "C015", "QMC-GC"):
            c = candidate_h6_config(name)
            if c is not None:
                self.assertFalse(bool(c.use_alternating_varpro), name)
        self.assertFalse(AVP.flag_enabled(None))
        self.assertFalse(AVP.flag_enabled(H6InvariantConfig()))
        old = os.environ.get("GLIA_H6_AVP")
        try:
            os.environ["GLIA_H6_AVP"] = "0"
            self.assertFalse(AVP.flag_enabled(cfg))
            os.environ["GLIA_H6_AVP"] = "1"
            self.assertTrue(AVP.flag_enabled(cfg))
        finally:
            if old is None:
                os.environ.pop("GLIA_H6_AVP", None)
            else:
                os.environ["GLIA_H6_AVP"] = old


class TestRoutedEquations(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(3)
        self.s = 4
        self.adapter = _tiny_adapter(0, self.s, 16)
        self.trunk, self.last = AVP.last_linear(self.adapter)
        self.zo = torch.randn(24, self.s)
        self.zn = torch.randn(24, self.s)
        self.P = _spd_mask(self.s, 0.2, seed=1)
        self.pairs = [(self.zo[:10], self.zn[:10]), (self.zo[10:], self.zn[10:])]
        w_aff = torch.randn(self.s, self.s) * 0.2
        b_aff = torch.randn(self.s) * 0.1
        self.centres = (self.zo[:5].clone(), self.zo[:5] @ w_aff + b_aff, 0.3)

    def test_t2_equations_match_explicit(self):
        Pinv = torch.linalg.inv(self.P.double())
        acc = AVP.accumulate_objective_equations(
            self.trunk, iter(self.pairs), self.centres, Pinv, "cpu")
        self.assertEqual(acc["n_pairs"], 24)
        self.assertEqual(acc["n_centres"], 5)
        self.assertEqual(acc["dim"], 17)
        HH, HY = AVP.combine_equations(acc, centre_weight=0.3)

        h = self.trunk(self.zo).double()
        ha = torch.cat([h, torch.ones(24, 1, dtype=torch.float64)], dim=1)
        x = self.zo.double()
        y = self.zn.double()
        u_star = x + (y - x) @ Pinv
        HH_ref = (ha.t() @ ha) / 24.0
        HY_ref = (ha.t() @ u_star) / 24.0
        hm = self.trunk(self.centres[0]).double()
        ham = torch.cat([hm, torch.ones(5, 1, dtype=torch.float64)], dim=1)
        xm = self.centres[0].double()
        ym = self.centres[1].double()
        um_star = xm + (ym - xm) @ Pinv
        HH_ref = HH_ref + (0.3 / 5.0) * (ham.t() @ ham)
        HY_ref = HY_ref + (0.3 / 5.0) * (ham.t() @ um_star)
        self.assertTrue(torch.allclose(HH, HH_ref, atol=1e-9))
        self.assertTrue(torch.allclose(HY, HY_ref, atol=1e-9))

    def test_t3_routed_solution_beats_unrouted(self):
        Pinv = torch.linalg.inv(self.P.double())
        acc = AVP.accumulate_objective_equations(
            self.trunk, iter(self.pairs), self.centres, Pinv, "cpu")
        HH, HY = AVP.combine_equations(acc, centre_weight=0.3)
        W_ls, _ = AVP.solve_ridge(HH, HY, ridge_rel=1e-3)
        acc_un = AVP.accumulate_objective_equations(
            self.trunk, iter(self.pairs), self.centres, None, "cpu")
        HH_u, HY_u = AVP.combine_equations(acc_un, centre_weight=0.3)
        W_un, _ = AVP.solve_ridge(HH_u, HY_u, ridge_rel=1e-3)
        obj_ls = AVP.routed_objective(
            self.trunk, W_ls, iter(self.pairs), self.centres, self.P, 0.3)
        obj_un = AVP.routed_objective(
            self.trunk, W_un, iter(self.pairs), self.centres, self.P, 0.3)
        self.assertLessEqual(obj_ls[2], obj_un[2] + 1e-9)
        self.assertLess(obj_ls[0], obj_un[0])
        g = torch.Generator().manual_seed(5)
        for _ in range(4):
            R = torch.randn(W_ls.shape, generator=g, dtype=torch.float64) * 1e-2
            obj_p = AVP.routed_objective(
                self.trunk, W_ls + R, iter(self.pairs), self.centres, self.P, 0.3)
            self.assertGreaterEqual(obj_p[2], obj_ls[2] - 1e-9)


class TestAlternatingClosure(unittest.TestCase):
    def _fixture(self, s=4, h=16, n=48, seed=11):
        torch.manual_seed(seed)
        adapter = _tiny_adapter(seed + 1, s, h)
        w_old = torch.randn(s, s) * 0.7
        w_new = torch.randn(s, s) * 0.7
        xs = torch.randn(n, s)
        loader = torch.utils.data.DataLoader(_VecDataset(xs), batch_size=16,
                                             shuffle=False, num_workers=0)
        P = _spd_mask(s, 0.2, seed=seed + 3)
        return adapter, _Lin(w_old), _Lin(w_new), loader, P

    def test_t4_alternating_trunk_and_exact_solve(self):
        adapter, om, m, loader, P = self._fixture()
        trunk, last = AVP.last_linear(adapter)
        w_first0 = trunk[0].weight.detach().clone()
        st = AVP.alternating_varpro_close(
            adapter, om, m, loader, None, None, P, "cpu",
            rounds=2, trunk_epochs=1, alpha=0.0, beta=1.0)
        self.assertEqual(st["applied"], 1, st["reason"])
        self.assertEqual(st["fallback"], 0)
        self.assertEqual(st["trunk_steps"], 2 * 3)   # 2 rounds x 3 batches
        self.assertLessEqual(st["pair_mse_final"], st["pair_mse_before"] + 1e-9)
        self.assertGreater(st["pair_rel_improve"], 0.0)
        # the trunk really moved
        self.assertFalse(torch.allclose(w_first0, trunk[0].weight.detach()))
        # trace: each solve/trunk phase never increases the pair objective
        self.assertLessEqual(st["mse_s0"], st["pair_mse_before"] + 1e-6)
        self.assertLessEqual(st["mse_t0"], st["mse_s0"] + 1e-4)
        self.assertLessEqual(st["mse_s1"], st["mse_t0"] + 1e-4)
        self.assertLessEqual(st["mse_t1"], st["mse_s1"] + 1e-4)
        self.assertLessEqual(st["mse_s2"], st["mse_t1"] + 1e-4)
        self.assertLessEqual(st["pair_mse_final"], st["mse_t1"] + 1e-4)
        # the final last layer is the exact routed ridge solution for the
        # final trunk on the same pairs
        zo = loader.dataset.xs
        x_old = om(zo).detach().float()
        x_new = m(zo).detach().float()
        h = trunk(x_old).double()
        ha = torch.cat([h, torch.ones(zo.shape[0], 1, dtype=torch.float64)], dim=1)
        Pinv = torch.linalg.inv(P.double())
        u_star = x_old.double() + (x_new.double() - x_old.double()) @ Pinv
        HH = (ha.t() @ ha) / float(zo.shape[0])
        HY = (ha.t() @ u_star) / float(zo.shape[0])
        W_ref, lam = AVP.solve_ridge(HH, HY, ridge_rel=1e-3)
        self.assertAlmostEqual(st["ridge"], lam, places=8)
        self.assertTrue(torch.allclose(last.weight.detach().double().t(),
                                       W_ref[:-1], atol=1e-4))
        self.assertTrue(torch.allclose(last.bias.detach().double(),
                                       W_ref[-1], atol=1e-4))
        self.assertGreater(st["w_norm_max"], 0.0)
        self.assertGreaterEqual(st["w_norm_final"], 0.0)

    def test_t5_determinism(self):
        adapter, om, m, loader, P = self._fixture(seed=31)
        adapter2 = _tiny_adapter(32, 4, 16)
        adapter2.load_state_dict(adapter.state_dict())
        st1 = AVP.alternating_varpro_close(
            adapter, om, m, loader, None, None, P, "cpu", rounds=2, trunk_epochs=1)
        st2 = AVP.alternating_varpro_close(
            adapter2, om, m, loader, None, None, P, "cpu", rounds=2, trunk_epochs=1)
        self.assertEqual(st1["applied"], 1)
        self.assertEqual(st2["applied"], 1)
        self.assertEqual(st1["trunk_steps"], st2["trunk_steps"])
        for k in adapter.state_dict():
            self.assertTrue(torch.equal(adapter.state_dict()[k],
                                        adapter2.state_dict()[k]), k)


class TestFailClosed(unittest.TestCase):
    def test_t6_fail_closed(self):
        torch.manual_seed(1)
        om = _Lin(torch.eye(4))
        m = _Lin(torch.eye(4))
        plain = nn.Linear(4, 4)
        st = AVP.alternating_varpro_close(plain, om, m, None, None, None, None, "cpu")
        self.assertEqual(st["fallback"], 1)
        self.assertEqual(st["applied"], 0)
        self.assertEqual(st["reason"], "unsupported_arch")
        adapter = _tiny_adapter(2, 4, 16)
        w0 = adapter[-1].weight.detach().clone()
        t0 = adapter[0].weight.detach().clone()

        class _Bad(nn.Module):
            def forward(self, x):
                return torch.full((x.shape[0], 4), float("nan"))

        loader = torch.utils.data.DataLoader(_VecDataset(torch.randn(16, 4)), batch_size=8)
        st2 = AVP.alternating_varpro_close(adapter, _Bad(), m, loader, None, None, None, "cpu")
        self.assertEqual(st2["fallback"], 1)
        self.assertEqual(st2["applied"], 0)
        self.assertTrue(torch.equal(w0, adapter[-1].weight))
        self.assertTrue(torch.equal(t0, adapter[0].weight))
        adapter3 = _tiny_adapter(3, 4, 16)
        w3 = adapter3[-1].weight.detach().clone()
        t3 = adapter3[0].weight.detach().clone()
        empty = torch.utils.data.DataLoader(_VecDataset(torch.zeros(0, 4)), batch_size=8)
        st3 = AVP.alternating_varpro_close(adapter3, om, m, empty, None, None, None, "cpu")
        self.assertEqual(st3["fallback"], 1)
        self.assertEqual(st3["applied"], 0)
        self.assertTrue(torch.equal(w3, adapter3[-1].weight))
        self.assertTrue(torch.equal(t3, adapter3[0].weight))


class TestTelemetryAndWiring(unittest.TestCase):
    def test_t7_record_and_wiring(self):
        torch.manual_seed(5)
        adapter = _tiny_adapter(6, 4, 16)
        om = _Lin(torch.randn(4, 4))
        m = _Lin(torch.randn(4, 4))
        loader = torch.utils.data.DataLoader(_VecDataset(torch.randn(32, 4)), batch_size=8)
        st = AVP.alternating_varpro_close(
            adapter, om, m, loader, None, None, _spd_mask(4), "cpu", rounds=2, trunk_epochs=1)
        rec = AVP.telemetry_record(st, task=4)
        self.assertEqual(rec["event"], "h6_c122_avp")
        self.assertEqual(rec["task"], 4)
        self.assertEqual(rec["avp_active"], 1)
        self.assertEqual(rec["avp_applied"], 1)
        self.assertEqual(rec["avp_fallback"], 0)
        self.assertEqual(rec["avp_samples"], 32)
        self.assertEqual(rec["avp_rounds"], 2)
        self.assertEqual(rec["avp_trunk_steps"], 2 * 4)
        for k in ("avp_pair_mse_before", "avp_pair_mse_final", "avp_pair_rel_improve",
                  "avp_w_norm_before", "avp_w_norm_final", "avp_w_norm_max",
                  "avp_delta_w_norm", "avp_mse_s0", "avp_mse_t0", "avp_mse_s1",
                  "avp_mse_t1", "avp_mse_s2", "avp_ridge"):
            self.assertIn(k, rec)
        lebt = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c122_avp", lebt)
        self.assertEqual(lebt.count("h6_c122_avp.alternating_varpro_close("), 2)
        self.assertEqual(lebt.count("h6_c122_avp.flag_enabled(_vpl_cfg)"), 2)
        self.assertEqual(lebt.count("if h6_c122_avp.flag_enabled(_vpl_cfg):"), 2)
        self.assertEqual(lebt.count("elif h6_c120_vpl.flag_enabled(_vpl_cfg):"), 2)
        cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertEqual(cfg.count("use_alternating_varpro=True"), 1)
        ops = (ROOT / "src/approach/h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertEqual(ops.count("use_alternating_varpro: bool = False"), 1)
        mod = (ROOT / "src/approach/h6_c122_avp.py").read_text(encoding="utf-8")
        self.assertIn('"event": "h6_c122_avp"', mod)


if __name__ == "__main__":
    unittest.main()
