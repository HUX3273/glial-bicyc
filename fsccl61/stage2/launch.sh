#!/bin/bash
# FSCCL-61 Stage 2 launcher.  Runs 80 immutable runs (20 mechanisms x 2 seeds
# x candidate/state-shuffled control) on 7 GPUs, never on GPU0.
set -u
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage2_10ep
REPO=/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl61_dev
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
BASE=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json
mkdir -p "$ROOT/_queue" "$ROOT/aggregation"

# Build the queue deterministically.  Candidates first so controls can follow.
Q=$ROOT/_queue/queue.txt
if [ ! -f "$Q" ]; then
    : > "$Q"
    for i in $(seq -w 1 20); do
        mid="M$i"
        for seed in 0 1; do
            echo "$mid $seed candidate" >> "$Q"
        done
    done
    for i in $(seq -w 1 20); do
        mid="M$i"
        for seed in 0 1; do
            echo "$mid $seed shuffle" >> "$Q"
        done
    done
fi

# Seven shared-machine GPUs; GPU0 is deliberately excluded.
PIDS=""
for gpu in 1 2 3 4 5 6 7; do
    bash "$REPO/fsccl61/stage2/worker.sh" "$gpu" &
    PIDS="$PIDS $!"
done
wait $PIDS

# Stage-level aggregation for all 20 mechanisms (fail-closed; empty Keep is OK).
for i in $(seq -w 1 20); do
    arm="R61-M$i"
    "$PY" "$REPO/fsccl61/pipeline/aggregate61.py" \
        --stage 10ep --arm "$arm" --runs-root "$ROOT" \
        --baseline "$BASE" \
        --out "$ROOT/aggregation/$arm.json" \
        > "$ROOT/aggregation/$arm.stdout" 2>&1 || true
done
echo "STAGE2_DONE $(date -u +%FT%TZ)" > "$ROOT/_queue/DONE"
