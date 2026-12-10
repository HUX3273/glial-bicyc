#!/usr/bin/env python3
"""CPU unit tests for the FSCCL-76 Stage 2R offline audit.

These tests never touch the server evidence.  They build tiny synthetic run
directories and check the audit's refusal behaviour, the metric definitions and
the read-only guarantee.
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "FSCCL76"))

import stage2r_forgetting_audit as s2r  # noqa: E402

ANY_BASE = "0" * 64
ANY_ORDER = "1" * 64


def causal_matrix(t: int, diag: float = 100.0, final_old: float = 50.0) -> np.ndarray:
    """Lower-triangular matrix with a known forgetting signature."""
    a = np.zeros((t, t), dtype=np.float64)
    for i in range(t):
        a[i, i] = diag
        for k in range(i + 1, t):
            a[k, i] = final_old
    a[t - 1, t - 1] = diag
    return a


def write_acc_tag(path: pathlib.Path, matrix: np.ndarray) -> str:
    lines = []
    for row in matrix:
        lines.append("\t".join(f"{v / 100.0:.6f}" for v in row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return s2r.sha256_file(path)


def make_run(
    root: pathlib.Path,
    protocol: str,
    method: str,
    seed: int,
    *,
    t: int,
    epochs: int = 30,
    base_hash: str = ANY_BASE,
    order_sha: str = ANY_ORDER,
    matrix: np.ndarray | None = None,
    summary_sha_override: str | None = None,
    write_acc_tag_file: bool = True,
    task_proj: float = 0.0,
) -> pathlib.Path:
    name = f"{protocol}_{method}_T{t}_s{seed}_deadbeef_cafebabe_fsccl76_test"
    d = root / name
    (d / "audit").mkdir(parents=True)
    (d / "results").mkdir(parents=True)
    m = causal_matrix(t) if matrix is None else matrix
    acc = d / "results" / "acc_tag-2026-12-10-00-00-00.txt"
    sha = write_acc_tag(acc, m) if write_acc_tag_file else "0" * 64
    if summary_sha_override is not None:
        sha = summary_sha_override

    metrics = s2r.recompute_metrics(m)
    summary = {
        "T": t, "num_tasks": t, "protocol": protocol, "method": method, "seed": seed,
        "base_config_hash": base_hash, "class_order_csv_sha256": order_sha,
        "acc_tag": str(acc), "acc_tag_sha256": sha,
        "A_last": metrics["A_last"], "A_inc": metrics["A_inc"],
        "F_old": metrics["F_old"], "F_last": metrics["F_last"],
        "forget_task": metrics["forget"], "mean_final": metrics["final"],
        "mean_diag": [float(x) for x in np.diag(m)],
        "final_config_hash": "f" * 64,
    }
    if t == 10:
        summary["F9"] = metrics["F9"]
        summary["F10"] = metrics["F10"]
    if t == 20:
        summary["F19"] = metrics["F19"]
        summary["F20"] = metrics["F20"]
    if method == "H6" and protocol == "P3":
        summary["task_proj_runtime"] = {
            "passed": True, "task_proj": task_proj, "task_proj_branch_true": False,
            "operator_task_p_uses": 0, "operator_calls": 6230,
        }
    (d / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    identity = {
        "protocol": protocol, "method": method, "seed": seed,
        "base_config_hash": base_hash, "class_order_csv_sha256": order_sha,
        "nepochs": epochs, "commit": "d" * 40, "repo": {"dirty": False},
    }
    (d / "run_identity.json").write_text(json.dumps(identity), encoding="utf-8")

    lines = []
    for i in range(t):
        lines.append(json.dumps({"event": "task_pre", "task": i, "errors": []}))
        lines.append(json.dumps({"event": "task_post", "task": i, "errors": []}))
    (d / "audit" / "task_index_audit.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return d


class TestMetricDefinitions(unittest.TestCase):
    def test_f9_f10_manual(self):
        m = s2r.recompute_metrics(causal_matrix(10, diag=100.0, final_old=50.0))
        self.assertAlmostEqual(m["A_last"], 55.0)      # (9*50 + 100) / 10
        self.assertAlmostEqual(m["A_inc"], 100.0)
        self.assertAlmostEqual(m["F9"], 50.0)
        self.assertAlmostEqual(m["F10"], 45.0)         # (9*50 + 0) / 10
        self.assertAlmostEqual(m["F_old"], m["F9"])
        self.assertAlmostEqual(m["F_last"], m["F10"])

    def test_f19_f20_boundary(self):
        m = s2r.recompute_metrics(causal_matrix(20, diag=100.0, final_old=40.0))
        self.assertAlmostEqual(m["F19"], 60.0)
        self.assertAlmostEqual(m["F20"], 57.0)         # 19*60/20
        self.assertNotIn("F9", m)
        self.assertNotIn("F10", m)

    def test_last_task_zero_forget(self):
        m = s2r.recompute_metrics(causal_matrix(10))
        self.assertEqual(m["forget"][-1], 0.0)
        m20 = s2r.recompute_metrics(causal_matrix(20))
        self.assertEqual(m20["forget"][-1], 0.0)

    def test_cross_check_with_audit_module(self):
        if s2r.fs76_audit is None:
            self.skipTest("FSCCL76.audit not importable")
        m = causal_matrix(20, diag=90.0, final_old=35.0)
        local = s2r.recompute_metrics(m)
        ref = s2r.fs76_audit.matrix_metrics(m, scale=1.0)
        for key in ("A_last", "A_inc", "F_old", "F_last"):
            self.assertAlmostEqual(local[key], ref[key], places=12)
        for a, b in zip(local["forget"], ref["forget_task"]):
            self.assertAlmostEqual(a, b, places=12)

    def test_non_causal_matrix_rejected(self):
        bad = np.ones((5, 5))
        with self.assertRaises(ValueError):
            s2r.recompute_metrics(bad)


class TestRunAuditRefusals(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _audit(self, d: pathlib.Path, protocol="P1", method="B0", seed=0, t=10):
        return s2r.audit_run(
            protocol, method, seed, d, expected_epochs=30,
            expected_base={("P1", "B0"): ANY_BASE, ("P3", "H6"): s2r.H6_PHASE20_HASH},
            expected_order={"P1": ANY_ORDER, "P3": ANY_ORDER},
            protocol_t={"P1": t, "P3": t},
        )

    def test_valid_synthetic_run(self):
        d = make_run(self.root, "P1", "B0", 0, t=10)
        rec = self._audit(d)
        self.assertEqual(rec["status"], s2r.VALID, rec["errors"])
        self.assertLessEqual(rec["max_abs_diff_pp"], 1e-9)

    def test_acc_tag_sha_mismatch_rejected(self):
        d = make_run(self.root, "P1", "B0", 0, t=10, summary_sha_override="b" * 64)
        rec = self._audit(d)
        self.assertEqual(rec["status"], s2r.INVALID)
        self.assertTrue(any("acc_tag_sha256" in e for e in rec["errors"]))

    def test_config_hash_mismatch_rejected(self):
        d = make_run(self.root, "P1", "B0", 0, t=10, base_hash="c" * 64)
        rec = self._audit(d)
        self.assertEqual(rec["status"], s2r.INVALID)
        self.assertTrue(any("base_config_hash" in e for e in rec["errors"]))

    def test_missing_matrix_rejected(self):
        d = make_run(self.root, "P1", "B0", 0, t=10, write_acc_tag_file=False)
        rec = self._audit(d)
        self.assertEqual(rec["status"], s2r.INVALID)
        self.assertTrue(any("acc_tag" in e for e in rec["errors"]))

    def test_p3_projection_guard_rejected(self):
        d = make_run(self.root, "P3", "H6", 0, t=20, task_proj=0.5)
        rec = self._audit(d, protocol="P3", method="H6", t=20)
        self.assertEqual(rec["status"], s2r.INVALID)
        self.assertTrue(any("task_proj" in e for e in rec["errors"]))

    def test_wrong_task_audit_length_rejected(self):
        d = make_run(self.root, "P1", "B0", 0, t=10)
        p = d / "audit" / "task_index_audit.jsonl"
        p.write_text("\n".join(p.read_text().splitlines()[:-1]) + "\n", encoding="utf-8")
        rec = self._audit(d)
        self.assertEqual(rec["status"], s2r.INVALID)
        self.assertTrue(any("task_audit_lines" in e for e in rec["errors"]))


class TestCompleteness(unittest.TestCase):
    def test_eighteen_runs_and_paired_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for protocol, t in (("P1", 10), ("P2", 10), ("P3", 20)):
                for method in ("B0", "H6"):
                    for seed in (0, 1, 2):
                        make_run(root, protocol, method, seed, t=t,
                                 base_hash=s2r.EXPECTED_BASE[(protocol, method)],
                                 order_sha=s2r.EXPECTED_ORDER[protocol])
            report = s2r.build_report(
                run_root=root, smoke_root=None, official_root=None,
                official_preflight=None, official_baseline=None, h6_root=None,
                profile_path=root / "profile.json", repo_src=root / "src")
        self.assertEqual(report["completeness"]["found"], 18)
        self.assertEqual(report["completeness"]["valid"], 18)
        self.assertEqual(report["completeness"]["missing"], [])
        self.assertTrue(report["input_readonly"]["unchanged"])
        for protocol, t in (("P1", 10), ("P2", 10), ("P3", 20)):
            table = report["per_task"][protocol]
            self.assertEqual(len(table["per_task_summary"]), t)
            self.assertEqual(sorted(table["groups"]),
                             ["all_old", "early", "last", "late_old", "mid"])

    def test_task_groups_are_declared_by_index(self):
        self.assertEqual(s2r.task_groups(10)["early"], [0, 1, 2])
        self.assertEqual(s2r.task_groups(10)["mid"], [3, 4, 5])
        self.assertEqual(s2r.task_groups(10)["late_old"], [6, 7, 8])
        self.assertEqual(s2r.task_groups(10)["last"], [9])
        self.assertEqual(s2r.task_groups(20)["early"], list(range(0, 6)))
        self.assertEqual(s2r.task_groups(20)["mid"], list(range(6, 13)))
        self.assertEqual(s2r.task_groups(20)["late_old"], list(range(13, 19)))
        self.assertEqual(s2r.task_groups(20)["last"], [19])


class TestP0AndReadOnly(unittest.TestCase):
    def test_p0_missing_evidence_marked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            rec = s2r.audit_p0_official(
                0, official_root=root / "official",
                preflight_path=root / "preflight.json",
                baseline_path=root / "baseline.json",
                repo_src=root / "src")
        self.assertEqual(rec["status"], s2r.MISSING_SOURCE)
        self.assertTrue(rec["errors"])

    def test_p0_h6_missing_run_marked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            rec = s2r.audit_p0_h6(0, h6_root=root, profile_path=root / "p.json",
                                  repo_src=root / "src")
        self.assertEqual(rec["status"], s2r.MISSING_SOURCE)

    def test_readonly_snapshot_detects_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "evidence.txt"
            p.write_text("original", encoding="utf-8")
            before = s2r.EvidenceSnapshot()
            before.add(p)
            p.write_text("tampered", encoding="utf-8")
            after = s2r.EvidenceSnapshot()
            after.add(p)
            problems = before.diff(after)
        self.assertEqual(len(problems), 1)
        self.assertIn("evidence.txt", problems[0])

    def test_readonly_snapshot_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "evidence.txt"
            p.write_text("stable", encoding="utf-8")
            before = s2r.EvidenceSnapshot()
            before.add(p)
            after = s2r.EvidenceSnapshot()
            after.add(p)
            self.assertEqual(before.diff(after), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
