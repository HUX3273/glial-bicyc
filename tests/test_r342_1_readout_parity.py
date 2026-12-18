"""R342.1 Stage-0.1 parity tests: deployed H6 readout telemetry (diagnostics only).

Run: PYTHONPATH=src python -m unittest tests.test_r342_1_readout_parity -v
"""
from __future__ import annotations

import json
import os
import random
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

from approach.bicyc_lebt import Appr as LEBTAppr, ca_protect_gate
from approach.bicyc import Appr as OfficialAppr
from approach.pgq_state import (
    QuadratureState, ca_gate_telemetry, telemetry_scores, tensor_sha256,
)


class DummyAppr:
    def __init__(self, lebt_active=False, scope="full", normalize=True, hybrid_tasks=0):
        self.device = torch.device("cpu")
        self.lebt_active = lebt_active
        self.lebt_scope = scope
        self.is_normalization = normalize
        self.classifier = "bayes"
        self.model = torch.nn.Identity()
        g = torch.Generator().manual_seed(31)
        self.means = torch.randn(4, 3, generator=g)
        A = torch.randn(3, 3, generator=g) / 3
        self.covs_inverted = torch.linalg.inv(A @ A.T + 0.5 * torch.eye(3)).unsqueeze(0).repeat(4, 1, 1)
        self.class_ca_states = torch.tensor([0.9, 0.3, 0.6, 0.1])
        self.task_offset = [0, 2, 4]
        self.classes_in_tasks = [2, 2, 2]
        self._lebt = None
        self._pgq_stage_eval_active = False
        if hybrid_tasks:
            os.environ["GLIA_EVAL_HYBRID_EARLY_TASKS"] = str(hybrid_tasks)
            os.environ["GLIA_EVAL_HYBRID_WEIGHT"] = "0.4"
        else:
            os.environ.pop("GLIA_EVAL_HYBRID_EARLY_TASKS", None)
            os.environ.pop("GLIA_EVAL_HYBRID_WEIGHT", None)


def batch():
    g = torch.Generator().manual_seed(77)
    X = torch.randn(12, 3, generator=g)
    # Task-0 target range (classes 0,1) so torchmetrics taw validation passes.
    y = torch.tensor([0, 1] * 6, dtype=torch.long)
    return [(X, y)]


def official_scores(appr, features):
    means, invs = appr.means, appr.covs_inverted
    if appr.is_normalization:
        diff = (torch.nn.functional.normalize(features.unsqueeze(1), p=2, dim=-1)
                - torch.nn.functional.normalize(means.unsqueeze(0), p=2, dim=-1))
    else:
        diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ invs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return -(res.squeeze(2).squeeze(2))


