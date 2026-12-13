#!/bin/bash
# Sequential run queue for one GPU. Usage: queue.sh <gpu> <run_root> <spec...>
# Each spec is a single argument string: "<runner> <args...>"
set -u
GPU="$1"; shift
RUNROOT="$1"; shift
ROOT=/data/hxz/fsccl74_h6_autoresearch
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
export PYTHONDONTWRITEBYTECODE=1
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
mkdir -p "$ROOT/runs/_logs"
cd "$ROOT/repo" || exit 1

QLOG="$ROOT/runs/_logs/queue_gpu${GPU}.log"
for spec in "$@"; do
  name=$(echo "$spec" | sed -e 's#fsccl74/##' -e 's#[ /]#_#g' -e 's#--##g')
  name=$(echo "$name" | cut -c1-90)
  LOG="$ROOT/runs/_logs/gpu${GPU}_${name}.log"
  echo "[QUEUE $(date -Is)] START gpu=$GPU $spec" >> "$QLOG"
  # shellcheck disable=SC2086
  $PY $spec --gpu "$GPU" --run-root "$RUNROOT" >> "$LOG" 2>&1
  rc=$?
  echo "[QUEUE $(date -Is)] END rc=$rc gpu=$GPU $spec" >> "$QLOG"
done
echo "[QUEUE $(date -Is)] DONE gpu=$GPU" >> "$QLOG"
