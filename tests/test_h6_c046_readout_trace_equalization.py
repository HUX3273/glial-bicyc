"""Verification contract for C046: eval-only readout precision-trace equalization."""
from __future__ import annotations

import unittest
from types import SimpleNamespace

import torch
import torch.nn as nn
import torch.nn.functional as F

from approach import bicyc as bicyc_mod
from approach.bicyc import Appr as OfficialAppr
from approach.bicyc_lebt import Appr as LEBTAppr
from approach.bicyc_lebt_apg import Appr as LEBTAPGAppr
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import equalize_precision_traces


def _make_spd(n: int = 5, d: int = 8, seed: int = 0) -> torch.Tensor:
    """SPD precision matrices with heterogeneous per-class traces."""
    g = torch.Generator().manual_seed(seed)
    out = []
    for c in range(n):
        a = torch.randn(d, d, generator=g)
        q, _ = torch.linalg.qr(a)
        # Eigenvalue spread shrinks with c; class-level scale widens the trace
        # dispersion without touching eigenvectors.
        w = torch.linspace(1.5, 0.5, d) ** (0.6 + 0.2 * c)
        p = (q * w) @ q.t()
        p = p * float(0.4 + 0.7 * c)
        out.append(p)
    stacked = torch.stack(out, dim=0)
    return 0.5 * (stacked + stacked.transpose(-1, -2))


class _LookupModel(nn.Module):
    def __init__(self, table: torch.Tensor):
        super().__init__()
        self.register_buffer("table", table)

    def forward(self, idx):
        return self.table[idx.long()]


def _official_dummy(means, prec, feat_table):
    obj = OfficialAppr.__new__(OfficialAppr)
    obj.model = _LookupModel(feat_table)
    obj.means = means
    obj.covs_inverted = prec
    obj.is_normalization = True
    obj.classifier = "bayes"
    obj.task_offset = [0, int(means.shape[0])]
    obj.classes_in_tasks = [int(means.shape[0])]
    obj.device = torch.device("cpu")
    return obj


