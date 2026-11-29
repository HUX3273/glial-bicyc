#!/usr/bin/env bash
# BT-APG R1 formal-matrix launcher.
#
# It reads the archived BiCyC baseline args and reuses lambda-cycle / lambda-bi /
# lamb / pair-preserve from that file.  It never hardcodes lambda-cycle.
#
# Usage (dry run first):
#   STAGE=R1S DRY_RUN=1 TRACK=local ACCEPT_OBSERVED_RESNET18=1 bash scripts/run_btapg_round1.sh
#
# Formal run on a multi-GPU server (one process per GPU, no sharing):
#   NOTE: lthpc GPU 0 failed twice with CUDA "illegal instruction" under full
#   training load.  Do not use GPU 0 for R1-S/R1-F; use only healthy GPUs.
#   STAGE=R1S GPU_IDS="2 3 4 5" TRACK=server \
#     PYTHON_BIN=/home/hxz/miniconda3/envs/jittor_env/bin/python \
#     RUN_PYTHONPATH=shims:src \
#     RUN_LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
#     ARCHIVED_ARGS=/data/hxz/official_repro/BiCyc/results_cf_lbi1/.../args-....txt \
#     bash scripts/run_btapg_round1.sh
#
# Optional overrides:
#   SEEDS="1993 1994" ARMS="B0 B1 B2 B3 B4" RESULTS_ROOT=...
#   APG_HORIZON_TASKS=1.0 NUM_WORKERS=4 SAVE_MODELS=0
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

# Server runs need the conda runtime and the worktree-local shims on the path.
# Keep these as explicit caller-provided values so a local dry run does not
# silently inherit a server-only library path.
if [ -n "${RUN_PYTHONPATH:-}" ]; then
  export PYTHONPATH="$RUN_PYTHONPATH${PYTHONPATH:+:$PYTHONPATH}"
fi
if [ -n "${RUN_LD_LIBRARY_PATH:-}" ]; then
  export LD_LIBRARY_PATH="$RUN_LD_LIBRARY_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

STAGE="${STAGE:-R1F}"
case "$STAGE" in
  R1S)
    DEFAULT_SEEDS_STR="1993 1994"
    DEFAULT_NEPOCHS="30"
    DEFAULT_RESULTS_ROOT="$REPO_ROOT/results/BTAPG_R1S"
    EXPECTED_NEPOCHS="30"
    ;;
  R1F)
    DEFAULT_SEEDS_STR="1993 1994 1995"
    DEFAULT_NEPOCHS="200"
    DEFAULT_RESULTS_ROOT="$REPO_ROOT/results/BTAPG_R1"
    EXPECTED_NEPOCHS="200"
    ;;
  *)
    echo "ERROR: unknown STAGE=$STAGE (expected R1S or R1F)" >&2
    exit 1
    ;;
esac

PYTHON_BIN="${PYTHON_BIN:-python}"
TRACK="${TRACK:-server}"
if [ "$TRACK" = "server" ]; then
  DEFAULT_ARCHIVED_ARGS="/data/hxz/official_repro/BiCyc/results_cf_lbi1/cifar100_icarl_bicyc_official_cf_lbi1_utv_s1993/args-2026-11-25-21-51-15.txt"
else
  DEFAULT_ARCHIVED_ARGS="$REPO_ROOT/evidence/runs/official_cf_lbi1_s1993/args-2026-11-25-21-51-15.txt"
fi
ARCHIVED_ARGS="${ARCHIVED_ARGS:-$DEFAULT_ARCHIVED_ARGS}"
RESULTS_ROOT="${RESULTS_ROOT:-$DEFAULT_RESULTS_ROOT}"
SEEDS_STR="${SEEDS:-$DEFAULT_SEEDS_STR}"
ARMS_STR="${ARMS:-B0 B1 B2 B3 B4}"
GPU_IDS_STR="${GPU_IDS:-0}"
APG_HORIZON_TASKS="${APG_HORIZON_TASKS:-1.0}"
NUM_WORKERS="${NUM_WORKERS:-4}"
SAVE_MODELS="${SAVE_MODELS:-0}"
ACCEPT_OBSERVED_RESNET18="${ACCEPT_OBSERVED_RESNET18:-0}"
DRY_RUN="${DRY_RUN:-0}"
NEPOCHS_ENV="${NEPOCHS:-}"

read -r -a SEEDS <<< "$SEEDS_STR"
read -r -a ARMS <<< "$ARMS_STR"
read -r -a GPU_IDS <<< "$GPU_IDS_STR"

if [ ! -f "$ARCHIVED_ARGS" ]; then
  echo "ERROR: archived args not found: $ARCHIVED_ARGS" >&2
  exit 1
fi
if [ "${#GPU_IDS[@]}" -eq 0 ]; then
  echo "ERROR: GPU_IDS is empty" >&2
  exit 1
