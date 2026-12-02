#!/usr/bin/env python3
"""R1-FULL-E scoring: per-arm/seed metrics under the unified Official readout.

The per-task matrix in ``raw_log-*.txt`` (``acc_tag``) is now produced by the
official readout for every task (GLIA_EVAL_PRIMARY=official), so it is the
primary object.  The dual-readout JSONL is used (a) as an invariant check that
``acc_official * 100`` equals the logged matrix point and (b) to report the
auxiliary raw-gate readout.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from summarize_dual import read_raw_matrix, read_dual_records, metrics  # noqa: E402

ARMS = ["official", "T0", "TD", "TA", "TDA"]


def exp_name(arm, seed, nepochs):
    return f"R1E{nepochs}_{arm.upper()}_s{seed}"


def find_run_dir(root: pathlib.Path, exp: str):
    hits = [p for p in (root / "raw_logs").rglob(f"*{exp}") if p.is_dir()]
    if len(hits) != 1:
        raise RuntimeError(f"{exp}: expected 1 run dir, got {hits}")
    return hits[0]


def load_one(root: pathlib.Path, arm: str, seed: int, nepochs: int):
    exp = exp_name(arm, seed, nepochs)
    run_dir = find_run_dir(root, exp)
    primary = read_raw_matrix(run_dir)          # Official readout by construction
    out = {"exp": exp, "run_dir": str(run_dir), "primary": metrics(primary)}
    dual_path = root / "dual_readout" / f"{exp}.jsonl"
    if dual_path.is_file():
        recs = read_dual_records(dual_path)
        # Invariant: the logged primary matrix must be the official readout.
        mism = []
        for k, r in recs.items():
            if r.get("acc_official") is None:
                continue
            if abs(float(r["acc_official"]) * 100.0 - primary[k]) > 1e-3:
                mism.append(k)
        out["official_matrix_matches_dual"] = (len(mism) == 0)
        out["official_matrix_mismatches"] = len(mism)
        raw = {}
        for k, r in recs.items():
            raw[k] = float(r["acc_raw"]) * 100.0
        if len(raw) == 55:
            out["raw_gate"] = metrics(raw)
        out["dual_points"] = len(recs)
    else:
        out["official_matrix_matches_dual"] = None
        out["dual_points"] = 0
    return out


def mean_std(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, None
    if len(vals) == 1:
        return round(vals[0], 4), 0.0
    return round(statistics.mean(vals), 4), round(statistics.stdev(vals), 4)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--nepochs", type=int, default=10)
    ap.add_argument("--seeds", default="0,1,2")
    args = ap.parse_args()
    root = pathlib.Path(args.results_root).expanduser().resolve()
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]

    table = {}
    raw_table = {}
    failures = {}
    for arm in ARMS:
        for seed in seeds:
            try:
                rec = load_one(root, arm, seed, args.nepochs)
            except Exception as exc:
                failures[f"{arm}_s{seed}"] = repr(exc)
                continue
            table.setdefault(arm, {})[seed] = rec["primary"]
            if "raw_gate" in rec:
                raw_table.setdefault(arm, {})[seed] = rec["raw_gate"]
            if rec.get("official_matrix_matches_dual") is False:
                failures[f"{arm}_s{seed}_readout_mismatch"] = rec["official_matrix_mismatches"]

    summary = {"nepochs": args.nepochs, "seeds": seeds, "arms": {},
               "failures": failures}
    keys = ("A_inc", "A_last", "Forget", "cur9", "task0")
    for arm in ARMS:
        per_seed = table.get(arm, {})
        if not per_seed:
            continue
        entry = {"per_seed": {str(k): {m: round(v[m], 4) for m in keys}
                              for k, v in per_seed.items()}}
        for m in keys:
            mu, sd = mean_std([per_seed[s][m] for s in per_seed])
            entry[f"{m}_mean"] = mu
            entry[f"{m}_sd"] = sd
        entry["task0_curve_mean"] = [
            round(statistics.mean([per_seed[s]["task0_curve"][i] for s in per_seed]), 4)
            for i in range(10)]
        entry["task1_curve_mean"] = [
            round(statistics.mean([per_seed[s]["task1_curve"][i] for s in per_seed]), 4)
            for i in range(9)]
        entry["per_task_A_mean"] = [
            round(statistics.mean([per_seed[s]["per_task_A"][i] for s in per_seed]), 4)
            for i in range(10)]
        summary["arms"][arm] = entry

    # Paired deltas against the official arm, same seed.
    official = table.get("official", {})
    summary["paired_vs_official"] = {}
    for arm in ARMS:
        if arm == "official":
            continue
        deltas = {m: [] for m in keys}
        per_seed = table.get(arm, {})
        for seed in seeds:
            if seed not in per_seed or seed not in official:
                continue
            for m in keys:
                deltas[m].append(per_seed[seed][m] - official[seed][m])
        if not deltas["task0"]:
            continue
        summary["paired_vs_official"][arm] = {
            m: {"mean": round(statistics.mean(v), 4),
                "per_seed": [round(x, 4) for x in v],
                "sign_consistent": bool(all(x > 0 for x in v) or all(x < 0 for x in v))}
            for m, v in deltas.items()}

    out = root / "metrics" / "summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
