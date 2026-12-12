#!/usr/bin/env python3
"""Canonical official-metric evaluator (BiCyc ICLR 2026, Appendix A.3.2, Eq. 27).

Normative definitions implemented here, from the raw task-level accuracy matrix
A[j, i] = accuracy on the test set of task i measured after finishing training on
task j (defined only for j >= i), with n_i classes introduced by task i:

    A_last = sum_i n_i A[K-1, i] / sum_i n_i
    A_inc  = (1/K) sum_j [ sum_{i<=j} n_i A[j, i] / sum_{i<=j} n_i ]
    F_last = sum_i n_i max(0, max_{j>=i} A[j, i] - A[K-1, i]) / sum_i n_i

Everything is recomputed from the matrix; nothing is read from a logged summary.
The evaluator refuses incomplete or invalid matrices instead of filling values.

Usage:
    python h6pi/official_metrics.py --run-dir DIR [--protocol P3] [--out FILE]
    python h6pi/official_metrics.py --scan ROOT1 [--scan ROOT2 ...] --out-csv FILE
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pathlib

import numpy as np

VERSION = "official-eq27-v1"
SRC = pathlib.Path(__file__).resolve()
EVAL_HASH = hashlib.sha256(SRC.read_bytes()).hexdigest()[:16]

PROTO_DIR = pathlib.Path(__file__).resolve().parents[1] / "FSCCL76" / "protocol"
PROTO_FILES = {"P0": "P0_CANONICAL_T10.json", "P1": "P1_PERMUTATION_A_T10.json",
               "P2": "P2_PERMUTATION_B_T10.json", "P3": "P3_CANONICAL_T20.json"}


def class_counts(protocol: str, K: int) -> list[int]:
    p = PROTO_DIR / PROTO_FILES[protocol]
    meta = json.loads(p.read_text(encoding="utf-8"))
    cpt = int(meta["classes_per_task"])
    return [cpt] * K


def evaluate(A: np.ndarray, n: list[int]) -> dict:
    A = np.asarray(A, dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        raise ValueError(f"accuracy matrix must be square, got {A.shape}")
    K = A.shape[0]
    if len(n) != K:
        raise ValueError(f"class-count vector has {len(n)} entries for K={K}")
    if any(int(x) <= 0 for x in n):
        raise ValueError("every task must introduce a positive number of classes")

    # validity: A[j, i] defined only for j >= i; the final row must be complete
    if not np.all(np.isfinite(A)):
        raise ValueError("matrix contains non-finite entries")
    last = A[K - 1, :]
    if np.allclose(last, 0.0):
        raise ValueError("final row is empty: the run did not evaluate the last stage")

    n = np.asarray(n, dtype=float)
    # A_last
    A_last = float((n * A[K - 1, :]).sum() / n.sum())

    # A_inc: per-stage class-weighted accuracy over tasks seen so far, then arithmetic mean
    stage = []
    for j in range(K):
        w = n[: j + 1]
        stage.append(float((w * A[j, : j + 1]).sum() / w.sum()))
    A_inc = float(np.mean(stage))

    # F_last: per-task positive-part forgetting, class-count weighted
    f = []
    for i in range(K):
        hist = A[i:, i].max()          # j >= i only
        fin = A[K - 1, i]
        f.append(max(0.0, float(hist - fin)))
    f = np.asarray(f)
    F_last = float((n * f).sum() / n.sum())

    return {
        "metric_definition_version": VERSION,
        "evaluator_source_hash": EVAL_HASH,
        "K": K,
        "A_last": A_last,
        "A_inc": A_inc,
        "F_last": F_last,
        "per_task_final_accuracy": [float(x) for x in A[K - 1, :]],
        "per_task_forgetting": [float(x) for x in f],
        "per_stage_weighted_accuracy": stage,
        "task_class_counts": [int(x) for x in n],
        "accuracy_matrix": A.tolist(),
        "accuracy_unit": "percent",
        "note": "recomputed from the raw task-level matrix; logged summaries are NOT used",
    }


def find_acc_tag(run_dir: pathlib.Path) -> pathlib.Path | None:
    rec = run_dir / "run_record.json"
    if rec.exists():
        try:
            r = json.loads(rec.read_text())
            p = r.get("acc_tag_file")
            if p and pathlib.Path(p).exists():
                return pathlib.Path(p)
        except Exception:
            pass
    hits = sorted(run_dir.glob("*/results/acc_tag-*.txt"))
    return hits[-1] if hits else None


def evaluate_run(run_dir: pathlib.Path, protocol: str | None = None) -> dict:
    tag = find_acc_tag(run_dir)
    if tag is None:
        raise ValueError(f"{run_dir}: no acc_tag matrix found")
    A = np.loadtxt(tag)
    if A.ndim != 2:
        raise ValueError(f"{tag}: matrix is not 2-D")
    if A.max() <= 1.0:
        A = A * 100.0
    K = A.shape[0]
    if protocol is None:
        rec = json.loads((run_dir / "run_record.json").read_text())
        protocol = rec["protocol"]
    return evaluate(A, class_counts(protocol, K)) | {"acc_tag": str(tag), "protocol": protocol}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir")
    ap.add_argument("--scan", action="append", default=[])
    ap.add_argument("--protocol")
    ap.add_argument("--out")
    ap.add_argument("--out-csv")
    args = ap.parse_args()

    if args.run_dir:
        out = evaluate_run(pathlib.Path(args.run_dir), args.protocol)
        text = json.dumps(out, indent=1)
        if args.out:
            pathlib.Path(args.out).write_text(text)
        print(f"A_last={out['A_last']:.3f} A_inc={out['A_inc']:.3f} F_last={out['F_last']:.3f} "
              f"(K={out['K']}, eval={out['evaluator_source_hash']})")
        return 0

    if not args.scan:
        ap.error("give --run-dir or at least one --scan root")

    rows = []
    for root in args.scan:
        root = pathlib.Path(root)
        if not root.exists():
            continue
        for rd in sorted(p for p in root.iterdir() if p.is_dir()):
            if not (rd / "run_record.json").exists():
                continue
            try:
                rec = json.loads((rd / "run_record.json").read_text())
                if rec.get("status") != "COMPLETED":
                    continue
                m = evaluate_run(rd, rec.get("protocol"))
                rows.append({
                    "run_dir": str(rd), "protocol": rec.get("protocol"),
                    "method": rec.get("method"), "seed": rec.get("seed"),
                    "epochs": rec.get("nepochs"),
                    "A_last_logged": rec.get("A_last"), "A_inc_logged": rec.get("A_inc"),
                    "F_last_logged": rec.get("F_last"),
                    "A_last_official": round(m["A_last"], 4), "A_inc_official": round(m["A_inc"], 4),
                    "F_last_official": round(m["F_last"], 4),
                    "evaluator": m["evaluator_source_hash"],
                })
            except Exception as exc:
                rows.append({"run_dir": str(rd), "protocol": rec.get("protocol"),
                             "method": rec.get("method"), "seed": rec.get("seed"),
                             "epochs": rec.get("nepochs"),
                             "A_last_logged": rec.get("A_last"), "A_inc_logged": rec.get("A_inc"),
                             "F_last_logged": rec.get("F_last"),
                             "A_last_official": "NOT_VERIFIABLE", "A_inc_official": str(exc)[:60],
                             "F_last_official": "", "evaluator": EVAL_HASH})
    if args.out_csv:
        p = pathlib.Path(args.out_csv)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    print(f"evaluated {len(rows)} completed runs (evaluator {EVAL_HASH}, {VERSION})")
    for r in rows[:20]:
        print(f"  {r['protocol']} {r['method']} s{r['seed']} {r['epochs']}ep  "
              f"logged {r['A_last_logged']}/{r['A_inc_logged']}/{r['F_last_logged']}  "
              f"official {r['A_last_official']}/{r['A_inc_official']}/{r['F_last_official']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
