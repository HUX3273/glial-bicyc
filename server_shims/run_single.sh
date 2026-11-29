#!/usr/bin/env bash
# Run one R1-S cell on one GPU.  Usage:
#   ARM=B0 SEED=1994 GPU=3 bash run_single.sh
# Preflight is skipped because the matrix launcher already ran it.
set -euo pipefail
cd /data/hxz/official_repro/BiCyc_btapg_r1s

: "${ARM:?ARM is required}"
: "${SEED:?SEED is required}"
: "${GPU:?GPU is required}"

export STAGE=R1S
export TRACK=server
export ACCEPT_OBSERVED_RESNET18=1
export SKIP_PREFLIGHT=1
export GPU_IDS="$GPU"
export SEEDS="$SEED"
export ARMS="$ARM"
export PYTHON_BIN=/home/hxz/miniconda3/envs/jittor_env/bin/python
export RUN_PYTHONPATH=shims:src
export RUN_LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib

exec bash scripts/run_btapg_round1.sh
