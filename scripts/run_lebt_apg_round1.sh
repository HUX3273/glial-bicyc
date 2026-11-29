#!/usr/bin/env bash
# R1-S3 LEBT x APG functional-channel launcher.
#
# This is a *new* script.  It reuses the frozen archived BiCyC config and adds
# the C0-C5 arms of the R1-S3 matrix.  It never writes into main and never
# reuses a run under a different protocol.
#
# Usage (smoke):
#   STAGE=R1S3 SEEDS="1993" ARMS="C0 C1 C3b1 C4b1" STOP_AT_TASK=2 \
#   GPU_IDS="2 3 4 5" TRACK=server \
#   PYTHON_BIN=/home/hxz/miniconda3/envs/jittor_env/bin/python \
#   RUN_PYTHONPATH=shims:src RUN_LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
#   SKIP_PREFLIGHT=1 bash scripts/run_lebt_apg_round1.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ -n "${RUN_PYTHONPATH:-}" ]; then
  export PYTHONPATH="$RUN_PYTHONPATH${PYTHONPATH:+:$PYTHONPATH}"
fi
if [ -n "${RUN_LD_LIBRARY_PATH:-}" ]; then
  export LD_LIBRARY_PATH="$RUN_LD_LIBRARY_PATH${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

STAGE="${STAGE:-R1S3}"
case "$STAGE" in
  R1S3)
    DEFAULT_SEEDS_STR="1993 1994"
    DEFAULT_NEPOCHS="30"
    DEFAULT_RESULTS_ROOT="$REPO_ROOT/results/LEBT_APG_INTEGRATION"
    EXPECTED_NEPOCHS="30"
    ;;
  *)
    echo "ERROR: unknown STAGE=$STAGE (expected R1S3)" >&2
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
ARMS_STR="${ARMS:-C0 C1 C2b1 C2b3 C3b1 C3b3 C4b1 C4b3 C5b1}"
GPU_IDS_STR="${GPU_IDS:-2 3 4 5}"
APG_HORIZON_TASKS="${APG_HORIZON_TASKS:-1.0}"
NUM_WORKERS="${NUM_WORKERS:-4}"
SAVE_MODELS="${SAVE_MODELS:-0}"
STOP_AT_TASK="${STOP_AT_TASK:-}"
ACCEPT_OBSERVED_RESNET18="${ACCEPT_OBSERVED_RESNET18:-1}"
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

mkdir -p "$RESULTS_ROOT"/{args,raw_logs,checkpoints,metrics,apg_diag,lebt_diag,tables,code_hashes,logs}
cp -f "$ARCHIVED_ARGS" "$RESULTS_ROOT/args/archived_baseline_args.json"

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
LAMB="${CFG[0]}"; LAMBDA_BI="${CFG[1]}"; LAMBDA_CYCLE="${CFG[2]}"; LAMBDA_PAIR="${CFG[3]}"
ALPHA="${CFG[4]}"; BETA="${CFG[5]}"; ARCHIVED_NEPOCHS="${CFG[6]}"; NEPOCHS="${NEPOCHS_ENV:-$DEFAULT_NEPOCHS}"
BATCH_SIZE="${CFG[7]}"; S="${CFG[8]}"; NUM_TASKS="${CFG[9]}"; NC_FIRST="${CFG[10]}"
LR="${CFG[11]}"; WD="${CFG[12]}"; LR_BACKBONE="${CFG[13]}"; LR_ADAPTER="${CFG[14]}"
MOMENTUM="${CFG[15]}"; CLIPPING="${CFG[16]}"; NORMALIZE="${CFG[17]}"; ROTATION="${CFG[18]}"
PAIR_PRESERVE="${CFG[19]}"; USE_TEST_AS_VAL="${CFG[20]}"; DISTILLATION="${CFG[21]}"
CLASSIFIER="${CFG[22]}"; CRITERION="${CFG[23]}"

if [ "$LAMBDA_BI" != "1.0" ] || [ "$LAMB" != "1.0" ] || [ "$LAMBDA_CYCLE" != "2.0" ]; then
  echo "ERROR: archived config is not the frozen comparison point." >&2
  echo "  lamb=$LAMB lambda_bi=$LAMBDA_BI lambda_cycle=$LAMBDA_CYCLE" >&2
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

