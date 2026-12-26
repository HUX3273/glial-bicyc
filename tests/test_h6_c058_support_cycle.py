"""C058 OSCC: old-support cycle closure (CPU contract tests).

The boundary-local A-map refit drops the joint objective's cycle term and is
unconstrained on the stored old-class Gaussians.  OSCC adds
``(lambda_cycle/lambda_bi) * mean ||D_g(A_g(u)) - u||^2`` on deterministic
probes drawn from the stored old-class Gaussians with a frozen task distiller.
These tests cover the probe design, the penalty, the weight rule, the config
gating, the context builder and the boundary telemetry record on CPU.
"""
import sys
import types
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.bicyc_lebt import Appr  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_c058_support_cycle import (  # noqa: E402
    build_support_probes,
    make_probe_design,
    support_cycle_enabled,
    support_cycle_penalty,
    support_cycle_residual,
    support_cycle_weight,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _TinyD(nn.Module):
    """Tiny new->old distiller-like map."""

    def __init__(self, s=8):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(s, s), nn.Tanh(), nn.Linear(s, s))

    def forward(self, x):
        return x + 0.1 * self.net(x)


class _TinyA(nn.Module):
    def __init__(self, s=8):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(s, s), nn.Tanh(), nn.Linear(s, s))

    def forward(self, x):
        return x + self.net(x)


def _stored_gaussians(c=4, s=8, seed=0):
    g = torch.Generator().manual_seed(seed)
    means = torch.randn(c, s, generator=g)
    a = torch.randn(c, s, s, generator=g)
    covs = a @ a.transpose(1, 2) / s + 0.05 * torch.eye(s)
    return means, covs


