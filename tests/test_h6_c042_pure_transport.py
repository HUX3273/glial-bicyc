"""C042: variance-unbiased transport operator fitting unit tests.

Covers H6-AR-only config enablement, safe helper dispatch, source-level gating
of the anti-collapse term in both boundary adapter loops (and its preservation
in backbone training / official BiCyC), a numerical demonstration that
alpha*loss_ac inflates mapped covariance relative to pure pair-MSE fitting while
pure fitting still learns, moment telemetry math, and boundary record emission.
"""
import inspect
import sys
import types
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import bicyc, bicyc_apg  # noqa: E402
from approach.bicyc_lebt import (  # noqa: E402
    Appr as LEBTAppr,
    _c042_mapped_chol_std,
    _c042_transport_moment_summary,
    loss_ac,
)
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _fit_adapter(pure_transport: bool, steps=60, lr=0.02, seed=11):
    """Fit one linear adapter on a fixed anisotropic paired-feature fixture.

    A single Linear layer is used so the variance-floor bias of ``alpha *
    loss_ac`` is mathematically transparent while the fitting procedure (SGD,
    momentum, weight decay, clipping, MSE regression) mirrors the real adapter
    loop.  The mechanism code itself is module-agnostic (any nn.Module).
    """
    S = 8
    g = torch.Generator().manual_seed(123)
    base = torch.randn(96, S, generator=g)
    scales = torch.tensor([0.15, 0.2, 0.25, 1.5, 1.6, 1.7, 1.8, 1.9])
    z_old = base * scales
    a_true = torch.diag(torch.tensor([0.6, 0.7, 0.8, 1.7, 1.8, 1.9, 2.0, 2.1]))
    b_true = torch.linspace(-0.1, 0.1, S)
    z_new = z_old @ a_true.t() + b_true + 0.01 * torch.randn(96, S, generator=g)

    g2 = torch.Generator().manual_seed(seed)
    net = torch.nn.Linear(S, S)
    with torch.no_grad():
        net.weight.copy_(torch.randn(S, S, generator=g2) * 0.15)
        net.bias.copy_(torch.randn(S, generator=g2) * 0.05)
    with torch.no_grad():
        init_mse = float(F.mse_loss(net(z_old), z_new))
    init_w = net.weight.detach().clone()
    opt = torch.optim.SGD(net.parameters(), lr=lr, momentum=0.9, weight_decay=5e-4)
    for _ in range(steps):
        opt.zero_grad()
        mapped = net(z_old)
        loss = F.mse_loss(mapped, z_new)
        if not pure_transport:
            ac, _ = loss_ac(mapped, 1.0)
            loss = loss + ac
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
    with torch.no_grad():
        full = net(z_old).detach()
        fit_mse = float(F.mse_loss(full, z_new))
        cov = torch.cov(full.t())
        trace = float(torch.diagonal(cov).sum())
        low_trace = float(torch.diagonal(cov)[:3].sum())
    delta = float((net.weight.detach() - init_w).abs().max())
    return {"fit_mse": fit_mse, "init_mse": init_mse, "trace": trace,
            "low_trace": low_trace, "delta": delta, "full": full}


