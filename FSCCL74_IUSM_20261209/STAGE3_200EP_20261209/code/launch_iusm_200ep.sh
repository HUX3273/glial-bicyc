#!/usr/bin/env bash
set -uo pipefail

cd /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python

export PYTHONPATH=src:fsccl61/pipeline
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
mkdir -p "$ROOT/logs"

launch() {
  local name="$1"
  shift
  nohup "$PY" fsccl74/run_iusm.py "$@" > "$ROOT/logs/${name}.log" 2>&1 &
  echo "${name}=$!" | tee -a "$ROOT/logs/pids.txt"
}

: > "$ROOT/logs/pids.txt"

# GPU 0 is excluded by project policy (unstable, no >1h training).
# GPU 2 is occupied by an external process; use 1/3/4/5/6/7.
launch H6-RESET_s0 --arm H6-RESET --seed 0 --gpu 1 --nepochs 200 --run-root "$ROOT" --tag fsccl74_200ep
launch H6-IUSM_s0  --arm H6-IUSM  --seed 0 --gpu 3 --nepochs 200 --run-root "$ROOT" --tag fsccl74_200ep
launch H6-RESET_s1 --arm H6-RESET --seed 1 --gpu 4 --nepochs 200 --run-root "$ROOT" --tag fsccl74_200ep
launch H6-IUSM_s1  --arm H6-IUSM  --seed 1 --gpu 5 --nepochs 200 --run-root "$ROOT" --tag fsccl74_200ep
launch H6-RESET_s2 --arm H6-RESET --seed 2 --gpu 6 --nepochs 200 --run-root "$ROOT" --tag fsccl74_200ep
launch H6-IUSM_s2  --arm H6-IUSM  --seed 2 --gpu 7 --nepochs 200 --run-root "$ROOT" --tag fsccl74_200ep
launch H6-IUSM_s2  --arm H6-IUSM  --seed 2 --gpu 7 --nepochs 200 --run-root "$ROOT" --tag fsccl74_200ep

sleep 2
cat "$ROOT/logs/pids.txt"