#!/bin/bash
# Controller-fix A/B smoke (2026-11-26, after Brain's coordinate-system finding).
# Three 2-task / 30ep runs, GLIA_GLIAL=off or the fixed true-null:
#   smoke_off_new  : fixed controller, GLIAL=off          (expect == old, off path untouched)
#   smoke_off_old  : pre-fix controller (3668a1e2), off    (reference)
#   smoke_null_new : fixed controller, GLIA=A lambda_A=0   (expect bitwise == smoke_off_new)
set -u
R=/data/hxz/official_repro
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
mkdir -p $R/BiCyc/results_smoke_fix $R/astro_logs
cd $R

COMMON="--approach bicyc_lebt --datasets cifar100_icarl --num-tasks 10 --nc-first-task 10 \
--nepochs 30 --batch-size 256 --criterion ce --classifier bayes --S 64 --lamb 1 \
--lr 0.1 --weight-decay 5e-4 --normalize --rotation --distillation projected_bi \
--lambda-bi 1 --lambda-cycle 2 --pair-preserve --lambda-pair 0.05 --use-test-as-val \
--seed 1993 --stop-at-task 2"

CUDA_VISIBLE_DEVICES=2 BICYC_SRC=$R/BiCyc/src \
  GLIA_VAR=lebt GLIA_LEBT_SHARED=1 GLIA_LAMBDA_BI=1 GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=1 GLIA_GLIAL=off \
  setsid $PY run_lebt_plugin.py $COMMON --exp-name smoke_off_new \
  --results-path $R/BiCyc/results_smoke_fix/ > $R/astro_logs/smoke_off_new.log 2>&1 < /dev/null &
echo "[launch] smoke_off_new gpu=2 pid=$!"

CUDA_VISIBLE_DEVICES=3 BICYC_SRC=$R/BiCyc/src_oldctrl \
  GLIA_VAR=lebt GLIA_LEBT_SHARED=1 GLIA_LAMBDA_BI=1 GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=1 GLIA_GLIAL=off \
  setsid $PY run_lebt_plugin.py $COMMON --exp-name smoke_off_old \
  --results-path $R/BiCyc/results_smoke_fix/ > $R/astro_logs/smoke_off_old.log 2>&1 < /dev/null &
echo "[launch] smoke_off_old gpu=3 pid=$!"

CUDA_VISIBLE_DEVICES=4 BICYC_SRC=$R/BiCyc/src \
  GLIA_VAR=lebt GLIA_LEBT_SHARED=1 GLIA_LAMBDA_BI=1 GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=1 \
  GLIA_GLIAL=A GLIA_GLIAL_LAMBDA_A=0.0 \
  setsid $PY run_lebt_plugin.py $COMMON --exp-name smoke_null_new \
  --results-path $R/BiCyc/results_smoke_fix/ > $R/astro_logs/smoke_null_new.log 2>&1 < /dev/null &
echo "[launch] smoke_null_new gpu=4 pid=$!"
