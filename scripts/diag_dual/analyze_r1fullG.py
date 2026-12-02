#!/usr/bin/env python3
"""R1-FULL-G analysis: acquisition-state D consolidation, 30ep x 3 seeds.

Arms: T0 / G-fixed(15) / G-fixed20 / G-state.

Reports
  - per-run Official-readout metrics (A_inc, A_last, Forget, cur9, task0, task1)
  - per-arm mean/std + same-seed paired deltas (state vs T0 / fixed15 / fixed20)
  - task0 and task1 boundary curves
  - per-task trigger epochs (trigger_detected_epoch, first_epoch_with_D5)
  - CE / train-acc / KD around the trigger
  - gradient decomposition (with the probe-density caveat)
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

ARMS = ["T0", "G-fixed", "G-fixed20", "G-state"]
DIR_RE = re.compile(r"\[R1E-DIRECTION\] task=(\d+)")
EP_RE = re.compile(r"^Epoch (\d+) \| loss ([0-9.]+) \| kd ([0-9.]+) \| acc ([0-9.]+)")


def exp_name(arm, seed, tag):
    return f"R1G{tag}_{arm.upper()}_s{seed}"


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
    """Per-task per-epoch CE / KD / train-acc from the stdout log."""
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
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

    def mget(run, k):
        if not run:
            return None
        if k == "task1_final":
            c = run.get("task1_curve")
            return c[-1] if c else None
        return run.get(k)

    keys = ["A_inc", "A_last", "Forget", "cur9", "task0"]
    table = {}
    for arm in ARMS:
        row = {}
        for k in keys:
            row[k] = agg([mget(runs[(arm, s)], k) for s in seeds
                          if mget(runs[(arm, s)], k) is not None])
        t1 = [mget(runs[(arm, s)], "task1_final") for s in seeds
              if mget(runs[(arm, s)], "task1_final") is not None]
        row["task1_final"] = agg(t1)
        row["n_runs"] = sum(1 for s in seeds
                            if runs[(arm, s)] and "A_inc" in runs[(arm, s)])
        table[arm] = row

    pairs = [("G-state", "T0"), ("G-state", "G-fixed"), ("G-state", "G-fixed20"),
             ("G-fixed20", "G-fixed"), ("G-fixed", "T0"), ("G-fixed20", "T0")]
    deltas = {}
    for a, b in pairs:
        d = {}
        for k in keys + ["task1_final"]:
            av = [mget(runs[(a, s)], k) for s in seeds
                  if mget(runs[(a, s)], k) is not None]
            bv = [mget(runs[(b, s)], k) for s in seeds
                  if mget(runs[(b, s)], k) is not None]
            n = min(len(av), len(bv))
            d[k] = agg([av[i] - bv[i] for i in range(n)]) if n else (None, None, 0)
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

    # ---------------- trigger analysis ----------------
    trig = {}
    for arm in ARMS:
        if arm == "T0":
            continue
        per_task = {}
        for t in range(1, 5):
            rows = []
            for s in seeds:
                recs = [r for r in jlines(root / "acq_state"
                                          / f"{exp_name(arm, s, args.tag)}.jsonl")
                        if int(r.get("task", -1)) == t]
                if not recs:
                    rows.append({"seed": s, "detected": None, "first": None})
                    continue
                fire = [r for r in recs if r.get("first_epoch_with_D5") is not None]
                det = min(int(r["trigger_detected_epoch"]) for r in fire) if fire else None
                first = det + 1 if det is not None else None
                p_at = None
                if det is not None:
                    for r in fire:
                        if int(r["trigger_detected_epoch"]) == det:
                            p_at = r.get("p_e")
                            break
                rows.append({"seed": s, "detected": det, "first": first,
                             "p_e": p_at,
                             "epochs_trained": len(recs)})
            per_task[str(t)] = rows
        trig[arm] = per_task

    # ---------------- around-trigger dynamics (CE / KD / acc) ----------------
    dyn = {}
    for arm in ("G-fixed", "G-fixed20", "G-state"):
        dyn[arm] = {}
        for field in ("ce", "kd", "acc"):
            per_off = {}
            for off in range(-2, 4):
                vals = []
                for t in range(1, 5):
                    for s in seeds:
                        ser = series.get((arm, s), {}).get(t)
                        row = [r for r in trig.get(arm, {}).get(str(t), [])
                               if r["seed"] == s]
                        first = row[0]["first"] if row else None
                        if not ser or first is None:
                            continue
                        e = first + off
                        if 0 <= e < len(ser[field]):
                            vals.append(ser[field][e])
                per_off[str(off)] = agg(vals)
            dyn[arm][field] = per_off

    # ---------------- gradient decomposition ----------------
    gd = {}
    for arm in ARMS:
        recs = []
        for s in seeds:
            recs += jlines(root / "grad_decomp" / f"{exp_name(arm, s, args.tag)}.jsonl")
        if not recs:
            continue
        per = {}
        for phase in ("early", "late"):
            sel = [r for r in recs if r.get("phase") == phase]
            if not sel:
                continue
            per[phase] = {}
            for key in ("w_D", "g_ce_backbone_norm", "g_D_backbone_norm",
                        "g_A_backbone_norm", "g_pair_backbone_norm",
                        "d_over_ce", "ce_D_cosine", "g_D_distiller_norm"):
                vals = [r[key] for r in sel if r.get(key) is not None]
                if vals:
                    per[phase][key] = (round(statistics.mean(vals), 4), len(vals))
        gd[arm] = per

    out = {"root": str(root), "seeds": seeds,
           "runs": {f"{a}_s{s}": r for (a, s), r in runs.items()},
           "table": {a: {k: (list(v) if isinstance(v, tuple) else v)
                         for k, v in row.items()} for a, row in table.items()},
           "deltas": {p: {k: list(v) for k, v in d.items()} for p, d in deltas.items()},
           "curves": curves, "triggers": trig, "dynamics": dyn, "grad_decomp": gd}
    (root / "summary_G.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))

    # ---------------- markdown ----------------
    L = []
    L.append(f"# R1-FULL-G {args.tag}ep summary\n")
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
        L.append(f"| {p} | {fmt(d['A_inc'])} | {fmt(d['A_last'])} | {fmt(d['Forget'])} | "
                 f"{fmt(d['cur9'])} | {fmt(d['task0'])} | {fmt(d['task1_final'])} |")
    L.append("\n## Trigger epochs (per task, per seed)\n")
    L.append("| arm | task | seed | detected | first_D5 | p_e@detect | epochs |")
    L.append("|" + "---|" * 7)
    for arm, per in trig.items():
        for t, rows in per.items():
            for r in rows:
                L.append(f"| {arm} | {t} | {r['seed']} | {r['detected']} | {r['first']} | "
                         f"{'--' if r.get('p_e') is None else round(r['p_e'], 4)} | "
                         f"{r['epochs_trained']} |")
    L.append("\n## Around first_D5 (offset 0 = first epoch trained with D=5)\n")
    L.append("| arm | offset | CE | KD | train acc |")
    L.append("|" + "---|" * 5)
    for arm, per in dyn.items():
        for off in range(-2, 4):
            L.append(f"| {arm} | {off:+d} | {fmt(per['ce'][str(off)])} | "
                     f"{fmt(per['kd'][str(off)])} | {fmt(per['acc'][str(off)])} |")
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
    L.append("\n## Gradient decomposition (batch probes, early = tasks 1-4)\n")
    L.append("| arm | phase | w_D | g_ce | g_D_bb | g_A_bb | g_pair | D/CE | cos(CE,D) | g_D_dist |")
    L.append("|" + "---|" * 10)
    for arm, per in gd.items():
        for phase in ("early", "late"):
            if phase not in per:
                continue
            p = per[phase]
            g = lambda k: f"{p[k][0]:.3f}" if k in p else "--"
            L.append(f"| {arm} | {phase} | {g('w_D')} | {g('g_ce_backbone_norm')} | "
                     f"{g('g_D_backbone_norm')} | {g('g_A_backbone_norm')} | "
                     f"{g('g_pair_backbone_norm')} | {g('d_over_ce')} | "
                     f"{g('ce_D_cosine')} | {g('g_D_distiller_norm')} |")
    md = "\n".join(L) + "\n"
    (root / "summary_G.md").write_text(md)
    print(md)
    print(f"saved {root/'summary_G.json'} and {root/'summary_G.md'}")


if __name__ == "__main__":
    raise SystemExit(main())
