#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 4 ]]; then
  echo "usage: $0 ARM SEED GPU NEPOCHS [TAG] [OFFICIAL_CONFIG]" >&2
  exit 2
fi
ARM="$1"
SEED="$2"
GPU="$3"
NEPOCHS="$4"
TAG="${5:-fsccl75_smoke10ep}"
OFFICIAL_CONFIG="${6:-FSCCL75_IUSM_B0_20261209/config/OFFICIAL_CONFIG_AUDIT.json}"
if [[ "$OFFICIAL_CONFIG" = /* ]]; then
  OFFICIAL_CONFIG_PATH="$OFFICIAL_CONFIG"
else
  OFFICIAL_CONFIG_PATH="$(cd "$(dirname "$0")/.." && pwd)/$OFFICIAL_CONFIG"
fi
EXPECTED_COMMIT="${EXPECTED_COMMIT:-}"
OFFICIAL_REF_ACC_TAG="${OFFICIAL_REF_ACC_TAG:-}"
REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
RUN_ROOT="${RUN_ROOT:-/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl75/iusm_b0}"
DATA_ROOT="${DATA_ROOT:-/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100}"
LOG_DIR="${LOG_DIR:-$RUN_ROOT/logs}"
mkdir -p "$LOG_DIR"

for v in $(env | awk -F= '/^GLIA_/{print $1}'); do unset "$v"; done
export PYTHONPATH="$REPO/src:$REPO/fsccl61/pipeline"
export LD_LIBRARY_PATH="/home/hxz/miniconda3/envs/jittor_env/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONUNBUFFERED=1
export CUDA_VISIBLE_DEVICES="$GPU"

STAMP="$(date +%Y%m%d_%H%M%S)"
LOG="$LOG_DIR/${ARM}_s${SEED}_${TAG}_${STAMP}.log"
PIDFILE="$LOG_DIR/${ARM}_s${SEED}_${TAG}_${STAMP}.pid"
EXTRA=()
if [[ -n "$EXPECTED_COMMIT" ]]; then
  EXTRA+=(--expected-commit "$EXPECTED_COMMIT")
fi
if [[ -n "$OFFICIAL_REF_ACC_TAG" ]]; then
  EXTRA+=(--official-ref-acc-tag "$OFFICIAL_REF_ACC_TAG")
fi
nohup /home/hxz/miniconda3/envs/jittor_env/bin/python \
  "$REPO/fsccl75/run_iusm_b0.py" \
  --arm "$ARM" \
  --seed "$SEED" \
  --gpu "$GPU" \
  --nepochs "$NEPOCHS" \
  --run-root "$RUN_ROOT" \
  --tag "$TAG" \
  --official-config "$OFFICIAL_CONFIG_PATH" \
  --data-root "$DATA_ROOT" \
  --repo "$REPO" \
  "${EXTRA[@]}" \
  >"$LOG" 2>&1 &
echo $! >"$PIDFILE"
echo "pid=$(cat "$PIDFILE") log=$LOG"
