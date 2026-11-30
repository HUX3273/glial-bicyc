#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-/home/hxz/miniconda3/envs/jittor_env/bin/python}"
LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-/home/hxz/miniconda3/envs/jittor_env/lib}"
CIFAR100_ROOT="${CIFAR100_ROOT:-/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100}"
RESULTS_ROOT="${RESULTS_ROOT:-/data/hxz/official_repro/full_budget_repro_v1}"
GPU_IDS="${GPU_IDS:-2 3 4 5}"
PHASE="${PHASE:-all}"
PREFLIGHT_ONLY="${PREFLIGHT_ONLY:-0}"
export PYTHON_BIN LD_LIBRARY_PATH CIFAR100_ROOT RESULTS_ROOT GPU_IDS PHASE PREFLIGHT_ONLY
if [[ "${DRY_RUN:-0}" == "1" ]]; then
  echo "R1-FULL dry run: OFFICIAL then T05"
  echo "python=$PYTHON_BIN"; echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH"
  echo "CIFAR100_ROOT=$CIFAR100_ROOT"; echo "RESULTS_ROOT=$RESULTS_ROOT"
  echo "GPU_IDS=$GPU_IDS"; echo "PHASE=$PHASE"; echo "seeds=0 1 2 3 4"
  echo "OFFICIAL: 200 ep/task, adapter 100 ep/task, lambda_bi=5"
  echo "T05: 200 ep/task, adapter 100 ep/task, early lambda_bi~1 / late~3.05, APG beta=1"
  exit 0
fi
cd "$ROOT"
if [[ "$PREFLIGHT_ONLY" == "1" ]]; then
  "$PYTHON_BIN" scripts/full_budget/run_full_budget.py \\
    --python-bin "$PYTHON_BIN" --ld-library-path "$LD_LIBRARY_PATH" \\
    --data-root "$CIFAR100_ROOT" --results-root "$RESULTS_ROOT" \\
    --gpus "$GPU_IDS" --seeds "0 1 2 3 4" --phase "$PHASE" --preflight-only
  exit $?
fi
"$PYTHON_BIN" scripts/full_budget/run_full_budget.py \
  --python-bin "$PYTHON_BIN" --ld-library-path "$LD_LIBRARY_PATH" \
  --data-root "$CIFAR100_ROOT" --results-root "$RESULTS_ROOT" \
  --gpus "$GPU_IDS" --seeds "0 1 2 3 4" --phase "$PHASE"
