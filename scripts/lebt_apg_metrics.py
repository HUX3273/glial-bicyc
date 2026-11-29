#!/usr/bin/env python
"""Aggregate R1-S3 LEBT x APG metrics from official raw logs + JSONL diags.

Accuracy definitions match scripts/btapg_metrics.py:

    rows[t] = mean_{u<=t} acc(t,u)
    A_inc   = mean_t rows[t]
    A_last  = rows[n-1]
    Forget  = mean_{u<n-1} (max_{t>=u} acc(t,u) - acc(n-1,u))
    cur9    = acc(n-1,n-1)
    task0   = acc(n-1,0)

For the 2-task smoke, use ``--num-tasks 2 --allow-partial``.
"""
import argparse
import csv
import glob
import json
import os


APPROACH = {
    "C0": "bicyc",
    "C1": "bicyc_lebt",
    "C1off": "bicyc_lebt_apg",
    "C2base": "bicyc_lebt_apg",
    "C2b1": "bicyc_apg",
    "C2b3": "bicyc_apg",
    "C3b1": "bicyc_lebt_apg",
    "C3b3": "bicyc_lebt_apg",
    "C4b1": "bicyc_lebt_apg",
    "C4b3": "bicyc_lebt_apg",
    "C5b1": "bicyc_lebt_apg",
}


def _run_dir(root, arm, seed):
    approach = APPROACH.get(arm)
    if approach is None:
        raise KeyError("unknown arm %s" % arm)
    name = "cifar100_icarl_%s_%s_s%s" % (approach, arm, seed)
    p = os.path.join(root, "raw_logs", name)
    return p if os.path.isdir(p) else os.path.join(root, "raw_logs", "%s_s%s" % (arm, seed))


def _raw_log(run_dir):
    c = glob.glob(os.path.join(run_dir, "**", "raw_log-*.txt"), recursive=True)
    if not c:
        return None

    def count(path):
        n = 0
        with open(path, errors="ignore") as fh:
            for line in fh:
                if '"acc_tag"' in line:
                    n += 1
        return n

    return max(c, key=count)


def _args_file(run_dir):
    c = glob.glob(os.path.join(run_dir, "**", "args-*.txt"), recursive=True)
    return max(c, key=os.path.getmtime) if c else None


def _parse_args(path):
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _parse_matrix(path, names=("acc_tag", "acc_taw")):
    if not path:
        return {}, None
    by = {n: {} for n in names}
    with open(path, errors="ignore") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("group") != "test" or r.get("name") not in by:
                continue
            try:
                by[r["name"]][(int(r["task"]), int(r["iter"]))] = float(r["value"])
            except Exception:
                pass
    name = max(names, key=lambda n: len(by[n]))
    return by[name], name


def _metrics(d, n):
    if len(d) != n * (n + 1) // 2:
        return None
    rows = [sum(d[(t, u)] for u in range(t + 1)) / float(t + 1) for t in range(n)]
    forg = [max(d[(t, u)] for t in range(u, n)) - d[(n - 1, u)] for u in range(n - 1)]
    return {
        "A_inc": round(sum(rows) / n, 3),
        "A_last": round(rows[-1], 3),
        "Forget": round(sum(forg) / len(forg), 3) if forg else None,
        "cur9": round(d[(n - 1, n - 1)], 2),
        "task0": round(d[(n - 1, 0)], 2),
        "rows": [round(x, 3) for x in rows],
        "matrix": {"%d,%d" % (t, u): round(v, 3) for (t, u), v in sorted(d.items())},
        "points": len(d),
    }


def _mean(xs):
    xs = [float(x) for x in xs if x is not None]
    return round(sum(xs) / len(xs), 6) if xs else None


def _max(xs):
    xs = [float(x) for x in xs if x is not None]
    return round(max(xs), 6) if xs else None


