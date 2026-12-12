#!/usr/bin/env python3
"""H6-PI round aggregator: paired candidate-vs-H6 (and vs official B0) comparison.

Usage:
    python h6pi/aggregate_round.py --spec round.json --out round_summary.json [--md round.md]

Spec (JSON)::

    {"round": "R01", "title": "...", "budget": 30,
     "candidate": {"P0": ["/path/run_s0", "/path/run_s1", ...], "P3": [...]},
     "h6":        {"P0": [...], "P3": [...]},          # same-protocol, same-seed H6 runs
     "b0":        {"P0": [...], "P3": [...]},          # protocol-matched official BiCyc (optional)
     "threshold_pp": 0.2}

Every run directory must contain ``run_record.json`` with status COMPLETED and
A_last / A_inc / F_last.  Pairing is by seed within a protocol.  The decision is
only a screening verdict (PROMISING / DISCARD); KEEP and above require the
200-epoch runs and all pre-registered protocols.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics as st

METRICS = ("A_last", "A_inc", "F_last")
HIGHER = {"A_last": True, "A_inc": True, "F_last": False}


def read_run(d):
    p = pathlib.Path(d) / "run_record.json"
    if not p.exists():
        return None
    r = json.loads(p.read_text())
    if r.get("status") != "COMPLETED":
        return None
    return {"seed": int(r["seed"]), "protocol": r["protocol"], "method": r.get("method"),
            "A_last": float(r["A_last"]), "A_inc": float(r["A_inc"]), "F_last": float(r["F_last"]),
            "F_old": float(r.get("F_old", float("nan"))), "commit": r.get("commit"),
            "run_dir": str(d)}


def by_seed(dirs):
    out = {}
    for d in dirs or []:
        r = read_run(d)
        if r is not None:
            out[r["seed"]] = r
    return out


def paired(cand, base):
    seeds = sorted(set(cand) & set(base))
    rows = []
    for s in seeds:
        row = {"seed": s}
        for m in METRICS:
            row[m] = cand[s][m]
            row[m + "_base"] = base[s][m]
            row["d_" + m] = cand[s][m] - base[s][m]
        rows.append(row)
    return rows


def summarize(rows):
    out = {"n": len(rows), "seeds": [r["seed"] for r in rows]}
    for m in METRICS:
        vals = [r[m] for r in rows]
        d = [r["d_" + m] for r in rows]
        out[m] = {"mean": st.mean(vals), "sd": st.stdev(vals) if len(vals) > 1 else 0.0,
                  "d_mean": st.mean(d), "d_sd": st.stdev(d) if len(d) > 1 else 0.0,
                  "d_per_seed": d, "wins": sum(1 for x in d if (x > 0) == HIGHER[m])}
    return out


def verdict(cand_sum, base_sum, thr):
    """Screening verdict against the paired H6 baseline."""
    reasons = []
    regress = False
    for m in METRICS:
        d = cand_sum[m]["d_mean"]
        good = d if HIGHER[m] else -d
        if good < -thr:
            regress = True
            reasons.append(f"{m} regresses by {d:+.3f} pp (beyond {thr} pp)")
    positive = any((cand_sum[m]["d_mean"] if HIGHER[m] else -cand_sum[m]["d_mean"]) > thr
                   and cand_sum[m]["wins"] >= max(2, cand_sum["n"] - 1) for m in METRICS)
    if regress:
        return "DISCARD", reasons
    if positive:
        reasons.append("positive paired signal on at least one primary metric without regression")
        return "PROMISING", reasons
    reasons.append("no positive signal beyond the noise threshold")
    return "DISCARD", reasons


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default="")
    args = ap.parse_args()
    spec = json.loads(pathlib.Path(args.spec).read_text())
    thr = float(spec.get("threshold_pp", 0.2))
    result = {"round": spec.get("round"), "title": spec.get("title"), "budget": spec.get("budget"),
              "threshold_pp": thr, "protocols": {}}
    md = [f"# {spec.get('round')} · {spec.get('title')}", "",
          f"budget: {spec.get('budget')} ep/task · noise threshold: {thr} pp", ""]
    for proto, dirs in spec["candidate"].items():
        cand = by_seed(dirs)
        h6 = by_seed(spec.get("h6", {}).get(proto, []))
        b0 = by_seed(spec.get("b0", {}).get(proto, []))
        entry = {"candidate": {s: cand[s] for s in sorted(cand)}}
        if h6:
            rows = paired(cand, h6)
            cs, bs = summarize(rows), summarize([{"A_last": h6[s]["A_last"], "A_inc": h6[s]["A_inc"],
                                                 "F_last": h6[s]["F_last"], "d_A_last": 0.0, "d_A_inc": 0.0,
                                                 "d_F_last": 0.0, "seed": s} for s in sorted(h6)])
            v, why = verdict(cs, bs, thr)
            entry["vs_h6"] = {"paired": rows, "candidate_summary": cs, "h6_summary": bs, "verdict": v, "reasons": why}
        if b0:
            rows = paired(cand, b0)
            entry["vs_b0"] = {"paired": rows, "candidate_summary": summarize(rows)}
        result["protocols"][proto] = entry
        md.append(f"## {proto}")
        md.append("")
        md.append("| seed | method | A_last | A_inc | F_last |")
        md.append("|---:|---|---:|---:|---:|")
        for s in sorted(cand):
            md.append(f"| {s} | candidate | {cand[s]['A_last']:.3f} | {cand[s]['A_inc']:.3f} | {cand[s]['F_last']:.3f} |")
            if s in h6:
                md.append(f"| {s} | H6 | {h6[s]['A_last']:.3f} | {h6[s]['A_inc']:.3f} | {h6[s]['F_last']:.3f} |")
            if s in b0:
                md.append(f"| {s} | B0 | {b0[s]['A_last']:.3f} | {b0[s]['A_inc']:.3f} | {b0[s]['F_last']:.3f} |")
        if h6:
            cs = entry["vs_h6"]["candidate_summary"]
            md.append("")
            md.append("| metric | candidate mean | Δ vs H6 (mean ± sd) | wins |")
            md.append("|---|---:|---:|---:|")
            for m in METRICS:
                md.append(f"| {m} | {cs[m]['mean']:.3f} | {cs[m]['d_mean']:+.3f} ± {cs[m]['d_sd']:.3f} | {cs[m]['wins']}/{cs['n']} |")
            md.append("")
            md.append(f"**screening verdict vs H6: {entry['vs_h6']['verdict']}** — " + "; ".join(entry["vs_h6"]["reasons"]))
        if b0:
            cs = entry["vs_b0"]["candidate_summary"]
            md.append("")
            md.append("| metric | Δ vs official B0 (mean ± sd) | wins |")
            md.append("|---|---:|---:|")
            for m in METRICS:
                md.append(f"| {m} | {cs[m]['d_mean']:+.3f} ± {cs[m]['d_sd']:.3f} | {cs[m]['wins']}/{cs['n']} |")
        md.append("")
    pathlib.Path(args.out).write_text(json.dumps(result, indent=1))
    if args.md:
        pathlib.Path(args.md).write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
