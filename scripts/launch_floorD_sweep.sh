#!/bin/bash
# Stage 4 (single factor): is the D-direction transport UNDER-powered?
# D1 (shared=0) kept floor_D at 0.15, i.e. non-consolidated directions pass only 15%
# of the residual. Sweep floor_D upward; everything else identical to D1.
set -u
R=/data/hxz/official_repro
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:${LD_LIBRARY_PATH:-}
mkdir -p $R/BiCyc/results_d1 $R/astro_logs
cd $R

COMMON="--approach bicyc_lebt --datasets cifar100_icarl --num-tasks 10 --nc-first-task 10 \
--nepochs 30 --batch-size 256 --criterion ce --classifier bayes --S 64 --lamb 1 \
--lr 0.1 --weight-decay 5e-4 --normalize --rotation --distillation projected_bi \
--lambda-bi 1 --lambda-cycle 2 --pair-preserve --lambda-pair 0.05 --use-test-as-val --seed 1993"

i=0
for fd in 0.35 0.55 0.75; do
  g=$((2 + i)); i=$((i + 1))
  tag=d1fd${fd/./}_30_s1993
  CUDA_VISIBLE_DEVICES=$g BICYC_SRC=$R/BiCyc/src \
    GLIA_VAR=lebt GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=$fd GLIA_LAMBDA_BI=1 \
    GLIA_LEBT_R1=off GLIA_LEBT_SHADOW=1 GLIA_GLIAL=off \
    setsid $PY run_lebt_plugin.py $COMMON --exp-name $tag \
    --results-path $R/BiCyc/results_d1/ > $R/astro_logs/$tag.log 2>&1 < /dev/null &
  echo "[launch] $tag floor_D=$fd gpu=$g pid=$!"
done