def _parse_apg(path):
    if not path or not os.path.exists(path):
        return {"present": False}
    recs = []
    with open(path, errors="ignore") as fh:
        for line in fh:
            try:
                recs.append(json.loads(line))
            except Exception:
                pass
    init = [r for r in recs if r.get("event") == "init"]
    batch = [r for r in recs if r.get("event") == "batch"]
    end = [r for r in recs if r.get("event") == "task_end"]
    last_by_task = {}
    for r in batch:
        last_by_task[int(r.get("task", -1))] = r
    p_fro, k_trace, p_min, p_max = {}, {}, {}, {}
    for t, r in sorted(last_by_task.items()):
        ps = r.get("P", {}) if isinstance(r.get("P"), dict) else {}
        ks = r.get("K", {}) if isinstance(r.get("K"), dict) else {}
        if "P_fro_norm" in ps:
            p_fro[t] = float(ps["P_fro_norm"])
        if "P_min_eig" in ps:
            p_min[t] = float(ps["P_min_eig"])
        if "P_max_eig" in ps:
            p_max[t] = float(ps["P_max_eig"])
        if "K_trace" in ks:
            k_trace[t] = float(ks["K_trace"])
    groups = {}
    for r in batch:
        pg = r.get("param_groups")
        if not isinstance(pg, dict):
            continue
        for name, m in pg.items():
            if not isinstance(m, dict):
                continue
            groups.setdefault(name, {}).setdefault("grad_pre", []).append(m.get("grad_norm_preclip"))
            groups.setdefault(name, {}).setdefault("grad_post", []).append(m.get("grad_norm_postclip"))
            groups.setdefault(name, {}).setdefault("update", []).append(m.get("update_norm"))
    group_summary = {}
    for name, m in groups.items():
        group_summary[name] = {
            "grad_pre_mean": _mean(m["grad_pre"]),
            "grad_post_mean": _mean(m["grad_post"]),
            "update_mean": _mean(m["update"]),
            "grad_pre_max": _max(m["grad_pre"]),
            "update_max": _max(m["update"]),
        }
    cls_b = [r.get("grad_cls_norm_before") for r in batch]
    cls_a = [r.get("grad_cls_norm_after") for r in batch]
    kd_b = [r.get("grad_distill_norm_before") for r in batch]
    kd_a = [r.get("grad_distill_norm_after") for r in batch]

    def ratio(a, b):
        return _mean([float(y) / float(x) for x, y in zip(a, b)
                      if x is not None and y is not None and float(x) > 0])

    return {
        "present": True,
        "records": len(recs),
        "batch_records": len(batch),
        "nepochs": init[0].get("nepochs") if init else None,
        "beta": init[0].get("beta") if init else None,
        "rho": init[0].get("rho") if init else None,
        "alpha": init[0].get("alpha") if init else None,
        "top_k": init[0].get("top_k") if init else None,
        "batches_per_task": init[0].get("batches_per_task") if init else None,
        "P_fro_by_task": {str(k): round(v, 6) for k, v in sorted(p_fro.items())},
        "K_trace_by_task": {str(k): round(v, 6) for k, v in sorted(k_trace.items())},
        "P_min_eig_by_task": {str(k): round(v, 6) for k, v in sorted(p_min.items())},
        "P_max_eig_by_task": {str(k): round(v, 6) for k, v in sorted(p_max.items())},
        "grad_cls_ratio_mean": ratio(cls_b, cls_a),
        "grad_distill_ratio_mean": ratio(kd_b, kd_a),
        "grad_cls_before_mean": _mean(cls_b),
        "grad_distill_before_mean": _mean(kd_b),
        "param_groups": group_summary,
        "task_end_records": len(end),
    }


def _parse_lebt(path):
    if not path or not os.path.exists(path):
        return {"present": False}
    rows = []
    with open(path, errors="ignore") as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    if not rows:
        return {"present": False}
    pa_t = [r.get("P_A_trace") for r in rows]
    pa_f = [r.get("P_A_fro") for r in rows]
    pd_t = [r.get("P_D_trace") for r in rows]
    pd_f = [r.get("P_D_fro") for r in rows]
    return {
        "present": True,
        "tasks": len(rows),
        "P_A_trace_first": pa_t[0] if pa_t else None,
        "P_A_trace_last": pa_t[-1] if pa_t else None,
        "P_A_fro_last": pa_f[-1] if pa_f else None,
        "P_D_trace_first": pd_t[0] if pd_t else None,
        "P_D_trace_last": pd_t[-1] if pd_t else None,
        "P_D_fro_last": pd_f[-1] if pd_f else None,
        "shared": rows[0].get("shared") if rows else None,
    }


