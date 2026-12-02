#!/usr/bin/env python3
"""R1-FULL-E analysis: tables + diagnostic aggregates for the Brain report."""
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


def jlines(path):
    if not pathlib.Path(path).is_file():
        return []
    out = []
    with open(path, "r", errors="replace") as fh:
        for line in fh:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def exp_name(arm, seed, nepochs):
    return f"R1E{nepochs}_{arm.upper()}_s{seed}"


def find_run_dir(root, exp):
    hits = [p for p in (root / "raw_logs").rglob(f"*{exp}") if p.is_dir()]
    return hits[0] if len(hits) == 1 else None


def load_run(root, arm, seed, nepochs):
    exp = exp_name(arm, seed, nepochs)
    rd = find_run_dir(root, exp)
    if rd is None:
        return None
    mat = read_raw_matrix(rd)
    m = metrics(mat)
    out = {"exp": exp, "metrics": m, "matrix": mat}
    dual = jlines(root / "dual_readout" / f"{exp}.jsonl")
    if dual:
        latest = {}
        for r in dual:
            k = (int(r["train_task"]), int(r["eval_task"]))
            if k not in latest or int(r.get("seq", -1)) >= int(latest[k].get("seq", -1)):
                latest[k] = r
        raw = {k: float(v["acc_raw"]) * 100.0 for k, v in latest.items()
               if v.get("acc_raw") is not None}
        off = {k: float(v["acc_official"]) * 100.0 for k, v in latest.items()
               if v.get("acc_official") is not None}
        out["raw_metrics"] = metrics(raw) if len(raw) == 55 else None
        out["n_dual"] = len(latest)
        if len(off) == 55:
            diff = max(abs(off[k] - mat[k]) for k in mat)
            out["readout_invariant_maxdiff"] = round(diff, 6)
    return out


