#!/bin/bash
# FSCCL-61 authoritative Stage 2 launcher.
# Deliberately blocked unless Brain has explicitly authorized this exact commit.
set -euo pipefail

: "${FSCCL61_STAGE2_AUTHORIZED:?Stage 2 is not authorized; set only after Brain release}"
[ "$FSCCL61_STAGE2_AUTHORIZED" = "1" ] || { echo "BLOCKED: FSCCL61_STAGE2_AUTHORIZED must equal 1"; exit 70; }
: "${FSCCL61_STAGE2_COMMIT:?Expected reviewed commit SHA is required}"
: "${FSCCL61_STAGE2_REPO:?Set path to the reviewed clean repository clone}"
: "${FSCCL61_STAGE2_RUN_ROOT:?Set a NEW run root; never reuse invalid Stage2 path}"

REPO="$FSCCL61_STAGE2_REPO"
ROOT="$FSCCL61_STAGE2_RUN_ROOT"
case "$(basename "$ROOT")" in
  stage2_10ep_authoritative_*) ;;
  *) echo "BLOCKED: run root must be a fresh stage2_10ep_authoritative_* directory"; exit 75 ;;
esac
PY="${FSCCL61_STAGE2_PYTHON:-/home/hxz/miniconda3/envs/jittor_env/bin/python}"
BASE="${FSCCL61_STAGE2_BASELINE:-/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json}"

ACTUAL=$(git -C "$REPO" rev-parse HEAD)
[ "$ACTUAL" = "$FSCCL61_STAGE2_COMMIT" ] || {
  echo "BLOCKED: checkout $ACTUAL != reviewed $FSCCL61_STAGE2_COMMIT"; exit 71;
}
[ -z "$(git -C "$REPO" status --porcelain)" ] || {
  echo "BLOCKED: repository worktree is dirty"; exit 72;
}
[ -f "$BASE" ] || { echo "BLOCKED: H6_eff baseline missing: $BASE"; exit 73; }
[ ! -e "$ROOT" ] || { echo "BLOCKED: run root already exists; refusing reuse: $ROOT"; exit 74; }

mkdir -p "$ROOT/_queue" "$ROOT/aggregation"
Q="$ROOT/_queue/queue.txt"
: > "$Q"
for i in $(seq -w 1 20); do
  for seed in 0 1; do echo "M$i $seed candidate" >> "$Q"; done
done
for i in $(seq -w 1 20); do
  for seed in 0 1; do echo "M$i $seed shuffle" >> "$Q"; done
done

PIDS=""
for gpu in 1 2 3 4 5 6 7; do
  FSCCL61_STAGE2_AUTHORIZED=1 \
  FSCCL61_STAGE2_COMMIT="$FSCCL61_STAGE2_COMMIT" \
  FSCCL61_STAGE2_REPO="$REPO" \
  FSCCL61_STAGE2_RUN_ROOT="$ROOT" \
  FSCCL61_STAGE2_BASELINE="$BASE" \
  FSCCL61_STAGE2_PYTHON="$PY" \
    bash "$REPO/fsccl61/stage2/worker.sh" "$gpu" &
  PIDS="$PIDS $!"
done
wait $PIDS

AGGREGATION_FAILED=0
for i in $(seq -w 1 20); do
  arm="R61-M$i"
  if "$PY" "$REPO/fsccl61/pipeline/aggregate61.py" \
      --stage 10ep --arm "$arm" --runs-root "$ROOT" \
      --baseline "$BASE" --out "$ROOT/aggregation/$arm.json" \
      > "$ROOT/aggregation/$arm.stdout" 2>&1; then
    echo "PASS $arm" >> "$ROOT/aggregation/status.txt"
  else
    echo "INCOMPLETE $arm" >> "$ROOT/aggregation/status.txt"
    AGGREGATION_FAILED=1
  fi
done
if [ "$AGGREGATION_FAILED" -ne 0 ]; then
  echo "STAGE2_AGGREGATION_INCOMPLETE $(date -u +%FT%TZ) COMMIT=$ACTUAL" > "$ROOT/_queue/FAILED"
  exit 80
fi
echo "STAGE2_DONE $(date -u +%FT%TZ) COMMIT=$ACTUAL" > "$ROOT/_queue/DONE"