def lebt_scores(appr, features, hybrid=False):
    means, invs = appr.means, appr.covs_inverted
    diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ invs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    dist = res.squeeze(2).squeeze(2).clamp_min(0)
    beta = float(os.environ.get("GLIA_ASG_PROT", 0.08) or 0.08)
    gate = ca_protect_gate(dist, appr.class_ca_states[:means.shape[0]], beta)
    scores = -(dist * gate)
    if hybrid:
        n_early = int(appr.task_offset[min(3, len(appr.task_offset)) - 1])
        feat_n = torch.nn.functional.normalize(features, p=2, dim=-1)
        mean_n = torch.nn.functional.normalize(means[:n_early], p=2, dim=-1)
        dn = feat_n.unsqueeze(1) - mean_n.unsqueeze(0)
        rn = dn.unsqueeze(2) @ invs.unsqueeze(0)
        rn = rn @ dn.unsqueeze(3)
        dn_dist = rn.squeeze(2).squeeze(2).clamp_min(0)
        w = float(os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0"))
        scores[:, :n_early] = -((1.0 - w) * (dist * gate)[:, :n_early] + w * dn_dist)
    return scores


class TestR342ReadoutParity(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("GLIA_EVAL_HYBRID_EARLY_TASKS", None)
        os.environ.pop("GLIA_EVAL_HYBRID_WEIGHT", None)

    def test_1_official_branch_parity(self):
        appr = DummyAppr(lebt_active=False)
        X, _ = batch()[0]
        scores, meta = telemetry_scores(appr, X, appr.means, appr.covs_inverted, 4)
        expected = official_scores(appr, X)
        self.assertEqual(meta["readout_kind"], "official_normalized_mahalanobis")
        self.assertLess(float((scores - expected).abs().max()), 1e-6)
        self.assertTrue(torch.equal(scores.argmax(1), expected.argmax(1)))

    def test_2_lebt_raw_ca_parity_with_evaluate_raw_gate(self):
        with patch.dict(os.environ, {"GLIA_ASG_PROT": "0.08"}):
            appr = DummyAppr(lebt_active=True, scope="full")
            loader = batch()
            scores, meta = telemetry_scores(appr, loader[0][0], appr.means, appr.covs_inverted, 4)
            expected = lebt_scores(appr, loader[0][0])
            self.assertEqual(meta["readout_kind"], "lebt_raw_ca_gate")
            self.assertLess(float((scores - expected).abs().max()), 1e-6)
            self.assertTrue(torch.equal(scores.argmax(1), expected.argmax(1)))
            # canonical _evaluate_raw_gate accuracy on the same deterministic batch
            _, _, tag = LEBTAppr._evaluate_raw_gate(appr, 0, loader)
            pred_acc = float((scores.argmax(1) == loader[0][1]).float().mean())
            self.assertAlmostEqual(tag, pred_acc, places=6)

    def test_3_scope_parity(self):
        with patch.dict(os.environ, {"GLIA_ASG_PROT": "0.08"}):
            X, _ = batch()[0]
            train = DummyAppr(lebt_active=True, scope="train")
            s_train, m_train = telemetry_scores(train, X, train.means, train.covs_inverted, 4)
            self.assertEqual(m_train["readout_kind"], "official_normalized_mahalanobis")
            self.assertLess(float((s_train - official_scores(train, X)).abs().max()), 1e-6)
            for scope in ("full", "readout"):
                a = DummyAppr(lebt_active=True, scope=scope)
                s, m = telemetry_scores(a, X, a.means, a.covs_inverted, 4)
                self.assertEqual(m["readout_kind"], "lebt_raw_ca_gate")
                self.assertLess(float((s - lebt_scores(a, X)).abs().max()), 1e-6)

    def test_4_hybrid_parity(self):
        with patch.dict(os.environ, {"GLIA_ASG_PROT": "0.08",
                                     "GLIA_EVAL_HYBRID_EARLY_TASKS": "3",
                                     "GLIA_EVAL_HYBRID_WEIGHT": "0.4"}):
            appr = DummyAppr(lebt_active=True, scope="full", hybrid_tasks=3)
            loader = batch()
            X, y = loader[0]
            scores, meta = telemetry_scores(appr, X, appr.means, appr.covs_inverted, 4)
            expected = lebt_scores(appr, X, hybrid=True)
            self.assertEqual(meta["readout_kind"], "lebt_raw_ca_hybrid")
            self.assertEqual(meta["hybrid_tasks"], 3)
            self.assertAlmostEqual(meta["hybrid_weight"], 0.4)
            self.assertLess(float((scores - expected).abs().max()), 1e-6)
            _, _, tag = LEBTAppr._evaluate_raw_gate(appr, 0, loader)
            self.assertAlmostEqual(tag, float((scores.argmax(1) == y).float().mean()), places=6)

    def test_5_margin_correctness(self):
        with tempfile.TemporaryDirectory() as d:
            appr = DummyAppr(lebt_active=True)
            appr._pgq_stage_eval_active = True
            loader = batch()
            st = QuadratureState("persistent", 256, 8, 0, torch.device("cpu"),
                                 eval_diag_path=os.path.join(d, "eval.jsonl"))
            rec = st.maybe_record_eval_telemetry(appr, 2, loader, force_split="test")
            X, y = loader[0]
            scores, _ = telemetry_scores(appr, X, appr.means, appr.covs_inverted, 4)
            s_y = scores.gather(1, y.unsqueeze(1)).squeeze(1)
            mask = scores.clone()
            mask.scatter_(1, y.unsqueeze(1), float("-inf"))
            margin = (s_y - mask.max(1).values).cpu().numpy()
            for c in range(4):
                sel = (y.numpy() == c)
                if sel.any():
                    self.assertAlmostEqual(rec["per_class"][str(c)]["margin_mean"],
                                           float(margin[sel].mean()), places=6)
                    self.assertAlmostEqual(rec["per_class"][str(c)]["margin_median"],
                                           float(np.median(margin[sel])), places=6)
            self.assertEqual(rec["readout_kind"], "lebt_raw_ca_gate")
            self.assertEqual(int(rec["n_samples"]), 12)

    def test_6_no_mutation(self):
        with patch.dict(os.environ, {"GLIA_ASG_PROT": "0.08"}):
            appr = DummyAppr(lebt_active=True)
            loader = batch()
            before = {
                "means": appr.means.clone(), "invs": appr.covs_inverted.clone(),
                "ca": appr.class_ca_states.clone(),
                "params": [p.detach().clone() for p in appr.model.parameters()],
                "buffers": [b.detach().clone() for b in appr.model.buffers()],
                "rng": torch.get_rng_state().clone(), "py": random.getstate(),
                "np": np.random.get_state(),
            }
            st = QuadratureState("qmc_gaussian_closure", 256, 8, 0, torch.device("cpu"))
            st.maybe_record_eval_telemetry(appr, 2, loader, force_split="test")
            self.assertTrue(torch.equal(before["means"], appr.means))
            self.assertTrue(torch.equal(before["invs"], appr.covs_inverted))
            self.assertTrue(torch.equal(before["ca"], appr.class_ca_states))
            self.assertTrue(all(torch.equal(a, b) for a, b in
                                zip(before["params"], appr.model.parameters())))
            self.assertTrue(all(torch.equal(a, b) for a, b in
                                zip(before["buffers"], appr.model.buffers())))
            self.assertTrue(torch.equal(before["rng"], torch.get_rng_state()))
            self.assertEqual(before["py"], random.getstate())
            self.assertEqual(before["np"][0], np.random.get_state()[0])

    def test_7_split_selection_second_call_only(self):
        with tempfile.TemporaryDirectory() as d:
            appr = DummyAppr(lebt_active=False)
            appr._pgq_stage_eval_active = True
            path = os.path.join(d, "eval.jsonl")
            st = QuadratureState("persistent", 256, 8, 0, torch.device("cpu"), eval_diag_path=path)
            loader = batch()
            self.assertIsNone(st.maybe_record_eval_telemetry(appr, 2, loader))
            rec = st.maybe_record_eval_telemetry(appr, 2, loader)
            self.assertIsNotNone(rec)
            self.assertEqual(rec["split"], "test")
            self.assertIsNone(st.maybe_record_eval_telemetry(appr, 2, loader))
            with open(path, encoding="utf-8") as fh:
                rows = [json.loads(x) for x in fh.read().splitlines()]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["eval_task"], 2)

    def test_8_canonical_eval_unchanged_by_telemetry(self):
        with patch.dict(os.environ, {"GLIA_ASG_PROT": "0.08"}):
            appr = DummyAppr(lebt_active=False)
            loader = batch()
            before = OfficialAppr.eval(appr, 0, loader)
            st = QuadratureState("persistent", 256, 8, 0, torch.device("cpu"))
            st.maybe_record_eval_telemetry(appr, 2, loader, force_split="test")
            after = OfficialAppr.eval(appr, 0, loader)
            self.assertEqual(before, after)
            self.assertEqual(before[2], float((official_scores(appr, loader[0][0]).argmax(1)
                                               == loader[0][1]).float().mean()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
