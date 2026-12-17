#!/bin/bash
# R330 Stage 2: automatic seed expansion (seeds 1/2) for the six Stage-1 cells,
# launched only after Stage-1 identity canary passes. Two runs chained per GPU.
set -u
R=/data/hxz/fsccl74_h6_autoresearch
REPO="$R/repo_r330_v3"
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$R/runs/_logs"
cd "$REPO" || exit 1

run_h6() {  # gpu proto variant seed
  g=$1; pr=$2; v=$3; s=$4
  root="$R/runs/R330_H6_${v}_${pr}_s${s}"
  dump="$root/tals"
  mkdir -p "$root" "$dump"
  log="$R/runs/_logs/gpu${g}_r330_stage2_${v}_${pr}_s${s}.log"
  echo "[R330_STAGE2 $(date -Is)] START gpu=$g $v $pr s$s dump=$dump" >> "$R/runs/_logs/cycle13_r330.log"
  GLIA_TALS_DUMP_DIR="$dump" "$PY" fsccl74/run_h6_reset.py \
    --arm H6-RESET --lossnorm off --h6-variant "$v" --nepochs 30 \
    --seed "$s" --protocol "$pr" --tag "R330V2S30${v}${pr}" \
    --gpu "$g" --run-root "$root" >> "$log" 2>&1
  rc=$?
  echo "[R330_STAGE2 $(date -Is)] END rc=$rc gpu=$g $v $pr s$s" >> "$R/runs/_logs/cycle13_r330.log"
}

run_b0() {  # gpu proto seed
  g=$1; pr=$2; s=$3
  root="$R/runs/R330_B0H6WEIGHT_${pr}_s${s}"
  dump="$root/tals"
  mkdir -p "$root" "$dump"
  log="$R/runs/_logs/gpu${g}_r330_stage2_B0H6WEIGHT_${pr}_s${s}.log"
  echo "[R330_STAGE2 $(date -Is)] START gpu=$g B0-H6WEIGHT $pr s$s dump=$dump" >> "$R/runs/_logs/cycle13_r330.log"
  GLIA_TALS_DUMP_DIR="$dump" "$PY" fsccl74/run_b0_official.py \
    --arm B0-H6WEIGHT --nepochs 30 --seed "$s" --protocol "$pr" \
    --gpu "$g" --run-root "$root" --tag "R330V2S30B0${pr}" >> "$log" 2>&1
  rc=$?
  echo "[R330_STAGE2 $(date -Is)] END rc=$rc gpu=$g B0-H6WEIGHT $pr s$s" >> "$R/runs/_logs/cycle13_r330.log"
}

chain_b0() { g=$1; pr=$2; run_b0 "$g" "$pr" 1; run_b0 "$g" "$pr" 2; }
chain_h6() { g=$1; pr=$2; v=$3; run_h6 "$g" "$pr" "$v" 1; run_h6 "$g" "$pr" "$v" 2; }

chain_b0 1 P0 &
chain_h6 3 P0 C016 &
chain_h6 4 P0 C017 &
chain_b0 5 P3 &
chain_h6 6 P3 C016 &
chain_h6 7 P3 C017 &
wait
echo "[R330_STAGE2 $(date -Is)] ALL_DONE" >> "$R/runs/_logs/cycle13_r330.log"