fi

mkdir -p "$RESULTS_ROOT"/{args,raw_logs,checkpoints,metrics,apg_diag,tables,code_hashes}
cp -f "$ARCHIVED_ARGS" "$RESULTS_ROOT/args/archived_baseline_args.json"

# ---------------------------------------------------------------------------
# Read the archived run arguments.  Keys are deliberately explicit: a missing
# key is a hard error, not a default.
# ---------------------------------------------------------------------------
mapfile -t CFG < <("$PYTHON_BIN" - "$ARCHIVED_ARGS" <<'PY' | tr -d '\r'
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as f:
    d = json.load(f)
keys = [
    "lamb", "lambda_bi", "lambda_cycle", "lambda_pair",
    "alpha", "beta", "nepochs", "batch_size", "S",
    "num_tasks", "nc_first_task", "lr", "weight_decay",
    "lr_backbone", "lr_adapter", "momentum", "clipping",
    "normalize", "rotation", "pair_preserve", "use_test_as_val",
    "distillation", "classifier", "criterion",
]
for k in keys:
    if k not in d:
        raise SystemExit(f"missing archived key: {k}")
    print(d[k])
PY
)

LAMB="${CFG[0]}"
LAMBDA_BI="${CFG[1]}"
LAMBDA_CYCLE="${CFG[2]}"
LAMBDA_PAIR="${CFG[3]}"
ALPHA="${CFG[4]}"
BETA="${CFG[5]}"
ARCHIVED_NEPOCHS="${CFG[6]}"
NEPOCHS="${NEPOCHS_ENV:-$DEFAULT_NEPOCHS}"
BATCH_SIZE="${CFG[7]}"
S="${CFG[8]}"
NUM_TASKS="${CFG[9]}"
NC_FIRST="${CFG[10]}"
LR="${CFG[11]}"
WD="${CFG[12]}"
LR_BACKBONE="${CFG[13]}"
LR_ADAPTER="${CFG[14]}"
MOMENTUM="${CFG[15]}"
CLIPPING="${CFG[16]}"
NORMALIZE="${CFG[17]}"
ROTATION="${CFG[18]}"
PAIR_PRESERVE="${CFG[19]}"
USE_TEST_AS_VAL="${CFG[20]}"
DISTILLATION="${CFG[21]}"
CLASSIFIER="${CFG[22]}"
CRITERION="${CFG[23]}"

# This round is paired with the archived lambda_bi=1 baseline.  If the archive
# says something else, stop and show the difference instead of silently
# changing the comparison.
if [ "$LAMBDA_BI" != "1.0" ] || [ "$LAMB" != "1.0" ] || [ "$LAMBDA_CYCLE" != "2.0" ]; then
  echo "ERROR: archived config is not the frozen BT-APG comparison point." >&2
  echo "  lamb=$LAMB lambda_bi=$LAMBDA_BI lambda_cycle=$LAMBDA_CYCLE" >&2
  echo "  expected lamb=1.0 lambda_bi=1.0 lambda_cycle=2.0" >&2
  exit 1
fi

if [ "$ARCHIVED_NEPOCHS" != "200" ]; then
  echo "ERROR: archived baseline nepochs=$ARCHIVED_NEPOCHS, expected 200." >&2
  exit 1
fi
if [ "$NEPOCHS" != "$EXPECTED_NEPOCHS" ]; then
  echo "ERROR: STAGE=$STAGE requires nepochs=$EXPECTED_NEPOCHS, got $NEPOCHS." >&2
  exit 1
fi

PAIR_FLAG=()
[ "$PAIR_PRESERVE" = "True" ] && PAIR_FLAG=(--pair-preserve)
NORM_FLAG=()
[ "$NORMALIZE" = "True" ] && NORM_FLAG=(--normalize)
ROT_FLAG=()
[ "$ROTATION" = "True" ] && ROT_FLAG=(--rotation)
VAL_FLAG=()
[ "$USE_TEST_AS_VAL" = "True" ] && VAL_FLAG=(--use-test-as-val)
SAVE_FLAG=()
[ "$SAVE_MODELS" = "1" ] && SAVE_FLAG=(--save-models)

if [ "$DRY_RUN" != "1" ] && [ "${SKIP_PREFLIGHT:-0}" != "1" ]; then
  PREFLIGHT_ARGS=(--preflight --track "$TRACK" --archived-args "$ARCHIVED_ARGS" \
                  --json-out "$RESULTS_ROOT/code_hashes/preflight_${TRACK}.json")
  if [ "$ACCEPT_OBSERVED_RESNET18" = "1" ]; then
    PREFLIGHT_ARGS+=(--accept-observed-resnet18)
  fi
  echo "=== preflight ($TRACK) ==="
  "$PYTHON_BIN" scripts/verify_btapg_round1.py "${PREFLIGHT_ARGS[@]}"