def agg(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, None, len(vals)
    if len(vals) == 1:
        return round(vals[0], 3), 0.0, 1
    return round(statistics.mean(vals), 3), round(statistics.stdev(vals), 3), len(vals)


def probe_summary(path, phase_tasks):
    """Aggregate loss/grad probe records over a set of tasks."""
    recs = [r for r in jlines(path) if int(r.get("task", -1)) in phase_tasks]
    if not recs:
        return None
    keys = ["L_D", "L_A", "w_D", "w_A", "w_D_contrib", "w_A_contrib",
            "kd_total", "ce_loss", "cycle_new", "cycle_old",
            "g_ce_norm", "g_transport_norm", "g_ratio_transport_over_ce",
            "g_cosine"]
    out = {"n": len(recs)}
    for k in keys:
        vals = [float(r[k]) for r in recs if r.get(k) is not None]
        if vals:
            out[k] = round(statistics.mean(vals), 4)
    return out


def class_acc_rows(path):
    rows = [r for r in jlines(path) if int(r.get("n_samples", 0)) == 1000]
    return rows


def apg_group_summary(path):
    """Per-task mean grad norms from the existing APG parameter-group ledger."""
    recs = [r for r in jlines(path) if r.get("event") == "batch"
            and isinstance(r.get("param_groups"), dict)]
    if not recs:
        return {}
    by_task = {}
    for r in recs:
        t = int(r["task"])
        g = r["param_groups"]
        row = by_task.setdefault(t, {"backbone": [], "classifier": [],
                                     "distiller": [], "adapter": []})
        for k in row:
            if k in g and "grad_norm_preclip" in g[k]:
                row[k].append(float(g[k]["grad_norm_preclip"]))
    out = {}
    for t, row in by_task.items():
        out[t] = {k: round(statistics.mean(v), 4) for k, v in row.items() if v}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--nepochs", type=int, default=10)
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    root = pathlib.Path(args.results_root).expanduser().resolve()
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]

    runs = {}
    for arm in ARMS:
        for s in seeds:
            r = load_run(root, arm, s, args.nepochs)
            if r:
                runs[(arm, s)] = r

    report = {"nepochs": args.nepochs, "seeds": seeds, "arms": {},
              "missing": [f"{a}_s{s}" for a in ARMS for s in seeds
                          if (a, s) not in runs]}
    keys = ("A_inc", "A_last", "Forget", "cur9", "task0", "task1")
    for arm in ARMS:
        per = {s: runs[(arm, s)] for s in seeds if (arm, s) in runs}
        if not per:
            continue
        entry = {"per_seed": {}}
        for s, r in per.items():
            m = dict(r["metrics"])
            m["task1"] = m["task1_curve"][-1]
            entry["per_seed"][str(s)] = {k: round(m[k], 3) for k in keys}
        for k in keys:
            mu, sd, n = agg([dict(r["metrics"],
                                  task1=r["metrics"]["task1_curve"][-1])[k]
                             for r in per.values()])
            entry[f"{k}_mean"], entry[f"{k}_sd"], entry[f"{k}_n"] = mu, sd, n
        entry["task0_curve_mean"] = [
            round(statistics.mean([r["metrics"]["task0_curve"][i] for r in per.values()]), 3)
            for i in range(10)]
        entry["task1_curve_mean"] = [
            round(statistics.mean([r["metrics"]["task1_curve"][i] for r in per.values()]), 3)
            for i in range(9)]
        entry["per_task_A_mean"] = [
            round(statistics.mean([r["metrics"]["per_task_A"][i] for r in per.values()]), 3)
            for i in range(10)]
        entry["readout_invariant_maxdiff"] = max(
            [r.get("readout_invariant_maxdiff", 0.0) for r in per.values()] or [0.0])
        # diagnostics
        diag = {}
        for phase, tasks in (("early_1_4", set(range(1, 5))),
                             ("late_5_9", set(range(5, 10))),
                             ("all_1_9", set(range(1, 10)))):
            lp = [probe_summary(root / "loss_probe" / f"{exp_name(arm, s, args.nepochs)}.jsonl", tasks)
                  for s in per]
            lp = [x for x in lp if x]
            gp = [probe_summary(root / "grad_probe" / f"{exp_name(arm, s, args.nepochs)}.jsonl", tasks)
                  for s in per]
            gp = [x for x in gp if x]
            if lp:
                diag[f"loss_{phase}"] = {
                    k: round(statistics.mean([x[k] for x in lp if k in x]), 4)
                    for k in lp[0] if k != "n"}
            if gp:
                diag[f"grad_{phase}"] = {
                    k: round(statistics.mean([x[k] for x in gp if k in x]), 4)
                    for k in gp[0] if k != "n"}
        entry["diagnostics"] = diag
        # readout effect: how much the historical raw-gate readout moved the matrix
        ro = []
        for s, r in per.items():
            if r.get("raw_metrics"):
                ro.append({k: r["raw_metrics"][k] - r["metrics"][k]
                           for k in ("A_inc", "A_last", "Forget", "cur9", "task0")})
        if ro:
            entry["raw_minus_official"] = {
                k: round(statistics.mean([x[k] for x in ro]), 3) for k in ro[0]}
        # existing APG param-group gradient ledger (backbone/distiller/adapter)
        apg = []
        for s in per:
            apg.append(apg_group_summary(
                root / "apg_diag" / f"{exp_name(arm, s, args.nepochs)}.jsonl"))
        apg = [x for x in apg if x]
        if apg:
            def _m(task_set, group):
                vals = [x[t][group] for x in apg for t in x
                        if t in task_set and group in x[t]]
                return round(statistics.mean(vals), 3) if vals else None
            entry["apg_grad_norm"] = {
                "early_backbone": _m(set(range(1, 5)), "backbone"),
                "late_backbone": _m(set(range(5, 10)), "backbone"),
                "early_distiller": _m(set(range(1, 5)), "distiller"),
                "late_distiller": _m(set(range(5, 10)), "distiller"),
                "early_adapter": _m(set(range(1, 5)), "adapter"),
                "late_adapter": _m(set(range(5, 10)), "adapter"),
            }
        # per-class accuracy at the last boundary (train_task 9)
        ca = {}
        for s in per:
            rows = class_acc_rows(root / "class_acc" / f"{exp_name(arm, s, args.nepochs)}.jsonl")
            last = {}
            for r in rows:
                k = int(r["eval_task"])
                last[k] = r
            if 0 in last and 1 in last:
                ca[str(s)] = last[0]["class_acc"] + last[1]["class_acc"]
        if ca:
            n = min(len(v) for v in ca.values())
            entry["class_acc_final_0_19_mean"] = [
                round(statistics.mean([v[i] for v in ca.values()]), 3) for i in range(n)]
        report["arms"][arm] = entry

    # paired deltas
    off = {s: runs[("official", s)] for s in seeds if ("official", s) in runs}
    report["paired_vs_official"] = {}
    for arm in ARMS:
        if arm == "official":
            continue
        d = {}
        for k in keys:
            vals = []
            for s in seeds:
                if (arm, s) in runs and s in off:
                    a = dict(runs[(arm, s)]["metrics"], task1=runs[(arm, s)]["metrics"]["task1_curve"][-1])[k]
                    b = dict(off[s]["metrics"], task1=off[s]["metrics"]["task1_curve"][-1])[k]
                    vals.append(a - b)
            if vals:
                d[k] = {"mean": round(statistics.mean(vals), 3),
                        "per_seed": [round(x, 3) for x in vals],
                        "all_same_sign": bool(all(x > 0 for x in vals) or all(x < 0 for x in vals)),
                        "min": round(min(vals), 3)}
        report["paired_vs_official"][arm] = d

    out = pathlib.Path(args.out) if args.out else root / "metrics" / "report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"written": str(out), "missing": report["missing"]}, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
