#!/usr/bin/env bash
# FSCCL-62 M20-only 10ep paired pilot. No 30ep/200ep path exists here.
set -euo pipefail

: "${FSCCL62_M20_AUTHORIZED:?Brain authorization is required}"
[ "$FSCCL62_M20_AUTHORIZED" = "1" ] || { echo "BLOCKED: authorization must equal 1"; exit 70; }
: "${FSCCL62_M20_COMMIT:?Brain-reviewed exact commit SHA is required}"
: "${FSCCL62_M20_REPO:?Set a clean clone at the reviewed commit}"
: "${FSCCL62_M20_RUN_ROOT:?Set a fresh isolated run root}"

REPO="$FSCCL62_M20_REPO"
ROOT="$FSCCL62_M20_RUN_ROOT"
PY="${FSCCL62_M20_PYTHON:-/home/hxz/miniconda3/envs/jittor_env/bin/python}"
BASE="${FSCCL62_M20_BASELINE:-/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json}"
GPU0="${FSCCL62_M20_GPU_SEED0:-1}"
GPU1="${FSCCL62_M20_GPU_SEED1:-3}"
CONFIG="$REPO/fsccl61/stage2/mechanisms/M20.json"

ACTUAL=$(git -C "$REPO" rev-parse HEAD)
[ "$ACTUAL" = "$FSCCL62_M20_COMMIT" ] || {
  echo "BLOCKED: checkout $ACTUAL != reviewed $FSCCL62_M20_COMMIT"; exit 71;
}
[ -z "$(git -C "$REPO" status --porcelain)" ] || {
  echo "BLOCKED: repository worktree is dirty"; exit 72;
}
[ -f "$BASE" ] || { echo "BLOCKED: H6_eff baseline missing: $BASE"; exit 73; }
[ -f "$CONFIG" ] || { echo "BLOCKED: M20 config missing: $CONFIG"; exit 74; }
[ ! -e "$ROOT" ] || { echo "BLOCKED: run root already exists: $ROOT"; exit 75; }
case "$(basename "$ROOT")" in
  stage2_10ep_authoritative_fsccl62_m20_*) ;;
  *) echo "BLOCKED: run root must start stage2_10ep_authoritative_fsccl62_m20_"; exit 76 ;;
esac
[ "$GPU0" != "$GPU1" ] || { echo "BLOCKED: seed workers must use distinct GPUs"; exit 77; }

mkdir -p "$ROOT/logs" "$ROOT/aggregation"
echo "FSCCL62_M20_PILOT_START $(date -u +%FT%TZ) COMMIT=$ACTUAL" > "$ROOT/status.txt"

run_candidate() {
  local seed="$1" gpu="$2"
  "$PY" "$REPO/runners/run_t05_autoresearch.py" \
    --seed "$seed" --gpu "$gpu" --nepochs 10 \
    --run-root "$ROOT" --arm R61-M20 \
    --mechanism-json "$CONFIG" --stage 10ep --baseline "$BASE" \
    --tag "fsccl62_m20_v2_s${seed}" \
    > "$ROOT/logs/candidate_s${seed}.log" 2>&1
}
run_shuffle() {
  local seed="$1" gpu="$2" source="$3"
  "$PY" "$REPO/runners/run_t05_autoresearch.py" \
    --seed "$seed" --gpu "$gpu" --nepochs 10 \
    --run-root "$ROOT" --arm R61-M20-SHUF \
    --mechanism-json "$CONFIG" --shuffle-source "$source/actions.jsonl" \
    --shuffle-source-run-id "$(basename "$source")" \
    --stage 10ep --baseline "$BASE" \
    --tag "fsccl62_m20_v2_s${seed}_shuf" \
    > "$ROOT/logs/shuf_s${seed}.log" 2>&1
}

# Candidate seeds are independent; run in parallel, then construct each exact
# applied-action SHUF only after its candidate has completed.
run_candidate 0 "$GPU0" &
P0=$!
run_candidate 1 "$GPU1" &
P1=$!
RC0=0; wait "$P0" || RC0=$?
RC1=0; wait "$P1" || RC1=$?
if [ "$RC0" -ne 0 ] || [ "$RC1" -ne 0 ]; then
  echo "FSCCL62_M20_CANDIDATE_FAILED rc0=$RC0 rc1=$RC1" >> "$ROOT/status.txt"
  exit 80
fi

declare -A CANDIDATE_DIR
for seed in 0 1; do
  mapfile -t hits < <(find "$ROOT" -mindepth 1 -maxdepth 1 -type d -name "R61-M20_s${seed}_*" | sort)
  [ "${#hits[@]}" -eq 1 ] || {
    echo "BLOCKED: expected exactly one candidate dir for seed $seed, found ${#hits[@]}"
    exit 81
  }
  CANDIDATE_DIR[$seed]="${hits[0]}"
  [ -f "${hits[0]}/run_record.json" ] && [ -f "${hits[0]}/summary.json" ] && [ -f "${hits[0]}/actions.jsonl" ] || {
    echo "BLOCKED: candidate evidence incomplete for seed $seed"; exit 82;
  }
  grep -q '"status": "COMPLETED"' "${hits[0]}/run_record.json" || {
    echo "BLOCKED: candidate not COMPLETED for seed $seed"; exit 83;
  }
done

run_shuffle 0 "$GPU0" "${CANDIDATE_DIR[0]}" &
S0=$!
run_shuffle 1 "$GPU1" "${CANDIDATE_DIR[1]}" &
S1=$!
RCS0=0; wait "$S0" || RCS0=$?
RCS1=0; wait "$S1" || RCS1=$?
if [ "$RCS0" -ne 0 ] || [ "$RCS1" -ne 0 ]; then
  echo "FSCCL62_M20_SHUF_FAILED rc0=$RCS0 rc1=$RCS1" >> "$ROOT/status.txt"
  exit 84
fi

"$PY" "$REPO/fsccl61/pipeline/aggregate61.py" \
  --stage 10ep --arm R61-M20 --runs-root "$ROOT" \
  --baseline "$BASE" --out "$ROOT/aggregation/R61-M20.json" \
  > "$ROOT/aggregation/R61-M20.stdout" 2>&1

echo "FSCCL62_M20_PILOT_DONE $(date -u +%FT%TZ) COMMIT=$ACTUAL" >> "$ROOT/status.txt"
echo "RESULT=$ROOT/aggregation/R61-M20.json"