class TestC042PureTransport(unittest.TestCase):
    def test_config_flag_only_in_h6_ar(self):
        self.assertFalse(H6InvariantConfig().use_pure_transport_adapter_fit)
        self.assertFalse(candidate_h6_config("QMC-GC").use_pure_transport_adapter_fit)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_pure_transport_adapter_fit)
        self.assertTrue(candidate_h6_config("H6-AR").use_pure_transport_adapter_fit)

    def test_enabled_helper_fails_safe_and_reads_cfg(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        self.assertFalse(obj._pure_transport_adapter_fit_enabled())
        obj._h6_cfg = H6InvariantConfig(use_pure_transport_adapter_fit=True)
        self.assertTrue(obj._pure_transport_adapter_fit_enabled())
        obj._h6_cfg = H6InvariantConfig(use_pure_transport_adapter_fit=False)
        self.assertFalse(obj._pure_transport_adapter_fit_enabled())
        obj2 = LEBTAppr.__new__(LEBTAppr)
        obj2._h6_cfg = None
        obj2._h6_hooks = types.SimpleNamespace(
            cfg=H6InvariantConfig(use_pure_transport_adapter_fit=True))
        self.assertTrue(obj2._pure_transport_adapter_fit_enabled())
        obj3 = LEBTAppr.__new__(LEBTAppr)
        obj3._h6_hooks = None
        self.assertFalse(obj3._pure_transport_adapter_fit_enabled())

    def test_both_adapter_loops_gated_and_backbone_untouched(self):
        unrouted = inspect.getsource(LEBTAppr._adapt_unrouted_quadrature)
        routed = inspect.getsource(LEBTAppr._adapt_routed)
        for src in (unrouted, routed):
            self.assertIn("if self.alpha > 0 and not _c042_pure_fit:", src)
            self.assertIn("elif self.alpha > 0:", src)
            self.assertIn("_c042_emit_transport_stats(", src)
            self.assertIn("_c042_mapped_chol_std(", src)
        backbone = inspect.getsource(bicyc_apg.Appr.train_backbone)
        self.assertIn("loss_ac(features_cls", backbone)
        self.assertNotIn("_c042", backbone)
        official = inspect.getsource(bicyc.Appr.adapt_distributions)
        self.assertIn("loss_ac(z_old_to_new, self.beta)", official)
        self.assertNotIn("_c042", official)

    def test_pure_transport_still_learns_and_removes_variance_floor_bias(self):
        pure = _fit_adapter(pure_transport=True)
        parent = _fit_adapter(pure_transport=False)
        # both paths learn: weights move and fit MSE decreases vs initialization
        self.assertGreater(pure["delta"], 1e-4)
        self.assertGreater(parent["delta"], 1e-4)
        self.assertLess(pure["fit_mse"], pure["init_mse"])
        # pure fitting actually learns the low-variance target directions well
        self.assertLess(pure["fit_mse"], 0.05 * pure["init_mse"])
        # paths differ materially because loss_ac was active in the parent fit
        self.assertGreater(float((pure["full"] - parent["full"]).abs().max()), 1e-3)
        self.assertGreater(abs(pure["trace"] - parent["trace"]), 1e-3)
        # loss_ac's variance floor inflates low-variance mapped coordinates
        self.assertGreater(parent["low_trace"], pure["low_trace"] * 1.2)

    def test_loss_ac_direction_expands_cloud_when_minimized(self):
        x = (torch.randn(64, 4, generator=torch.Generator().manual_seed(4)) * 0.2)
        x = x.clone().requires_grad_(True)
        ac, _ = loss_ac(x, 1.0)
        self.assertLess(float(ac), 0.0)
        g = torch.autograd.grad(ac, x)[0]
        self.assertTrue(bool(torch.isfinite(g).all()))
        self.assertGreater(float(g.abs().sum()), 0.0)
        with torch.no_grad():
            trace_before = float(torch.diagonal(torch.cov(x.detach().t())).sum())
            x_step = x.detach() - 1e-2 * g.detach()
            trace_after = float(torch.diagonal(torch.cov(x_step.t())).sum())
        # descending on loss_ac (negative mean clamped Cholesky scale) expands
        # the mapped cloud's covariance trace (the variance-floor effect)
        self.assertGreater(trace_after, trace_before)

    def test_moment_summary_math_and_empty_case(self):
        old_covs = torch.eye(2).unsqueeze(0).repeat(3, 1, 1) * 2.0  # trace 4
        new_covs = torch.eye(2).unsqueeze(0).repeat(3, 1, 1) * 4.0  # trace 8
        new_means = torch.tensor([[-1.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
        s = _c042_transport_moment_summary(old_covs, new_covs, new_means)
        self.assertAlmostEqual(s["cov_trace_before"], 4.0, places=6)
        self.assertAlmostEqual(s["cov_trace_after"], 8.0, places=6)
        self.assertAlmostEqual(s["cov_trace_ratio"], 2.0, places=6)
        mc = new_means - new_means.mean(0, keepdim=True)
        between_ref = float((mc * mc).sum() / 3.0)
        self.assertAlmostEqual(s["between_trace_after"], between_ref, places=6)
        self.assertAlmostEqual(s["snr_after"], between_ref / 8.0, places=6)
        empty = _c042_transport_moment_summary(
            torch.zeros(0, 2, 2), torch.zeros(0, 2, 2), torch.zeros(0, 2))
        self.assertEqual(empty["cov_trace_ratio"], 1.0)
        self.assertEqual(empty["snr_after"], 0.0)

    def test_mapped_chol_std_matches_exact_formula(self):
        x = torch.randn(64, 4, generator=torch.Generator().manual_seed(9))
        got = _c042_mapped_chol_std(x)
        cov = torch.cov(x.t())
        cov = 0.5 * (cov + cov.t())
        eye = torch.eye(4)
        ref = float(torch.diagonal(torch.linalg.cholesky(cov + 1e-6 * eye)).mean())
        self.assertAlmostEqual(got, ref, places=6)
        self.assertEqual(_c042_mapped_chol_std(torch.zeros(0, 4)), 0.0)
        self.assertEqual(_c042_mapped_chol_std(torch.zeros(1, 4)), 0.0)

    def test_emit_transport_stats_record_and_counter(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        obj.means = torch.tensor([[-1.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
        obj.covs = torch.eye(2).unsqueeze(0).repeat(3, 1, 1) * 4.0
        records = []
        obj._apg_emit = records.append
        old_covs = torch.eye(2).unsqueeze(0).repeat(3, 1, 1) * 2.0
        obj._c042_emit_transport_stats(2, "routed", old_covs, 7, [0.5, 0.6], 5)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c042_pure_transport_adapter_fit")
        self.assertEqual(rec["phase"], "routed")
        self.assertEqual(rec["task"], 2)
        self.assertEqual(rec["active"], 1)
        self.assertEqual(rec["n_old"], 3)
        self.assertEqual(rec["skipped_ac_steps"], 7)
        self.assertEqual(rec["effective_alpha_ac"], 0.0)
        self.assertAlmostEqual(rec["cov_trace_ratio"], 2.0, places=6)
        self.assertAlmostEqual(rec["mapped_chol_std_mean"], 0.55, places=6)
        self.assertEqual(rec["c042_boundaries_active"], 1)
        self.assertEqual(obj._c042_last_transport_stats, rec)
        self.assertNotIn("task_id", rec)
        obj._c042_emit_transport_stats(3, "unrouted", old_covs, 0, [], 5)
        self.assertEqual(records[1]["c042_boundaries_active"], 2)
        self.assertEqual(records[1]["mapped_chol_std_mean"], 0.0)

    def test_added_helpers_have_no_forbidden_tokens(self):
        sources = [
            inspect.getsource(_c042_transport_moment_summary),
            inspect.getsource(_c042_mapped_chol_std),
            inspect.getsource(LEBTAppr._pure_transport_adapter_fit_enabled),
            inspect.getsource(LEBTAppr._c042_emit_transport_stats),
        ]
        joined = "\n".join(sources)
        for token in ("task_id", "task_position", "old_images", "exemplar_memory",
                      "TinyImageNet", "num_tasks == 10", '== "P0"', '== "P3"'):
            self.assertNotIn(token, joined)


if __name__ == "__main__":
    unittest.main()
