"""Verification contract for C043: cross-class pooled correlation-shape shrinkage."""
from __future__ import annotations

import inspect
import unittest
from types import SimpleNamespace

import torch

from approach.bicyc_lebt import Appr as LEBTAppr
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import pool_correlation_shapes


def _make_covs(seed: int = 0, n: int = 4, d: int = 8):
    g = torch.Generator().manual_seed(seed)
    base = torch.randn(n, d, d, generator=g)
    covs = base @ base.transpose(-1, -2) + 0.75 * torch.eye(d)
    covs[0] = covs[0] * 7.0
    if n > 1:
        covs[1] = covs[1] * 0.15
    return 0.5 * (covs + covs.transpose(-1, -2))


def _corr(covs):
    d = torch.diagonal(covs, dim1=-2, dim2=-1).sqrt()
    r = covs / (d.unsqueeze(2) * d.unsqueeze(1))
    eye = torch.eye(covs.shape[-1]).unsqueeze(0)
    return r * (1.0 - eye) + eye


class TestC043CovariancePooling(unittest.TestCase):
    def test_config_enabled_only_for_h6_ar(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_transported_cov_pooling)
        self.assertAlmostEqual(float(cfg.transported_cov_pool_rho), 0.5)
        self.assertFalse(candidate_h6_config("QMC-GC").use_transported_cov_pooling)
        self.assertFalse(candidate_h6_config("PGQ").use_transported_cov_pooling)

    def test_preserves_diagonal_trace_symmetry_and_psd(self):
        covs = _make_covs(3, 5, 6)
        out, stats = pool_correlation_shapes(covs, rho=0.5)
        self.assertEqual(tuple(out.shape), tuple(covs.shape))
        self.assertTrue(torch.isfinite(out).all())
        self.assertLessEqual(float((out - out.transpose(-1, -2)).abs().max()), 1e-6)
        old_diag = torch.diagonal(covs, dim1=-2, dim2=-1)
        new_diag = torch.diagonal(out, dim1=-2, dim2=-1)
        self.assertLessEqual(float((old_diag - new_diag).abs().max()), 1e-6)
        old_tr = old_diag.sum(-1)
        new_tr = new_diag.sum(-1)
        self.assertLessEqual(float((old_tr - new_tr).abs().max()), 1e-5)
        self.assertLessEqual(float(stats["trace_preserved_max_abs"]), 1e-5)
        min_eig = float(torch.linalg.eigvalsh(out).min())
        self.assertGreaterEqual(min_eig, -1e-5)
        self.assertEqual(stats["n_classes"], 5)
        self.assertEqual(stats["rho"], 0.5)

    def test_correlation_moves_exactly_halfway_to_pooled_correlation(self):
        covs = _make_covs(11, 4, 6)
        r0 = _corr(covs)
        pooled = r0.mean(dim=0, keepdim=True)
        expected = 0.5 * r0 + 0.5 * pooled
        out, stats = pool_correlation_shapes(covs, rho=0.5)
        r1 = _corr(out)
        self.assertLessEqual(float((r1 - expected).abs().max()), 2e-5)
        self.assertGreater(float(stats["mean_rel_fro_change"]), 1e-3)
        self.assertGreater(float(stats["mean_abs_corr_shift"]), 1e-3)
        # rho=0 is the identity on the off-diagonal correlation shape.
        out0, stats0 = pool_correlation_shapes(covs, rho=0.0)
        self.assertLessEqual(float((out0 - covs).abs().max()), 1e-5)
        self.assertLessEqual(float(stats0["mean_rel_fro_change"]), 1e-6)

    def test_different_scales_do_not_dominate_pooled_correlation(self):
        base = _make_covs(5, 3, 5)
        scaled = base.clone()
        scaled[0] = scaled[0] * 1000.0
        out_a, _ = pool_correlation_shapes(base, rho=0.5)
        out_b, _ = pool_correlation_shapes(scaled, rho=0.5)
        # Correlation matrices are invariant to a class's global scale, so the
        # pooled target (and resulting correlations) must be scale invariant.
        self.assertLessEqual(float((_corr(out_a) - _corr(out_b)).abs().max()), 2e-5)

    def test_validation_rejects_bad_inputs(self):
        covs = _make_covs(2, 3, 4)
        with self.assertRaises(ValueError):
            pool_correlation_shapes(covs, rho=-0.01)
        with self.assertRaises(ValueError):
            pool_correlation_shapes(covs, rho=1.01)
        with self.assertRaises(ValueError):
            pool_correlation_shapes(covs[:1], rho=0.5)
        bad = covs.clone()
        bad[0, 0, 0] = 0.0
        with self.assertRaises(ValueError):
            pool_correlation_shapes(bad, rho=0.5)
        nan = covs.clone()
        nan[1, 2, 2] = float("nan")
        with self.assertRaises(ValueError):
            pool_correlation_shapes(nan, rho=0.5)

    def test_boundary_application_updates_only_covs_and_emits_telemetry(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        obj._h6_cfg = SimpleNamespace(use_transported_cov_pooling=True,
                                      transported_cov_pool_rho=0.5)
        obj.covs = _make_covs(7, 4, 6)
        obj.covs_raw = obj.covs.clone() + 0.125 * torch.eye(6)
        obj.means = torch.randn(4, 6)
        before_covs = obj.covs.clone()
        before_raw = obj.covs_raw.clone()
        before_means = obj.means.clone()
        records = []
        obj._apg_emit = records.append
        obj._c043_apply_transported_cov_pooling(2, "routed", 4)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c043_transported_cov_pooling")
        self.assertEqual(rec["phase"], "routed")
        self.assertEqual(rec["task"], 2)
        self.assertEqual(rec["active"], 1)
        self.assertEqual(rec["n_old"], 4)
        self.assertEqual(rec["c043_boundaries_active"], 1)
        self.assertEqual(rec["c043_total_classes_pooled"], 4)
        self.assertGreater(rec["mean_abs_corr_shift"], 1e-3)
        self.assertGreater(rec["mean_rel_fro_change"], 1e-3)
        self.assertEqual(obj._c043_last_pool_stats, rec)
        self.assertGreater(float((obj.covs - before_covs).abs().max()), 1e-3)
        self.assertTrue(torch.equal(obj.covs_raw, before_raw))
        self.assertTrue(torch.equal(obj.means, before_means))
        # One old class is below the two-class pooling threshold: no event.
        obj.covs = before_covs.clone()
        obj._c043_apply_transported_cov_pooling(3, "unrouted", 1)
        self.assertEqual(len(records), 1)
        # Disabled flag leaves covariance untouched and emits nothing.
        obj._h6_cfg = SimpleNamespace(use_transported_cov_pooling=False,
                                      transported_cov_pool_rho=0.5)
        obj.covs = before_covs.clone()
        obj._c043_apply_transported_cov_pooling(4, "routed", 4)
        self.assertEqual(len(records), 1)
        self.assertTrue(torch.equal(obj.covs, before_covs))

    def test_invalid_covariance_fails_safe_with_zero_activation_record(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        obj._h6_cfg = SimpleNamespace(use_transported_cov_pooling=True,
                                      transported_cov_pool_rho=0.5)
        obj.covs = torch.zeros(3, 4, 4)
        records = []
        obj._apg_emit = records.append
        obj._c043_apply_transported_cov_pooling(1, "routed", 3)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["active"], 0)
        self.assertEqual(records[0]["c043_pooling_errors"], 1)
        self.assertTrue(torch.equal(obj.covs, torch.zeros(3, 4, 4)))

    def test_both_adaptation_paths_call_covariance_pooling(self):
        src_unrouted = inspect.getsource(LEBTAppr._adapt_unrouted_quadrature)
        src_routed = inspect.getsource(LEBTAppr._adapt_routed)
        self.assertIn("_c043_apply_transported_cov_pooling", src_unrouted)
        self.assertIn("_c043_apply_transported_cov_pooling", src_routed)
        self.assertIn('"unrouted"', src_unrouted)
        self.assertIn('"routed"', src_routed)

    def test_added_helpers_have_no_forbidden_tokens(self):
        sources = [
            inspect.getsource(pool_correlation_shapes),
            inspect.getsource(LEBTAppr._c043_cov_pool_enabled),
            inspect.getsource(LEBTAppr._c043_apply_transported_cov_pooling),
        ]
        joined = "\n".join(sources)
        for token in ("task_id", "task_position", "old_images", "exemplar_memory",
                      "TinyImageNet", "num_tasks == 10", '== "P0"', '== "P3"'):
            self.assertNotIn(token, joined)


if __name__ == "__main__":
    unittest.main()
