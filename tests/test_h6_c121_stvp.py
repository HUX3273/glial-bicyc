"""C121 STVP: support-trust-region variable projection of the boundary refit.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_support_trust_varpro),
      honours GLIA_H6_STVP=0, default/None/legacy are False; trust radius
      defaults to 0.25 and is read from the config;
  T2  accumulate_objective_equations + combine_equations match the explicit
      float64 normal equations of the ROUTED refit objective (pair MSE plus
      the routed support-anchor term with routed targets U* = x + (y-x) P^-1);
  T3  the routed ridge solution minimises the actual routed objective and is
      strictly better than the un-routed (C120) solution when P != I;
  T4  support trust region: when the unconstrained closure would move the
      deployed map on the stored old-class probes by more than tau * parent
      transport amplitude, nu > 0, the realised displacement respects the
      bound, the weight step shrinks, and the routed objective never increases;
  T5  unconstrained limit: a huge trust radius sets nu = 0 and reproduces the
      explicit routed ridge least-squares solution exactly;
  T6  determinism of the closure and of the stored-Gaussian probe design;
  T7  fail-closed paths (unsupported arch, non-finite features, empty data)
      leave the adapter untouched and set fallback=1;
  T8  telemetry_record fields and source wiring (both refit loops, config,
      H6InvariantConfig declaration, event name).
"""
import math
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c121_stvp as STVP  # noqa: E402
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


def _gauss_stats(n_cls=6, s=4, seed=7):
    g = torch.Generator().manual_seed(seed)
    means = torch.randn(n_cls, s, generator=g)
    a = torch.randn(n_cls, s, s, generator=g) * 0.3
    covs = a @ a.transpose(1, 2) + 0.05 * torch.eye(s).unsqueeze(0)
    return means, covs


class TestFlag(unittest.TestCase):
    def test_t1_flag_h6ar_only(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg.use_support_trust_varpro))
        self.assertAlmostEqual(float(cfg.varpro_trust_rel), 0.25, places=12)
        self.assertTrue(STVP.flag_enabled(cfg))
        for name in ("legacy", "C015", "QMC-GC"):
            c = candidate_h6_config(name)
            if c is not None:
                self.assertFalse(bool(c.use_support_trust_varpro), name)
        self.assertFalse(STVP.flag_enabled(None))
        self.assertFalse(STVP.flag_enabled(H6InvariantConfig()))
        self.assertAlmostEqual(STVP.trust_rel(cfg), 0.25, places=12)
        self.assertAlmostEqual(STVP.trust_rel(None), 0.25, places=12)
        old = os.environ.get("GLIA_H6_STVP")
        try:
            os.environ["GLIA_H6_STVP"] = "0"
            self.assertFalse(STVP.flag_enabled(cfg))
            os.environ["GLIA_H6_STVP"] = "1"
            self.assertTrue(STVP.flag_enabled(cfg))
        finally:
            if old is None:
                os.environ.pop("GLIA_H6_STVP", None)
            else:
                os.environ["GLIA_H6_STVP"] = old


