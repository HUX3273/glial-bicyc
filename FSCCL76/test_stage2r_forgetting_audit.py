#!/usr/bin/env python3
"""CPU unit tests for the FSCCL-76 Stage 2R offline audit.

These tests never touch the server evidence.  They build tiny synthetic run
directories and check the audit's refusal behaviour, the metric definitions and
the read-only guarantee.
"""
from __future__ import annotations

import contextlib
import json
import pathlib
import shutil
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


# --------------------------------------------------------------------------
# Stage 2R-R1: evidence-snapshot coverage and fail-closed P0 identity
# --------------------------------------------------------------------------

PROFILE_PATH = ROOT / "FSCCL76" / "protocol" / "H6_EFF_PROFILE.json"
SRC = ROOT / "src"
RUNNER = ROOT / s2r.H6_RUNNER_REL


def _write_json(path: pathlib.Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def _md5(data: bytes) -> str:
    import hashlib
    return hashlib.md5(data).hexdigest()


@contextlib.contextmanager
def patched_md5(values: dict[str, str]):
    old = dict(s2r.DATA_MD5)
    s2r.DATA_MD5.update(values)
    try:
        yield
    finally:
        s2r.DATA_MD5.clear()
        s2r.DATA_MD5.update(old)


@contextlib.contextmanager
def patched_attr(name: str, value):
    old = getattr(s2r, name)
    setattr(s2r, name, value)
    try:
        yield
    finally:
        setattr(s2r, name, old)


def make_data_root(root: pathlib.Path, train: bytes = b"train-bytes", test: bytes = b"test-bytes"):
    d = root / "data" / "cifar100" / "cifar-100-python"
    d.mkdir(parents=True, exist_ok=True)
    (d / "train").write_bytes(train)
    (d / "test").write_bytes(test)
    return root / "data" / "cifar100", {"train": _md5(train), "test": _md5(test)}


def write_acc(run_dir: pathlib.Path, t: int = 10):
    acc = run_dir / "results" / "acc_tag-2026-12-10-00-00-00.txt"
    acc.parent.mkdir(parents=True, exist_ok=True)
    m = causal_matrix(t)
    return acc, write_acc_tag(acc, m), m


def make_h6_run(
    root: pathlib.Path,
    *,
    seed: int = 0,
    args_file: bool = True,
    argv_batch: int | None = 256,
    args_batch: int = 256,
    data_root: pathlib.Path | None = None,
) -> pathlib.Path:
    run_dir = root / f"H6-RESET_s{seed}_e7b2946509ee_c97379ecb865_fsccl74_200ep"
    run_dir.mkdir(parents=True, exist_ok=True)
    acc, acc_sha, m = write_acc(run_dir)
    metrics = s2r.recompute_metrics(m)

    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    effective = profile["effective_config"]
    _write_json(run_dir / "effective_config.json", effective)
    _write_json(run_dir / "config_hash.json",
                {"config_hash": s2r.H6_EFF_HASH, "effective_config": effective})
    _write_json(run_dir / "env.json", {})

    argv = ["fsccl74/run_iusm.py", "--nepochs", "200", "--seed", str(seed)]
    if argv_batch is not None:
        argv += ["--batch-size", str(argv_batch)]
    if data_root is not None:
        argv += ["--data-root", str(data_root)]
    _write_json(run_dir / "run_record.json", {
        "commit": s2r.H6_COMMIT, "repo": {"dirty": False}, "argv": argv,
        "run_config_hash": "a" * 64, "seed": seed,
    })
    _write_json(run_dir / "summary.json", {
        "base_config_hash": s2r.H6_EFF_HASH, "config_hash": "a" * 64,
        "arm": "H6-RESET", "iusm_enabled": False, "iusm_audit": {"events": 0},
        "acc_tag": str(acc), "acc_tag_sha256": acc_sha,
        "A_last": metrics["A_last"], "A_inc": metrics["A_inc"],
        "Forget": metrics["F_last"],
    })
    manifest = {"files": {
        s2r.H6_RUNNER_REL: s2r.sha256_file(RUNNER),
        "src/datasets/data_loader.py": s2r.sha256_file(SRC / "datasets" / "data_loader.py"),
        "src/datasets/dataset_config.py": s2r.sha256_file(SRC / "datasets" / "dataset_config.py"),
    }}
    _write_json(run_dir / "source_manifest.json", manifest)

    if args_file:
        d = run_dir / f"cifar100_icarl_bicyc_lebt_apg_T05_AR_FSCCL74_H6-RESET_s{seed}"
        d.mkdir(exist_ok=True)
        (d / "args-2026-12-10-00-00-00.txt").write_text(
            json.dumps({"nepochs": 200, "batch_size": args_batch}), encoding="utf-8")
    return run_dir


def make_official(root: pathlib.Path, *, phase_summary: bool = True):
    official = root / "official"
    run_dir = official / "cifar100_icarl_bicyc_FULL200_OFFICIAL_s0"
    run_dir.mkdir(parents=True, exist_ok=True)
    data_root, _ = make_data_root(root / "b0data", b"b0-train", b"b0-test")

    code = {"_src_tree": {"git_tree_sha": s2r.OFFICIAL_SRC_TREE}}
    for rel, sha in s2r.OFFICIAL_BLOBS.items():
        code[rel] = {"git_blob_sha": sha}
    _write_json(official / "_metadata" / "seed0.json", {
        "data_root": str(data_root), "code": code,
        "argv": ["--nepochs", "200", "--batch-size", "256", "--seed", "0",
                 "--approach", "bicyc", "--datasets", "cifar100_icarl",
                 "--classifier", "bayes", "--S", "64"],
    })
    _write_json(root / "preflight.json", {
        "repository": {"commit": s2r.OFFICIAL_COMMIT, "dirty": False},
        "upstream_commit": s2r.OFFICIAL_UPSTREAM_COMMIT,
    })
    acc, acc_sha, m = write_acc(run_dir)
    metrics = s2r.recompute_metrics(m)
    _write_json(root / "baseline.json", {"seeds": {"0": {
        "acc_tag": str(acc), "acc_tag_sha256": acc_sha,
        "A_last": metrics["A_last"], "A_inc": metrics["A_inc"], "Forget": metrics["F9"],
    }}})
    if phase_summary:
        _write_json(official / "phase_summary.json", {"stage": "full200", "seeds": 5})
    return official, data_root


@unittest.skipUnless(PROFILE_PATH.is_file() and RUNNER.is_file(), "frozen profile/runner unavailable")
class TestR1EvidenceHardening(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _audit_h6(self, run_root, **kw):
        return s2r.audit_p0_h6(0, h6_root=run_root, profile_path=PROFILE_PATH,
                               repo_src=SRC, **kw)

    def test_h6_complete_evidence_reuse_verified(self):
        data_root, md5s = make_data_root(self.root)
        run = make_h6_run(self.root / "runs", data_root=data_root)
        with patched_md5(md5s):
            rec = self._audit_h6(self.root / "runs")
        self.assertEqual(rec["status"], s2r.REUSE_VERIFIED, rec["errors"])

    def test_h6_data_md5_mismatch_rejected(self):
        data_root, _ = make_data_root(self.root)
        make_h6_run(self.root / "runs", data_root=data_root)
        with patched_md5({"train": "0" * 32, "test": "1" * 32}):
            rec = self._audit_h6(self.root / "runs")
        self.assertEqual(rec["status"], s2r.REUSE_REJECTED)
        self.assertTrue(any(i["item"].startswith("data_md5") and i["ok"] is False
                            for i in rec["items"]))

    def test_h6_data_path_missing_is_missing_source(self):
        make_h6_run(self.root / "runs", data_root=self.root / "no-such-root")
        rec = self._audit_h6(self.root / "runs")
        self.assertEqual(rec["status"], s2r.MISSING_SOURCE, rec["errors"])
        self.assertTrue(any(i["item"].startswith("data_md5") and i["ok"] is None
                            for i in rec["items"]))

    def test_h6_args_file_missing_blocks_verification(self):
        data_root, md5s = make_data_root(self.root)
        make_h6_run(self.root / "runs", args_file=False, data_root=data_root)
        with patched_md5(md5s):
            rec = self._audit_h6(self.root / "runs")
        self.assertNotEqual(rec["status"], s2r.REUSE_VERIFIED)
        self.assertTrue(any(i["item"] == "args_file_present" and i["ok"] is False
                            for i in rec["items"]))

    def test_h6_batch_size_conflict_rejected(self):
        data_root, md5s = make_data_root(self.root)
        make_h6_run(self.root / "runs", argv_batch=128, args_batch=256, data_root=data_root)
        with patched_md5(md5s):
            rec = self._audit_h6(self.root / "runs")
        self.assertEqual(rec["status"], s2r.REUSE_REJECTED)
        self.assertTrue(any(i["item"] == "batch_size_cross_check" and i["ok"] is False
                            for i in rec["items"]))

    def test_h6_run_record_batch_size_missing_rejected(self):
        data_root, md5s = make_data_root(self.root)
        make_h6_run(self.root / "runs", argv_batch=None, args_batch=256, data_root=data_root)
        with patched_md5(md5s):
            rec = self._audit_h6(self.root / "runs")
        self.assertNotEqual(rec["status"], s2r.REUSE_VERIFIED)
        self.assertTrue(any(i["item"] in {"batch_size_record", "batch_size_cross_check"}
                            and i["ok"] is not True for i in rec["items"]))

    def test_h6_profile_and_data_registered_in_snapshot(self):
        data_root, md5s = make_data_root(self.root)
        make_h6_run(self.root / "runs", data_root=data_root)
        snap = s2r.EvidenceSnapshot()
        with patched_md5(md5s):
            self._audit_h6(self.root / "runs", snapshot=snap)
        for expected in (PROFILE_PATH, data_root / "cifar-100-python" / "train",
                         data_root / "cifar-100-python" / "test", RUNNER):
            self.assertIn(str(expected), snap.files)

    def test_git_blob_sha_matches_pinned_loader(self):
        self.assertEqual(
            s2r.git_blob_sha(SRC / "datasets" / "data_loader.py"),
            s2r.OFFICIAL_BLOBS["src/datasets/data_loader.py"],
        )

    def test_official_complete_evidence_reuse_verified(self):
        official, _ = make_official(self.root)
        md5s = {"train": _md5(b"b0-train"), "test": _md5(b"b0-test")}
        phase_sha = s2r.sha256_file(official / "phase_summary.json")
        with patched_md5(md5s), patched_attr("OFFICIAL_PHASE_SUMMARY_SHA", phase_sha):
            rec = s2r.audit_p0_official(
                0, official_root=official, preflight_path=self.root / "preflight.json",
                baseline_path=self.root / "baseline.json", repo_src=SRC)
        self.assertEqual(rec["status"], s2r.REUSE_VERIFIED, rec["errors"])

    def test_official_missing_phase_summary_blocks_verification(self):
        official, _ = make_official(self.root, phase_summary=False)
        rec = s2r.audit_p0_official(
            0, official_root=official, preflight_path=self.root / "preflight.json",
            baseline_path=self.root / "baseline.json", repo_src=SRC)
        self.assertNotEqual(rec["status"], s2r.REUSE_VERIFIED)
        self.assertTrue(any(i["item"] == "phase_summary_present" and i["ok"] is None
                            for i in rec["items"]))

    def test_official_data_files_registered_in_snapshot(self):
        official, data_root = make_official(self.root)
        md5s = {"train": _md5(b"b0-train"), "test": _md5(b"b0-test")}
        phase_sha = s2r.sha256_file(official / "phase_summary.json")
        snap = s2r.EvidenceSnapshot()
        with patched_md5(md5s), patched_attr("OFFICIAL_PHASE_SUMMARY_SHA", phase_sha):
            s2r.audit_p0_official(
                0, official_root=official, preflight_path=self.root / "preflight.json",
                baseline_path=self.root / "baseline.json", repo_src=SRC, snapshot=snap)
        for expected in (data_root / "cifar-100-python" / "train",
                         data_root / "cifar-100-python" / "test",
                         official / "phase_summary.json"):
            self.assertIn(str(expected), snap.files)

    def test_official_local_loader_blob_mismatch_rejected(self):
        official, _ = make_official(self.root)
        repo_src = self.root / "mutated_repo" / "src"
        shutil.copytree(SRC, repo_src)
        with (repo_src / "datasets" / "data_loader.py").open("a", encoding="utf-8") as f:
            f.write("\n# injected mutation for audit test\n")
        md5s = {"train": _md5(b"b0-train"), "test": _md5(b"b0-test")}
        phase_sha = s2r.sha256_file(official / "phase_summary.json")
        with patched_md5(md5s), patched_attr("OFFICIAL_PHASE_SUMMARY_SHA", phase_sha):
            rec = s2r.audit_p0_official(
                0, official_root=official, preflight_path=self.root / "preflight.json",
                baseline_path=self.root / "baseline.json", repo_src=repo_src)
        self.assertNotEqual(rec["status"], s2r.REUSE_VERIFIED)
        self.assertTrue(any(i["item"] == "local_official_blob:src/datasets/data_loader.py"
                            and i["ok"] is False for i in rec["items"]))

    def test_data_change_after_registration_breaks_readonly(self):
        _, data_root = make_official(self.root)
        train = data_root / "cifar-100-python" / "train"
        before = s2r.EvidenceSnapshot()
        before.add(train)
        train.write_bytes(b"tampered-during-audit")
        after = s2r.EvidenceSnapshot()
        after.add(train)
        self.assertEqual(len(before.diff(after)), 1)

    def test_thirty_ep_run_registers_every_input(self):
        d = make_run(self.root / "v", "P1", "B0", 0, t=10,
                     base_hash=s2r.EXPECTED_BASE[("P1", "B0")],
                     order_sha=s2r.EXPECTED_ORDER["P1"])
        snap = s2r.EvidenceSnapshot()
        rec = s2r.audit_run("P1", "B0", 0, d, expected_epochs=30, snapshot=snap)
        self.assertEqual(rec["status"], s2r.VALID, rec["errors"])
        registered = set(snap.files)
        for name in ("summary.json", "run_identity.json", "task_index_audit.jsonl"):
            self.assertTrue(any(p.endswith(name) for p in registered), name)
        self.assertIn(rec["acc_tag_path"], registered)

    def test_report_requires_all_p0_reuse_and_zero_missing_inputs(self):
        good = {
            "completeness": {"valid": 18, "expected": 18},
            "input_readonly": {"unchanged": True, "n_missing_at_read": 0},
            "p0": {
                "official_b0": {"seeds": [{"status": s2r.REUSE_VERIFIED} for _ in range(5)]},
                "h6_reset": {"seeds": [{"status": s2r.REUSE_VERIFIED} for _ in range(3)]},
            },
        }
        self.assertTrue(s2r.report_is_valid(good))
        missing_p0 = {
            **good,
            "p0": {"official_b0": {"seeds": []}, "h6_reset": {"seeds": []}},
        }
        self.assertFalse(s2r.report_is_valid(missing_p0))
        missing_inputs = {
            **good,
            "input_readonly": {"unchanged": False, "n_missing_at_read": 1},
        }
        self.assertFalse(s2r.report_is_valid(missing_inputs))

    def test_snapshot_detects_missing_input_becoming_present(self):
        path = self.root / "initially_missing.json"
        before = s2r.EvidenceSnapshot()
        before.add(path)
        path.write_text("{}", encoding="utf-8")
        after = s2r.EvidenceSnapshot()
        after.add(path)
        self.assertTrue(before.diff(after))


if __name__ == "__main__":
    unittest.main(verbosity=2)
