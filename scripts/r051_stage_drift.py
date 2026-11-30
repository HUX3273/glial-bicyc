#!/usr/bin/env python
"""R051: localise old-task functional drift to the training stage that causes it.

Reads the official raw logs (already produced by every 10-task run).  The
triangular ``acc_tag`` matrix gives accuracy on old task ``u`` after every later
task ``t``, so no checkpoint is required for the first causal localisation:

    drop(t, u) = acc(t, u) - acc(t-1, u)       # damage done by learning task t
    cum(t, u)  = acc(t, u) - acc(u, u)         # cumulative drift since task u

The script compares a candidate run with C0 and reports, for every old task,
the stage where the candidate first falls behind C0 and the stage that accounts
for most of the final gap.
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lebt_apg_metrics import _metrics, _parse_matrix  # noqa: E402


def find_raw(run_root, run_name, seed):
    pats = [
        os.path.join(run_root, "raw_logs", f"*{run_name}_s{seed}*", "**", "raw_log-*.txt"),
        os.path.join(run_root, "raw_logs", f"{run_name}_s{seed}", "**", "raw_log-*.txt"),
    ]
    for pat in pats:
        cands = glob.glob(pat, recursive=True)
        if cands:
            def count(p):
                n = 0
                with open(p, errors="ignore") as fh:
                    for line in fh:
                        if '"acc_tag"' in line:
                            n += 1
                return n
            return max(cands, key=count)
    return None


def load(path, n):
    mat, _ = _parse_matrix(path)
    if len(mat) != n * (n + 1) // 2:
        raise SystemExit(f"incomplete matrix in {path}: {len(mat)} points")
    return mat


def trajectories(mat, n):
    """Per old task: accuracy after each stage t >= u."""
    out = {}
    for u in range(n):
        out[u] = [{"stage": t, "acc": round(mat[(t, u)], 3)} for t in range(u, n)]
    return out


def stage_damage(mat, n):
    """damage[t][u] = acc(t-1,u) - acc(t,u), the loss caused by learning task t."""
    return {
        t: {u: round(mat[(t - 1, u)] - mat[(t, u)], 3) for u in range(t)}
        for t in range(1, n)
    }


def first_behind(cand, ref, n, tol=0.05):
    """First stage where candidate is below C0 by more than tol, per old task."""
    out = {}
    for u in range(n):
        hit = None
        for t in range(u, n):
            if cand[(t, u)] < ref[(t, u)] - tol:
                hit = t
                break
        out[u] = hit
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand-raw", required=True)
    ap.add_argument("--ref-raw", required=True)
    ap.add_argument("--num-tasks", type=int, default=10)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    n = args.num_tasks
    cand = load(args.cand_raw, n)
    ref = load(args.ref_raw, n)
    cm, rm = _metrics(cand, n), _metrics(ref, n)
    traj_c, traj_r = trajectories(cand, n), trajectories(ref, n)
    dmg_c, dmg_r = stage_damage(cand, n), stage_damage(ref, n)

    final_gap = {u: round(cand[(n - 1, u)] - ref[(n - 1, u)], 3) for u in range(n)}
    # Which stage contributes most to the final candidate-minus-reference gap?
    gap_by_stage = {}
    for u in range(n):
        parts = {}
        for t in range(u + 1, n):
            d = (dmg_c[t][u] - dmg_r[t][u])  # positive = candidate lost more at t
            parts[str(t)] = round(d, 3)
        gap_by_stage[u] = parts

    report = {
        "candidate": {"raw": args.cand_raw, "metrics": cm},
        "reference": {"raw": args.ref_raw, "metrics": rm},
        "final_gap_cand_minus_ref": final_gap,
        "first_stage_behind_ref": first_behind(cand, ref, n),
        "candidate_trajectories": traj_c,
        "reference_trajectories": traj_r,
        "candidate_stage_damage": dmg_c,
        "reference_stage_damage": dmg_r,
        "gap_by_stage_positive_means_candidate_lost_more": gap_by_stage,
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(text)


if __name__ == "__main__":
    raise SystemExit(main())
