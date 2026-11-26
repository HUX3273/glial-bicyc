#!/bin/bash
# Stage 3: D1 (shared=0, independent old-space mask) at 200ep, both seeds, with per-task
# checkpoints (--save-models -> models/task{t}.ckpt) so a second evaluator can re-score.
# Only launch after the 30ep screen passes Brain's criterion.
set -u
R=/data/hxz/official_repro
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
mkdir -p $R/BiCyc/results_d1 $R/astro_logs
cd $R

COMMON="--approach bicyc_lebt --datasets cifar100_icarl --num-tasks 10 --nc-first-task 10 \
--nepochs 200 --batch-size 256 --criterion ce --classifier bayes --S 64 --lamb 1 \
--lr 0.1 --weight-decay 5e-4 --normalize --rotation --distillation projected_bi \
--lambda-bi 1 --lambda-cycle 2 --pair-preserve --lambda-pair 0.05 --use-test-as-val \
--save-models"

# usage: bash launch_d1_200.sh [floor_D]   (default 0.05, the 30ep screen winner)
FD=${1:-0.05}
FDTAG=${FD/./}
for s in 1993 1994; do
  g=$(( s == 1993 ? 2 : 3 ))
  tag=d1fd${FDTAG}_200_s$s
  CUDA_VISIBLE_DEVICES=$g BICYC_SRC=$R/BiCyc/src \
    GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=$FD GLIA_LAMBDA_BI=1 \
    GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=1 GLIA_GLIAL=off \
    setsid $PY run_lebt_plugin.py $COMMON --seed $s --exp-name $tag \
    --results-path $R/BiCyc/results_d1/ > $R/astro_logs/$tag.log 2>&1 < /dev/null &
  echo "[launch] $tag floor_D=$FD gpu=$g pid=$!"
done
