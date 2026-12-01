#!/usr/bin/env python3
"""Autoresearch verifier: run one Stage-B T05 candidate on the lthpc server.

The candidate environment is read from ``current_config.json`` at the repo
root.  The current commit is pushed to the server-side bare mirror, a separate
trial clone is reset to that commit, and the 30ep/10-task T05 run is measured
against the frozen Stage-A Official baseline.

Final stdout line is a compact JSON object consumed by codex-autoresearch.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shlex
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _run(cmd, **kw):
    p = subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True, **kw)
    if p.returncode != 0:
        raise RuntimeError(
            f"command failed ({p.returncode}): {' '.join(cmd)}\n"
            f"stdout:\n{p.stdout[-4000:]}\nstderr:\n{p.stderr[-4000:]}")
    return p.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="current_config.json")
    ap.add_argument("--server", default="hxz@10.108.12.142")
    ap.add_argument("--remote-repo", default="/data/hxz/official_repro/BiCyc_stageB_trials")
    ap.add_argument("--remote-results", default="/data/hxz/official_repro/stageB_trials")
    ap.add_argument("--remote-python", default="/home/hxz/miniconda3/envs/jittor_env/bin/python")
    ap.add_argument("--remote-data", default="/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100")
    ap.add_argument("--remote-official",
                    default="/data/hxz/official_repro/r1full_stageA_dual_v2/metrics/dual_readout_metrics.json")
    ap.add_argument("--local-baseline", default="baselines/stageA_T05_score.json")
    ap.add_argument("--gpu", type=int, default=1)
    args = ap.parse_args()

    cfg_path = ROOT / args.config
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if cfg.get("baseline"):
        score_path = ROOT / args.local_baseline
        score = json.loads(score_path.read_text(encoding="utf-8"))
        (ROOT / "autoresearch-results").mkdir(exist_ok=True)
        (ROOT / "autoresearch-results" / "last_score.json").write_text(
            json.dumps(score, indent=2), encoding="utf-8")
        print(json.dumps(score, ensure_ascii=False), flush=True)
        return 0

    # Push the trial commit to the server-side bare mirror.  This does not
    # change the local worktree.
    _run(["git", "push", "-q", "r1full-server",
          "HEAD:refs/heads/r1full-dualreadout"])

    rp = shlex.quote(args.remote_repo)
    rr = shlex.quote(args.remote_results)
    py = shlex.quote(args.remote_python)
    data = shlex.quote(args.remote_data)
    off = shlex.quote(args.remote_official)
    cfgq = shlex.quote(str(cfg_path.name))
    remote = f"""
set -e
cd {rp}
git fetch -q origin
git checkout -f r1full-dualreadout
git reset --hard origin/r1full-dualreadout
COMMIT=$(git rev-parse --short HEAD)
OUT={rr}/$COMMIT
rm -rf "$OUT"
mkdir -p "$OUT"
export GLIA_TRIAL_CONFIG={rp}/{cfgq}
{py} scripts/diag_dual/run_dual_readout.py --method t05 --seed 0 --gpu {args.gpu} \
  --results-root "$OUT" --data-root {data}
{py} scripts/diag_dual/score_trial.py --results-root "$OUT" \
  --official-metrics {off}
"""
    out = _run(["ssh", "-n", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes",
                args.server, "bash -c " + shlex.quote(remote)])
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError("remote verifier produced no output")
    try:
        score = json.loads(lines[-1])
    except Exception as exc:
        raise RuntimeError(f"last remote line is not JSON: {lines[-1]!r}") from exc
    if "task0_gap" not in score:
        raise RuntimeError(f"score missing task0_gap: {score}")
    (ROOT / "autoresearch-results").mkdir(exist_ok=True)
    (ROOT / "autoresearch-results" / "last_score.json").write_text(
        json.dumps(score, indent=2), encoding="utf-8")
    (ROOT / "autoresearch-results" / "last_remote_stdout.txt").write_text(
        out, encoding="utf-8")
    print(json.dumps(score, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