def _flatten(arm, seed, metrics, args, apg, lebt, status, raw):
    row = {
        "run": "%s_s%s" % (arm, seed),
        "arm": arm,
        "seed": seed,
        "status": status,
        "raw_log": raw or "",
        "nepochs": args.get("nepochs"),
        "lambda_bi": args.get("lambda_bi"),
        "lambda_cycle": args.get("lambda_cycle"),
        "apg_mode": args.get("apg_mode", ""),
        "apg_beta": args.get("apg_beta"),
    }
    for k in ("A_inc", "A_last", "Forget", "cur9", "task0"):
        row[k] = metrics.get(k) if metrics else None
    row["per_task_A_t"] = " ".join("%.1f" % x for x in metrics["rows"]) if metrics else ""
    row["matrix"] = metrics.get("matrix") if metrics else None
    row["points"] = metrics.get("points") if metrics else None
    for k in ("beta", "rho", "alpha", "top_k", "batches_per_task", "P_fro_by_task",
              "K_trace_by_task", "P_min_eig_by_task", "P_max_eig_by_task",
              "grad_cls_ratio_mean", "grad_distill_ratio_mean",
              "grad_cls_before_mean", "grad_distill_before_mean", "param_groups"):
        row[k] = apg.get(k) if apg.get("present") else None
    for k in ("P_A_trace_first", "P_A_trace_last", "P_A_fro_last", "P_D_trace_first",
              "P_D_trace_last", "P_D_fro_last", "shared"):
        row["lebt_" + k] = lebt.get(k) if lebt.get("present") else None
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", default="results/LEBT_APG_INTEGRATION")
    ap.add_argument("--stage", default="R1S3")
    ap.add_argument("--arms", nargs="+",
                    default=["C0", "C1", "C2b1", "C2b3", "C3b1", "C3b3",
                             "C4b1", "C4b3", "C5b1"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[1993, 1994])
    ap.add_argument("--num-tasks", type=int, default=10)
    ap.add_argument("--allow-partial", action="store_true")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--csv-out", default="")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    n = int(args.num_tasks)
    need = n * (n + 1) // 2
    if not args.json_out:
        args.json_out = os.path.join(args.results_root, "metrics", "lebt_apg_%s_metrics.json" % args.stage.lower())
    if not args.csv_out:
        args.csv_out = os.path.join(args.results_root, "tables", "lebt_apg_%s_metrics.csv" % args.stage.lower())

    rows = []
    for arm in args.arms:
        for seed in args.seeds:
            run_dir = _run_dir(args.results_root, arm, seed)
            raw = _raw_log(run_dir)
            mat, source = _parse_matrix(raw)
            met = _metrics(mat, n)
            cfg = _parse_args(_args_file(run_dir))
            apg = _parse_apg(os.path.join(args.results_root, "apg_diag", "%s_s%s.jsonl" % (arm, seed)))
            lebt = _parse_lebt(os.path.join(args.results_root, "lebt_diag", "%s_s%s.jsonl" % (arm, seed)))
            if raw is None:
                status = "missing_raw_log"
            elif met is None:
                status = "incomplete_accuracy_%d_of_%d" % (len(mat), need)
                if args.allow_partial:
                    met = _metrics(mat, n)
            elif arm not in ("C0", "C1", "C1off") and not apg.get("present"):
                status = "missing_apg_diag"
            else:
                status = "complete"
            rows.append(_flatten(arm, seed, met, cfg, apg, lebt, status, raw))

    print("%-12s %-10s %6s %7s %8s %7s %7s" %
          ("run", "status", "seed", "A_inc", "A_last", "Forget", "cur9"))
    for r in rows:
        def fmt(x):
            return "%.2f" % x if isinstance(x, (int, float)) else "-"
        print("%-12s %-10s %6d %7s %8s %7s %7s" %
              (r["run"], r["status"][:10], r["seed"], fmt(r.get("A_inc")),
               fmt(r.get("A_last")), fmt(r.get("Forget")), fmt(r.get("cur9"))))

    os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
    with open(args.json_out, "w", encoding="utf-8") as fh:
        json.dump({"stage": args.stage, "num_tasks": n, "runs": rows}, fh, indent=1, sort_keys=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.csv_out)), exist_ok=True)
    fields = ["run", "arm", "seed", "status", "A_inc", "A_last", "Forget", "cur9", "task0",
              "per_task_A_t", "nepochs", "lambda_bi", "lambda_cycle", "apg_mode", "apg_beta",
              "beta", "rho", "alpha", "top_k", "batches_per_task", "P_fro_by_task",
              "K_trace_by_task", "P_min_eig_by_task", "P_max_eig_by_task",
              "grad_cls_ratio_mean", "grad_distill_ratio_mean", "grad_cls_before_mean",
              "grad_distill_before_mean", "param_groups",
              "lebt_P_A_trace_first", "lebt_P_A_trace_last", "lebt_P_A_fro_last",
              "lebt_P_D_trace_first", "lebt_P_D_trace_last", "lebt_P_D_fro_last",
              "lebt_shared", "raw_log"]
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
    raise SystemExit(main())
