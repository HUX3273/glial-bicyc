#!/usr/bin/env python
"""Aggregate BT-APG R1-S (and R1-F) metrics.

The accuracy definitions match scripts/ecaf_metrics.py:

    rows[t] = mean_{u<=t} acc(t,u)
    A_inc   = mean_t rows[t]
    A_last  = rows[9]
    Forget  = mean_{u<9} ( max_{t>=u} acc(t,u) - acc(9,u) )
    cur9    = acc(9,9)
    task0   = acc(9,0)

This script reads only files produced by the official logger and by
``bicyc_apg`` diagnostics.  It does not invent missing cells: incomplete runs
are reported as incomplete with their observed point count.

Run:
    python scripts/btapg_metrics.py --results-root results/BTAPG_R1S \
        --stage R1S --arms B0 B1 B2 B3 B4 --seeds 1993 1994
"""
import argparse
import csv
import glob
import json
import os
import sys


def _official_run_dir(results_root, arm, seed):
    """Official logger writes dataset_approach_exp under raw_logs root.

    The launcher's ``$exp`` directory only holds the captured stdout; the
    accuracy raw log lives in a sibling named
    ``cifar100_icarl_<approach>_<exp>``.  Resolve that sibling explicitly
    instead of silently reporting every run as missing.
    """
    approach = "bicyc" if arm == "B0" else "bicyc_apg"
    name = "cifar100_icarl_%s_%s_s%s" % (approach, arm, seed)
    candidate = os.path.join(results_root, "raw_logs", name)
    if os.path.isdir(candidate):
        return candidate
    return os.path.join(results_root, "raw_logs", "%s_s%s" % (arm, seed))


def _run_dirs(results_root, arms, seeds):
    out = []
    for arm in arms:
        for seed in seeds:
            out.append((arm, seed, _official_run_dir(results_root, arm, seed)))
    return out


def _raw_log(run_dir):
    candidates = glob.glob(os.path.join(run_dir, "**", "raw_log-*.txt"), recursive=True)
    if not candidates:
        return None
    # A relaunch can leave a truncated raw log behind; keep the one with the
    # largest number of test acc_tag lines.
    def count(path):
        n = 0
        with open(path, "r", errors="ignore") as fh:
            for line in fh:
                if '"acc_tag"' in line:
                    n += 1
        return n
    return max(candidates, key=count)


def _args_file(run_dir):
    candidates = glob.glob(os.path.join(run_dir, "**", "args-*.txt"), recursive=True)
    if not candidates:
        return None
    return max(candidates, key=os.path.getmtime)


def _parse_args(path):
    if path is None:
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _parse_matrix(path, names=("acc_tag", "acc_taw")):
    if path is None:
        return {}, None
    by_name = {name: {} for name in names}
    with open(path, "r", errors="ignore") as fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if rec.get("group") != "test":
                continue
            name = rec.get("name")
            if name not in by_name:
                continue
            try:
                by_name[name][(int(rec["task"]), int(rec["iter"]))] = float(rec["value"])
            except Exception:
                continue
    for name in names:
        if len(by_name[name]) == 55:
            return by_name[name], name
    # Return the most complete one; caller will judge completeness.
    name = max(names, key=lambda n: len(by_name[n]))
    return by_name[name], name


def _accuracy_metrics(d):
    if len(d) != 55:
        return None
    rows = [sum(d[(t, u)] for u in range(t + 1)) / float(t + 1) for t in range(10)]
    forgetting = []
    for u in range(9):
        seq = [d[(t, u)] for t in range(u, 10)]
        forgetting.append(max(seq) - d[(9, u)])
    return {
        "A_inc": round(sum(rows) / 10.0, 3),
        "A_last": round(rows[-1], 3),
        "Forget": round(sum(forgetting) / float(len(forgetting)), 3),
        "cur9": round(d[(9, 9)], 2),
        "task0": round(d[(9, 0)], 2),
        "rows": [round(x, 3) for x in rows],
        "matrix": {"%d,%d" % (t, u): round(v, 3) for (t, u), v in sorted(d.items())},
    }


