#!/usr/bin/env python
"""Read the current search config and score its completed remote run.

The final stdout line is the single numeric search score required by the
codex-autoresearch controller.  All diagnostic text goes to stderr.
"""
import argparse
import json
import os
import shlex
import subprocess
import sys

DEFAULT_CONFIG = os.path.join(
    "research", "LEBT_APG_SEARCH", "current_config.json")
REMOTE = "hxz@10.108.12.142"
REMOTE_REPO = "/data/hxz/official_repro/BiCyc_btapg_r1s"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--num-tasks", type=int, default=10)
    args = ap.parse_args()
    with open(args.config, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    name = cfg["name"]
    run_name = cfg.get("run_name", name)
    run_root = cfg["run_root"]
    seed = int(cfg.get("seed", 1993))
    remote_cmd = (
        f"cd {shlex.quote(REMOTE_REPO)} && "
        f"/home/hxz/miniconda3/envs/jittor_env/bin/python scripts/score_one_run.py "
        f"--name {shlex.quote(name)} --run-name {shlex.quote(run_name)} "
        f"--run-root {shlex.quote(run_root)} --seed {seed} --num-tasks {args.num_tasks}"
    )
    proc = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", REMOTE, remote_cmd],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.stderr.write(proc.stdout)
        # A missing/incomplete run is a measurement failure, not a bad score.
        return proc.returncode
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        sys.stderr.write("empty score output\n")
        return 4
    try:
        rec = json.loads(lines[-1])
    except Exception:
        sys.stderr.write("non-JSON score output:\n" + proc.stdout)
        return 5
    if rec.get("status") != "ok" or rec.get("score") is None:
        sys.stderr.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return 6
    print(f"{float(rec['score']):.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
