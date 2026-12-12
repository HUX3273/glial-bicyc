"""Full experiment inventory + policy-compliance audit.

Scans every run root, recomputes the official Eq.(27) metrics from the raw
task-level accuracy matrix, and prints:

  1. one line per run: protocol / budget / seed / method / tag / status / commit / metrics
  2. a coverage matrix of (protocol, budget, seed) cells, showing which methods
     exist in each cell -- this is what the promotion ladder needs
  3. policy findings: runs that cannot be used for any verdict, and missing
     protocol-matched baselines

Usage:
  python h6pi/audit_inventory.py --root RUNS_A --root RUNS_B ... [--json out.json]
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import pathlib
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, HERE / fn)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OM = _load("official_metrics", "official_metrics.py")


def scan_run(d: pathlib.Path):
    rec_p = d / "run_record.json"
    rec = {}
    if rec_p.exists():
        try:
            rec = json.loads(rec_p.read_text())
        except Exception:
            rec = {}
    row = {
        "dir": str(d),
        "name": d.name,
        "protocol": rec.get("protocol"),
        "budget": rec.get("nepochs"),
        "seed": rec.get("seed"),
        "method": rec.get("method"),
        "tag": rec.get("tag"),
        "status": rec.get("status"),
        "commit": (rec.get("commit") or rec.get("git_commit") or "")[:10],
        "matrix": None,
    }
    tag = OM.find_acc_tag(d)
    if tag is not None:
        row["matrix"] = str(tag)
        try:
            res = OM.evaluate_run(d, row["protocol"])
            row.update({
                "A_last": round(res["A_last"], 3),
                "A_inc": round(res["A_inc"], 3),
                "F_last": round(res["F_last"], 3),
                "K": res["K"],
                "metric": res["metric_definition_version"],
            })
        except Exception as exc:                     # keep the evidence, mark unusable
            row["metric_error"] = str(exc)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", action="append", required=True)
    ap.add_argument("--json")
    args = ap.parse_args()

    rows = []
    for root in args.root:
        for d in sorted(glob.glob(os.path.join(root, "*"))):
            p = pathlib.Path(d)
            if not p.is_dir() or not (p / "run_record.json").exists():
                continue
            rows.append(scan_run(p))

    print(f"# {len(rows)} run directories scanned\n")
    hdr = f"{'protocol':9s} {'bud':>4s} {'s':>2s} {'method':5s} {'tag':10s} {'status':10s} {'A_last':>7s} {'A_inc':>7s} {'F_last':>7s}  name"
    print(hdr)
    print("-" * len(hdr))
    for r in sorted(rows, key=lambda x: (str(x["protocol"]), x["budget"] or 0, x["seed"] or 0, str(x["method"]), str(x["tag"]))):
        if r.get("A_last") is None:
            met = f"{'-':>7s} {'-':>7s} {'-':>7s}"
        else:
            met = f"{r['A_last']:7.2f} {r['A_inc']:7.2f} {r['F_last']:7.2f}"
        print(f"{str(r['protocol']):9s} {str(r['budget']):>4s} {str(r['seed']):>2s} "
              f"{str(r['method']):5s} {str(r['tag'])[:10]:10s} {str(r['status']):10s} {met}  {r['name'][:58]}")

    # coverage: (protocol, budget, seed) -> methods present
    cells = defaultdict(set)
    for r in rows:
        if r.get("A_last") is None:
            continue
        cells[(r["protocol"], r["budget"], r["seed"])].add(f"{r['method']}/{r['tag']}")
    print("\n## coverage matrix (usable official metrics only)")
    print(f"{'protocol':9s} {'bud':>4s} {'seed':>4s}  methods")
    for (p, b, s) in sorted(cells, key=lambda k: (str(k[0]), k[1] or 0, k[2] or 0)):
        print(f"{str(p):9s} {str(b):>4s} {str(s):>4s}  {', '.join(sorted(cells[(p, b, s)]))}")

    # policy findings
    print("\n## policy findings")
    bad = [r for r in rows if r.get("A_last") is None]
    print(f"- runs without a usable official-metric matrix: {len(bad)}")
    for r in bad[:20]:
        print(f"    {r['name'][:60]:62s} status={r['status']} err={r.get('metric_error', 'no acc_tag')[:60]}")

    has_b0 = {(r["protocol"], r["budget"], r["seed"]) for r in rows
              if r.get("A_last") is not None and str(r["method"]) in ("B0", "BiCyc", "OFFICIAL")}
    cand_cells = {(r["protocol"], r["budget"], r["seed"]) for r in rows
                  if r.get("A_last") is not None and str(r["method"]) not in ("B0", "BiCyc", "OFFICIAL")}
    missing = sorted(cand_cells - has_b0, key=lambda k: (str(k[0]), k[1] or 0, k[2] or 0))
    print(f"- candidate cells missing a protocol+budget+seed matched official BiCyc: {len(missing)}")
    for m in missing:
        print(f"    needs B0: protocol={m[0]} budget={m[1]} seed={m[2]}")

    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(rows, indent=1))
        print(f"\n[json] {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
