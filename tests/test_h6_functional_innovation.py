"""C111 FNIR: functional-nullspace innovation reinvestment contract tests.

CPU-only, no GPU, no training.  Covers the Stage-0 contract:
  V1  old-margin Fisher is finite, symmetric PSD, class-order invariant;
  V2  its Jacobian agrees with finite differences of the exact normalised
      Mahalanobis decision margin at the stored class centres;
  V3  empirical per-example CE gradients match autograd of the linear head;
  V4  generalized innovation filter is finite/bounded and degenerate
      old/new Fisher or one-class memory fail closed;
  V5  identity APG returns exactly zero correction;
  V6  diagonal APG reinvests only attenuated directions, bounded by the lost
      norm, and zeroes negative per-example rows;
  V7  non-symmetric APG and route mismatch fail closed;
  V8  feature-hook integration changes only the CE contribution at the shared
      feature tensor: head, distiller/adapter and KD/AC parameter gradients are
      unchanged while the backbone receives exactly the CE + correction sum;
  V9  the training-path helper registers the hook only when active and fails
      closed on non-linear/unsmoothed head assumptions;
  V10 hook handles are always removed on normal and exceptional exits;
  V11 config/registry/source wiring: H6-AR-FNIR exists, matches H6-AR exactly
      on the single FNIR flag, H6-AR carries the flag, and the required files
      and telemetry event are present.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.h6_functional_innovation import (  # noqa: E402
    empirical_ce_fisher,
    functional_innovation_reinvestment,
    old_readout_margin_fisher,
)
from approach.apg_geometry import route_gradient  # noqa: E402
from approach.criterions.ce import CE  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids  # noqa: E402


def _fixture(batch=12, classes=5, dim=8, seed=17):
    torch.manual_seed(seed)
    x = torch.randn(batch, dim)
    head = nn.Linear(dim, classes, bias=False)
    y = torch.randint(0, classes, (batch,))
    logits = head(x)
    return x, head, y, logits


def _old_stats(c=7, dim=8, seed=3):
    torch.manual_seed(seed)
    means = torch.randn(c, dim)
    a = torch.randn(c, dim, dim)
    precision = a @ a.transpose(1, 2) + 0.2 * torch.eye(dim)
    return means, precision


class TestC111FNIR(unittest.TestCase):
    # ------------------------------------------------------------------ V1
    def test_old_margin_fisher_psd_and_permutation_invariant(self):
        means, precision = _old_stats()
        f1, s1 = old_readout_margin_fisher(means, precision, normalize=True)
        order = torch.randperm(means.shape[0])
        f2, s2 = old_readout_margin_fisher(means[order], precision[order], normalize=True)
        self.assertTrue(bool(torch.isfinite(f1).all()))
        self.assertTrue(torch.allclose(f1, f1.T, atol=1e-6))
        self.assertGreaterEqual(float(torch.linalg.eigvalsh(f1).min()), -1e-4)
        self.assertTrue(torch.allclose(f1, f2, atol=2e-5, rtol=2e-5))
        self.assertEqual(s1["fnir_old_rank"], s2["fnir_old_rank"])
        self.assertEqual(s1["fnir_old_classes"], 7.0)

    # ------------------------------------------------------------------ V2
    def test_old_margin_jacobian_matches_finite_differences(self):
        means, precision = _old_stats(c=6, dim=5, seed=11)
        means = means.double()
        precision = precision.double()
        u = F.normalize(means, p=2, dim=1)
        # nearest competitor under the exact normalised Mahalanobis score
        diff = u[:, None, :] - u[None, :, :]
        weighted = torch.einsum("cjd,jde->cje", diff, precision)
        scores = (weighted * diff).sum(dim=-1)
        scores.fill_diagonal_(float("inf"))
        competitor = scores.argmin(dim=1)
        eps = 1e-6
        for c in range(means.shape[0]):
            j = int(competitor[c].item())
            mu = means[c]
            m_c = F.normalize(mu, p=2, dim=0)
            m_j = F.normalize(means[j], p=2, dim=0)

            def _margin(z):
                uu = F.normalize(z.reshape(1, -1), p=2, dim=1).reshape(-1)
                return float((uu - m_j) @ precision[j] @ (uu - m_j)
                             - (uu - m_c) @ precision[c] @ (uu - m_c))

            grad_u = 2.0 * (precision[j] @ (m_c - m_j))
            expected = (grad_u - torch.dot(grad_u, m_c) * m_c) / float(mu.norm())
            fd = torch.zeros_like(mu)
            for d in range(mu.numel()):
                e = torch.zeros_like(mu)
                e[d] = eps
                fd[d] = (_margin(mu + e) - _margin(mu - e)) / (2.0 * eps)
            self.assertLess(float((expected - fd).abs().max()), 1e-4,
                            msg=f"class {c} jacobian mismatch")

    # ------------------------------------------------------------------ V3
    def test_empirical_ce_feature_gradient_matches_autograd(self):
        x, head, y, logits = _fixture()
        x = x.clone().requires_grad_(True)
        logits2 = head(x)
        loss = F.cross_entropy(logits2, y, reduction="mean", label_smoothing=0.0)
        actual = torch.autograd.grad(loss, x)[0]
        per_example, fisher = empirical_ce_fisher(logits2, y, head.weight)
        self.assertTrue(torch.allclose(actual, per_example / x.shape[0],
                                       atol=1e-6, rtol=1e-5))
        self.assertTrue(torch.allclose(fisher, fisher.T, atol=1e-6))
        self.assertGreaterEqual(float(torch.linalg.eigvalsh(fisher).min()), -1e-4)

    # ------------------------------------------------------------------ V4
    def test_degenerate_old_new_fisher_fail_closed(self):
        x, head, y, logits = _fixture(dim=8)
        per_example, _ = empirical_ce_fisher(logits, y, head.weight)
        raw = per_example / x.shape[0]
        p = torch.diag(torch.tensor([0.5, 1.4, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]))
        routed = raw @ p.T
        zero = torch.zeros(8, 8)
        corr, st = functional_innovation_reinvestment(routed, logits, y, head.weight, p, zero)
        self.assertEqual(float(corr.abs().sum()), 0.0)
        self.assertEqual(st["fnir_active"], 0.0)
        # zero new Fisher: logits constant -> softmax residual zero
        const_logits = torch.zeros_like(logits)
        corr2, st2 = functional_innovation_reinvestment(
            torch.zeros_like(raw), const_logits, y, head.weight, p, torch.eye(8))
        self.assertEqual(float(corr2.abs().sum()), 0.0)
        self.assertEqual(st2["fnir_active"], 0.0)
        # one-class old memory
        f1, s1 = old_readout_margin_fisher(torch.randn(1, 8), torch.eye(8).unsqueeze(0))
        self.assertEqual(float(f1.abs().sum()), 0.0)
        self.assertEqual(s1["fnir_old_classes"], 1.0)

    # ------------------------------------------------------------------ V5
    def test_identity_apg_returns_exact_zero_correction(self):
        x, head, y, logits = _fixture()
        per_example, _ = empirical_ce_fisher(logits, y, head.weight)
        raw = per_example / x.shape[0]
        old = torch.eye(x.shape[1])
        correction, stats = functional_innovation_reinvestment(
            raw, logits, y, head.weight, torch.eye(x.shape[1]), old)
        self.assertTrue(torch.equal(correction, torch.zeros_like(correction)))
        self.assertEqual(stats["fnir_active"], 0.0)

    # ------------------------------------------------------------------ V6
    def test_reinvestment_bounded_and_confined_to_attenuated_subspace(self):
        x, head, y, logits = _fixture(dim=8)
        per_example, _ = empirical_ce_fisher(logits, y, head.weight)
        raw = per_example / x.shape[0]
        p = torch.diag(torch.tensor([0.5, 1.4, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]))
        routed = raw @ p.T
        correction, stats = functional_innovation_reinvestment(
            routed, logits, y, head.weight, p, torch.eye(8))
        self.assertTrue(bool(torch.isfinite(correction).all()))
        lost = raw - routed
        self.assertLessEqual(float(correction.norm()), float(lost.norm()) + 1e-6)
        # only the attenuated first axis can be reinjected
        self.assertTrue(torch.allclose(correction[:, 1:],
                                       torch.zeros_like(correction[:, 1:]), atol=1e-6))
        # per-example safety mask: no correction row points against raw CE
        dots = (raw * correction).sum(dim=1)
        self.assertTrue(bool((dots >= -1e-7).all()))
        self.assertEqual(stats["fnir_route_match_rel"] < 1e-5, True)
        self.assertEqual(stats["fnir_active"], 1.0)
        self.assertGreater(stats["fnir_lost_norm"], 0.0)
        self.assertGreater(stats["fnir_corr_norm"], 0.0)
        self.assertGreaterEqual(stats["fnir_mean_gate"], 0.0)
        self.assertLess(stats["fnir_mean_gate"], 1.0)

    # ------------------------------------------------------------------ V7
    def test_nonsymmetric_apg_and_route_mismatch_fail_closed(self):
        x, head, y, logits = _fixture(dim=8)
        per_example, _ = empirical_ce_fisher(logits, y, head.weight)
        raw = per_example / x.shape[0]
        old = torch.eye(8)
        p = torch.eye(8)
        p[0, 1] = 0.2
        correction, stats = functional_innovation_reinvestment(
            raw, logits, y, head.weight, p, old)
        self.assertTrue(torch.equal(correction, torch.zeros_like(correction)))
        self.assertEqual(stats["fnir_active"], 0.0)
        self.assertGreater(stats["fnir_apg_sym_err"], 1e-4)

        p2 = 0.5 * torch.eye(8)
        correction2, stats2 = functional_innovation_reinvestment(
            raw, logits, y, head.weight, p2, old)
        self.assertTrue(torch.equal(correction2, torch.zeros_like(correction2)))
        self.assertEqual(stats2["fnir_active"], 0.0)
        self.assertGreater(stats2["fnir_route_match_rel"], 2e-3)

    # ------------------------------------------------------------------ V8
    def test_feature_hook_changes_only_ce_contribution(self):
        torch.manual_seed(5)
        S, C, B = 6, 4, 10
        model = nn.Linear(S, S, bias=True)
        head = nn.Linear(S, C, bias=False)
        adapter = nn.Linear(S, S, bias=True)
        x = torch.randn(B, S)
        y = torch.randint(0, C, (B,))
        target = torch.randn(B, S)
        P = torch.diag(torch.tensor([0.4, 0.7, 1.0, 1.2, 1.0, 0.9]))
        old_fisher = torch.eye(S)

        def _run(add_correction: bool):
            model.zero_grad(); head.zero_grad(); adapter.zero_grad()
            feat = model(x)
            feat_cls = route_gradient(feat, P, None)
            feat_kd = feat.view_as(feat)
            logits = head(feat_cls)
            cls_loss = F.cross_entropy(logits, y)
            kd_target = target.detach()
            kd_loss = F.mse_loss(adapter(feat_kd), kd_target)
            total = cls_loss + kd_loss
            if add_correction:
                routed = torch.autograd.grad(
                    cls_loss, feat, retain_graph=True, create_graph=False)[0]
                corr, st = functional_innovation_reinvestment(
                    routed.detach(), logits.detach(), y, head.weight.detach(),
                    P, old_fisher)
                self.assertEqual(st["fnir_active"], 1.0)
                handle = feat.register_hook(lambda g, _c=corr: g + _c)
                try:
                    total.backward()
                finally:
                    handle.remove()
            else:
                total.backward()
            return {
                "model_w": model.weight.grad.detach().clone(),
                "model_b": model.bias.grad.detach().clone(),
                "head_w": head.weight.grad.detach().clone(),
                "adapter_w": adapter.weight.grad.detach().clone(),
                "adapter_b": adapter.bias.grad.detach().clone(),
            }

        base = _run(False)
        hook = _run(True)
        # head and adapter parameter gradients are untouched by a feature-space
        # correction (the correction is a constant added at the feature tensor)
        for key in ("head_w", "adapter_w", "adapter_b"):
            self.assertTrue(torch.allclose(base[key], hook[key], atol=1e-6),
                            msg=f"{key} changed by feature hook")
        # backbone gradient changes exactly by the correction propagated through
        # the linear model: d(total)/dW = (g + corr) x^T
        self.assertFalse(torch.allclose(base["model_w"], hook["model_w"], atol=1e-7))
        # explicit equivalent: add the constant feature correction as a loss
        model.zero_grad(); head.zero_grad(); adapter.zero_grad()
        feat = model(x)
        feat_cls = route_gradient(feat, P, None)
        feat_kd = feat.view_as(feat)
        logits = head(feat_cls)
        cls_loss = F.cross_entropy(logits, y)
        kd_loss = F.mse_loss(adapter(feat_kd), target.detach())
        routed = torch.autograd.grad(cls_loss, feat, retain_graph=True)[0]
        corr, _ = functional_innovation_reinvestment(
            routed.detach(), logits.detach(), y, head.weight.detach(), P, old_fisher)
        total = cls_loss + kd_loss + (feat * corr.detach()).sum()
        total.backward()
        self.assertTrue(torch.allclose(model.weight.grad, hook["model_w"], atol=1e-6))
        self.assertTrue(torch.allclose(head.weight.grad, hook["head_w"], atol=1e-6))
        self.assertTrue(torch.allclose(adapter.weight.grad, hook["adapter_w"], atol=1e-6))

    # ------------------------------------------------------------------ V9
    def test_training_helper_hook_lifecycle_and_fail_closed(self):
        from approach.bicyc_apg import Appr as APGAppr

        class _Dummy:
            _fnir_enabled = APGAppr._fnir_enabled
            _fnir_old_fisher = APGAppr._fnir_old_fisher
            _fnir_accumulate = APGAppr._fnir_accumulate
            _fnir_apply_correction = APGAppr._fnir_apply_correction

            def __init__(self, cfg):
                self._h6_cfg = cfg
                self.device = torch.device("cpu")
                self.S = 6
                self.is_normalization = True
                self.means = torch.randn(5, 6)
                self.covs_inverted = torch.eye(6).unsqueeze(0).repeat(5, 1, 1)
                self.records = []

            def _apg_emit(self, rec):
                self.records.append(dict(rec))

        cfg = candidate_h6_config("H6-AR-FNIR")
        dummy = _Dummy(cfg)
        S, C, B = 6, 4, 8
        torch.manual_seed(9)
        feat = torch.randn(B, S, requires_grad=True)
        head = nn.Linear(S, C, bias=False)
        crit = CE(C, S, torch.device("cpu"), smoothing=0.0)
        with torch.no_grad():
            crit.head.weight.copy_(head.weight)
        y = torch.randint(0, C, (B,))
        P = torch.diag(torch.tensor([0.5, 0.8, 1.0, 1.1, 1.0, 0.9]))
        feat_cls = route_gradient(feat, P, None)
        logits = crit.head(feat_cls)
        cls_loss = F.cross_entropy(logits, y)
        handles = []
        stats = dummy._fnir_apply_correction(
            1, 0, 0, cls_loss, logits, y, feat, P.numpy(), handles, 1, crit)
        self.assertEqual(len(handles), 1)
        self.assertGreaterEqual(stats["fnir_active"], 0.0)
        # remove handles as train_backbone's finally does; the feature tensor
        # must carry no leftover hook
        for h in handles:
            h.remove()
        self.assertEqual(len(getattr(feat, "_backward_hooks", None) or {}), 0)
        # fail closed on non-zero smoothing: no hook, reason code 1
        crit_bad = CE(C, S, torch.device("cpu"), smoothing=0.1)
        handles2 = []
        stats2 = dummy._fnir_apply_correction(
            1, 0, 0, cls_loss, logits, y, feat, P.numpy(), handles2, 1, crit_bad)
        self.assertEqual(len(handles2), 0)
        self.assertEqual(stats2["fnir_fail_closed"], 1.0)
        self.assertEqual(stats2["fnir_reason_code"], 1.0)
        # flag off -> _fnir_enabled False
        dummy_off = _Dummy(H6InvariantConfig())
        self.assertFalse(dummy_off._fnir_enabled())

    # ------------------------------------------------------------------ V10
    def test_handles_removed_on_exception_path(self):
        torch.manual_seed(2)
        x = torch.randn(4, 3, requires_grad=True)
        handles = []
        try:
            handles.append(x.register_hook(lambda g: g + 1.0))
            raise RuntimeError("boom")
        except RuntimeError:
            pass
        finally:
            for h in handles:
                h.remove()
        self.assertEqual(len(getattr(x, "_backward_hooks", None) or {}), 0)
        # source contract: train_backbone removes every handle in finally and
        # appends the FNIR hook to the same handles list
        src = (ROOT / "src/approach/bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn("handles.append(features.register_hook(_fnir_feature_hook))", src)
        self.assertIn("for handle in handles:", src)
        self.assertIn("handle.remove()", src)

    # ------------------------------------------------------------------ V11
    def test_config_registry_and_source_wiring(self):
        default = H6InvariantConfig()
        self.assertFalse(default.use_functional_innovation_reinvestment)
        self.assertFalse(default.use_pooled_view_query_readout)
        cfg = candidate_h6_config("H6-AR-FNIR")
        self.assertTrue(cfg.use_functional_innovation_reinvestment)
        self.assertTrue(cfg.use_pooled_view_query_readout)
        self.assertTrue(cfg.use_two_view_flip_consistent_readout)
        self.assertEqual(cfg, candidate_h6_config("H6-AR"))
        self.assertIn("H6-AR-FNIR", candidate_h6_config_ids())
        # default-off legacy path stays off
        self.assertFalse(candidate_h6_config("C015").use_functional_innovation_reinvestment)
        # required files exist and telemetry event name is present
        self.assertTrue((ROOT / "src/approach/h6_functional_innovation.py").is_file())
        apg_src = (ROOT / "src/approach/bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn('"event": "h6_functional_innovation"', apg_src)
        self.assertEqual(apg_src.count('"event": "h6_functional_innovation"'), 2)
        cfg_src = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertIn("use_functional_innovation_reinvestment=True", cfg_src)
        self.assertIn('table["H6-AR-FNIR"] = dict(table["H6-AR"])', cfg_src)


if __name__ == "__main__":
    unittest.main()
