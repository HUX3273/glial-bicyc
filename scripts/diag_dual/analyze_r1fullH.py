#!/usr/bin/env python3
"""R1-FULL-H analysis: D dose x window matrix, 30ep x 3 seeds.

Arms: T0 / D25-Early / D25-Late / D5-Early / D5-Late.

Reports
  - Official-readout main table + same-seed paired deltas
  - pulse verification from acq_state (high-epoch set per task/seed)
  - CE / KD / train-acc around pulse start and pulse end
  - task0 / task1 boundary curves
  - per-epoch probes: feature drift (vs task start, vs previous epoch),
    backbone update norm, pre/post-clip gradient norm
  - gradient decomposition by epoch: CE vs D norms, cosine, w_D
  - D5-Late vs R1-G G-fixed@15 run-level reproduction check
  - frozen screening verdict per arm
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from summarize_dual import read_raw_matrix, metrics  # noqa: E402

ARMS = ["T0", "D25-Early", "D25-Late", "D5-Early", "D5-Late"]
WINDOWS = {"D25-Early": (5, 19, 2.5), "D25-Late": (15, 29, 2.5),
           "D5-Early": (5, 19, 5.0), "D5-Late": (15, 29, 5.0)}
KEYS = ["A_inc", "A_last", "Forget", "cur9", "task0", "task1_final"]
DIR_RE = re.compile(r"\[R1E-DIRECTION\] task=(\d+)")
EP_RE = re.compile(r"^Epoch (\d+) \| loss ([0-9.]+) \| kd ([0-9.]+) \| acc ([0-9.]+)")


def exp_name(arm, seed, tag):
    return f"R1H{tag}_{arm.upper()}_s{seed}"


def find_run_dir(root, exp):
    hits = [p for p in (root / "raw_logs").rglob(f"*{exp}") if p.is_dir()]
    return hits[0] if len(hits) == 1 else None


def jlines(path):
    if not path.is_file():
        return []
    out = []
    with open(path, "r", errors="replace") as fh:
        for line in fh:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def parse_epochs(run_dir):
    logs = sorted(run_dir.rglob("stdout-*.txt"),
                  key=lambda p: p.stat().st_size, reverse=True)
    if not logs:
        return {}
    series = {}
    cur = None
    with open(logs[0], "r", errors="replace") as fh:
        for line in fh:
            m = DIR_RE.search(line)
            if m:
                cur = int(m.group(1))
                series.setdefault(cur, {"ce": [], "kd": [], "acc": []})
                continue
            m = EP_RE.match(line.strip())
            if m and cur is not None:
                s = series.setdefault(cur, {"ce": [], "kd": [], "acc": []})
                s["ce"].append(float(m.group(2)))
                s["kd"].append(float(m.group(3)))
                s["acc"].append(float(m.group(4)))
    return series


def agg(vals, nd=2):
    vals = [v for v in vals if v is not None]
    if not vals:
        return (None, None, 0)
    if len(vals) == 1:
        return (round(vals[0], nd), 0.0, 1)
    return (round(statistics.mean(vals), nd), round(statistics.stdev(vals), nd), len(vals))


def fmt(t, nd=2):
    m, s, n = t
    if m is None:
        return "--"
    return f"{m:.{nd}f}±{s:.{nd}f}" if n > 1 else f"{m:.{nd}f}"


def mget(run, k):
    if not run:
        return None
    if k == "task1_final":
        c = run.get("task1_curve")
        return c[-1] if c else None
    return run.get(k)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--r1g-root", default="/data/hxz/official_repro/r1fullG")
    ap.add_argument("--tag", default="30")
    ap.add_argument("--seeds", default="0,1,2")
    args = ap.parse_args()
    root = pathlib.Path(args.results_root).expanduser().resolve()
    seeds = [int(s) for s in args.seeds.split(",")]

    runs, series = {}, {}
    for arm in ARMS:
        for s in seeds:
            d = find_run_dir(root, exp_name(arm, s, args.tag))
            runs[(arm, s)] = None
            if d is not None:
                try:
                    m = metrics(read_raw_matrix(d))
                    m["dir"] = str(d)
                    runs[(arm, s)] = m
                    series[(arm, s)] = parse_epochs(d)
                except Exception as exc:
                    runs[(arm, s)] = {"error": str(exc), "dir": str(d)}

    table = {}
    for arm in ARMS:
        row = {k: agg([mget(runs[(arm, s)], k) for s in seeds
                       if mget(runs[(arm, s)], k) is not None]) for k in KEYS}
        row["n_runs"] = sum(1 for s in seeds
                            if runs[(arm, s)] and "A_inc" in runs[(arm, s)])
        table[arm] = row

    pairs = [("D25-Early", "T0"), ("D25-Late", "T0"),
             ("D5-Early", "T0"), ("D5-Late", "T0"),
             ("D5-Early", "D25-Early"), ("D5-Late", "D25-Late"),
             ("D25-Late", "D25-Early"), ("D5-Late", "D5-Early")]
    deltas = {}
    for a, b in pairs:
        d = {}
        for k in KEYS:
            av = [mget(runs[(a, s)], k) for s in seeds]
            bv = [mget(runs[(b, s)], k) for s in seeds]
            vals = [(x - y) for x, y in zip(av, bv) if x is not None and y is not None]
            d[k] = agg(vals)
        deltas[f"{a}-{b}"] = d

    curves = {}
    for arm in ARMS:
        c0, c1 = [], []
        for s in seeds:
            r = runs[(arm, s)]
            if r and "task0_curve" in r:
                c0.append(r["task0_curve"])
                c1.append([None] + r["task1_curve"])
        curves[arm] = {
            "task0": [agg([c[i] for c in c0 if len(c) > i])[0] for i in range(10)],
            "task1": [agg([c[i] for c in c1 if len(c) > i and c[i] is not None])[0]
                      for i in range(10)],
        }

    # ---------------- pulse verification ----------------
    pulse = {}
    for arm in ARMS:
        if arm == "T0":
            continue
        start, end, d_high = WINDOWS[arm]
        per_task = {}
        for t in range(1, 5):
            rows = []
            for s in seeds:
                recs = [r for r in jlines(root / "acq_state"
                                          / f"{exp_name(arm, s, args.tag)}.jsonl")
                        if int(r.get("task", -1)) == t]
                high = [int(r["epoch"]) for r in recs
                        if float(r.get("d_weight_used", 0)) > 1.0001]
                expect = list(range(start, end + 1))
                ok = (sorted(high) == expect)
                rows.append({"seed": s, "n_epochs": len(recs),
                             "high_epochs": high, "matches": ok})
            per_task[str(t)] = rows
        pulse[arm] = {"window": [start, end], "d_high": d_high,
                      "all_match": all(r["matches"] for rows in per_task.values()
                                       for r in rows),
                      "per_task": per_task}

    # ---------------- window dynamics ----------------
    def around(arm, anchor_first, offsets):
        out = {}
        for field in ("ce", "kd", "acc"):
            per_off = {}
            for off in offsets:
                vals = []
                for t in range(1, 5):
                    for s in seeds:
                        ser = series.get((arm, s), {}).get(t)
                        e = anchor_first + off
                        if ser and 0 <= e < len(ser[field]):
                            vals.append(ser[field][e])
                per_off[str(off)] = agg(vals)
            out[field] = per_off
        return out

    dyn = {}
    for arm in ARMS:
        if arm == "T0":
            continue
        start, end, _ = WINDOWS[arm]
        dyn[arm] = {"start": around(arm, start, range(-2, 4)),
                    "end": around(arm, end + 1, range(-2, 4))}

    # ---------------- per-epoch probes ----------------
    probe = {}
    for arm in ARMS:
        recs = []
        for s in seeds:
            recs += jlines(root / "epoch_probe" / f"{exp_name(arm, s, args.tag)}.jsonl")
        if not recs:
            continue
        early = [r for r in recs if int(r.get("task", 0)) in (1, 2, 3, 4)]
        all_t = [r for r in recs]
        entry = {"n": len(recs)}
        for tag, sel in (("tasks1_4", early), ("all_tasks", all_t)):
            if not sel:
                continue
            ep = {}
            for key in ("feat_drift_from_start", "feat_drift_prev", "feat_cos_start",
                        "feat_cos_prev", "backbone_update_norm",
                        "backbone_param_norm", "clip_pre_mean", "clip_post_mean",
                        "clip_pre_max", "clip_frac"):
                vals = [r[key] for r in sel if r.get(key) is not None]
                if vals:
                    ep[key] = (round(statistics.mean(vals), 5), len(vals))
            entry[tag] = ep
        # phase comparison: epochs 0-4 / window / after window (arms with window)
        if arm != "T0":
            start, end, _ = WINDOWS[arm]
            phases = {"pre": (0, start - 1), "window": (start, end),
                      "post": (end + 1, 29)}
            ph = {}
            for name, (lo, hi) in phases.items():
                sel = [r for r in early if lo <= int(r.get("epoch", -1)) <= hi]
                if not sel:
                    continue
                ph[name] = {}
                for key in ("feat_drift_prev", "backbone_update_norm",
                            "clip_pre_mean", "clip_frac", "feat_drift_from_start"):
                    vals = [r[key] for r in sel if r.get(key) is not None]
                    if vals:
                        ph[name][key] = round(statistics.mean(vals), 5)
            entry["phases"] = ph
            # selected absolute epochs
            sel_ep = sorted({max(0, start - 1), start, min(29, start + 7),
                             end, min(29, end + 1), 29})
            ep_tab = {}
            for e in sel_ep:
                sel = [r for r in early if int(r.get("epoch", -1)) == e]
                if not sel:
                    continue
                ep_tab[str(e)] = {}
                for key in ("feat_drift_from_start", "feat_drift_prev",
                            "backbone_update_norm", "clip_pre_mean"):
                    vals = [r[key] for r in sel if r.get(key) is not None]
                    if vals:
                        ep_tab[str(e)][key] = round(statistics.mean(vals), 5)
            entry["by_epoch"] = ep_tab
        # common-epoch reference phases so T0 and pulse arms can be compared
        # on identical epoch ranges (separates natural plateau from D effect)
        refs = {"early": (("pre", 0, 4), ("window", 5, 19), ("post", 20, 29)),
                "late": (("pre", 0, 14), ("window", 15, 29))}
        entry["phase_ref"] = {}
        for regime, spans in refs.items():
            entry["phase_ref"][regime] = {}
            for name, lo, hi in spans:
                sel = [r for r in early if lo <= int(r.get("epoch", -1)) <= hi]
                if not sel:
                    continue
                vals = {}
                for key in ("feat_drift_prev", "backbone_update_norm",
                            "clip_pre_mean", "feat_drift_from_start"):
                    v = [r[key] for r in sel if r.get(key) is not None]
                    if v:
                        vals[key] = round(statistics.mean(v), 5)
                entry["phase_ref"][regime][name] = vals
        probe[arm] = entry

    # ---------------- gradient decomposition by epoch ----------------
    gd = {}
    for arm in ARMS:
        recs = []
        for s in seeds:
            recs += jlines(root / "grad_decomp" / f"{exp_name(arm, s, args.tag)}.jsonl")
        if not recs:
            continue
        entry = {"n": len(recs)}
        for tag, sel in (("tasks1_4", [r for r in recs
                                       if int(r.get("task", 0)) in (1, 2, 3, 4)]),):
            if not sel:
                continue
            ep = {}
            for key in ("w_D", "g_ce_backbone_norm", "g_D_backbone_norm",
                        "g_A_backbone_norm", "ce_D_cosine", "d_over_ce"):
                vals = [r[key] for r in sel if r.get(key) is not None]
                if vals:
                    ep[key] = round(statistics.mean(vals), 4)
            entry[tag] = ep
        if arm != "T0":
            start, end, d_high = WINDOWS[arm]
            base14 = [r for r in recs if int(r.get("task", 0)) in (1, 2, 3, 4)]
            hi = [r for r in base14 if start <= int(r.get("epoch", -1)) <= end]
            lo = [r for r in base14 if int(r.get("epoch", -1)) < start
                  or int(r.get("epoch", -1)) > end]
            entry["window_vs_out"] = {}
            for name, sel in (("window", hi), ("outside", lo)):
                vals = {}
                for key in ("w_D", "g_ce_backbone_norm", "g_D_backbone_norm",
                            "ce_D_cosine", "d_over_ce"):
                    v = [r[key] for r in sel if r.get(key) is not None]
                    if v:
                        vals[key] = round(statistics.mean(v), 4)
                entry["window_vs_out"][name] = vals
        gd[arm] = entry

    # ---------------- D5-Late vs R1-G G-fixed@15 reproduction ----------------
    repro = {"available": False, "per_seed": {}}
    r1g_summary = pathlib.Path(args.r1g_root) / "summary_G.json"
    if r1g_summary.is_file():
        g = json.loads(r1g_summary.read_text())
        runs_g = g.get("runs", {})
        diffs = []
        for s in seeds:
            old = runs_g.get(f"G-fixed_s{s}")
            new = runs[( "D5-Late", s)]
            if not old or not new:
                continue
            row = {}
            for k in KEYS:
                a, b = mget(new, k), old.get(k) if k != "task1_final" else (
                    old.get("task1_curve")[-1] if old.get("task1_curve") else None)
                if a is not None and b is not None:
                    row[k] = round(a - b, 6)
                    diffs.append(abs(a - b))
            row["task0_curve_maxdiff"] = round(max(
                abs(x - y) for x, y in zip(new.get("task0_curve", []),
                                           old.get("task0_curve", []))), 6) \
                if new.get("task0_curve") and old.get("task0_curve") else None
            if row["task0_curve_maxdiff"] is not None:
                diffs.append(row["task0_curve_maxdiff"])
            repro["per_seed"][str(s)] = row
        repro["available"] = bool(repro["per_seed"])
        repro["max_abs_diff"] = round(max(diffs), 6) if diffs else None
        repro["bit_identical"] = bool(diffs and max(diffs) < 1e-9)

    # ---------------- frozen screening verdict ----------------
    verdict = {}
    for arm in ARMS:
        if arm == "T0":
            continue
        d = deltas[f"{arm}-T0"]
        per_seed = {}
        for k in ("task0", "A_inc", "A_last", "cur9", "task1_final"):
            av = [mget(runs[(arm, s)], k) for s in seeds]
            bv = [mget(runs[("T0", s)], k) for s in seeds]
            per_seed[k] = [None if x is None or y is None else round(x - y, 2)
                           for x, y in zip(av, bv)]
        task0_up = sum(1 for v in per_seed["task0"] if v is not None and v > 0)
        ainc_down = sum(1 for v in per_seed["A_inc"] if v is not None and v < -0.10)
        alast_down = sum(1 for v in per_seed["A_last"] if v is not None and v < -0.10)
        cur9_down = sum(1 for v in per_seed["cur9"] if v is not None and v < -0.20)
        t1_down = sum(1 for v in per_seed["task1_final"]
                      if v is not None and v < -0.30)
        means = {k: d[k][0] for k in ("task0", "A_inc", "A_last", "cur9", "task1_final")}
        verdict[arm] = {
            "means": means, "per_seed": per_seed,
            "task0_seeds_positive": task0_up,
            "A_inc_seeds_below_-0.1": ainc_down,
            "A_last_seeds_below_-0.1": alast_down,
            "cur9_seeds_below_-0.2": cur9_down,
            "task1_seeds_below_-0.3": t1_down,
            "passes_screen": bool(
                task0_up >= 2 and (means["task0"] or 0) > 0
                and ainc_down == 0 and alast_down == 0
                and cur9_down == 0 and t1_down == 0),
        }

    out = {"root": str(root), "seeds": seeds,
           "runs": {f"{a}_s{s}": r for (a, s), r in runs.items()},
           "table": {a: {k: (list(v) if isinstance(v, tuple) else v)
                         for k, v in row.items()} for a, row in table.items()},
           "deltas": {p: {k: list(v) for k, v in d.items()} for p, d in deltas.items()},
           "curves": curves, "pulse": pulse, "dynamics": dyn,
           "epoch_probe": probe, "grad_decomp": gd,
           "repro_D5Late_vs_Gfixed15": repro, "verdict": verdict}
    (root / "summary_H.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))

    # ---------------- markdown ----------------
    L = []
    L.append(f"# R1-FULL-H {args.tag}ep summary\n")
    L.append("## Main metrics (Official readout, mean±std over seeds)\n")
    L.append("| arm | n | A_inc | A_last | Forget | cur9 | task0 | task1(final) |")
    L.append("|" + "---|" * 8)
    for arm in ARMS:
        r = table[arm]
        L.append(f"| {arm} | {r['n_runs']} | {fmt(r['A_inc'])} | {fmt(r['A_last'])} | "
                 f"{fmt(r['Forget'])} | {fmt(r['cur9'])} | {fmt(r['task0'])} | "
                 f"{fmt(r['task1_final'])} |")
    L.append("\n## Paired deltas (same seed)\n")
    L.append("| pair | A_inc | A_last | Forget | cur9 | task0 | task1(final) |")
    L.append("|" + "---|" * 7)
    for p, d in deltas.items():
        L.append(f"| {p} | {fmt(d['A_inc'])} | {fmt(d['A_last'])} | "
                 f"{fmt(d['Forget'])} | {fmt(d['cur9'])} | {fmt(d['task0'])} | "
                 f"{fmt(d['task1_final'])} |")
    L.append("\n## Pulse verification (acq_state high-dose epochs)\n")
    L.append("| arm | window | D_high | all 12 match |")
    L.append("|---|---|---|---|")
    for arm, p in pulse.items():
        L.append(f"| {arm} | {p['window'][0]}-{p['window'][1]} | {p['d_high']} | "
                 f"{'YES' if p['all_match'] else 'NO'} |")
    L.append("\n## Around pulse start (offset 0 = first epoch at D_high)\n")
    L.append("| arm | offset | CE | KD | train acc |")
    L.append("|" + "---|" * 5)
    for arm, per in dyn.items():
        for off in range(-2, 4):
            L.append(f"| {arm} | {off:+d} | {fmt(per['start']['ce'][str(off)])} | "
                     f"{fmt(per['start']['kd'][str(off)])} | "
                     f"{fmt(per['start']['acc'][str(off)])} |")
    L.append("\n## Around pulse end (offset 0 = first epoch back at D=1)\n")
    L.append("| arm | offset | CE | KD | train acc |")
    L.append("|" + "---|" * 5)
    for arm, per in dyn.items():
        for off in range(-2, 4):
            L.append(f"| {arm} | {off:+d} | {fmt(per['end']['ce'][str(off)])} | "
                     f"{fmt(per['end']['kd'][str(off)])} | "
                     f"{fmt(per['end']['acc'][str(off)])} |")
    L.append("\n## task0 curve (mean)\n")
    L.append("| arm | " + " | ".join(f"t{i}" for i in range(10)) + " |")
    L.append("|" + "---|" * 11)
    for arm in ARMS:
        L.append(f"| {arm} | " + " | ".join("--" if v is None else f"{v:.2f}"
                                            for v in curves[arm]["task0"]) + " |")
    L.append("\n## task1 curve (mean)\n")
    L.append("| arm | " + " | ".join(f"t{i}" for i in range(1, 10)) + " |")
    L.append("|" + "---|" * 10)
    for arm in ARMS:
        L.append(f"| {arm} | " + " | ".join("--" if v is None else f"{v:.2f}"
                                            for v in curves[arm]["task1"][1:]) + " |")
    L.append("\n## Epoch probes, tasks 1-4 (mean over seeds; drift vs task start / prev epoch)\n")
    L.append("| arm | drift_start | drift_prev | cos_start | backbone upd | clip pre | clip frac |")
    L.append("|" + "---|" * 7)
    for arm, p in probe.items():
        e = p.get("tasks1_4", {})
        g = lambda k: f"{e[k][0]:.5f}" if k in e else "--"
        L.append(f"| {arm} | {g('feat_drift_from_start')} | {g('feat_drift_prev')} | "
                 f"{g('feat_cos_start')} | {g('backbone_update_norm')} | "
                 f"{g('clip_pre_mean')} | {g('clip_frac')} |")
    L.append("\n## Epoch probes by phase (tasks 1-4; pre=0..start-1, window, post=end+1..29)\n")
    L.append("| arm | phase | drift_prev | backbone upd | clip pre | clip frac | drift_start |")
    L.append("|" + "---|" * 7)
    for arm, p in probe.items():
        for ph, vals in p.get("phases", {}).items():
            g = lambda k: f"{vals[k]:.5f}" if k in vals else "--"
            L.append(f"| {arm} | {ph} | {g('feat_drift_prev')} | "
                     f"{g('backbone_update_norm')} | {g('clip_pre_mean')} | "
                     f"{g('clip_frac')} | {g('feat_drift_from_start')} |")
    L.append("\n## Epoch probes, common-epoch reference (tasks 1-4)\n")
    L.append("| arm | regime | phase | drift_prev | backbone upd | clip pre | drift_start |")
    L.append("|" + "---|" * 7)
    for arm, p in probe.items():
        for regime, phases in p.get("phase_ref", {}).items():
            for ph, vals in phases.items():
                g = lambda k: f"{vals[k]:.5f}" if k in vals else "--"
                L.append(f"| {arm} | {regime} | {ph} | {g('feat_drift_prev')} | "
                         f"{g('backbone_update_norm')} | {g('clip_pre_mean')} | "
                         f"{g('feat_drift_from_start')} |")
    L.append("\n## Epoch probes at selected epochs (tasks 1-4 mean)\n")
    L.append("| arm | epoch | drift_start | drift_prev | backbone upd | clip pre |")
    L.append("|" + "---|" * 6)
    for arm, p in probe.items():
        for e, vals in p.get("by_epoch", {}).items():
            g = lambda k: f"{vals[k]:.5f}" if k in vals else "--"
            L.append(f"| {arm} | {e} | {g('feat_drift_from_start')} | "
                     f"{g('feat_drift_prev')} | {g('backbone_update_norm')} | "
                     f"{g('clip_pre_mean')} |")
    L.append("\n## Gradient decomposition, tasks 1-4\n")
    L.append("| arm | scope | w_D | g_ce | g_D_bb | cos(CE,D) | D/CE |")
    L.append("|" + "---|" * 7)
    for arm, p in gd.items():
        e = p.get("tasks1_4", {})
        if e:
            g = lambda k: f"{e[k]:.4f}" if k in e else "--"
            L.append(f"| {arm} | all | {g('w_D')} | {g('g_ce_backbone_norm')} | "
                     f"{g('g_D_backbone_norm')} | {g('ce_D_cosine')} | {g('d_over_ce')} |")
        for scope, vals in p.get("window_vs_out", {}).items():
            g = lambda k: f"{vals[k]:.4f}" if k in vals else "--"
            L.append(f"| {arm} | {scope} | {g('w_D')} | {g('g_ce_backbone_norm')} | "
                     f"{g('g_D_backbone_norm')} | {g('ce_D_cosine')} | {g('d_over_ce')} |")
    L.append("\n## D5-Late vs R1-G G-fixed@15 (run-level reproduction)\n")
    if repro["available"]:
        L.append(f"- bit identical (max abs diff < 1e-9): **{repro['bit_identical']}** "
                 f"(max abs diff = {repro['max_abs_diff']})")
        L.append("")
        L.append("| seed | " + " | ".join(KEYS) + " | task0 curve maxdiff |")
        L.append("|" + "---|" * 8)
        for s, row in repro["per_seed"].items():
            L.append(f"| {s} | " + " | ".join(
                "--" if row.get(k) is None else f"{row[k]:+.6f}" for k in KEYS)
                + f" | {row.get('task0_curve_maxdiff')} |")
    else:
        L.append("- R1-G summary not found; reproduction check skipped")
    L.append("\n## Frozen screening verdict (vs T0, same seed)\n")
    L.append("| arm | task0 Δ | seeds task0>0 | A_inc Δ | A_last Δ | cur9 Δ | t1 Δ | screen |")
    L.append("|" + "---|" * 8)
    for arm, v in verdict.items():
        m = v["means"]
        f = lambda k: f"{m[k]:+.2f}" if m[k] is not None else "--"
        L.append(f"| {arm} | {f('task0')} | {v['task0_seeds_positive']}/3 | "
                 f"{f('A_inc')} | {f('A_last')} | {f('cur9')} | {f('task1_final')} | "
                 f"{'PASS' if v['passes_screen'] else 'no'} |")
    md = "\n".join(L) + "\n"
    (root / "summary_H.md").write_text(md)
    print(md)
    print(f"saved {root/'summary_H.json'} and {root/'summary_H.md'}")


if __name__ == "__main__":
    raise SystemExit(main())
