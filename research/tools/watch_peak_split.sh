#!/bin/bash
# Wait for the three formal-budget B0-H6WEIGHT summaries, then produce the
# peak/forgetting decomposition (R67/R68 method) against the verified arms.
ROOT=/data/hxz/fsccl74_h6_autoresearch
RR=$ROOT/runs/B0H6W_200ep_20261213
mkdir -p "$ROOT/analysis"
while true; do
  n=$(ls "$RR"/*/b0_summary.json 2>/dev/null | grep -v _aborted | wc -l)
  if [ "$n" -ge 3 ]; then break; fi
  sleep 120
done
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
cd "$ROOT/gate0_canonical_20261213" || exit 1
/home/hxz/miniconda3/envs/jittor_env/bin/python peak_forgetting_split.py \
  --h6w-root "$RR" \
  --gate0 "$ROOT/repo/research/gate0/acc_tag" \
  --out "$ROOT/analysis/PEAK_SPLIT_RESULT.json" > "$ROOT/analysis/peak_split.log" 2>&1
echo "DONE $(date -Is)" >> "$ROOT/analysis/peak_split.log"
