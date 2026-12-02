#!/bin/bash
set -e
cd /data/hxz/official_repro/BiCyc_r1fullE
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
rm -rf /tmp/r1f_smoke
$PY scripts/diag_dual/run_r1fullE.py --arm T0 --seed 0 --nepochs 1 --num-tasks 2 --gpu 6 \
  --results-root /tmp/r1f_smoke \
  --env-override '{"GLIA_TEACHER_BN_ADAPT":"1","GLIA_TEACHER_BN_PATH":"/tmp/r1f_smoke/teacher_bn/smoke.jsonl","GLIA_GRAD_DECOMP_PATH":"/tmp/r1f_smoke/grad_decomp/smoke.jsonl"}'
echo "SMOKE_RC=$?"
echo "--- stdout tail ---"
tail -25 /tmp/r1f_smoke/logs/R1E1_T0_s0.stdout.log
echo "--- teacher bn ---"
cat /tmp/r1f_smoke/teacher_bn/smoke.jsonl 2>/dev/null || echo missing
echo "--- grad decomp (first 2) ---"
head -2 /tmp/r1f_smoke/grad_decomp/smoke.jsonl 2>/dev/null || echo missing