class TestC058OldSupportCycleClosure(unittest.TestCase):
    def test_probe_design_is_deterministic_and_zero_mean(self):
        z1 = make_probe_design(4, 6)
        z2 = make_probe_design(4, 6)
        self.assertTrue(torch.equal(z1, z2))
        self.assertEqual(tuple(z1.shape), (4, 6))
        self.assertLess(float(z1.mean().abs().item()), 1e-6)
        z3 = make_probe_design(5, 6)
        self.assertEqual(tuple(z3.shape), (5, 6))
        # antithetic pairs: rows are [z0, z1, z2, -z0, -z1]
        self.assertTrue(torch.allclose(z3[0] + z3[3], torch.zeros(6)))
        self.assertTrue(torch.allclose(z3[1] + z3[4], torch.zeros(6)))
        with self.assertRaises(ValueError):
            make_probe_design(0, 6)

    def test_probes_reproduce_means_and_covariance_scale(self):
        means, covs = _stored_gaussians(c=3, s=6, seed=3)
        probes, meta = build_support_probes(means, covs, n_per_class=4)
        self.assertEqual(tuple(probes.shape), (12, 6))
        self.assertEqual(meta, {"n_classes": 3, "n_per_class": 4, "n_probes": 12,
                                "mean_within_var": meta["mean_within_var"]})
        self.assertGreater(meta["mean_within_var"], 0.0)
        by_class = probes.reshape(3, 4, 6)
        self.assertLess(float((by_class.mean(dim=1) - means).abs().max().item()), 1e-4)
        # probe spread is on the scale of the stored within-class covariance
        for c in range(3):
            emp = torch.cov(by_class[c].t())
            self.assertGreater(float(emp.trace()), 0.0)
            d_stored = float(covs[c].diagonal().mean())
            self.assertLess(float(emp.trace()) / max(d_stored * 6, 1e-8), 50.0)

    def test_empty_inputs_return_none(self):
        none_p, none_m = build_support_probes(torch.zeros(0, 8), torch.zeros(0, 8, 8))
        self.assertIsNone(none_p)
        self.assertIsNone(none_m)

    def test_weight_rule_is_frozen_cycle_over_mse_balance(self):
        self.assertAlmostEqual(support_cycle_weight(2.0, 2.95), 2.0 / 2.95, places=12)
        self.assertAlmostEqual(support_cycle_weight(2.0, 2.95), 0.677966, places=5)
        self.assertEqual(support_cycle_weight(2.0, 0.0), 0.0)
        self.assertEqual(support_cycle_weight(2.0, -1.0), 0.0)
        self.assertEqual(support_cycle_weight(float("nan"), 2.95), 0.0)
        self.assertEqual(support_cycle_weight(2.0, float("nan")), 0.0)
        self.assertEqual(support_cycle_weight(-1.0, 2.95), 0.0)

    def test_penalty_identity_and_translation_values(self):
        torch.manual_seed(0)
        s = 6
        probes = torch.randn(8, s)
        ident = nn.Identity()
        loss_id, meta_id = support_cycle_penalty(ident, ident, probes)
        self.assertAlmostEqual(float(loss_id.item()), 0.0, places=12)
        self.assertEqual(meta_id["cycle_res"], float(loss_id.item()))

        shift = 0.4
        d = nn.Linear(s, s, bias=False)
        with torch.no_grad():
            d.weight.copy_(torch.eye(s))
            a = _TinyA(s)
            with torch.no_grad():
                for p in a.parameters():
                    p.zero_()
        # A = id, D(x) = x + shift  -> residual mean = shift^2
        d2 = nn.Sequential()
        class _Shift(nn.Module):
            def __init__(self, v):
                super().__init__()
                self.v = v
            def forward(self, x):
                return x + self.v
        loss_sh, _ = support_cycle_penalty(a, _Shift(shift), probes)
        self.assertAlmostEqual(float(loss_sh.item()), shift ** 2, places=8)
        self.assertAlmostEqual(support_cycle_residual(a, _Shift(shift), probes),
                               shift ** 2, places=8)

    def test_penalty_gradient_flows_to_adapter_only(self):
        torch.manual_seed(1)
        s = 6
        a = _TinyA(s)
        d = _TinyD(s)
        for p in d.parameters():
            p.requires_grad_(False)
        probes = torch.randn(10, s)
        loss, _ = support_cycle_penalty(a, d, probes)
        self.assertTrue(torch.isfinite(loss))
        loss.backward()
        a_grads = [p.grad for p in a.parameters()]
        self.assertTrue(all(g is not None for g in a_grads))
        self.assertGreater(sum(float(g.abs().sum().item()) for g in a_grads), 0.0)
        self.assertTrue(all(p.grad is None for p in d.parameters()))
        self.assertTrue(torch.isfinite(loss.detach()))

    def test_config_enables_oscc_only_on_h6_ar(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg_ar.use_boundary_support_cycle))
        self.assertTrue(support_cycle_enabled(cfg_ar))
        self.assertFalse(support_cycle_enabled(None))
        self.assertFalse(bool(H6InvariantConfig().use_boundary_support_cycle))
        for other in ("C015", "C016", "C019", "QMC-GC", "QMC-GC-C003", "REF_PROBE"):
            cfg = candidate_h6_config(other)
            self.assertFalse(
                bool(getattr(cfg, "use_boundary_support_cycle", False)),
                f"{other} must not enable OSCC")
            self.assertFalse(support_cycle_enabled(cfg))

    def test_context_builder_gating_and_telemetry_record(self):
        torch.manual_seed(2)
        means, covs = _stored_gaussians(c=3, s=8, seed=5)

        def _mk(flag, has_D=True):
            obj = Appr.__new__(Appr)
            obj.device = torch.device("cpu")
            obj.lambda_cycle = 2.0
            obj.lambda_bi = 2.95
            obj._h6_cfg = types.SimpleNamespace(use_boundary_support_cycle=bool(flag))
            obj.distiller_module = _TinyD(8) if has_D else None
            obj._lebt = None
            return obj

        obj_off = _mk(False)
        a = _TinyA(8)
        self.assertIsNone(obj_off._build_c058_context(means, covs, a))

        obj_nod = _mk(True, has_D=False)
        self.assertIsNone(obj_nod._build_c058_context(means, covs, a))

        obj = _mk(True)
        ctx = obj._build_c058_context(means, covs, a)
        self.assertIsNotNone(ctx)
        self.assertEqual(ctx["meta"]["n_probes"], 12)
        self.assertAlmostEqual(ctx["weight"], 2.0 / 2.95, places=12)
        self.assertGreaterEqual(ctx["warm_res"], 0.0)
        # frozen distiller copy: no grad on its parameters, eval mode, not the live module
        self.assertTrue(all(not p.requires_grad for p in ctx["D"].parameters()))
        self.assertFalse(ctx["D"].training)
        self.assertIsNot(ctx["D"], obj.distiller_module)
        # live distiller still trainable / ownership untouched
        self.assertTrue(all(p.requires_grad for p in obj.distiller_module.parameters()))

        records = []
        obj._apg_emit = records.append
        ctx["calls"] = 7
        ctx["steps"] = 7
        obj._c058_emit_boundary(3, ctx, a)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c058_support_cycle")
        self.assertEqual(rec["task"], 3)
        self.assertEqual(rec["enabled"], 1)
        self.assertEqual(rec["n_old"], 3)
        self.assertEqual(rec["n_probes"], 12)
        self.assertEqual(rec["calls"], 7)
        self.assertEqual(rec["steps"], 7)
        self.assertEqual(rec["support_cycle_applied"], 1)
        for k in ("weight", "cycle_res_warm", "cycle_res_final", "cycle_res_reduction"):
            self.assertTrue(torch.isfinite(torch.tensor(float(rec[k]))), k)
        self.assertAlmostEqual(rec["cycle_res_reduction"],
                               rec["cycle_res_warm"] - rec["cycle_res_final"], places=12)
        # None context is a no-op
        records.clear()
        obj._c058_emit_boundary(3, None, a)
        self.assertEqual(records, [])

    def test_mini_fit_lowers_support_cycle_residual(self):
        """Fitting an adapter with the penalty lowers old-support cycle residual."""
        torch.manual_seed(7)
        s = 8
        d = _TinyD(s)
        for p in d.parameters():
            p.requires_grad_(False)
        g = torch.Generator().manual_seed(11)
        # current-task pairs: new frame coincides with the old frame (identity target),
        # so the unpenalised fit drives the residual adapter net to zero.
        z_old = torch.randn(128, s, generator=g)
        z_new = z_old.clone()
        d.eval()
        means = z_old[:3].clone()
        a_mat = torch.randn(3, s, s, generator=g)
        covs = a_mat @ a_mat.transpose(1, 2) / s + 0.02 * torch.eye(s)
        probes, _ = build_support_probes(means, covs, n_per_class=4)

        def _fit(use_penalty):
            torch.manual_seed(3)
            a = _TinyA(s)
            opt = torch.optim.SGD(a.parameters(), lr=0.02, momentum=0.9)
            w = support_cycle_weight(2.0, 2.95)
            for _ in range(200):
                opt.zero_grad()
                loss = ((a(z_old) - z_new) ** 2).mean()
                if use_penalty:
                    lp, _ = support_cycle_penalty(a, d, probes)
                    loss = loss + w * lp
                loss.backward()
                opt.step()
            return support_cycle_residual(a, d, probes)

        r_plain = _fit(False)
        r_pen = _fit(True)
        self.assertLess(r_pen, r_plain,
                        f"cycle residual with penalty {r_pen} should be < plain {r_plain}")

    def test_single_penalty_step_decreases_residual(self):
        torch.manual_seed(9)
        s = 6
        a = _TinyA(s)
        d = _TinyD(s)
        for p in d.parameters():
            p.requires_grad_(False)
        probes = torch.randn(12, s)
        r0 = support_cycle_residual(a, d, probes)
        opt = torch.optim.SGD(a.parameters(), lr=1e-2)
        opt.zero_grad()
        loss, _ = support_cycle_penalty(a, d, probes)
        loss.backward()
        opt.step()
        r1 = support_cycle_residual(a, d, probes)
        self.assertLess(r1, r0)


if __name__ == "__main__":
    unittest.main()
