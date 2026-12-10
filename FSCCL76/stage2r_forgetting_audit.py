#!/usr/bin/env python3
"""FSCCL-76 Stage 2R: offline forgetting completeness and P0 identity audit.

This module is strictly read-only with respect to experiment evidence:

* it never writes inside a run directory;
* it never starts, resumes or modifies training;
* it re-derives every forgetting metric from the raw ``acc_tag`` text matrix
  instead of trusting the recorded summary;
* it records the SHA256 of every evidence file it reads, before and after the
  audit, so the caller can prove the inputs were untouched.

Scope (per the Stage 2R task book):

  A. 18-run integrity check for the 30ep protocol validation;
  B. recompute A_last / A_inc / F9 / F10 / F19 / F20 from raw acc_tag;
  C. per-task paired forgetting analysis (H6 - B0) with task-phase grouping;
  D. P3 10ep smoke vs 30ep validation budget comparison (descriptive only);
  E. P0 historical-result reuse identity audit (official B0 0-4, H6 0-2).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import statistics
import sys
from typing import Any, Iterable, Mapping

import numpy as np

try:  # cross-check only; the audit works without the package on sys.path
    from FSCCL76 import audit as fs76_audit
except Exception:  # pragma: no cover - import guard
    fs76_audit = None

# --------------------------------------------------------------------------
# Frozen identities (Stage 0R / Stage 2)
# --------------------------------------------------------------------------

H6_EFF_HASH = "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287"
H6_PHASE20_HASH = "a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4"
H6_COMMIT = "e7b2946509eefe699e0246096dbd840a49a40476"

EXPECTED_BASE = {
    ("P1", "B0"): "72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2",
    ("P2", "B0"): "72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2",
    ("P3", "B0"): "72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2",
    ("P1", "H6"): H6_EFF_HASH,
    ("P2", "H6"): H6_EFF_HASH,
    ("P3", "H6"): H6_PHASE20_HASH,
}
EXPECTED_ORDER = {
    "P1": "f6d9351e79d81d152bc787be2d81e584b87afe4f40539051f1981759dae7d3d4",
    "P2": "3fa848d6b7d4fa05ae03031b5cc3e64f69734af92f5c5090f8b5940c582d7297",
    "P3": "997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e",
}
PROTOCOL_T = {"P1": 10, "P2": 10, "P3": 20}
CANONICAL_ORDER_SHA = "997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e"
TOL_PP = 1e-6

OFFICIAL_COMMIT = "989ebd3a969c9f5d9394de8e67151cc3b4d04f82"
OFFICIAL_UPSTREAM_COMMIT = "73c9717621cfdb9d47d2a07b74809b1c2156a046"
OFFICIAL_SRC_TREE = "1cd31939d51b4733f4c7b15c71537ae6e3eabd86"
OFFICIAL_BLOBS = {
    "src/approach/__init__.py": "bfc334c7f2c34407c4a70b208ac0f483a1786619",
    "src/approach/bicyc.py": "b6b82e4308066d209fd40670d145b8052a4cec49",
    "src/approach/models/resnet18.py": "0be05d150fca538f79a13246f970e67c6971af6c",
    "src/datasets/data_loader.py": "9e189e571028d0711ded9e7fc6a48e5f109273b1",
    "src/datasets/dataset_config.py": "93982ecf518d202f07b480012c4626b53b213ba7",
    "src/main_incremental.py": "7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2",
    "src/utils.py": "a1ce737a39d7417bf76be05928c1fb529f38ddad",
}
LOADER_BLOB = "9e189e571028d0711ded9e7fc6a48e5f109273b1"
OFFICIAL_PHASE_SUMMARY_SHA = "bc1b7fff94c893cef4f9831935541cc42959821e28614f93ae901e2370177d86"
H6_RUNNER_REL = "fsccl74/run_iusm.py"
DATA_MD5 = {
    "train": "16019d7e3df5f24257cddd939b257f8d",
    "test": "f0ef6b0ae62326f3e7ffdfab6717acfc",
}
EXPECTED_TRAIN_TRANSFORMS = [
    "RandomCrop(32, padding=4)",
    "RandomHorizontalFlip()",
    "TrivialAugmentWide(",
    "ToTensor()",
    "Normalize((0.5071, 0.4867, 0.4408), (0.2675, 0.2565, 0.2761))",
]

VALID = "VALID"
INVALID = "INVALID_OR_INCOMPLETE_EVIDENCE"
REUSE_VERIFIED = "REUSE_VERIFIED"
REUSE_REJECTED = "REUSE_REJECTED"
MISSING_SOURCE = "MISSING_SOURCE_EVIDENCE"

# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def sha256_file(path: str | pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_file(path: str | pathlib.Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha(path: str | pathlib.Path) -> str:
    """Return the Git blob object ID for the exact file bytes."""
    data = pathlib.Path(path).read_bytes()
    header = b"blob " + str(len(data)).encode("ascii") + b"\x00"
    return hashlib.sha1(header + data).hexdigest()


def load_json(path: str | pathlib.Path) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------
# Raw acc_tag parsing and metric recomputation
# --------------------------------------------------------------------------


def read_matrix_text(path: str | pathlib.Path, *, scale: float = 100.0) -> np.ndarray:
    """Parse a raw ``acc_tag-*.txt`` file into a TÃ—T matrix in percentage points.

    The official logger writes one row per task with whitespace-separated
    fractions (0..1).  Rows of unequal length or non-finite values are fatal:
    we refuse to guess a matrix shape.
    """
    rows: list[list[float]] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows.append([float(x) for x in line.split()])
    if not rows:
        raise ValueError(f"{path}: empty acc_tag")
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise ValueError(f"{path}: ragged acc_tag rows")
    a = np.asarray(rows, dtype=np.float64) * float(scale)
    if a.ndim != 2 or a.shape[0] != a.shape[1]:
        raise ValueError(f"{path}: acc_tag is not square: {a.shape}")
    if not np.all(np.isfinite(a)):
        raise ValueError(f"{path}: non-finite acc_tag values")
    if (a < -1e-9).any() or (a > 100.0 + 1e-6).any():
        raise ValueError(f"{path}: acc_tag outside [0, 100]")
    return a


def recompute_metrics(matrix: np.ndarray) -> dict[str, Any]:
    """Recompute every reported metric from a raw causal accuracy matrix.

    Definitions follow the Stage 2R task book:
        best_i   = max(a[k, i] for k <= i)
        final_i  = a[T-1, i]
        forget_i = best_i - final_i
        F_old    = mean(forget_i for i < T-1)
        F_last   = mean(forget_i for i <= T-1)   (last task contributes 0)
    """
    a = np.asarray(matrix, dtype=np.float64)
    if a.ndim != 2 or a.shape[0] != a.shape[1]:
        raise ValueError(f"acc_tag must be square, got {a.shape}")
    t = a.shape[0]
    if t < 2:
        raise ValueError(f"acc_tag needs at least 2 tasks, got {t}")
    if not np.allclose(np.triu(a, 1), 0.0, atol=1e-9):
        raise ValueError("acc_tag upper triangle is not zero; matrix is not causal")

    best = np.array([np.max(a[: i + 1, i]) for i in range(t)], dtype=np.float64)
    final = a[t - 1, :].astype(np.float64)
    forget = best - final
    out: dict[str, Any] = {
        "T": int(t),
        "A_last": float(np.mean(final)),
        "A_inc": float(np.mean(np.diag(a))),
        "F_old": float(np.mean(forget[:-1])),
        "F_last": float(np.mean(forget)),
        "best": [float(x) for x in best],
        "final": [float(x) for x in final],
        "forget": [float(x) for x in forget],
    }
    if t == 10:
        out["F9"] = out["F_old"]
        out["F10"] = out["F_last"]
    elif t == 20:
        out["F19"] = out["F_old"]
        out["F20"] = out["F_last"]
    return out


METRIC_KEYS_BY_T = {
    10: ("A_last", "A_inc", "F9", "F10", "F_old", "F_last"),
    20: ("A_last", "A_inc", "F19", "F20", "F_old", "F_last"),
}


def compare_with_summary(recomputed: Mapping[str, Any], summary: Mapping[str, Any], t: int) -> list[dict[str, Any]]:
    """Return per-metric (recomputed - summary) diffs, flagged against TOL_PP."""
    rows = []
    for key in METRIC_KEYS_BY_T[t]:
        got = recomputed.get(key)
        ref = summary.get(key)
        if ref is None:
            if key in ("F9", "F10") and t != 10:
                continue
            if key in ("F19", "F20") and t != 20:
                continue
            rows.append({"metric": key, "recomputed": got, "summary": None,
                         "diff": None, "within_tol": False, "note": "summary missing"})
            continue
        diff = float(got) - float(ref)
        rows.append({"metric": key, "recomputed": float(got), "summary": float(ref),
                     "diff": diff, "within_tol": abs(diff) <= TOL_PP})
    return rows


# --------------------------------------------------------------------------
# Evidence snapshot (read-only proof)
# --------------------------------------------------------------------------


class EvidenceSnapshot:
    """SHA256 registry for every evidence file the audit reads.

    Every read path in this module registers the file *before* it is opened
    (even when the file is absent), so ``files`` is the authoritative list of
    inputs and ``missing`` records evidence that was expected but absent.
    """

    def __init__(self) -> None:
        self.files: dict[str, str] = {}
        self.missing: list[str] = []

    def add(self, path: str | pathlib.Path) -> str | None:
        p = pathlib.Path(path)
        if not p.is_file():
            if str(p) not in self.missing:
                self.missing.append(str(p))
            return None
        h = sha256_file(p)
        self.files[str(p)] = h
        return h

    def add_many(self, paths: Iterable[str | pathlib.Path]) -> None:
        for p in paths:
            self.add(p)

    def diff(self, other: "EvidenceSnapshot") -> list[str]:
        problems = []
        for path, digest in self.files.items():
            if other.files.get(path) != digest:
                problems.append(f"{path}: {digest} -> {other.files.get(path)}")
        for path in self.missing:
            if path not in other.missing:
                problems.append(f"{path}: missing -> {other.files.get(path, 'not registered')}")
        return problems


# --------------------------------------------------------------------------
# Stage 2R-A/B: per-run audit + recomputation
# --------------------------------------------------------------------------


def _read_jsonl(path: pathlib.Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def audit_run(
    protocol: str,
    method: str,
    seed: int,
    run_dir: pathlib.Path,
    *,
    expected_epochs: int,
    expected_base: Mapping[tuple[str, str], str] = EXPECTED_BASE,
    expected_order: Mapping[str, str] = EXPECTED_ORDER,
    protocol_t: Mapping[str, int] = PROTOCOL_T,
    tolerance: float = TOL_PP,
    snapshot: EvidenceSnapshot | None = None,
) -> dict[str, Any]:
    """Audit one validation/smoke run and recompute its metrics from raw acc_tag."""
    run_dir = pathlib.Path(run_dir)
    t = protocol_t[protocol]
    checks: list[dict[str, Any]] = []
    errors: list[str] = []

    def check(name: str, ok: bool, detail: Any = None) -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            errors.append(f"{name}: {detail}")

    rec: dict[str, Any] = {
        "protocol": protocol, "method": method, "seed": int(seed),
        "run": run_dir.name, "run_dir": str(run_dir), "T": t,
        "checks": checks, "errors": errors,
    }

    summary_path = run_dir / "summary.json"
    identity_path = run_dir / "run_identity.json"
    for p in (summary_path, identity_path):
        if snapshot is not None:
            snapshot.add(p)

    if not summary_path.is_file() or not identity_path.is_file():
        check("summary_and_identity_present", False, "summary.json or run_identity.json missing")
        rec["status"] = INVALID
        return rec

    summary = load_json(summary_path)
    identity = load_json(identity_path)

    # --- identity ---------------------------------------------------------
    want_base = expected_base[(protocol, method)]
    check("base_config_hash", identity.get("base_config_hash") == want_base,
          {"got": identity.get("base_config_hash"), "want": want_base})
    check("summary_base_config_hash", summary.get("base_config_hash") == want_base,
          {"got": summary.get("base_config_hash"), "want": want_base})
    want_order = expected_order[protocol]
    check("class_order_sha", summary.get("class_order_csv_sha256") == want_order,
          {"got": summary.get("class_order_csv_sha256"), "want": want_order})
    check("T_declared", summary.get("T") == t and summary.get("num_tasks") == t,
          {"T": summary.get("T"), "num_tasks": summary.get("num_tasks"), "want": t})
    check("epoch_budget", identity.get("nepochs") == expected_epochs,
          {"got": identity.get("nepochs"), "want": expected_epochs})
    check("method_seed", identity.get("method") == method and identity.get("seed") == int(seed),
          {"method": identity.get("method"), "seed": identity.get("seed")})
    rec["commit"] = identity.get("commit")
    rec["repo_dirty"] = (identity.get("repo") or {}).get("dirty")
    check("repo_clean", (identity.get("repo") or {}).get("dirty") is False,
          (identity.get("repo") or {}).get("dirty"))

    # --- raw matrix -------------------------------------------------------
    acc_tag = summary.get("acc_tag")
    matrix = None
    matrix_sha = None
    if not acc_tag:
        check("acc_tag_declared", False, "summary has no acc_tag path")
    else:
        acc_path = pathlib.Path(acc_tag)
        if snapshot is not None:
            snapshot.add(acc_path)
        if not acc_path.is_file():
            check("acc_tag_present", False, str(acc_path))
        else:
            matrix_sha = sha256_file(acc_path)
            check("acc_tag_sha256", matrix_sha == summary.get("acc_tag_sha256"),
                  {"got": matrix_sha, "want": summary.get("acc_tag_sha256")})
            try:
                matrix = read_matrix_text(acc_path)
                check("acc_tag_dim", matrix.shape == (t, t), list(matrix.shape))
                check("acc_tag_causal", bool(np.allclose(np.triu(matrix, 1), 0.0, atol=1e-9)))
            except Exception as exc:  # noqa: BLE001 - reported, never raised
                check("acc_tag_parse", False, str(exc))
                matrix = None
    rec["acc_tag_path"] = acc_tag
    rec["acc_tag_sha256"] = matrix_sha

    # --- task audit -------------------------------------------------------
    audit_path = run_dir / "audit" / "task_index_audit.jsonl"
    if snapshot is not None:
        snapshot.add(audit_path)
    if not audit_path.is_file():
        check("task_audit_present", False, str(audit_path))
    else:
        records = _read_jsonl(audit_path)
        check("task_audit_lines", len(records) == 2 * t, {"got": len(records), "want": 2 * t})
        bad = [r for r in records if r.get("errors")]
        check("task_audit_errors", not bad, [f"t={r.get('task')} {r.get('errors')}" for r in bad[:3]])
        tasks = sorted({int(r["task"]) for r in records if "task" in r})
        check("task_audit_coverage", tasks == list(range(t)), tasks)

    failure = run_dir / "failure.json"
    check("no_failure_json", not failure.exists(), str(failure))

    # --- P3 projection ----------------------------------------------------
    if method == "H6" and protocol == "P3":
        rt = summary.get("task_proj_runtime") or {}
        check("p3_task_proj_passed", rt.get("passed") is True, rt)
        check("p3_task_proj_zero", rt.get("task_proj") == 0.0, rt.get("task_proj"))
        check("p3_task_proj_no_branch", rt.get("task_proj_branch_true") is False,
              rt.get("task_proj_branch_true"))
        check("p3_task_proj_no_task_p", rt.get("operator_task_p_uses") == 0,
              rt.get("operator_task_p_uses"))

    # --- metric recomputation --------------------------------------------
    if matrix is not None:
        recomputed = recompute_metrics(matrix)
        if fs76_audit is not None:
            ref = fs76_audit.matrix_metrics(matrix, scale=1.0)
            cross = all(abs(recomputed[k] - ref[k]) <= 1e-12
                        for k in ("A_last", "A_inc", "F_old", "F_last"))
            cross = cross and all(abs(a - b) <= 1e-12
                                  for a, b in zip(recomputed["forget"], ref["forget_task"]))
            check("cross_check_audit_module", cross, "local recompute vs FSCCL76.audit")
        diffs = compare_with_summary(recomputed, summary, t)
        rec["recomputed"] = {k: recomputed[k] for k in METRIC_KEYS_BY_T[t]}
        rec["summary_metrics"] = {k: summary.get(k) for k in METRIC_KEYS_BY_T[t]}
        rec["diffs"] = diffs
        rec["per_task"] = {
            "best": recomputed["best"], "final": recomputed["final"],
            "forget": recomputed["forget"],
        }
        rec["max_abs_diff_pp"] = max((abs(d["diff"]) for d in diffs if d["diff"] is not None), default=0.0)
        check("metrics_match_summary", all(d["within_tol"] for d in diffs),
              [d for d in diffs if not d["within_tol"]])
        # per-task arrays must agree with the summary when the summary has them
        for key, field in (("forget_task", "forget"), ("mean_final", "final"), ("mean_diag", None)):
            if key in summary and summary[key] is not None:
                if field is None:
                    continue
                got = recomputed[field]
                ok = len(summary[key]) == len(got) and all(
                    abs(float(a) - float(b)) <= tolerance for a, b in zip(got, summary[key]))
                check(f"per_task_{key}", ok, summary[key] if not ok else None)

    rec["status"] = VALID if not errors else INVALID
    return rec


def find_run(root: pathlib.Path, protocol: str, method: str, seed: int) -> pathlib.Path | None:
    hits = sorted(root.glob(f"{protocol}_{method}_*_s{seed}_*"))
    hits = [h for h in hits if h.is_dir()]
    return hits[0] if len(hits) == 1 else None


# --------------------------------------------------------------------------
# Stage 2R-C: per-task paired analysis
# --------------------------------------------------------------------------


def task_groups(t: int) -> dict[str, list[int]]:
    """Fixed task-index groups (declared before looking at any result)."""
    early_end = t // 3
    mid_end = (2 * t) // 3
    return {
        "early": list(range(0, early_end)),
        "mid": list(range(early_end, mid_end)),
        "late_old": list(range(mid_end, t - 1)),
        "last": [t - 1],
    }


def paired_task_analysis(runs: Iterable[dict[str, Any]], protocol: str) -> dict[str, Any]:
    t = PROTOCOL_T[protocol]
    by_key = {(r["method"], r["seed"]): r for r in runs if r["protocol"] == protocol}
    seeds = sorted({r["seed"] for r in runs if r["protocol"] == protocol})
    per_seed = {}
    for seed in seeds:
        b0 = by_key.get(("B0", seed))
        h6 = by_key.get(("H6", seed))
        if not b0 or not h6 or "per_task" not in b0 or "per_task" not in h6:
            continue
        rows = []
        for i in range(t):
            rows.append({
                "task": i,
                "b0_best": b0["per_task"]["best"][i], "b0_final": b0["per_task"]["final"][i],
                "b0_forget": b0["per_task"]["forget"][i],
                "h6_best": h6["per_task"]["best"][i], "h6_final": h6["per_task"]["final"][i],
                "h6_forget": h6["per_task"]["forget"][i],
                "delta_forget": h6["per_task"]["forget"][i] - b0["per_task"]["forget"][i],
                "delta_final": h6["per_task"]["final"][i] - b0["per_task"]["final"][i],
            })
        per_seed[str(seed)] = rows

    summary = []
    for i in range(t):
        deltas = [per_seed[s][i]["delta_forget"] for s in per_seed]
        finals = [per_seed[s][i]["delta_final"] for s in per_seed]
        summary.append({
            "task": i,
            "mean_delta_forget": statistics.mean(deltas) if deltas else None,
            "std_delta_forget": statistics.stdev(deltas) if len(deltas) > 1 else 0.0,
            "n_positive": sum(1 for d in deltas if d > 1e-9),
            "n_negative": sum(1 for d in deltas if d < -1e-9),
            "worst_seed_delta": max(deltas) if deltas else None,
            "best_seed_delta": min(deltas) if deltas else None,
            "mean_delta_final": statistics.mean(finals) if finals else None,
        })

    groups = {}
    for name, idx in task_groups(t).items():
        vals = [summary[i]["mean_delta_forget"] for i in idx
                if summary[i]["mean_delta_forget"] is not None]
        groups[name] = {
            "tasks": idx,
            "mean_delta_forget": statistics.mean(vals) if vals else None,
            "sum_delta_forget": sum(vals) if vals else None,
        }
    old_vals = [summary[i]["mean_delta_forget"] for i in range(t - 1)
                if summary[i]["mean_delta_forget"] is not None]
    groups["all_old"] = {
        "tasks": list(range(t - 1)),
        "mean_delta_forget": statistics.mean(old_vals) if old_vals else None,
    }
    return {"protocol": protocol, "T": t, "per_seed": per_seed,
            "per_task_summary": summary, "groups": groups}


# --------------------------------------------------------------------------
# Stage 2R-D: budget comparison (10ep smoke vs 30ep validation, seed 0)
# --------------------------------------------------------------------------


def budget_gap(smoke: dict[str, Any], validation: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"note": "descriptive only; independent runs, not a checkpoint trajectory"}
    for method in ("B0", "H6"):
        s = smoke.get(method)
        v = validation.get(method)
        if not s or not v:
            out[method] = None
            continue
        out[method] = {
            "F19_10ep": s["F19"], "F20_10ep": s["F20"],
            "F19_30ep": v["F19"], "F20_30ep": v["F20"],
            "dF19_10_to_30": v["F19"] - s["F19"],
            "dF20_10_to_30": v["F20"] - s["F20"],
            "A_last_10ep": s["A_last"], "A_last_30ep": v["A_last"],
            "A_inc_10ep": s["A_inc"], "A_inc_30ep": v["A_inc"],
        }
    if out.get("B0") and out.get("H6"):
        for metric in ("F19", "F20"):
            d10 = out["H6"][f"{metric}_10ep"] - out["B0"][f"{metric}_10ep"]
            d30 = out["H6"][f"{metric}_30ep"] - out["B0"][f"{metric}_30ep"]
            out[f"delta_{metric}_10ep"] = d10
            out[f"delta_{metric}_30ep"] = d30
            out[f"change_delta_{metric}"] = d30 - d10
    return out


# --------------------------------------------------------------------------
# Stage 2R-E: P0 historical reuse audit
# --------------------------------------------------------------------------


def _loader_transforms(data_loader_path: pathlib.Path) -> list[str]:
    text = data_loader_path.read_text(encoding="utf-8")
    start = text.index('if "cifar" in ds_name.lower():')
    block = text[start:start + 900]
    found = []
    for token in EXPECTED_TRAIN_TRANSFORMS:
        found.append(token if token in block else f"MISSING:{token}")
    return found


def _class_order_sha(dataset_config_path: pathlib.Path) -> str:
    src = dataset_config_path.read_text(encoding="utf-8")
    i = src.index("'cifar100_icarl'")
    j = src.index("'class_order'", i)
    k = src.index("[", j)
    e = src.index("]", k)
    order = [int(x) for x in re.findall(r"\d+", src[k:e])]
    return hashlib.sha256(",".join(str(x) for x in order).encode()).hexdigest()


def _forget_definition(metrics: Mapping[str, Any], recorded: float, tol: float = TOL_PP) -> str:
    """Which historical ``Forget`` definition does a recorded value follow?

    The official 200ep baseline averaged forgetting over the T-1 old tasks,
    while the FSCCL-74 runner averaged over all T tasks (last task contributes
    zero).  The two differ by a factor T/(T-1) and must never be compared
    naively, so each historical source is classified explicitly.
    """
    if not np.isfinite(recorded):
        return "UNKNOWN"
    if abs(metrics["F_old"] - recorded) <= tol:
        return "old_tasks_F9"
    if abs(metrics["F_last"] - recorded) <= tol:
        return "all_tasks_F10"
    return "UNKNOWN"


def _argv_value(argv: Iterable[str], flag: str) -> Any:
    argv = list(argv)
    return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None


def _agrees(recorded: Any, dumped: Any) -> bool:
    """Fail closed: both provenance sources must contain the same value."""
    return recorded is not None and dumped is not None and str(recorded) == str(dumped)


def _h6_data_root(
    run_dir: pathlib.Path,
    record: Mapping[str, Any],
    manifest: Mapping[str, Any],
    repo_root: pathlib.Path,
    snapshot: EvidenceSnapshot | None = None,
) -> tuple[pathlib.Path | None, str]:
    """Trace the data root an H6 run actually used.

    Never inherits the official B0 ``data_root``: the value must come from this
    run's own metadata (CLI override or args dump) or, when the runner used its
    default, from the runner source that the run's ``source_manifest`` pins.
    """
    # the pinned runner is part of the provenance either way, so always register it
    rel = H6_RUNNER_REL
    runner = repo_root / rel
    if snapshot is not None:
        snapshot.add(runner)
    runner_sha = sha256_file(runner) if runner.is_file() else None
    pinned_sha = (manifest.get("files") or {}).get(rel)

    explicit = _argv_value(record.get("argv") or [], "--data-root")
    if explicit:
        return pathlib.Path(str(explicit)), "run_record.argv --data-root"
    for p in sorted(run_dir.glob("*/args-*.txt")):
        try:
            args = _parse_args_txt(p)
        except Exception:  # noqa: BLE001 - unreadable dump falls through to the next source
            continue
        for key in ("data_root", "data_path"):
            if args.get(key):
                return pathlib.Path(str(args[key])), f"{p.name}:{key}"

    if runner_sha is None:
        return None, f"{rel} missing; data root cannot be traced"
    if pinned_sha and runner_sha != pinned_sha:
        return None, f"{rel} sha256 {runner_sha} != pinned {pinned_sha}"
    match = re.search(r'^DATA\s*=\s*pathlib\.Path\("([^"]+)"\)', runner.read_text(encoding="utf-8"),
                      re.MULTILINE)
    if not match:
        return None, f"no DATA constant in {rel}"
    return pathlib.Path(match.group(1)), f"pinned {rel} DATA default (sha256 {runner_sha[:12]}…)"


def audit_p0_official(
    seed: int,
    *,
    official_root: pathlib.Path,
    preflight_path: pathlib.Path,
    baseline_path: pathlib.Path,
    repo_src: pathlib.Path,
    snapshot: EvidenceSnapshot | None = None,
) -> dict[str, Any]:
    """Audit one official B0 200ep seed for formal P0 reuse."""
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    missing: list[str] = []

    def item(name: str, ok: bool | None, got: Any, want: Any) -> None:
        if ok is None:
            missing.append(name)
        items.append({"item": name, "ok": ok, "got": got, "want": want})
        if ok is False:
            errors.append(f"{name}: {got!r} != {want!r}")

    meta_path = official_root / "_metadata" / f"seed{seed}.json"
    run_dir = official_root / f"cifar100_icarl_bicyc_FULL200_OFFICIAL_s{seed}"
    phase_summary_path = official_root / "phase_summary.json"
    rec: dict[str, Any] = {"seed": seed, "run_dir": str(run_dir), "items": items}

    required = {
        "metadata": meta_path,
        "preflight": preflight_path,
        "baseline": baseline_path,
        "phase_summary": phase_summary_path,
    }
    for p in required.values():
        if snapshot is not None:
            snapshot.add(p)

    absent = [name for name, p in required.items() if not p.is_file()]
    if absent:
        for name in absent:
            item(f"{name}_present", None, str(required[name]), "file")
        rec.update({"status": MISSING_SOURCE, "missing": missing,
                    "errors": [f"missing required evidence {n}: {required[n]}" for n in absent]})
        return rec
    for name, p in required.items():
        item(f"{name}_present", True, str(p), "file")

    phase_sha = sha256_file(phase_summary_path)
    item("phase_summary_sha256", phase_sha == OFFICIAL_PHASE_SUMMARY_SHA,
         phase_sha, OFFICIAL_PHASE_SUMMARY_SHA)

    meta = load_json(meta_path)
    preflight = load_json(preflight_path)
    baseline = load_json(baseline_path)

    # code identity
    repo = preflight.get("repository") or {}
    item("commit", repo.get("commit") == OFFICIAL_COMMIT, repo.get("commit"), OFFICIAL_COMMIT)
    item("commit_dirty", repo.get("dirty") is False, repo.get("dirty"), False)
    item("upstream_commit", preflight.get("upstream_commit") == OFFICIAL_UPSTREAM_COMMIT,
         preflight.get("upstream_commit"), OFFICIAL_UPSTREAM_COMMIT)
    tree = ((meta.get("code") or {}).get("_src_tree") or {}).get("git_tree_sha")
    item("src_tree_sha", tree == OFFICIAL_SRC_TREE, tree, OFFICIAL_SRC_TREE)
    code = meta.get("code") or {}
    for rel, want in OFFICIAL_BLOBS.items():
        got = (code.get(rel) or {}).get("git_blob_sha")
        item(f"blob:{rel}", got == want, got, want)

    # loader / augmentation (read from the pinned source file, blob-checked above)
    loader_path = repo_src / "datasets" / "data_loader.py"
    dsconf_path = repo_src / "datasets" / "dataset_config.py"
    if snapshot is not None:
        snapshot.add_many((loader_path, dsconf_path))
    if loader_path.is_file():
        transforms = _loader_transforms(loader_path)
        item("official_loader_v1_transforms", transforms == EXPECTED_TRAIN_TRANSFORMS,
             transforms, EXPECTED_TRAIN_TRANSFORMS)
    else:
        item("official_loader_v1_transforms", None, None, EXPECTED_TRAIN_TRANSFORMS)
    if dsconf_path.is_file():
        if snapshot is not None:
            snapshot.add(dsconf_path)
        order_sha = _class_order_sha(dsconf_path)
        item("canonical_class_order_sha", order_sha == CANONICAL_ORDER_SHA,
             order_sha, CANONICAL_ORDER_SHA)
    else:
        item("canonical_class_order_sha", None, None, CANONICAL_ORDER_SHA)

    # The local files used to interpret transforms and class order must be the
    # exact upstream files recorded by the official run metadata.
    for rel, local in (
        ("src/datasets/data_loader.py", loader_path),
        ("src/datasets/dataset_config.py", dsconf_path),
    ):
        got = git_blob_sha(local) if local.is_file() else None
        item(f"local_official_blob:{rel}", got == OFFICIAL_BLOBS[rel] if got else None,
             got, OFFICIAL_BLOBS[rel])

    # data identity
    declared_root = meta.get("data_root") or ""
    item("data_root_declared", True if declared_root else None, declared_root,
         "non-empty data_root")
    data_root = pathlib.Path(declared_root) if declared_root else None
    for split in ("train", "test"):
        p = (data_root / "cifar-100-python" / split) if data_root else pathlib.Path(f"<no data_root>/{split}")
        if snapshot is not None:
            snapshot.add(p)
        if p.is_file():
            got = md5_file(p)
            item(f"data_md5:{split}", got == DATA_MD5[split], got, DATA_MD5[split])
        else:
            item(f"data_md5:{split}", None, str(p), DATA_MD5[split])

    # budget / args
    argv = meta.get("argv") or []
    def arg(name: str) -> Any:
        return argv[argv.index(name) + 1] if name in argv else None

    item("nepochs", str(arg("--nepochs")) == "200", arg("--nepochs"), 200)
    item("batch_size", str(arg("--batch-size")) == "256", arg("--batch-size"), 256)
    item("seed_arg", str(arg("--seed")) == str(seed), arg("--seed"), seed)
    item("approach_arg", arg("--approach") == "bicyc", arg("--approach"), "bicyc")
    item("dataset_arg", arg("--datasets") == "cifar100_icarl", arg("--datasets"), "cifar100_icarl")
    item("classifier_arg", arg("--classifier") == "bayes", arg("--classifier"), "bayes")
    item("S_arg", str(arg("--S")) == "64", arg("--S"), 64)

    # metrics from raw acc_tag
    seed_entry = (baseline.get("seeds") or {}).get(str(seed))
    if seed_entry and seed_entry.get("acc_tag"):
        acc = pathlib.Path(seed_entry["acc_tag"])
        if snapshot is not None:
            snapshot.add(acc)
        if acc.is_file():
            got_sha = sha256_file(acc)
            item("acc_tag_sha256", got_sha == seed_entry.get("acc_tag_sha256"),
                 got_sha, seed_entry.get("acc_tag_sha256"))
            matrix = read_matrix_text(acc)
            item("acc_tag_dim", matrix.shape == (10, 10), list(matrix.shape), [10, 10])
            m = recompute_metrics(matrix)
            rec["recomputed"] = {k: m[k] for k in METRIC_KEYS_BY_T[10]}
            rec["baseline_metrics"] = {k: seed_entry.get(k) for k in ("A_last", "A_inc", "Forget")}
            rec["diffs"] = {
                "A_last": m["A_last"] - float(seed_entry.get("A_last", "nan")),
                "A_inc": m["A_inc"] - float(seed_entry.get("A_inc", "nan")),
                # official "Forget" is the mean over the T-1 old tasks (= F9 here)
                "Forget_vs_F9": m["F_old"] - float(seed_entry.get("Forget", "nan")),
            }
            definition = _forget_definition(m, float(seed_entry.get("Forget", "nan")))
            rec["forget_definition"] = definition
            item("forget_definition", definition == "old_tasks_F9", definition, "old_tasks_F9")
            item("metrics_match_baseline",
                 all(abs(v) <= TOL_PP for v in rec["diffs"].values() if np.isfinite(v)),
                 rec["diffs"], f"|diff| <= {TOL_PP}")
            rec["per_task"] = {"best": m["best"], "final": m["final"], "forget": m["forget"]}
        else:
            item("acc_tag_sha256", None, str(acc), seed_entry.get("acc_tag_sha256"))
    else:
        item("acc_tag_sha256", None, None, "baseline seed entry")

    rec["baseline_json"] = str(baseline_path)
    rec["baseline_sha256"] = sha256_file(baseline_path)
    rec["phase_summary_sha256"] = phase_sha
    rec["errors"] = errors
    if errors:
        rec["status"] = REUSE_REJECTED
    elif missing:
        rec["status"] = MISSING_SOURCE
    else:
        rec["status"] = REUSE_VERIFIED
    return rec


def audit_p0_h6(
    seed: int,
    *,
    h6_root: pathlib.Path,
    profile_path: pathlib.Path,
    repo_src: pathlib.Path,
    snapshot: EvidenceSnapshot | None = None,
) -> dict[str, Any]:
    """Audit one H6-RESET 200ep seed for formal P0 reuse."""
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    missing: list[str] = []

    def item(name: str, ok: bool | None, got: Any, want: Any) -> None:
        if ok is None:
            missing.append(name)
        items.append({"item": name, "ok": ok, "got": got, "want": want})
        if ok is False:
            errors.append(f"{name}: {got!r} != {want!r}")

    hits = sorted(p for p in h6_root.glob(f"H6-RESET_s{seed}_*") if p.is_dir())
    rec: dict[str, Any] = {"seed": seed}
    if len(hits) != 1:
        rec.update({"status": MISSING_SOURCE, "items": items,
                    "errors": [f"expected 1 H6-RESET_s{seed} run, found {len(hits)}"]})
        return rec
    run_dir = hits[0]
    rec["run_dir"] = str(run_dir)
    rec["items"] = items

    required = {
        "run_record": run_dir / "run_record.json",
        "summary": run_dir / "summary.json",
        "effective_config": run_dir / "effective_config.json",
        "config_hash": run_dir / "config_hash.json",
        "env": run_dir / "env.json",
        "source_manifest": run_dir / "source_manifest.json",
        "profile": profile_path,
    }
    for p in required.values():
        if snapshot is not None:
            snapshot.add(p)

    absent = [name for name, p in required.items() if not p.is_file()]
    if absent:
        for name in absent:
            item(f"{name}_present", None, str(required[name]), "file")
        rec.update({"status": MISSING_SOURCE, "missing": missing,
                    "errors": [f"missing required evidence {n}: {required[n]}" for n in absent]})
        return rec
    for name, p in required.items():
        item(f"{name}_present", True, str(p), "file")

    record = load_json(required["run_record"])
    summary = load_json(required["summary"])
    effective = load_json(required["effective_config"])
    cfg_hash = load_json(required["config_hash"])
    env = load_json(required["env"])
    manifest = load_json(required["source_manifest"])
    profile = load_json(required["profile"])

    item("commit", record.get("commit") == H6_COMMIT, record.get("commit"), H6_COMMIT)
    item("repo_dirty", (record.get("repo") or {}).get("dirty") is False,
         (record.get("repo") or {}).get("dirty"), False)
    item("base_config_hash", summary.get("base_config_hash") == H6_EFF_HASH,
         summary.get("base_config_hash"), H6_EFF_HASH)
    item("config_hash_json",
         (cfg_hash.get("config_hash") or cfg_hash.get("base_config_hash")) == H6_EFF_HASH,
         cfg_hash.get("config_hash") or cfg_hash.get("base_config_hash"), H6_EFF_HASH)
    item("run_config_hash", summary.get("config_hash") == record.get("run_config_hash"),
         summary.get("config_hash"), record.get("run_config_hash"))
    item("arm", summary.get("arm") == "H6-RESET", summary.get("arm"), "H6-RESET")
    item("iusm_disabled", summary.get("iusm_enabled") is False, summary.get("iusm_enabled"), False)
    item("iusm_no_events", (summary.get("iusm_audit") or {}).get("events") == 0,
         (summary.get("iusm_audit") or {}).get("events"), 0)

    want_cfg = profile.get("effective_config") or {}
    item("effective_config_fields", len(effective) == len(want_cfg), len(effective), len(want_cfg))
    diff = {k: (effective.get(k), v) for k, v in want_cfg.items() if str(effective.get(k)) != str(v)}
    item("effective_config_values", not diff, diff, "identical to frozen profile")
    item("config_hash_of_effective",
         hashlib.sha256(json.dumps({k: str(v) for k, v in sorted(effective.items())},
                                   separators=(",", ":")).encode()).hexdigest() == H6_EFF_HASH,
         "recomputed", H6_EFF_HASH)

    # loader / class order pinned through the recorded source manifest
    src_files = (manifest.get("files") or {})
    loader_rel = "src/datasets/data_loader.py"
    dsconf_rel = "src/datasets/dataset_config.py"
    loader_path = repo_src / "datasets" / "data_loader.py"
    dsconf_path = repo_src / "datasets" / "dataset_config.py"
    if snapshot is not None:
        snapshot.add_many((loader_path, dsconf_path))
    for rel, local in ((loader_rel, loader_path), (dsconf_rel, dsconf_path)):
        got = src_files.get(rel)
        want = sha256_file(local) if local.is_file() else None
        item(f"source_sha:{rel}", got == want if want else None, got, want)

    if loader_path.is_file():
        transforms = _loader_transforms(loader_path)
        item("official_loader_v1_transforms", transforms == EXPECTED_TRAIN_TRANSFORMS,
             transforms, EXPECTED_TRAIN_TRANSFORMS)
    else:
        item("official_loader_v1_transforms", None, str(loader_path), EXPECTED_TRAIN_TRANSFORMS)
    if dsconf_path.is_file():
        order_sha = _class_order_sha(dsconf_path)
        item("canonical_class_order_sha", order_sha == CANONICAL_ORDER_SHA,
             order_sha, CANONICAL_ORDER_SHA)
    else:
        item("canonical_class_order_sha", None, str(dsconf_path), CANONICAL_ORDER_SHA)

    # budget: run_record argv and the args dump are cross-checked, never skipped
    argv = record.get("argv") or []
    argv_nep = _argv_value(argv, "--nepochs")
    argv_batch = _argv_value(argv, "--batch-size")
    item("nepochs_record", str(argv_nep) == "200" if argv_nep is not None else None,
         argv_nep, 200)
    item("batch_size_record", str(argv_batch) == "256" if argv_batch is not None else None,
         argv_batch, 256)
    args_files = sorted(run_dir.glob("*/args-*.txt"))
    if snapshot is not None:
        snapshot.add_many(args_files)
    item("args_file_present", len(args_files) == 1,
         [str(p) for p in args_files], "exactly one args-*.txt")
    if len(args_files) == 1:
        train_args = _parse_args_txt(args_files[0])
        item("train_nepochs", str(train_args.get("nepochs")) == "200",
             train_args.get("nepochs"), 200)
        item("train_batch_size", str(train_args.get("batch_size")) == "256",
             train_args.get("batch_size"), 256)
        item("batch_size_cross_check", _agrees(argv_batch, train_args.get("batch_size")),
             {"run_record_argv": argv_batch, "args_file": train_args.get("batch_size")},
             "both sources present and equal to 256")
        item("nepochs_cross_check", _agrees(argv_nep, train_args.get("nepochs")),
             {"run_record_argv": argv_nep, "args_file": train_args.get("nepochs")},
             "both sources present and equal to 200")

    # data identity: traced from this run's own metadata, never inherited from B0
    repo_root = pathlib.Path(repo_src).parent
    data_root, provenance = _h6_data_root(run_dir, record, manifest, repo_root, snapshot)
    item("data_root_traced", data_root is not None, provenance, "traceable H6 data root")
    if data_root is not None:
        for split in ("train", "test"):
            p = data_root / "cifar-100-python" / split
            if snapshot is not None:
                snapshot.add(p)
            if p.is_file():
                got = md5_file(p)
                item(f"data_md5:{split}", got == DATA_MD5[split], got, DATA_MD5[split])
            else:
                item(f"data_md5:{split}", None, str(p), DATA_MD5[split])

    # metrics from raw acc_tag
    acc = pathlib.Path(summary.get("acc_tag", ""))
    if snapshot is not None:
        snapshot.add(acc)
    if acc.is_file():
        got_sha = sha256_file(acc)
        item("acc_tag_sha256", got_sha == summary.get("acc_tag_sha256"),
             got_sha, summary.get("acc_tag_sha256"))
        matrix = read_matrix_text(acc)
        item("acc_tag_dim", matrix.shape == (10, 10), list(matrix.shape), [10, 10])
        m = recompute_metrics(matrix)
        rec["recomputed"] = {k: m[k] for k in METRIC_KEYS_BY_T[10]}
        rec["summary_metrics"] = {k: summary.get(k) for k in METRIC_KEYS_BY_T[10]}
        rec["diffs"] = {
            "A_last": m["A_last"] - float(summary.get("A_last", "nan")),
            "A_inc": m["A_inc"] - float(summary.get("A_inc", "nan")),
            "Forget_vs_F9": m["F_old"] - float(summary.get("Forget", "nan")),
            "Forget_vs_F10": m["F_last"] - float(summary.get("Forget", "nan")),
        }
        definition = _forget_definition(m, float(summary.get("Forget", "nan")))
        rec["forget_definition"] = definition
        item("forget_definition", definition != "UNKNOWN", definition,
             "old_tasks_F9 or all_tasks_F10")
        item("metrics_match_summary",
             all(abs(rec["diffs"][k]) <= TOL_PP for k in ("A_last", "A_inc"))
             and definition != "UNKNOWN",
             rec["diffs"], f"|A_last/A_inc diff| <= {TOL_PP} and known Forget definition")
        rec["per_task"] = {"best": m["best"], "final": m["final"], "forget": m["forget"]}
    else:
        item("acc_tag_sha256", None, str(acc), summary.get("acc_tag_sha256"))

    rec["summary_sha256"] = sha256_file(run_dir / "summary.json")
    rec["source_manifest_sha256"] = sha256_file(run_dir / "source_manifest.json")
    rec["errors"] = errors
    if errors:
        rec["status"] = REUSE_REJECTED
    elif missing:
        rec["status"] = MISSING_SOURCE
    else:
        rec["status"] = REUSE_VERIFIED
    return rec


def _parse_args_txt(path: pathlib.Path) -> dict[str, Any]:
    """Parse the official ``args-*.txt`` dump into a plain dict."""
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if text.startswith("{"):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    out: dict[str, Any] = {}
    for m in re.finditer(r'"([A-Za-z_0-9]+)"\s*:\s*("?[^,\n]+"?)', text):
        key, val = m.group(1), m.group(2).strip().strip('"')
        out[key] = val
    return out


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------


def build_report(
    *,
    run_root: pathlib.Path,
    smoke_root: pathlib.Path | None,
    official_root: pathlib.Path | None,
    official_preflight: pathlib.Path | None,
    official_baseline: pathlib.Path | None,
    h6_root: pathlib.Path | None,
    profile_path: pathlib.Path,
    repo_src: pathlib.Path,
) -> dict[str, Any]:
    before = EvidenceSnapshot()
    runs: list[dict[str, Any]] = []
    missing_runs: list[str] = []

    for protocol in PROTOCOL_T:
        for method in ("B0", "H6"):
            for seed in (0, 1, 2):
                d = find_run(run_root, protocol, method, seed)
                if d is None:
                    missing_runs.append(f"{protocol}_{method}_s{seed}")
                    continue
                runs.append(audit_run(protocol, method, seed, d,
                                      expected_epochs=30, snapshot=before))

    valid = [r for r in runs if r["status"] == VALID]
    completeness = {
        "expected": 18, "found": len(runs), "valid": len(valid),
        "failed": [{"run": r["run"], "errors": r["errors"]} for r in runs if r["status"] != VALID],
        "missing": missing_runs,
    }

    aggregates: dict[str, Any] = {}
    per_task: dict[str, Any] = {}
    for protocol in PROTOCOL_T:
        t = PROTOCOL_T[protocol]
        rows = [r for r in valid if r["protocol"] == protocol]
        methods: dict[str, Any] = {}
        for method in ("B0", "H6"):
            sel = [r for r in rows if r["method"] == method]
            if not sel:
                continue
            methods[method] = {
                "A_last": statistics.mean(r["recomputed"]["A_last"] for r in sel),
                "A_inc": statistics.mean(r["recomputed"]["A_inc"] for r in sel),
                "F_old": statistics.mean(r["recomputed"]["F_old"] for r in sel),
                "F_last": statistics.mean(r["recomputed"]["F_last"] for r in sel),
                "seeds": {r["seed"]: r["recomputed"] for r in sel},
            }
        deltas = []
        for seed in (0, 1, 2):
            b = next((r for r in rows if r["method"] == "B0" and r["seed"] == seed), None)
            h = next((r for r in rows if r["method"] == "H6" and r["seed"] == seed), None)
            if not b or not h:
                continue
            deltas.append({
                "seed": seed,
                "dA_last": h["recomputed"]["A_last"] - b["recomputed"]["A_last"],
                "dA_inc": h["recomputed"]["A_inc"] - b["recomputed"]["A_inc"],
                "dF_old": h["recomputed"]["F_old"] - b["recomputed"]["F_old"],
                "dF_last": h["recomputed"]["F_last"] - b["recomputed"]["F_last"],
            })
        aggregates[protocol] = {
            "T": t, "methods": methods, "paired_deltas": deltas,
            "mean_paired_delta": {
                k: statistics.mean(d[k] for d in deltas)
                for k in ("dA_last", "dA_inc", "dF_old", "dF_last")
            } if deltas else None,
        }
        per_task[protocol] = paired_task_analysis(valid, protocol)

    gap = None
    smoke_records: dict[str, Any] = {}
    if smoke_root and smoke_root.is_dir():
        for method in ("B0", "H6"):
            d = find_run(smoke_root, "P3", method, 0)
            if d is None:
                continue
            rec = audit_run("P3", method, 0, d, expected_epochs=10, snapshot=before)
            smoke_records[method] = rec
        val_seed0 = {}
        for method in ("B0", "H6"):
            r = next((x for x in valid if x["protocol"] == "P3" and x["method"] == method
                      and x["seed"] == 0), None)
            if r:
                val_seed0[method] = r["recomputed"]
        gap = budget_gap(
            {m: smoke_records[m]["recomputed"] for m in smoke_records if "recomputed" in smoke_records[m]},
            val_seed0)

    p0: dict[str, Any] = {}
    if official_root and official_preflight and official_baseline:
        p0["official_b0"] = {
            "root": str(official_root),
            "seeds": [audit_p0_official(s, official_root=official_root,
                                        preflight_path=official_preflight,
                                        baseline_path=official_baseline,
                                        repo_src=repo_src, snapshot=before)
                      for s in range(5)],
        }
    if h6_root:
        p0["h6_reset"] = {
            "root": str(h6_root),
            "seeds": [audit_p0_h6(s, h6_root=h6_root, profile_path=profile_path,
                                  repo_src=repo_src, snapshot=before)
                      for s in range(3)],
        }
    p0["missing_work"] = [
        {"arm": "H6", "seed": 3, "status": "not_run", "authorisation": "Stage 3 / Brain"},
        {"arm": "H6", "seed": 4, "status": "not_run", "authorisation": "Stage 3 / Brain"},
    ]

    after = EvidenceSnapshot()
    for p in before.files:
        after.add(p)
    for p in before.missing:
        after.add(p)
    changed = before.diff(after)
    readonly = {
        "n_files_hashed": len(before.files),
        "n_missing_at_read": len(before.missing),
        "missing_at_read": list(before.missing),
        "changed": changed,
        "unchanged": not changed and not before.missing,
        "files": sorted(before.files),
    }

    return {
        "audit": "FSCCL-76 Stage 2R forgetting completeness and P0 identity audit",
        "generated_utc": utc_now(),
        "tolerance_pp": TOL_PP,
        "run_root": str(run_root),
        "smoke_root": str(smoke_root) if smoke_root else None,
        "completeness": completeness,
        "validation_runs": runs,
        "aggregate": aggregates,
        "per_task": per_task,
        "smoke_runs": smoke_records,
        "budget_gap": gap,
        "p0": p0,
        "input_readonly": readonly,
    }


def report_is_valid(report: Mapping[str, Any]) -> bool:
    """Require the complete 18-run matrix, all eight P0 reuses and a closed input snapshot."""
    completeness = report.get("completeness") or {}
    readonly = report.get("input_readonly") or {}
    p0 = report.get("p0") or {}
    official = (p0.get("official_b0") or {}).get("seeds") or []
    h6 = (p0.get("h6_reset") or {}).get("seeds") or []
    p0_ok = (
        len(official) == 5 and all(x.get("status") == REUSE_VERIFIED for x in official)
        and len(h6) == 3 and all(x.get("status") == REUSE_VERIFIED for x in h6)
    )
    return (
        completeness.get("expected") == 18
        and completeness.get("valid") == 18
        and p0_ok
        and readonly.get("unchanged") is True
        and int(readonly.get("n_missing_at_read", 0)) == 0
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--smoke-root", default="")
    ap.add_argument("--official-root", default="")
    ap.add_argument("--official-preflight", default="")
    ap.add_argument("--official-baseline", default="")
    ap.add_argument("--h6-root", default="")
    ap.add_argument("--profile", default=str(pathlib.Path(__file__).parent / "protocol" / "H6_EFF_PROFILE.json"))
    ap.add_argument("--repo-src", default=str(pathlib.Path(__file__).resolve().parents[1] / "src"))
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    report = build_report(
        run_root=pathlib.Path(args.run_root),
        smoke_root=pathlib.Path(args.smoke_root) if args.smoke_root else None,
        official_root=pathlib.Path(args.official_root) if args.official_root else None,
        official_preflight=pathlib.Path(args.official_preflight) if args.official_preflight else None,
        official_baseline=pathlib.Path(args.official_baseline) if args.official_baseline else None,
        h6_root=pathlib.Path(args.h6_root) if args.h6_root else None,
        profile_path=pathlib.Path(args.profile),
        repo_src=pathlib.Path(args.repo_src),
    )
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        pathlib.Path(args.out).write_text(text + "\n", encoding="utf-8")
    ok = report_is_valid(report)
    p0 = report.get("p0") or {}
    official = (p0.get("official_b0") or {}).get("seeds") or []
    h6 = (p0.get("h6_reset") or {}).get("seeds") or []
    print(json.dumps({
        "completeness": report["completeness"]["valid"],
        "expected": report["completeness"]["expected"],
        "official_b0_reuse_verified": sum(x.get("status") == REUSE_VERIFIED for x in official),
        "h6_reuse_verified": sum(x.get("status") == REUSE_VERIFIED for x in h6),
        "inputs_unchanged": report["input_readonly"]["unchanged"],
        "missing_inputs": report["input_readonly"]["n_missing_at_read"],
        "out": args.out,
    }, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
