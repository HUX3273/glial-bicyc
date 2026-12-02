#!/usr/bin/env python3
"""R1-FULL-F analysis: 2x2 D-strength x teacher-BN matrix, 30ep/3seed.

Outputs JSON + markdown tables:
  - per-run metrics (A_inc, A_last, Forget, cur9, task0, task1_final)
  - per-arm mean/std and paired deltas
  - task0 / task1 boundary curves
  - gradient decomposition aggregates (backbone / distiller / adapter)
  - teacher BN drift aggregates
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from summarize_dual import read_raw_matrix, metrics  # noqa: E402

ARMS = ["official", "T0", "TD", "T0-BN", "TD-BN"]


def exp_name(arm, seed, tag):
    return f"R1F{tag}_{arm.upper()}_s{seed}"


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


def safe_metrics(root, arm, seed, tag):
    d = find_run_dir(root, exp_name(arm, seed, tag))
    if d is None:
        return None
    try:
        m = metrics(read_raw_matrix(d))
    except Exception as exc:
        return {"error": str(exc), "dir": str(d)}
    m["dir"] = str(d)
    return m


def agg(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return (None, None, 0)
    if len(vals) == 1:
        return (vals[0], 0.0, 1)
    return (statistics.mean(vals), statistics.stdev(vals), len(vals))


def fmt(m, s, n, nd=2):
    if m is None:
        return "--"
    if n and n > 1 and s is not None:
        return f"{m:.{nd}f}±{s:.{nd}f}"
    return f"{m:.{nd}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--tag", default="30")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--out-md", default=None)
    args = ap.parse_args()
    root = pathlib.Path(args.results_root).expanduser().resolve()
    seeds = [int(s) for s in args.seeds.split(",")]

    runs = {}
    for arm in ARMS:
        for s in seeds:
            runs[(arm, s)] = safe_metrics(root, arm, s, args.tag)

    keys = ["A_inc", "A_last", "Forget", "cur9", "task0"]
    table = {}
    for arm in ARMS:
        row = {}
        for k in keys:
            vals = [runs[(arm, s)][k] for s in seeds
                    if runs[(arm, s)] and k in runs[(arm, s)]]
            row[k] = agg(vals)
        t1 = []
        for s in seeds:
            r = runs[(arm, s)]
            if r and "task1_curve" in r and r["task1_curve"]:
                t1.append(r["task1_curve"][-1])
        row["task1_final"] = agg(t1)
        row["n_runs"] = sum(1 for s in seeds if runs[(arm, s)] and "A_inc" in runs[(arm, s)])
        table[arm] = row

    deltas = {}
    pairs = [("TD", "T0"), ("T0-BN", "T0"), ("TD-BN", "TD"), ("TD-BN", "T0-BN"),
             ("TD-BN", "official"), ("T0", "official")]
    for a, b in pairs:
        d = {}
        for k in keys + ["task1_final"]:
            av = [runs[(a, s)][k] for s in seeds
                  if runs[(a, s)] and k in runs[(a, s)]]
            bv = [runs[(b, s)][k] for s in seeds
                  if runs[(b, s)] and k in runs[(b, s)]]
            n = min(len(av), len(bv))
            if n == 0:
                d[k] = (None, None, 0)
                continue
            diff = [av[i] - bv[i] for i in range(n)]
            d[k] = agg(diff)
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

    # ---------------- diagnostics ----------------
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
            for key in ("g_ce_backbone_norm", "g_D_backbone_norm", "g_A_backbone_norm",
                        "g_cycle_new_backbone_norm", "g_cycle_old_backbone_norm",
                        "g_pair_backbone_norm", "d_over_ce", "a_over_ce",
                        "ce_D_cosine", "g_D_distiller_norm", "g_A_adapter_norm"):
                vals = [r[key] for r in sel if r.get(key) is not None]
                if vals:
                    per[phase][key] = (statistics.mean(vals), len(vals),
                                       statistics.pstdev(vals))
        gd[arm] = per

    teacher = {}
    for arm in ARMS:
        recs = []
        for s in seeds:
            recs += jlines(root / "teacher_bn" / f"{exp_name(arm, s, args.tag)}.jsonl")
        if not recs:
            continue
        per_task = {}
        for r in recs:
            per_task.setdefault(int(r["task"]), []).append(r)
        teacher[arm] = {
            str(t): {
                "bn_mean_rel_change_mean": statistics.mean(
                    [x["bn_mean_rel_change_mean"] for x in v]),
                "bn_mean_rel_change_max": max(x["bn_mean_rel_change_max"] for x in v),
                "bn_var_rel_change_mean": statistics.mean(
                    [x["bn_var_rel_change_mean"] for x in v]),
                "teacher_feat_rel_shift": statistics.mean(
                    [x["teacher_feat_rel_shift"] for x in v
                     if x.get("teacher_feat_rel_shift") is not None] or [0.0]),
                "n": len(v),
            }
            for t, v in sorted(per_task.items())
        }

    out = {"root": str(root), "seeds": seeds, "runs": {f"{a}_s{s}": r for (a, s), r in runs.items()},
           "table": {a: {k: list(v) if isinstance(v, tuple) else v for k, v in row.items()}
                     for a, row in table.items()},
           "deltas": {p: {k: list(v) for k, v in d.items()} for p, d in deltas.items()},
           "curves": curves, "grad_decomp": gd, "teacher_bn": teacher}

    # ---------------- markdown ----------------
    lines = []
    lines.append(f"# R1-FULL-F {args.tag}ep summary\n")
    lines.append("## Main metrics (mean±std over seeds)\n")
    hdr = "| arm | n | A_inc | A_last | Forget | cur9 | task0 | task1(final) |"
    lines.append(hdr)
    lines.append("|" + "---|" * 8)
    for arm in ARMS:
        row = table[arm]
        lines.append("| {} | {} | {} | {} | {} | {} | {} | {} |".format(
            arm, row["n_runs"],
            fmt(*row["A_inc"]), fmt(*row["A_last"]), fmt(*row["Forget"]),
            fmt(*row["cur9"]), fmt(*row["task0"]), fmt(*row["task1_final"])))
    lines.append("\n## Paired deltas (same seed)\n")
    lines.append("| pair | A_inc | A_last | Forget | cur9 | task0 | task1(final) |")
    lines.append("|" + "---|" * 7)
    for p, d in deltas.items():
        lines.append("| {} | {} | {} | {} | {} | {} | {} |".format(
            p, fmt(*d["A_inc"]), fmt(*d["A_last"]), fmt(*d["Forget"]),
            fmt(*d["cur9"]), fmt(*d["task0"]), fmt(*d["task1_final"])))
    lines.append("\n## task0 curve (mean)\n")
    lines.append("| arm | " + " | ".join(f"t{i}" for i in range(10)) + " |")
    lines.append("|" + "---|" * 11)
    for arm in ARMS:
        lines.append(f"| {arm} | " + " | ".join(
            "--" if v is None else f"{v:.2f}" for v in curves[arm]["task0"]) + " |")
    lines.append("\n## task1 curve (mean, eval tasks 1..9)\n")
    lines.append("| arm | " + " | ".join(f"t{i}" for i in range(1, 10)) + " |")
    lines.append("|" + "---|" * 10)
    for arm in ARMS:
        lines.append(f"| {arm} | " + " | ".join(
            "--" if v is None else f"{v:.2f}" for v in curves[arm]["task1"][1:]) + " |")
    lines.append("\n## Gradient decomposition (mean, all logged batches)\n")
    lines.append("| arm | phase | g_ce | g_D_bb | g_A_bb | cyc_new | cyc_old | pair | D/CE | cos(CE,D) | g_D_dist | g_A_adp |")
    lines.append("|" + "---|" * 12)
    for arm, per in gd.items():
        for phase in ("early", "late"):
            if phase not in per:
                continue
            p = per[phase]

            def g(k):
                return f"{p[k][0]:.3f}" if k in p else "--"
            lines.append(f"| {arm} | {phase} | {g('g_ce_backbone_norm')} | {g('g_D_backbone_norm')} | "
                         f"{g('g_A_backbone_norm')} | {g('g_cycle_new_backbone_norm')} | "
                         f"{g('g_cycle_old_backbone_norm')} | {g('g_pair_backbone_norm')} | "
                         f"{g('d_over_ce')} | {g('ce_D_cosine')} | {g('g_D_distiller_norm')} | "
                         f"{g('g_A_adapter_norm')} |")
    if teacher:
        lines.append("\n## Teacher BN drift (mean over seeds)\n")
        lines.append("| arm | task | mean_rel | max_rel | var_rel | feat_shift | n |")
        lines.append("|" + "---|" * 7)
        for arm, per in teacher.items():
            for t, v in per.items():
                lines.append(f"| {arm} | {t} | {v['bn_mean_rel_change_mean']:.4f} | "
                             f"{v['bn_mean_rel_change_max']:.4f} | {v['bn_var_rel_change_mean']:.4f} | "
                             f"{v['teacher_feat_rel_shift']:.4f} | {v['n']} |")

    md = "\n".join(lines) + "\n"
    out_json = pathlib.Path(args.out_json) if args.out_json else root / "summary_F.json"
    out_md = pathlib.Path(args.out_md) if args.out_md else root / "summary_F.md"
    out_json.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    out_md.write_text(md)
    print(md)
    print(f"saved {out_json} and {out_md}")


if __name__ == "__main__":
    main()
