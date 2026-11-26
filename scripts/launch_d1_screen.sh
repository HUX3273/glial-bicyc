#!/bin/bash
# Stage 2 (Brain 2026-11-26): old-space independent mask screen, 30ep / 10 task / seed 1993.
#   d1_30_s1993      : shared=0 -> M_D from ca_old/core/bridge (independent old-space mask)
#   null_30_s1993    : shared=1, GLIA=A lambda_A=0 -> must be bitwise identical to P0
# P0 (p0_30_s1993, 55.122/41.530) is reused: its code path is untouched by the fix,
# and the 2-task smoke proves GLIA_GLIAL=off is bitwise unchanged.
set -u
R=/data/hxz/official_repro
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
mkdir -p $R/BiCyc/results_d1 $R/astro_logs
cd $R

COMMON="--approach bicyc_lebt --datasets cifar100_icarl --num-tasks 10 --nc-first-task 10 \
--nepochs 30 --batch-size 256 --criterion ce --classifier bayes --S 64 --lamb 1 \
--lr 0.1 --weight-decay 5e-4 --normalize --rotation --distillation projected_bi \
--lambda-bi 1 --lambda-cycle 2 --pair-preserve --lambda-pair 0.05 --use-test-as-val \
--seed 1993"

CUDA_VISIBLE_DEVICES=2 BICYC_SRC=$R/BiCyc/src \
  GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LAMBDA_BI=1 GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=1 GLIA_GLIAL=off \
  setsid $PY run_lebt_plugin.py $COMMON --exp-name d1_30_s1993 \
  --results-path $R/BiCyc/results_d1/ > $R/astro_logs/d1_30_s1993.log 2>&1 < /dev/null &
echo "[launch] d1_30_s1993 gpu=2 pid=$!"

CUDA_VISIBLE_DEVICES=3 BICYC_SRC=$R/BiCyc/src \
  GLIA_VAR=lebt GLIA_LEBT_SHARED=1 GLIA_LAMBDA_BI=1 GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=1 \
  GLIA_GLIAL=A GLIA_GLIAL_LAMBDA_A=0.0 GLIA_DIAG_PATH=$R/astro_logs/null_30_s1993.diag.jsonl \
  setsid $PY run_lebt_plugin.py $COMMON --exp-name null_30_s1993 \
  --results-path $R/BiCyc/results_d1/ > $R/astro_logs/null_30_s1993.log 2>&1 < /dev/null &
echo "[launch] null_30_s1993 gpu=3 pid=$!"
