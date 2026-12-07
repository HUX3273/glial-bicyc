#!/bin/bash
# FSCCL-61 authoritative Stage 2 worker. One GPU, immutable candidate/control runs.
set -euo pipefail
GPU="$1"

: "${FSCCL61_STAGE2_AUTHORIZED:?Stage 2 is not authorized}"
[ "$FSCCL61_STAGE2_AUTHORIZED" = "1" ] || { echo "BLOCKED: authorization missing"; exit 70; }
: "${FSCCL61_STAGE2_COMMIT:?Reviewed commit SHA required}"
: "${FSCCL61_STAGE2_REPO:?Reviewed repository clone required}"
: "${FSCCL61_STAGE2_RUN_ROOT:?New isolated run root required}"

REPO="$FSCCL61_STAGE2_REPO"
ROOT="$FSCCL61_STAGE2_RUN_ROOT"
case "$(basename "$ROOT")" in
  stage2_10ep_authoritative_*) ;;
  *) echo "BLOCKED: run root must be a fresh stage2_10ep_authoritative_* directory"; exit 75 ;;
esac
PY="${FSCCL61_STAGE2_PYTHON:-/home/hxz/miniconda3/envs/jittor_env/bin/python}"
BASE="${FSCCL61_STAGE2_BASELINE:-/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json}"
ACTUAL=$(git -C "$REPO" rev-parse HEAD)
[ "$ACTUAL" = "$FSCCL61_STAGE2_COMMIT" ] || { echo "BLOCKED: wrong commit $ACTUAL"; exit 71; }
[ -z "$(git -C "$REPO" status --porcelain)" ] || { echo "BLOCKED: dirty worktree"; exit 72; }
[ -f "$BASE" ] || { echo "BLOCKED: baseline missing"; exit 73; }
[ -d "$ROOT/_queue" ] || { echo "BLOCKED: queue not initialized by launch.sh"; exit 74; }

QUEUE="$ROOT/_queue/queue.txt"
LOCK="$ROOT/_queue/queue.lock"
LOG="$ROOT/_queue/worker_${GPU}.log"
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}

log() { echo "[$(date '+%F %T') gpu$GPU] $*" >> "$LOG"; }
completed() {
  local d="$1"
  [ -f "$d/run_record.json" ] || return 1
  grep -q '"status": "COMPLETED"' "$d/run_record.json" 2>/dev/null || return 1
  [ -f "$d/summary.json" ] && [ -f "$d/actions.jsonl" ] && [ -f "$d/transitions61.jsonl" ]
}
failed() {
  local d="$1"
  [ -f "$d/worker_failure.flag" ] && return 0
  [ -f "$d/run_record.json" ] &&
    grep -Eq '"status"\s*:\s*"(FAILED|INVALID)"' "$d/run_record.json" 2>/dev/null
}

while :; do
  line=""
  (
    flock -x 9
    line=$(head -n 1 "$QUEUE" 2>/dev/null || true)
    if [ -n "$line" ]; then
      tail -n +2 "$QUEUE" > "$QUEUE.tmp" && mv "$QUEUE.tmp" "$QUEUE"
    fi
    printf '%s' "$line" > "$ROOT/_queue/claimed_$GPU"
  ) 9>"$LOCK"
  line=$(cat "$ROOT/_queue/claimed_$GPU" 2>/dev/null || true)
  [ -z "$line" ] && { log "queue empty, worker exiting"; break; }

  mid=$(echo "$line" | awk '{print $1}')
  seed=$(echo "$line" | awk '{print $2}')
  kind=$(echo "$line" | awk '{print $3}')
  low=$(echo "$mid" | tr 'A-Z' 'a-z')
  config="fsccl61/stage2/mechanisms/$mid.json"

  if [ "$kind" = "candidate" ]; then
    arm="R61-$mid"
    tag="${low}_s${seed}_authoritative"
    n=$(find "$ROOT" -maxdepth 1 -type d -name "${arm}_s${seed}_*" 2>/dev/null | wc -l)
    if [ "$n" -gt 0 ]; then log "$mid s$seed candidate already reserved; skip"; continue; fi
    log "START candidate $mid s$seed commit=$ACTUAL"
    cd "$REPO"
    set +e
    "$PY" runners/run_t05_autoresearch.py \
      --seed "$seed" --gpu "$GPU" --nepochs 10 \
      --run-root "$ROOT" --arm "$arm" \
      --mechanism-json "$config" \
      --stage 10ep --baseline "$BASE" --tag "$tag" >> "$LOG" 2>&1
    rc=$?
    set -e
    echo "$rc" > "$ROOT/_queue/candidate_${mid}_s${seed}.exit"
    if [ "$rc" -ne 0 ]; then
      cand_fail=$(find "$ROOT" -maxdepth 1 -type d -name "${arm}_s${seed}_*" 2>/dev/null | head -n 1)
      [ -z "$cand_fail" ] || touch "$cand_fail/worker_failure.flag"
    fi
    log "END candidate $mid s$seed rc=$rc"
  else
    arm="R61-$mid-SHUF"
    tag="${low}_s${seed}_authoritative_shuf"
    n=$(find "$ROOT" -maxdepth 1 -type d -name "${arm}_s${seed}_*" 2>/dev/null | wc -l)
    if [ "$n" -gt 0 ]; then log "$mid s$seed shuffle already reserved; skip"; continue; fi
    cand=$(find "$ROOT" -maxdepth 1 -type d -name "R61-${mid}_s${seed}_*" 2>/dev/null | head -n 1)
    exit_file="$ROOT/_queue/candidate_${mid}_s${seed}.exit"
    if [ -f "$exit_file" ] && [ "$(cat "$exit_file")" != "0" ]; then
      log "$mid s$seed candidate process failed; control cannot be dose-matched, skip"
      continue
    fi
    if [ -z "$cand" ]; then
      log "$mid s$seed candidate not reserved yet; requeue control"
      ( flock -x 9; echo "$line" >> "$QUEUE" ) 9>"$LOCK"
      sleep 90
      continue
    fi
    if failed "$cand"; then
      log "$mid s$seed candidate failed/invalid; control cannot be dose-matched, skip"
      continue
    fi
    if [ ! -f "$cand/run_record.json" ]; then
      log "$mid s$seed candidate directory has no run record; mark control skipped"
      continue
    fi
    if ! completed "$cand"; then
      log "$mid s$seed candidate still running; requeue control"
      ( flock -x 9; echo "$line" >> "$QUEUE" ) 9>"$LOCK"
      sleep 90
      continue
    fi
    log "START shuffle $mid s$seed source=$(basename "$cand")"
    cd "$REPO"
    set +e
    "$PY" runners/run_t05_autoresearch.py \
      --seed "$seed" --gpu "$GPU" --nepochs 10 \
      --run-root "$ROOT" --arm "$arm" \
      --mechanism-json "$config" \
      --shuffle-source "$cand/actions.jsonl" \
      --shuffle-source-run-id "$(basename "$cand")" \
      --stage 10ep --baseline "$BASE" --tag "$tag" >> "$LOG" 2>&1
    rc=$?
    set -e
    log "END shuffle $mid s$seed rc=$rc"
  fi
done
