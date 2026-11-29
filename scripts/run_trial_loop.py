#!/usr/bin/env python
"""Drive the 20 codex-autoresearch trials over a precomputed full-run grid."""
import argparse
import json
import os
import subprocess
import sys

CONTROL = r"C:\Users\13219\.agents\skills\codex-autoresearch\scripts\autoresearch.py"
DEFAULT_REPO = r"D:\Desktop\基于谱隙的胶质实现\_gh"
DEFAULT_GRID = os.path.join("research", "LEBT_APG_SEARCH", "grid20.json")
DEFAULT_CURRENT = os.path.join("research", "LEBT_APG_SEARCH", "current_config.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--grid", default=DEFAULT_GRID)
    ap.add_argument("--current", default=DEFAULT_CURRENT)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--order", default="",
                    help="Optional JSON list of config names; default grid order.")
    ap.add_argument("--seed", type=int, default=1993)
    args = ap.parse_args()
    with open(os.path.join(args.repo, args.grid), "r", encoding="utf-8") as fh:
        grid = json.load(fh)
    by_name = {c["name"]: c for c in grid}
    order = json.loads(args.order) if args.order else [c["name"] for c in grid]
    missing = [n for n in order if n not in by_name]
    if missing:
        raise SystemExit(f"unknown configs: {missing}")

    results = []
    for i, name in enumerate(order, 1):
        cfg = dict(by_name[name])
        cfg["run_name"] = name
        cfg["seed"] = args.seed
        cfg["run_root"] = args.run_root
        with open(os.path.join(args.repo, args.current), "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        desc = f"trial {i:02d}: {name} (LEBT x APG, 30ep/10-task, seed {args.seed})"
        proc = subprocess.run(
            [sys.executable, CONTROL, "finish", "--repo", args.repo, "--description", desc],
            cwd=args.repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        sys.stderr.write(proc.stderr)
        print(proc.stdout, flush=True)
        if proc.returncode != 0:
            results.append({"name": name, "status": "finish_error", "returncode": proc.returncode})
            break
        try:
            rec = json.loads(proc.stdout)
        except Exception:
            rec = {"raw": proc.stdout}
        rec["name"] = name
        results.append(rec)
        status = rec.get("status")
        if status in ("complete", "stopped", "blocked", "error"):
            break
    out = os.path.join(args.repo, "research", "LEBT_APG_SEARCH", "trial_loop_summary.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2, ensure_ascii=False)
    print(f"trial loop stopped: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