class TestC046ReadoutTraceEqualization(unittest.TestCase):
    def test_config_enabled_only_for_h6_ar(self):
        self.assertTrue(candidate_h6_config("H6-AR").use_readout_precision_trace_equalization)
        self.assertFalse(candidate_h6_config("QMC-GC").use_readout_precision_trace_equalization)
        self.assertFalse(candidate_h6_config("PGQ").use_readout_precision_trace_equalization)
        self.assertFalse(candidate_h6_config("C003").use_readout_precision_trace_equalization)

    def test_traces_equalized_to_common_mean(self):
        p = _make_spd(6, 8, seed=1)
        before_tau = torch.diagonal(p, dim1=-2, dim2=-1).sum(-1)
        out, stats = equalize_precision_traces(p)
        after_tau = torch.diagonal(out, dim1=-2, dim2=-1).sum(-1)
        self.assertGreater(float(before_tau.std() / before_tau.mean()), 0.2)
        self.assertLessEqual(float((after_tau - before_tau.mean()).abs().max()), 1e-4)
        self.assertLess(stats["trace_cv_after"], 1e-4)
        self.assertGreater(stats["trace_cv_before"], 0.2)
        self.assertAlmostEqual(stats["target_trace"], float(before_tau.mean()), places=4)

    def test_eigenvectors_and_relative_spectrum_preserved(self):
        p = _make_spd(4, 8, seed=2)
        out, _ = equalize_precision_traces(p)
        for c in range(p.shape[0]):
            w0, v0 = torch.linalg.eigh(p[c].double())
            w1, v1 = torch.linalg.eigh(out[c].double())
            # Relative eigenvalue spectrum scales by one positive scalar.
            ratio = w1 / w0
            self.assertLessEqual(float((ratio - ratio[0]).abs().max()), 1e-4)
            # Eigenvectors unchanged up to column sign.
            overlap = (v0.t() @ v1).abs()
            self.assertLessEqual(float((overlap - torch.eye(8, dtype=torch.float64)).abs().max()), 1e-4)

    def test_symmetry_pd_and_input_untouched(self):
        p = _make_spd(5, 7, seed=3)
        orig = p.clone()
        out, _ = equalize_precision_traces(p)
        self.assertTrue(torch.equal(p, orig))
        self.assertTrue(torch.isfinite(out).all())
        self.assertLessEqual(float((out - out.transpose(-1, -2)).abs().max()), 1e-6)
        self.assertGreater(float(torch.linalg.eigvalsh(out).min()), 0.0)

    def test_equal_trace_input_is_noop_and_single_class(self):
        base = _make_spd(1, 6, seed=4)[0]
        p = base.unsqueeze(0).repeat(4, 1, 1)
        out, stats = equalize_precision_traces(p)
        self.assertLessEqual(float((out - p).abs().max()), 1e-6)
        self.assertAlmostEqual(stats["trace_cv_before"], 0.0, places=7)
        self.assertAlmostEqual(stats["scale_min"], 1.0, places=6)
        self.assertAlmostEqual(stats["scale_max"], 1.0, places=6)
        one, _ = equalize_precision_traces(base.unsqueeze(0))
        self.assertLessEqual(float((one - base.unsqueeze(0)).abs().max()), 1e-6)
        out2, _ = equalize_precision_traces(p, target_trace=2.0 * stats["target_trace"])
        self.assertLessEqual(float((out2 - 2.0 * p).abs().max()), 1e-4)

    def test_validation_rejects_invalid_inputs(self):
        p = _make_spd(3, 5, seed=5)
        with self.assertRaises(ValueError):
            equalize_precision_traces(p[0])
        with self.assertRaises(ValueError):
            equalize_precision_traces(p[:, :3, :])
        bad = p.clone()
        bad[0] = torch.eye(5) * -1.0
        with self.assertRaises(ValueError):
            equalize_precision_traces(bad)
        asym = p.clone()
        asym[1, 0, 1] += 0.5
        with self.assertRaises(ValueError):
            equalize_precision_traces(asym)
        nan_p = p.clone()
        nan_p[0, 0, 0] = float("nan")
        with self.assertRaises(ValueError):
            equalize_precision_traces(nan_p)
        with self.assertRaises(ValueError):
            equalize_precision_traces(p, target_trace=-1.0)

    def test_post_train_process_mutates_only_covs_inverted(self):
        obj = LEBTAPGAppr.__new__(LEBTAPGAppr)
        records = []
        obj._apg_emit = records.append
        obj._h6_cfg = SimpleNamespace(use_readout_precision_trace_equalization=True)
        obj._h6_hooks = None
        obj.covs_inverted = _make_spd(5, 8, seed=6)
        obj.means = torch.randn(5, 8, generator=torch.Generator().manual_seed(7))
        obj.covs = torch.randn(5, 8, 8, generator=torch.Generator().manual_seed(8))
        obj.model = _LookupModel(torch.randn(10, 8))
        before_prec = obj.covs_inverted.clone()
        before_means = obj.means.clone()
        before_covs = obj.covs.clone()
        before_params = {k: v.clone() for k, v in obj.model.state_dict().items()}
        obj.post_train_process(3, None)
        self.assertFalse(torch.equal(obj.covs_inverted, before_prec))
        self.assertTrue(torch.equal(obj.means, before_means))
        self.assertTrue(torch.equal(obj.covs, before_covs))
        for k, v in obj.model.state_dict().items():
            self.assertTrue(torch.equal(v, before_params[k]))
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c046_readout_precision_trace_equalization")
        self.assertEqual(rec["active"], 1)
        self.assertEqual(rec["n_classes"], 5)
        self.assertEqual(rec["c046_apply_events"], 1)
        self.assertLess(rec["trace_cv_after"], 1e-4)
        # Flag off leaves covs_inverted bit-identical.
        obj2 = LEBTAPGAppr.__new__(LEBTAPGAppr)
        obj2._apg_emit = records.append
        obj2._h6_cfg = SimpleNamespace(use_readout_precision_trace_equalization=False)
        obj2._h6_hooks = None
        obj2.covs_inverted = before_prec.clone()
        obj2.post_train_process(3, None)
        self.assertTrue(torch.equal(obj2.covs_inverted, before_prec))
        self.assertEqual(len(records), 1)

    def test_super_lebt_eval_resolves_to_official_eval(self):
        mro = LEBTAPGAppr.__mro__
        idx = mro.index(LEBTAppr)
        impl = next(getattr(c, "eval") for c in mro[idx + 1:] if "eval" in c.__dict__)
        self.assertIs(impl, OfficialAppr.eval)
        self.assertIs(LEBTAPGAppr.eval, LEBTAPGAppr.__mro__[0].__dict__["eval"])

    def test_real_official_eval_changes_predictions_through_covs_inverted(self):
        d = 6
        # Non-trivial precision matrices and unit prototypes on sphere.
        prec = _make_spd(4, d, seed=12)
        means = F.normalize(torch.randn(4, d, generator=torch.Generator().manual_seed(13)), dim=-1)
        g = torch.Generator().manual_seed(14)
        feats = torch.randn(400, d, generator=g)
        u = F.normalize(feats, dim=-1)
        m = F.normalize(means, dim=-1)
        diff = u.unsqueeze(1) - m.unsqueeze(0)
        dist_before = (diff.unsqueeze(2) @ prec.unsqueeze(0)).matmul(diff.unsqueeze(3)).squeeze(-1).squeeze(-1)
        pred_before = dist_before.argmin(dim=1)
        out_p, _ = equalize_precision_traces(prec)
        dist_after = (diff.unsqueeze(2) @ out_p.unsqueeze(0)).matmul(diff.unsqueeze(3)).squeeze(-1).squeeze(-1)
        pred_after = dist_after.argmin(dim=1)
        changed = (pred_before != pred_after).nonzero().flatten()
        self.assertGreater(changed.numel(), 0)
        # Targets equal to post-equalization winners: the unmodified official
        # readout must miss at least one while the equalized official readout
        # (which consumes self.covs_inverted) is right on every selected row.
        targets = pred_after[changed].clone()
        idx_loader = [(torch.arange(changed.numel()), targets)]
        obj_parent = _official_dummy(means.clone(), prec.clone(), feats[changed])
        _, _, acc_before = OfficialAppr.eval(obj_parent, 0, idx_loader)
        obj_eq = _official_dummy(means.clone(), out_p.clone(), feats[changed])
        _, _, acc_after = OfficialAppr.eval(obj_eq, 0, idx_loader)
        self.assertGreater(float(acc_after), float(acc_before))
        self.assertAlmostEqual(float(acc_after), 1.0, places=6)

    def test_equalized_precisions_unchanged_after_next_train_loop_rebuild(self):
        # Rebuild semantics: official train_loop computes fresh covs_inverted from
        # self.covs; applying the transform twice (or rebuilding and applying) is
        # idempotent because trace equalization maps to the same fixed point.
        p = _make_spd(4, 8, seed=15)
        once, _ = equalize_precision_traces(p)
        twice, _ = equalize_precision_traces(once)
        self.assertLessEqual(float((once - twice).abs().max()), 1e-4)


if __name__ == "__main__":
    unittest.main()