def _parse_diag(path):
    """Summarize APG diagnostics without filling missing values."""
    if not path or not os.path.exists(path):
        return {"present": False}
    recs = []
    with open(path, "r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            try:
                recs.append(json.loads(line))
            except Exception:
                continue
    batch = [r for r in recs if r.get("event") == "batch"]
    task_end = [r for r in recs if r.get("event") == "task_end"]
    init = [r for r in recs if r.get("event") == "init"]

    def mean(vals):
        vals = [float(v) for v in vals if v is not None]
        return round(sum(vals) / len(vals), 6) if vals else None

    def mx(vals):
        vals = [float(v) for v in vals if v is not None]
        return round(max(vals), 6) if vals else None

    def ratio(a, b):
        vals = []
        for x, y in zip(a, b):
            if x is not None and y is not None and float(x) > 0.0:
                vals.append(float(y) / float(x))
        return mean(vals)

    k_task = {}
    p_task = {}
    k_max_task = {}
    k_min_task = {}
    p_max_task = {}
    p_min_task = {}
    for r in task_end:
        t = int(r.get("task", -1))
        if "K_trace" in r:
            k_task[t] = float(r["K_trace"])
        if "P_fro_norm" in r:
            p_task[t] = float(r["P_fro_norm"])
    # Last batch record per task for spectral endpoints.
    last_by_task = {}
    for r in batch:
        last_by_task[int(r.get("task", -1))] = r
    for t, r in sorted(last_by_task.items()):
        ks = r.get("K", {}) if isinstance(r.get("K"), dict) else {}
        ps = r.get("P", {}) if isinstance(r.get("P"), dict) else {}
        if "K_max_eig" in ks:
            k_max_task[t] = float(ks["K_max_eig"])
        if "K_min_eig" in ks:
            k_min_task[t] = float(ks["K_min_eig"])
        if "P_max_eig" in ps:
            p_max_task[t] = float(ps["P_max_eig"])
        if "P_min_eig" in ps:
            p_min_task[t] = float(ps["P_min_eig"])

    q_mean = [r.get("q", {}).get("q_mean") for r in batch]
    q_sat = [r.get("q", {}).get("q_saturated_fraction") for r in batch]
    q_nonzero = [r.get("q", {}).get("q_nonzero_fraction") for r in batch]
    cls_before = [r.get("grad_cls_norm_before") for r in batch]
    cls_after = [r.get("grad_cls_norm_after") for r in batch]
    kd_before = [r.get("grad_distill_norm_before") for r in batch]
    kd_after = [r.get("grad_distill_norm_after") for r in batch]
    p_delta = [r.get("P_delta_fro") for r in batch]
    p_identity = [1.0 if r.get("P_is_identity") else 0.0 for r in batch]

    return {
        "present": True,
        "records": len(recs),
        "batch_records": len(batch),
        "task_end_records": len(task_end),
        "nepochs": init[0].get("nepochs") if init else None,
        "batches_per_task": init[0].get("batches_per_task") if init else None,
        "rho": init[0].get("rho") if init else None,
        "alpha": init[0].get("alpha") if init else None,
        "top_k": init[0].get("top_k") if init else None,
        "K_trace_by_task": {str(k): round(v, 6) for k, v in sorted(k_task.items())},
        "P_fro_by_task": {str(k): round(v, 6) for k, v in sorted(p_task.items())},
        "K_max_eig_by_task": {str(k): round(v, 6) for k, v in sorted(k_max_task.items())},
        "K_min_eig_by_task": {str(k): round(v, 6) for k, v in sorted(k_min_task.items())},
        "P_max_eig_by_task": {str(k): round(v, 6) for k, v in sorted(p_max_task.items())},
        "P_min_eig_by_task": {str(k): round(v, 6) for k, v in sorted(p_min_task.items())},
        "q_mean": mean(q_mean),
        "q_nonzero_fraction_min": min([float(x) for x in q_nonzero if x is not None]) if any(x is not None for x in q_nonzero) else None,
        "q_saturated_fraction_max": mx(q_sat),
        "P_delta_fro_mean": mean(p_delta),
        "P_delta_fro_max": mx(p_delta),
        "P_identity_fraction": mean(p_identity),
        "grad_cls_ratio_mean": ratio(cls_before, cls_after),
        "grad_distill_ratio_mean": ratio(kd_before, kd_after),
        "grad_cls_before_mean": mean(cls_before),
        "grad_distill_before_mean": mean(kd_before),
    }


def _flatten(run, arm, seed, metrics, args, diag, status, raw_log, metric_source):
    row = {
        "run": run,
        "arm": arm,
        "seed": seed,
        "status": status,
        "metric_source": metric_source or "",
        "raw_log": raw_log or "",
        "nepochs": args.get("nepochs"),
        "lambda_bi": args.get("lambda_bi"),
        "lambda_cycle": args.get("lambda_cycle"),
        "apg_mode": args.get("apg_mode", ""),
        "apg_stage": args.get("apg_stage", ""),
    }
    if metrics:
        for k in ("A_inc", "A_last", "Forget", "cur9", "task0"):
            row[k] = metrics[k]
        row["per_task_A_t"] = " ".join("%.1f" % x for x in metrics["rows"])
    else:
        for k in ("A_inc", "A_last", "Forget", "cur9", "task0"):
            row[k] = None
        row["per_task_A_t"] = ""
    if diag.get("present"):
        for k in ("rho", "alpha", "top_k", "batches_per_task", "K_trace_by_task",
                  "P_fro_by_task", "q_mean", "q_nonzero_fraction_min",
                  "q_saturated_fraction_max", "P_delta_fro_mean", "P_delta_fro_max",
                  "P_identity_fraction", "grad_cls_ratio_mean", "grad_distill_ratio_mean"):
            row[k] = diag.get(k)
        row["diag_records"] = diag.get("records")
    else:
        for k in ("rho", "alpha", "top_k", "batches_per_task", "K_trace_by_task",
                  "P_fro_by_task", "q_mean", "q_nonzero_fraction_min",
                  "q_saturated_fraction_max", "P_delta_fro_mean", "P_delta_fro_max",
                  "P_identity_fraction", "grad_cls_ratio_mean", "grad_distill_ratio_mean"):
            row[k] = None
        row["diag_records"] = 0
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default="results/BTAPG_R1S")
    ap.add_argument("--stage", default="R1S")
    ap.add_argument("--arms", nargs="+", default=["B0", "B1", "B2", "B3", "B4"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[1993, 1994])
    ap.add_argument("--json-out", default="")
    ap.add_argument("--csv-out", default="")
    ap.add_argument("--strict", action="store_true",
                    help="exit nonzero if any run is incomplete")
    args = ap.parse_args()

    if not args.json_out:
        args.json_out = os.path.join(args.results_root, "metrics", "btapg_%s_metrics.json" % args.stage.lower())
    if not args.csv_out:
        args.csv_out = os.path.join(args.results_root, "tables", "btapg_%s_metrics.csv" % args.stage.lower())

    rows = []
    for arm, seed, run_dir in _run_dirs(args.results_root, args.arms, args.seeds):
        raw = _raw_log(run_dir)
        mat, source = _parse_matrix(raw)
        acc = _accuracy_metrics(mat)
        cfg = _parse_args(_args_file(run_dir))
        diag = _parse_diag(os.path.join(args.results_root, "apg_diag", "%s_s%s.jsonl" % (arm, seed)))
        if raw is None:
            status = "missing_raw_log"
        elif acc is None:
            status = "incomplete_accuracy_%d_of_55" % len(mat)
        elif arm != "B0" and not diag.get("present"):
            status = "missing_apg_diag"
        else:
            status = "complete"
        rows.append(_flatten("%s_s%s" % (arm, seed), arm, seed, acc, cfg, diag,
                             status, raw, source))

    print("%-10s %-6s %6s %7s %7s %7s %7s %7s %6s" %
          ("run", "status", "seed", "A_inc", "A_last", "Forget", "cur9", "task0", "diag"))
    for r in rows:
        def fmt(x):
            return "%.2f" % x if isinstance(x, (int, float)) else "-"
        print("%-10s %-6s %6d %7s %7s %7s %7s %7s %6s" %
              (r["run"], r["status"][:6], r["seed"], fmt(r.get("A_inc")),
               fmt(r.get("A_last")), fmt(r.get("Forget")), fmt(r.get("cur9")),
               fmt(r.get("task0")), r.get("diag_records", 0)))

    os.makedirs(os.path.dirname(args.json_out), exist_ok=True)
    with open(args.json_out, "w", encoding="utf-8") as fh:
        json.dump({"stage": args.stage, "results_root": args.results_root, "runs": rows},
                  fh, indent=1, sort_keys=True)
    os.makedirs(os.path.dirname(args.csv_out), exist_ok=True)
    fields = ["run", "arm", "seed", "status", "A_inc", "A_last", "Forget", "cur9", "task0",
              "per_task_A_t", "nepochs", "lambda_bi", "lambda_cycle", "apg_mode", "apg_stage",
              "rho", "alpha", "top_k", "batches_per_task", "K_trace_by_task", "P_fro_by_task",
              "q_mean", "q_nonzero_fraction_min", "q_saturated_fraction_max",
              "P_delta_fro_mean", "P_delta_fro_max", "P_identity_fraction",
              "grad_cls_ratio_mean", "grad_distill_ratio_mean", "diag_records", "metric_source", "raw_log"]
    with open(args.csv_out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)

    print("\nwrote %s" % args.json_out)
    print("wrote %s" % args.csv_out)

    if args.strict and any(r["status"] != "complete" for r in rows):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