PAIR_FLAG=(); [ "$PAIR_PRESERVE" = "True" ] && PAIR_FLAG=(--pair-preserve)
NORM_FLAG=(); [ "$NORMALIZE" = "True" ] && NORM_FLAG=(--normalize)
ROT_FLAG=(); [ "$ROTATION" = "True" ] && ROT_FLAG=(--rotation)
VAL_FLAG=(); [ "$USE_TEST_AS_VAL" = "True" ] && VAL_FLAG=(--use-test-as-val)
SAVE_FLAG=(); [ "$SAVE_MODELS" = "1" ] && SAVE_FLAG=(--save-models)
STOP_FLAG=(); [ -n "$STOP_AT_TASK" ] && STOP_FLAG=(--stop-at-task "$STOP_AT_TASK")

if [ "$DRY_RUN" != "1" ]; then
  sha256sum src/approach/bicyc.py src/approach/bicyc_apg.py src/approach/bicyc_lebt.py \
    src/approach/bicyc_lebt_apg.py src/approach/lebt_controller.py src/approach/apg_geometry.py \
    src/main_incremental.py > "$RESULTS_ROOT/code_hashes/plugin_sha256.txt"
fi

if [ "$DRY_RUN" != "1" ] && [ "${SKIP_PREFLIGHT:-0}" != "1" ]; then
  PREFLIGHT_ARGS=(--preflight --track "$TRACK" --archived-args "$ARCHIVED_ARGS" \
                  --json-out "$RESULTS_ROOT/code_hashes/preflight_${TRACK}.json")
  if [ "$ACCEPT_OBSERVED_RESNET18" = "1" ]; then
    PREFLIGHT_ARGS+=(--accept-observed-resnet18)
  fi
  echo "=== preflight ($TRACK) ==="
  "$PYTHON_BIN" scripts/verify_btapg_round1.py "${PREFLIGHT_ARGS[@]}"
fi

LEBT_ENV=(
  GLIA_VAR=lebt
  GLIA_LEBT_SHARED=1
  GLIA_LAMBDA_BI=1
  GLIA_LEBT_R1=off
  GLIA_LEBT_SHADOW=1
  GLIA_GLIAL=off
)

