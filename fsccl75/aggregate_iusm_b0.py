#!/usr/bin/env python3
"""Aggregate FSCCL-75 B0-IUSM runs (smoke or formal)."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True,
                              ensure_ascii=False) + "\n", encoding="utf-8")


def read_runs(root: Path) -> list[dict]:
    runs = []
    for p in sorted(root.rglob("summary.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        d["summary_path"] = str(p)
        d["run_dir"] = str(p.parent)
        runs.append(d)
    if not runs:
        raise RuntimeError(f"no summary.json under {root}")
    return runs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    root = Path(args.run_root)
    runs = read_runs(root)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    per_seed = {}
    for r in runs:
        per_seed.setdefault(int(r["seed"]), {})[r["arm"]] = r
    paired = []
    for seed in sorted(per_seed):
        arms = per_seed[seed]
        if set(arms) != {"B0-RESET", "B0-IUSM"}:
            continue
        reset = arms["B0-RESET"]
        iusm = arms["B0-IUSM"]
        row = {
            "seed": seed,
            "reset_A_last": reset["A_last"],
            "iusm_A_last": iusm["A_last"],
            "delta_A_last": iusm["A_last"] - reset["A_last"],
            "reset_A_inc": reset["A_inc"],
            "iusm_A_inc": iusm["A_inc"],
            "delta_A_inc": iusm["A_inc"] - reset["A_inc"],
            "reset_ForgetF9": reset["ForgetF9"],
            "iusm_ForgetF9": iusm["ForgetF9"],
            "delta_ForgetF9": iusm["ForgetF9"] - reset["ForgetF9"],
            "reset_ForgetF10": reset["ForgetF10"],
            "iusm_ForgetF10": iusm["ForgetF10"],
            "delta_ForgetF10": iusm["ForgetF10"] - reset["ForgetF10"],
            "reset_commit": reset.get("runtime_identity", ""),
            "iusm_commit": iusm.get("runtime_identity", ""),
        }
        paired.append(row)

    rows = []
    for r in runs:
        rows.append({
            "run": Path(r["run_dir"]).name,
            "arm": r["arm"],
            "seed": r["seed"],
            "nepochs": int(r["stage"].replace("ep", "")),
            "A_last": r["A_last"],
            "A_inc": r["A_inc"],
            "ForgetF9": r["ForgetF9"],
            "ForgetF10": r["ForgetF10"],
            "acc_tag_sha256": r["acc_tag_sha256"],
            "summary_path": r["summary_path"],
            "iusm_saves": r.get("iusm_audit", {}).get("saves", 0),
            "iusm_restores": r.get("iusm_audit", {}).get("restores", 0),
        })
    with open(out / "PER_SEED.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(out / "PAIRED_DELTA.csv", "w", newline="", encoding="utf-8") as fh:
        if paired:
            w = csv.DictWriter(fh, fieldnames=list(paired[0]))
            w.writeheader()
            w.writerows(paired)
        else:
            fh.write("seed,note\n")
            fh.write("none,no complete pair\n")

    summary = {
        "generated_utc": utc(),
        "run_root": str(root),
        "n_runs": len(runs),
        "arms": sorted({r["arm"] for r in runs}),
        "seeds": sorted(per_seed),
        "paired": paired,
        "runs": rows,
        "note": "SMOKE_ONLY: not a formal Gate 1/Gate 2 verdict",
    }
    write_json(out / "SUMMARY.json", summary)

    md = [
        "# FSCCL-75 B0-IUSM Smoke Aggregate",
        "",
        f"- generated: `{summary['generated_utc']}`",
        f"- runs: **{len(runs)}**",
        f"- seeds: `{summary['seeds']}`",
        "",
        "| arm | seed | A_last | A_inc | ForgetF9 | ForgetF10 | saves | restores |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        md.append(
            f"| {r['arm']} | {r['seed']} | {r['A_last']:.4f} | "
            f"{r['A_inc']:.4f} | {r['ForgetF9']:.4f} | "
            f"{r['ForgetF10']:.4f} | {r['iusm_saves']} | {r['iusm_restores']} |")
    md += ["", "## Same-seed paired delta", "",
           "| seed | ΔA_last | ΔA_inc | ΔForgetF9 | ΔForgetF10 |",
           "|---:|---:|---:|---:|---:|"]
    for r in paired:
        md.append(
            f"| {r['seed']} | {r['delta_A_last']:+.4f} | "
            f"{r['delta_A_inc']:+.4f} | {r['delta_ForgetF9']:+.4f} | "
            f"{r['delta_ForgetF10']:+.4f} |")
    if not paired:
        md.append("| none | — | — | — | — |")
    md += ["", "Smoke result only; do not interpret as a formal performance Gate.", ""]
    (out / "README.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({
        "n_runs": len(runs), "paired": len(paired),
        "out": str(out),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
