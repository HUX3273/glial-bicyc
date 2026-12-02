#!/bin/bash
set -e
cd /data/hxz/official_repro/BiCyc_r1fullE
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
rm -rf /tmp/r1f_smoke_a /tmp/r1f_smoke_b
echo "=== A: BN adapt ON ==="
$PY scripts/diag_dual/run_r1fullE.py --arm T0 --seed 0 --nepochs 1 --num-tasks 2 --gpu 6 \
  --results-root /tmp/r1f_smoke_a \
  --env-override '{"GLIA_TEACHER_BN_ADAPT":"1","GLIA_TEACHER_BN_PATH":"/tmp/r1f_smoke_a/teacher_bn/x.jsonl","GLIA_GRAD_DECOMP_PATH":"/tmp/r1f_smoke_a/grad_decomp/x.jsonl"}'
cat /tmp/r1f_smoke_a/teacher_bn/x.jsonl
echo "=== B: BN adapt OFF (frozen) ==="
$PY scripts/diag_dual/run_r1fullE.py --arm T0 --seed 0 --nepochs 1 --num-tasks 2 --gpu 6 \
  --results-root /tmp/r1f_smoke_b \
  --env-override '{"GLIA_TEACHER_BN_PATH":"/tmp/r1f_smoke_b/teacher_bn/x.jsonl","GLIA_GRAD_DECOMP_PATH":"/tmp/r1f_smoke_b/grad_decomp/x.jsonl"}'
cat /tmp/r1f_smoke_b/teacher_bn/x.jsonl
echo "=== decompose sample (task1, first) ==="
head -1 /tmp/r1f_smoke_b/grad_decomp/x.jsonl