run_one() {
  local arm="$1" seed="$2" gpu="$3"
  local approach exp beta base_mode extra=() run_env=()
  exp="${arm}_s${seed}"
  local log_dir="$RESULTS_ROOT/raw_logs/$exp"
  mkdir -p "$log_dir"

  beta="1.0"
  case "$arm" in
    C0)
      approach="bicyc"
      ;;
    C1)
      approach="bicyc_lebt"
      run_env=("${LEBT_ENV[@]}" "GLIA_DIAG_PATH=$RESULTS_ROOT/lebt_diag/${exp}.jsonl")
      ;;
    C1off)
      # Test 1 only: fusion wrapper with APG disabled must equal C1.
      approach="bicyc_lebt_apg"
      run_env=("${LEBT_ENV[@]}")
      extra=(--apg-mode off --apg-stage "$STAGE")
      ;;
    C2base)
      # Test 2 only: fusion wrapper with LEBT disabled must equal C2b1.
      approach="bicyc_lebt_apg"
      run_env=(GLIA_VAR=base)
      extra=(--apg-mode plastic --apg-beta 1.0 --apg-seed "$seed"
             --apg-horizon-tasks "$APG_HORIZON_TASKS" --apg-stage "$STAGE"
             --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    C2b1|C2b3)
      approach="bicyc_apg"
      beta="${arm#C2b}"; [ "$beta" = "1" ] && beta="1.0"; [ "$beta" = "3" ] && beta="3.0"
      extra=(--apg-mode plastic --apg-beta "$beta" --apg-seed "$seed"
             --apg-horizon-tasks "$APG_HORIZON_TASKS" --apg-stage "$STAGE"
             --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    C3b1|C3b3)
      approach="bicyc_lebt_apg"
      beta="${arm#C3b}"; [ "$beta" = "1" ] && beta="1.0"; [ "$beta" = "3" ] && beta="3.0"
      run_env=("${LEBT_ENV[@]}" "GLIA_DIAG_PATH=$RESULTS_ROOT/lebt_diag/${exp}.jsonl")
      extra=(--apg-mode lebt_apg_transport_aware --apg-beta "$beta" --apg-seed "$seed"
             --apg-horizon-tasks "$APG_HORIZON_TASKS" --apg-stage "$STAGE"
             --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    C4b1|C4b3)
      approach="bicyc_lebt_apg"
      beta="${arm#C4b}"; [ "$beta" = "1" ] && beta="1.0"; [ "$beta" = "3" ] && beta="3.0"
      run_env=("${LEBT_ENV[@]}" "GLIA_DIAG_PATH=$RESULTS_ROOT/lebt_diag/${exp}.jsonl")
      extra=(--apg-mode isotropic --apg-beta "$beta" --apg-seed "$seed"
             --apg-horizon-tasks "$APG_HORIZON_TASKS" --apg-stage "$STAGE"
             --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    C5b1)
      approach="bicyc_lebt_apg"
      beta="1.0"
      run_env=("${LEBT_ENV[@]}" "GLIA_DIAG_PATH=$RESULTS_ROOT/lebt_diag/${exp}.jsonl")
      extra=(--apg-mode lebt_apg_naive --apg-beta "$beta" --apg-seed "$seed"
             --apg-horizon-tasks "$APG_HORIZON_TASKS" --apg-stage "$STAGE"
             --apg-diag-path "$RESULTS_ROOT/apg_diag/${exp}.jsonl")
      ;;
    *)
      echo "ERROR: unknown arm $arm" >&2
      return 2
      ;;
  esac

  local cmd=(
    "$PYTHON_BIN" src/main_incremental.py
    --approach "$approach"
    --datasets cifar100_icarl --num-tasks "$NUM_TASKS" --nc-first-task "$NC_FIRST"
    --nepochs "$NEPOCHS" --batch-size "$BATCH_SIZE" --criterion "$CRITERION"
    --classifier "$CLASSIFIER" --S "$S" --lamb "$LAMB" --lr "$LR"
    --weight-decay "$WD" --distillation "$DISTILLATION"
    --lambda-bi "$LAMBDA_BI" --lambda-cycle "$LAMBDA_CYCLE" --lambda-pair "$LAMBDA_PAIR"
    --alpha "$ALPHA" --beta "$BETA" --lr-backbone "$LR_BACKBONE" --lr-adapter "$LR_ADAPTER"
    --momentum "$MOMENTUM" --clipping "$CLIPPING" --num-workers "$NUM_WORKERS"
    --seed "$seed" --exp-name "$exp/" --results-path "$RESULTS_ROOT/raw_logs"
    "${PAIR_FLAG[@]}" "${NORM_FLAG[@]}" "${ROT_FLAG[@]}" "${VAL_FLAG[@]}" "${SAVE_FLAG[@]}"
    "${STOP_FLAG[@]}" "${extra[@]}"
  )

  if [ "$DRY_RUN" = "1" ]; then
    local cmd_str; printf -v cmd_str '%q ' "${cmd[@]}"
    printf 'CUDA_VISIBLE_DEVICES=%s %s %s\n' "$gpu" "${run_env[*]}" "$cmd_str"
    return 0
  fi

  printf '%q ' "${cmd[@]}" > "$RESULTS_ROOT/args/${exp}.cmd.txt"; printf '\n' >> "$RESULTS_ROOT/args/${exp}.cmd.txt"
  echo "[$(date -Is)] start $exp on GPU $gpu (beta=$beta, approach=$approach)"
  if env PYTHONUNBUFFERED=1 CUDA_VISIBLE_DEVICES="$gpu" "${run_env[@]}" "${cmd[@]}" > "$log_dir/stdout.log" 2>&1; then
    echo "[$(date -Is)] done  $exp"
  else
    local rc=$?
    echo "[$(date -Is)] FAIL  $exp (rc=$rc); see $log_dir/stdout.log" >&2
    return "$rc"
  fi
}

PIDS=()
wait_batch() {
  local fail=0 pid
  for pid in "${PIDS[@]}"; do wait "$pid" || fail=1; done
  PIDS=()
  return "$fail"
}

idx=0
for seed in "${SEEDS[@]}"; do
  for arm in "${ARMS[@]}"; do
    if [ "${#PIDS[@]}" -ge "${#GPU_IDS[@]}" ]; then
      if ! wait_batch; then echo "ERROR: at least one run failed" >&2; exit 1; fi
    fi
    gpu="${GPU_IDS[$((idx % ${#GPU_IDS[@]}))]}"
    run_one "$arm" "$seed" "$gpu" &
    PIDS+=("$!")
    idx=$((idx + 1))
  done
done
if [ "${#PIDS[@]}" -gt 0 ]; then
  if ! wait_batch; then echo "ERROR: at least one run failed" >&2; exit 1; fi
fi
echo "All requested runs finished. Results root: $RESULTS_ROOT"
