#!/bin/bash
# Watchdog loop: refresh the registry, then report status/errors, every 3 minutes.
set -u
ROOT=/data/hxz/fsccl74_h6_autoresearch
G0=$ROOT/gate0_canonical_20261213
LOG=$ROOT/analysis/watchdog.log
mkdir -p "$ROOT/analysis"
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python

echo "[$(date +%F_%H:%M:%S)] watchdog start" >> "$LOG"
while true; do
  cd "$G0" || exit 1
  "$PY" build_registry.py --out "$G0/registry.csv" --split >> "$LOG" 2>&1
  "$PY" watchdog.py >> "$LOG" 2>&1
  sleep 180
done
