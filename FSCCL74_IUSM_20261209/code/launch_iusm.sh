#!/usr/bin/env bash
set -euo pipefail
cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_10ep
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export PYTHONPATH=src:fsccl61/pipeline
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
mkdir -p "$ROOT/logs"
nohup "$PY" fsccl74/run_iusm.py --arm H6-RESET --seed 0 --gpu 3 --nepochs 10 --run-root "$ROOT" --tag fsccl74_10ep > "$ROOT/logs/H6-RESET_s0.log" 2>&1 &
echo "RESET_s0=$!"
nohup "$PY" fsccl74/run_iusm.py --arm H6-RESET --seed 1 --gpu 4 --nepochs 10 --run-root "$ROOT" --tag fsccl74_10ep > "$ROOT/logs/H6-RESET_s1.log" 2>&1 &
echo "RESET_s1=$!"
nohup "$PY" fsccl74/run_iusm.py --arm H6-RESET --seed 2 --gpu 5 --nepochs 10 --run-root "$ROOT" --tag fsccl74_10ep > "$ROOT/logs/H6-RESET_s2.log" 2>&1 &
echo "RESET_s2=$!"
nohup "$PY" fsccl74/run_iusm.py --arm H6-IUSM --seed 0 --gpu 6 --nepochs 10 --run-root "$ROOT" --tag fsccl74_10ep > "$ROOT/logs/H6-IUSM_s0.log" 2>&1 &
echo "IUSM_s0=$!"
nohup "$PY" fsccl74/run_iusm.py --arm H6-IUSM --seed 1 --gpu 7 --nepochs 10 --run-root "$ROOT" --tag fsccl74_10ep > "$ROOT/logs/H6-IUSM_s1.log" 2>&1 &
echo "IUSM_s1=$!"
nohup "$PY" fsccl74/run_iusm.py --arm H6-IUSM --seed 2 --gpu 0 --nepochs 10 --run-root "$ROOT" --tag fsccl74_10ep > "$ROOT/logs/H6-IUSM_s2.log" 2>&1 &
echo "IUSM_s2=$!"
