#!/bin/bash
# R330 Stage 1 rerun after recorder integrity fix (APG hook + task0 placeholder).
# Six instrumented 30ep seed0 identity canary cells: P0/P3 x {B0-H6WEIGHT,C016,C017}.
set -u
R=/data/hxz/fsccl74_h6_autoresearch
REPO="$R/repo_r330_v3"
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$R/runs/_logs"
cd "$REPO" || exit 1

run_h6() {  # gpu proto variant
  g=$1; pr=$2; v=$3
  root="$R/runs/R330_H6_${v}_${pr}_s0b"
  dump="$root/tals"
  mkdir -p "$root" "$dump"
  log="$R/runs/_logs/gpu${g}_r330_stage1b_${v}_${pr}_s0.log"
  echo "[R330_STAGE1B $(date -Is)] START gpu=$g $v $pr s0 dump=$dump" >> "$R/runs/_logs/cycle12b_r330.log"
  GLIA_TALS_DUMP_DIR="$dump" "$PY" fsccl74/run_h6_reset.py \
    --arm H6-RESET --lossnorm off --h6-variant "$v" --nepochs 30 \
    --seed 0 --protocol "$pr" --tag "R330V2S30${v}${pr}" \
    --gpu "$g" --run-root "$root" >> "$log" 2>&1
  rc=$?
  echo "[R330_STAGE1B $(date -Is)] END rc=$rc gpu=$g $v $pr s0" >> "$R/runs/_logs/cycle12b_r330.log"
}

run_b0() {  # gpu proto
  g=$1; pr=$2
  root="$R/runs/R330_B0H6WEIGHT_${pr}_s0b"
  dump="$root/tals"
  mkdir -p "$root" "$dump"
  log="$R/runs/_logs/gpu${g}_r330_stage1b_B0H6WEIGHT_${pr}_s0.log"
  echo "[R330_STAGE1B $(date -Is)] START gpu=$g B0-H6WEIGHT $pr s0 dump=$dump" >> "$R/runs/_logs/cycle12b_r330.log"
  GLIA_TALS_DUMP_DIR="$dump" "$PY" fsccl74/run_b0_official.py \
    --arm B0-H6WEIGHT --nepochs 30 --seed 0 --protocol "$pr" \
    --gpu "$g" --run-root "$root" --tag "R330V2S30B0${pr}" >> "$log" 2>&1
  rc=$?
  echo "[R330_STAGE1B $(date -Is)] END rc=$rc gpu=$g B0-H6WEIGHT $pr s0" >> "$R/runs/_logs/cycle12b_r330.log"
}

run_b0 1 P0 &
run_h6 3 P0 C016 &
run_h6 4 P0 C017 &
run_b0 5 P3 &
run_h6 6 P3 C016 &
run_h6 7 P3 C017 &
wait
echo "[R330_STAGE1B $(date -Is)] ALL_DONE" >> "$R/runs/_logs/cycle12b_r330.log"