fi

run_one() {
  local arm="$1"
  local seed="$2"
  local gpu="$3"
  local approach
  local extra=()
  local exp="${arm}_s${seed}"
  local log_dir="$RESULTS_ROOT/raw_logs/$exp"

  case "$arm" in
    B0)
      approach="bicyc"
      ;;
    B1)
      approach="bicyc_apg"
      extra=(--apg-mode all --apg-seed "$seed" --apg-horizon-tasks "$APG_HORIZON_TASKS" \
             --apg-stage "$STAGE" --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    B2)
      approach="bicyc_apg"
      extra=(--apg-mode plastic --apg-seed "$seed" --apg-horizon-tasks "$APG_HORIZON_TASKS" \
             --apg-stage "$STAGE" --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    B3)
      approach="bicyc_apg"
      extra=(--apg-mode shuffled --apg-seed "$seed" --apg-horizon-tasks "$APG_HORIZON_TASKS" \
             --apg-stage "$STAGE" --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    B4)
      approach="bicyc_apg"
      extra=(--apg-mode isotropic --apg-seed "$seed" --apg-horizon-tasks "$APG_HORIZON_TASKS" \
             --apg-stage "$STAGE" --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    *)
      echo "ERROR: unknown arm $arm" >&2
      return 2
      ;;
  esac

  mkdir -p "$log_dir"
  local cmd=(
    "$PYTHON_BIN" src/main_incremental.py
    --approach "$approach"
    --datasets cifar100_icarl
    --num-tasks "$NUM_TASKS"
    --nc-first-task "$NC_FIRST"
    --nepochs "$NEPOCHS"
    --batch-size "$BATCH_SIZE"
    --criterion "$CRITERION"
    --classifier "$CLASSIFIER"
    --S "$S"
    --lamb "$LAMB"
    --lr "$LR"
    --weight-decay "$WD"
    --distillation "$DISTILLATION"
    --lambda-bi "$LAMBDA_BI"
    --lambda-cycle "$LAMBDA_CYCLE"
    --lambda-pair "$LAMBDA_PAIR"
    --alpha "$ALPHA"
    --beta "$BETA"
    --lr-backbone "$LR_BACKBONE"
    --lr-adapter "$LR_ADAPTER"
    --momentum "$MOMENTUM"
    --clipping "$CLIPPING"
    --num-workers "$NUM_WORKERS"
    --seed "$seed"
    --exp-name "$exp/"
    --results-path "$RESULTS_ROOT/raw_logs"
    "${PAIR_FLAG[@]}"
    "${NORM_FLAG[@]}"
    "${ROT_FLAG[@]}"
    "${VAL_FLAG[@]}"
    "${SAVE_FLAG[@]}"
    "${extra[@]}"
  )

  if [ "$DRY_RUN" = "1" ]; then
    local cmd_str
    printf -v cmd_str '%q ' "${cmd[@]}"
    # Print one complete line atomically: background workers would otherwise
    # interleave their CUDA prefix and command fragments.
    printf 'CUDA_VISIBLE_DEVICES=%s %s\n' "$gpu" "$cmd_str"
    return 0
  fi

  printf '%q ' "${cmd[@]}" > "$RESULTS_ROOT/args/${exp}.cmd.txt"
  printf '\n' >> "$RESULTS_ROOT/args/${exp}.cmd.txt"

  echo "[$(date -Is)] start $exp on GPU $gpu"
  if CUDA_VISIBLE_DEVICES="$gpu" "${cmd[@]}" > "$log_dir/stdout.log" 2>&1; then
    echo "[$(date -Is)] done  $exp"
  else
    local rc=$?
    echo "[$(date -Is)] FAIL  $exp (rc=$rc); see $log_dir/stdout.log" >&2
    return "$rc"
  fi
}

PIDS=()
wait_batch() {
  local fail=0
  local pid
  for pid in "${PIDS[@]}"; do
    wait "$pid" || fail=1
  done
  PIDS=()
  return "$fail"
}

idx=0
for seed in "${SEEDS[@]}"; do
  for arm in "${ARMS[@]}"; do
    if [ "${#PIDS[@]}" -ge "${#GPU_IDS[@]}" ]; then
      if ! wait_batch; then
        echo "ERROR: at least one run in the previous batch failed" >&2
        exit 1
      fi
    fi
    gpu="${GPU_IDS[$((idx % ${#GPU_IDS[@]}))]}"
    run_one "$arm" "$seed" "$gpu" &
    PIDS+=("$!")
    idx=$((idx + 1))
  done
done

if [ "${#PIDS[@]}" -gt 0 ]; then
  if ! wait_batch; then
    echo "ERROR: at least one run in the final batch failed" >&2
    exit 1
  fi
fi

echo "All requested runs finished. Results root: $RESULTS_ROOT"