class TestRoutedEquations(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(3)
        self.s = 4
        self.adapter = _tiny_adapter(0, self.s, 16)
        self.trunk, self.last = STVP.last_linear(self.adapter)
        self.zo = torch.randn(24, self.s)
        self.zn = torch.randn(24, self.s)
        self.P = _spd_mask(self.s, 0.2, seed=1)
        self.pairs = [(self.zo[:10], self.zn[:10]), (self.zo[10:], self.zn[10:])]
        self.means, self.covs = _gauss_stats(5, self.s)
        self.teacher = (torch.randn(self.s, self.s) * 0.2, torch.randn(self.s) * 0.1, 0.3)
        w_aff, b_aff, _ = self.teacher
        self.centres = (self.means, self.means @ w_aff + b_aff, 0.3)

    def test_t2_equations_match_explicit(self):
        Pinv = torch.linalg.inv(self.P.double())
        acc = STVP.accumulate_objective_equations(
            self.trunk, iter(self.pairs), self.centres, Pinv, "cpu")
        self.assertEqual(acc["n_pairs"], 24)
        self.assertEqual(acc["n_centres"], 5)
        self.assertEqual(acc["dim"], 17)
        HH, HY = STVP.combine_equations(acc, centre_weight=0.3)

        h = self.trunk(self.zo).double()
        ha = torch.cat([h, torch.ones(24, 1, dtype=torch.float64)], dim=1)
        x = self.zo.double()
        y = self.zn.double()
        u_star = x + (y - x) @ Pinv
        HH_ref = (ha.t() @ ha) / 24.0
        HY_ref = (ha.t() @ u_star) / 24.0
        hm = self.trunk(self.means).double()
        ham = torch.cat([hm, torch.ones(5, 1, dtype=torch.float64)], dim=1)
        xm = self.means.double()
        ym = self.centres[1].double()
        um_star = xm + (ym - xm) @ Pinv
        HH_ref = HH_ref + (0.3 / 5.0) * (ham.t() @ ham)
        HY_ref = HY_ref + (0.3 / 5.0) * (ham.t() @ um_star)
        self.assertTrue(torch.allclose(HH, HH_ref, atol=1e-9))
        self.assertTrue(torch.allclose(HY, HY_ref, atol=1e-9))

    def test_t3_routed_solution_beats_unrouted(self):
        Pinv = torch.linalg.inv(self.P.double())
        acc = STVP.accumulate_objective_equations(
            self.trunk, iter(self.pairs), self.centres, Pinv, "cpu")
        HH, HY = STVP.combine_equations(acc, centre_weight=0.3)
        W_ls, _ = STVP.solve_ridge(HH, HY, ridge_rel=1e-3)
        # un-routed (C120) target Y instead of U*
        acc_un = STVP.accumulate_objective_equations(
            self.trunk, iter(self.pairs), self.centres, None, "cpu")
        HH_u, HY_u = STVP.combine_equations(acc_un, centre_weight=0.3)
        W_un, _ = STVP.solve_ridge(HH_u, HY_u, ridge_rel=1e-3)

        obj_ls = STVP.routed_objective(
            self.trunk, W_ls, iter(self.pairs), self.centres, self.P, 0.3)
        obj_un = STVP.routed_objective(
            self.trunk, W_un, iter(self.pairs), self.centres, self.P, 0.3)
        self.assertLessEqual(obj_ls[2], obj_un[2] + 1e-9)
        self.assertLess(obj_ls[0], obj_un[0])
        # random perturbation never beats the routed ridge solution
        g = torch.Generator().manual_seed(5)
        for _ in range(4):
            R = torch.randn(W_ls.shape, generator=g, dtype=torch.float64) * 1e-2
            obj_p = STVP.routed_objective(
                self.trunk, W_ls + R, iter(self.pairs), self.centres, self.P, 0.3)
            self.assertGreaterEqual(obj_p[2], obj_ls[2] - 1e-9)


class TestTrustRegion(unittest.TestCase):
    def _fixture(self, s=4, h=16, n=48, seed=11):
        torch.manual_seed(seed)
        adapter = _tiny_adapter(seed + 1, s, h)
        w_old = torch.randn(s, s) * 0.7
        w_new = torch.randn(s, s) * 0.7
        xs = torch.randn(n, s)
        loader = torch.utils.data.DataLoader(_VecDataset(xs), batch_size=16,
                                             shuffle=False, num_workers=0)
        means, covs = _gauss_stats(6, s, seed=seed + 2)
        P = _spd_mask(s, 0.2, seed=seed + 3)
        return adapter, _Lin(w_old), _Lin(w_new), loader, means, covs, P

    def test_t4_trust_region_binds(self):
        adapter, om, m, loader, means, covs, P = self._fixture()
        w0 = adapter[-1].weight.detach().clone()
        st = STVP.support_trust_close_last_layer(
            adapter, om, m, loader, means, covs, P, "cpu",
            tau_rel=0.1, n_probes=8)
        self.assertEqual(st["applied"], 1, st["reason"])
        self.assertEqual(st["fallback"], 0)
        self.assertEqual(st["probes"], 6 * 8)
        self.assertEqual(st["old_classes"], 6)
        self.assertGreater(st["nu"], 0.0)
        self.assertGreater(st["support_disp_rel_unconstrained"], 0.1)
        self.assertLessEqual(st["support_disp_rel"], 0.1 + 1e-4)
        self.assertLessEqual(st["pair_mse_after"], st["pair_mse_before"] + 1e-9)
        self.assertLessEqual(st["filter_rank"], st["dim"])
        self.assertGreater(st["delta_w_norm"], 0.0)
        self.assertFalse(torch.allclose(w0, adapter[-1].weight))

    def test_t5_unconstrained_limit_is_exact_ls(self):
        adapter, om, m, loader, means, covs, P = self._fixture(seed=21)
        st = STVP.support_trust_close_last_layer(
            adapter, om, m, loader, means, covs, P, "cpu",
            tau_rel=1e9, n_probes=8)
        self.assertEqual(st["applied"], 1, st["reason"])
        self.assertEqual(st["nu"], 0.0)
        self.assertEqual(st["filter_rank"], st["dim"])
        self.assertAlmostEqual(st["support_disp_rel"],
                               st["support_disp_rel_unconstrained"], places=6)
        # explicit routed ridge least-squares on the same pairs
        trunk, last = STVP.last_linear(adapter)
        zo = loader.dataset.xs
        x_old = om(zo).detach().float()
        x_new = m(zo).detach().float()
        Pinv = torch.linalg.inv(P.double())
        h = trunk(x_old).double()
        ha = torch.cat([h, torch.ones(zo.shape[0], 1, dtype=torch.float64)], dim=1)
        u_star = x_old.double() + (x_new.double() - x_old.double()) @ Pinv
        HH = (ha.t() @ ha) / float(zo.shape[0])
        HY = (ha.t() @ u_star) / float(zo.shape[0])
        lam = 1e-3 * float(torch.diagonal(HH).sum().detach()) / float(HH.shape[0])
        W_ref = torch.linalg.solve(HH + lam * torch.eye(HH.shape[0], dtype=torch.float64), HY)
        self.assertTrue(torch.allclose(last.weight.detach().double().t(),
                                       W_ref[:-1], atol=1e-5))
        self.assertTrue(torch.allclose(last.bias.detach().double(),
                                       W_ref[-1], atol=1e-5))

    def test_t6_determinism(self):
        adapter, om, m, loader, means, covs, P = self._fixture(seed=31)
        adapter2 = _tiny_adapter(32, 4, 16)
        adapter2.load_state_dict(adapter.state_dict())
        st1 = STVP.support_trust_close_last_layer(
            adapter, om, m, loader, means, covs, P, "cpu", tau_rel=0.15)
        st2 = STVP.support_trust_close_last_layer(
            adapter2, om, m, loader, means, covs, P, "cpu", tau_rel=0.15)
        self.assertEqual(st1["applied"], 1)
        self.assertEqual(st2["applied"], 1)
        self.assertTrue(torch.equal(adapter[-1].weight, adapter2[-1].weight))
        self.assertTrue(torch.equal(adapter[-1].bias, adapter2[-1].bias))
        x1, c1, k1 = STVP.build_support_probes(means, covs, n_probes=8)
        x2, c2, k2 = STVP.build_support_probes(means, covs, n_probes=8)
        self.assertEqual((c1, k1), (6, 8))
        self.assertTrue(torch.equal(x1, x2))
        # zero-mean design per class
        self.assertTrue(torch.allclose(x1.reshape(6, 8, 4).mean(dim=1),
                                       means, atol=1e-5))


class TestFailClosed(unittest.TestCase):
    def test_t7_fail_closed(self):
        torch.manual_seed(1)
        om = _Lin(torch.eye(4))
        m = _Lin(torch.eye(4))
        means, covs = _gauss_stats(4, 4)
        # unsupported architecture
        plain = nn.Linear(4, 4)
        st = STVP.support_trust_close_last_layer(
            plain, om, m, None, means, covs, None, "cpu")
        self.assertEqual(st["fallback"], 1)
        self.assertEqual(st["applied"], 0)
        self.assertEqual(st["reason"], "unsupported_arch")
        # non-finite features
        adapter = _tiny_adapter(2, 4, 16)
        w0 = adapter[-1].weight.detach().clone()

        class _Bad(nn.Module):
            def forward(self, x):
                return torch.full((x.shape[0], 4), float("nan"))

        loader = torch.utils.data.DataLoader(_VecDataset(torch.randn(16, 4)), batch_size=8)
        st2 = STVP.support_trust_close_last_layer(
            adapter, _Bad(), m, loader, means, covs, None, "cpu")
        self.assertEqual(st2["fallback"], 1)
        self.assertEqual(st2["applied"], 0)
        self.assertTrue(torch.equal(w0, adapter[-1].weight))
        # empty dataset
        adapter3 = _tiny_adapter(3, 4, 16)
        w3 = adapter3[-1].weight.detach().clone()
        empty = torch.utils.data.DataLoader(_VecDataset(torch.zeros(0, 4)), batch_size=8)
        st3 = STVP.support_trust_close_last_layer(
            adapter3, om, m, empty, means, covs, None, "cpu")
        self.assertEqual(st3["fallback"], 1)
        self.assertEqual(st3["applied"], 0)
        self.assertTrue(torch.equal(w3, adapter3[-1].weight))
        # no stored old-class statistics -> closure runs without support probes
        adapter4 = _tiny_adapter(4, 4, 16)
        loader4 = torch.utils.data.DataLoader(_VecDataset(torch.randn(24, 4)), batch_size=8)
        st4 = STVP.support_trust_close_last_layer(
            adapter4, om, m, loader4, None, None, None, "cpu")
        self.assertEqual(st4["applied"], 1, st4["reason"])
        self.assertEqual(st4["probes"], 0)


class TestTelemetryAndWiring(unittest.TestCase):
    def test_t8_record_and_wiring(self):
        torch.manual_seed(5)
        adapter = _tiny_adapter(6, 4, 16)
        om = _Lin(torch.randn(4, 4))
        m = _Lin(torch.randn(4, 4))
        loader = torch.utils.data.DataLoader(_VecDataset(torch.randn(32, 4)), batch_size=8)
        means, covs = _gauss_stats(5, 4)
        st = STVP.support_trust_close_last_layer(
            adapter, om, m, loader, means, covs, _spd_mask(4), "cpu", tau_rel=0.2)
        rec = STVP.telemetry_record(st, task=3)
        self.assertEqual(rec["event"], "h6_c121_stvp")
        self.assertEqual(rec["task"], 3)
        self.assertEqual(rec["stvp_active"], 1)
        self.assertEqual(rec["stvp_applied"], 1)
        self.assertEqual(rec["stvp_fallback"], 0)
        self.assertEqual(rec["stvp_probes"], 40)
        self.assertAlmostEqual(rec["stvp_tau"], 0.2, places=12)
        self.assertGreaterEqual(rec["stvp_etr"], 0.0)
        self.assertGreaterEqual(rec["stvp_pair_mse_before"], 0.0)
        for k in ("stvp_nu", "stvp_filter_rank", "stvp_filter_dof",
                  "stvp_support_disp_rel", "stvp_support_disp_rel_unconstrained",
                  "stvp_delta_w_norm", "stvp_w_norm_before", "stvp_w_norm_after"):
            self.assertIn(k, rec)
        lebt = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c121_stvp", lebt)
        self.assertEqual(
            lebt.count("h6_c121_stvp.support_trust_close_last_layer("), 2)
        self.assertEqual(lebt.count("h6_c121_stvp.flag_enabled(_vpl_cfg)"), 2)
        # STVP is dispatched before the parent closure in both refit paths
        self.assertEqual(lebt.count("if h6_c121_stvp.flag_enabled(_vpl_cfg):"), 2)
        self.assertEqual(lebt.count("elif h6_c120_vpl.flag_enabled(_vpl_cfg):"), 2)
        cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertEqual(cfg.count("use_support_trust_varpro=True"), 1)
        ops = (ROOT / "src/approach/h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertEqual(ops.count("use_support_trust_varpro: bool = False"), 1)
        mod = (ROOT / "src/approach/h6_c121_stvp.py").read_text(encoding="utf-8")
        self.assertIn('"event": "h6_c121_stvp"', mod)


if __name__ == "__main__":
    unittest.main()
