#!/usr/bin/env python3
"""Build the persistent research ledger from raw run artefacts (reproducibility constitution §8).

Reads only ``run_record.json`` files (append-only raw evidence) and writes:

  research/EXPERIMENT_REGISTRY.csv   one row per experiment, full identity
  research/BASELINE_REGISTRY.csv     official BiCyc baselines, indexed by (protocol, budget, seed)
  research/CANDIDATE_REGISTRY.csv    candidates, indexed by their effective-config hash

Nothing is written into the run directories.  Re-running is idempotent.

Usage:
    python h6pi/ledger.py --root RUNROOT [--root RUNROOT ...] --out research
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import pathlib

FIELDS = [
    "experiment_id", "candidate_id", "protocol_id", "epoch_budget", "seed",
    "method", "approach", "git_commit_sha", "git_worktree_status", "source_tree_hash",
    "config_hash", "dataset_split_identity", "evaluation_version",
    "official_baseline_experiment_id", "status", "A_last", "A_inc", "F_last",
    "start_timestamp", "result_path", "run_root",
]
STAGES = {10: "stage_10ep", 30: "stage_30ep", 200: "stage_200ep"}


def source_tree_hash(src_dir: pathlib.Path) -> str:
    """Content hash of the executed source tree (stable across checkouts)."""
    h = hashlib.sha256()
    for p in sorted(src_dir.rglob("*.py")):
        if "__pycache__" in str(p):
            continue
        h.update(str(p.relative_to(src_dir)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:32]


def load_records(roots):
    rows = []
    for root in roots:
        root = pathlib.Path(root)
        if not root.exists():
            continue
        for rec_path in sorted(root.glob("*/run_record.json")):
            try:
                r = json.loads(rec_path.read_text())
            except Exception:
                continue
            rows.append((root, rec_path.parent, r))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", action="append", required=True)
    ap.add_argument("--out", default="research")
    ap.add_argument("--src", default="src")
    args = ap.parse_args()

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sth = source_tree_hash(pathlib.Path(args.src)) if pathlib.Path(args.src).exists() else ""

    rows = load_records(args.root)
    experiments = []
    for root, rundir, r in rows:
        proto = r.get("protocol")
        budget = int(r.get("nepochs") or 0)
        seed = int(r.get("seed") or 0)
        method = r.get("method")
        cfg_hash = r.get("h6_profile_hash") or r.get("config_hash") or ""
        cand_id = f"{method}-{cfg_hash[:12]}" if cfg_hash else f"{method}-unhashed"
        experiments.append({
            "experiment_id": f"{proto}_{method}_{budget}ep_s{seed}_{rundir.name.split('_')[-1]}",
            "candidate_id": cand_id,
            "protocol_id": proto,
            "epoch_budget": budget,
            "seed": seed,
            "method": method,
            "approach": r.get("approach", ""),
            "git_commit_sha": (r.get("commit") or "")[:12],
            "git_worktree_status": "dirty" if r.get("dirty") else "clean",
            "source_tree_hash": sth,
            "config_hash": (r.get("config_hash") or cfg_hash)[:16],
            "dataset_split_identity": (r.get("class_order_sha256") or "")[:16],
            "evaluation_version": (r.get("commit") or "")[:12],
            "official_baseline_experiment_id": "",
            "status": r.get("status", ""),
            "A_last": r.get("A_last"), "A_inc": r.get("A_inc"), "F_last": r.get("F_last"),
            "start_timestamp": r.get("created_utc", ""),
            "result_path": str(rundir),
            "run_root": str(root),
        })

    # official BiCyc index by (protocol, budget, seed)
    b0 = {}
    for e in experiments:
        if e["method"] == "B0" and e["status"] == "COMPLETED":
            b0[(e["protocol_id"], e["epoch_budget"], e["seed"])] = e["experiment_id"]
    for e in experiments:
        if e["method"] != "B0":
            e["official_baseline_experiment_id"] = b0.get(
                (e["protocol_id"], e["epoch_budget"], e["seed"]), "")

    with (out / "EXPERIMENT_REGISTRY.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for e in sorted(experiments, key=lambda x: (x["protocol_id"], x["epoch_budget"], x["seed"], x["method"])):
            w.writerow(e)

    with (out / "BASELINE_REGISTRY.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["protocol_id", "epoch_budget", "seed", "experiment_id", "A_last", "A_inc", "F_last", "status"])
        for e in sorted(experiments, key=lambda x: (x["protocol_id"], x["epoch_budget"], x["seed"])):
            if e["method"] == "B0":
                w.writerow([e["protocol_id"], e["epoch_budget"], e["seed"], e["experiment_id"],
                            e["A_last"], e["A_inc"], e["F_last"], e["status"]])

    bycand = collections.defaultdict(list)
    for e in experiments:
        bycand[e["candidate_id"]].append(e)
    with (out / "CANDIDATE_REGISTRY.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["candidate_id", "method", "n_experiments", "budgets", "protocols", "seeds",
                    "n_completed", "note"])
        for cid, es in sorted(bycand.items()):
            budgets = sorted({e["epoch_budget"] for e in es})
            protos = sorted({e["protocol_id"] for e in es})
            seeds = sorted({e["seed"] for e in es})
            done = sum(1 for e in es if e["status"] == "COMPLETED")
            note = ""
            if 10 not in budgets:
                note = "no 10ep gate"
            w.writerow([cid, es[0]["method"], len(es), "|".join(map(str, budgets)),
                        "|".join(protos), "|".join(map(str, seeds)), done, note])

    n_done = sum(1 for e in experiments if e["status"] == "COMPLETED")
    print(f"experiments={len(experiments)} completed={n_done} baselines_indexed={len(b0)} "
          f"source_tree_hash={sth}")
    missing = [(p, b, s) for p in ("P0", "P1", "P2", "P3") for b in (10, 30, 200) for s in (0, 1, 2)
               if (p, b, s) not in b0]
    print(f"missing official-BiCyc cells: {len(missing)} / 36")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
