#!/bin/bash
# FSCCL-61 Stage 2 worker: one GPU, one queued run at a time.
# Idempotent: a run directory with a COMPLETED run_record is never re-run.
set -u
GPU="$1"
REPO=/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl61_dev
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage2_10ep
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
BASE=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json
QUEUE=$ROOT/_queue/queue.txt
LOCK=$ROOT/_queue/queue.lock
LOG=$ROOT/_queue/worker_${GPU}.log
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}

log() { echo "[$(date '+%F %T') gpu$GPU] $*" >> "$LOG"; }

completed() {
    local d="$1"
    [ -f "$d/run_record.json" ] || return 1
    grep -q '"status": "COMPLETED"' "$d/run_record.json" 2>/dev/null || return 1
    [ -f "$d/summary.json" ] || return 1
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

    if [ "$kind" = "candidate" ]; then
        arm="R61-$mid"
        tag="${low}_s${seed}"
        n=$(find "$ROOT" -maxdepth 1 -type d -name "${arm}_s${seed}_*" 2>/dev/null | wc -l)
        if [ "$n" -gt 0 ]; then
            log "$mid s$seed candidate already reserved; skip"
            continue
        fi
        log "START candidate $mid s$seed"
        cd "$REPO" || exit 2
        "$PY" runners/run_t05_autoresearch.py \
            --seed "$seed" --gpu "$GPU" --nepochs 10 \
            --run-root "$ROOT" --arm "$arm" \
            --mechanism-json "fsccl61/stage2/mechanisms/$mid.json" \
            --stage 10ep --baseline "$BASE" --tag "$tag" >> "$LOG" 2>&1
        rc=$?
        log "END candidate $mid s$seed rc=$rc"
    else
        arm="R61-$mid-SHUF"
        tag="${low}_s${seed}shuf"
        n=$(find "$ROOT" -maxdepth 1 -type d -name "${arm}_s${seed}_*" 2>/dev/null | wc -l)
        if [ "$n" -gt 0 ]; then
            log "$mid s$seed shuffle already reserved; skip"
            continue
        fi
        cand=$(find "$ROOT" -maxdepth 1 -type d -name "R61-${mid}_s${seed}_*" 2>/dev/null | head -n 1)
        if [ -z "$cand" ] || ! completed "$cand" || [ ! -f "$cand/actions.jsonl" ]; then
            log "$mid s$seed candidate not ready; requeue control"
            ( flock -x 9; echo "$line" >> "$QUEUE" ) 9>"$LOCK"
            sleep 90
            continue
        fi
        log "START shuffle $mid s$seed source=$(basename "$cand")"
        cd "$REPO" || exit 2
        "$PY" runners/run_t05_autoresearch.py \
            --seed "$seed" --gpu "$GPU" --nepochs 10 \
            --run-root "$ROOT" --arm "$arm" \
            --mechanism-json "fsccl61/stage2/mechanisms/$mid.json" \
            --shuffle-source "$cand/actions.jsonl" \
            --shuffle-source-run-id "$(basename "$cand")" \
            --stage 10ep --baseline "$BASE" --tag "$tag" >> "$LOG" 2>&1
        rc=$?
        log "END shuffle $mid s$seed rc=$rc"
    fi
done
