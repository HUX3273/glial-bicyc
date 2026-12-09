# H-TSI execution commands

The analysis was run on the lab server, GPU 1, forward-only. No training or optimizer step was executed.

```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl_transport_support_identifiability_20261209
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:$LD_LIBRARY_PATH
export CUDA_VISIBLE_DEVICES=1

cd "$ROOT"

# 1. Identity audit, support geometry, and damage alignment.
"$PY" code/htsi_analysis.py --out "$ROOT" \
  > logs/build_stdout.txt 2> logs/build_stderr.txt
echo $? > logs/build_exit.txt

# 2. Held-out statistics and pre-registered gate.
"$PY" code/htsi_stats.py --out "$ROOT" \
  > logs/stats_stdout.txt 2> logs/stats_stderr.txt
echo $? > logs/stats_exit.txt
```

Artifact checksum generation:

```bash
cd "$ROOT"
find . -type f \
  ! -name SHA256SUMS \
  ! -path './code/__pycache__/*' \
  -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
```

Notes:

- `stageA2_ckpt200` and `stageA2_ckpt30` are read from
  `/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/`.
- The taskbook path with the extra `autoresearch/adaptive50/` prefix does not
  exist; the resolution is recorded in `identity_manifest.json`.
- The primary support cloud is one deterministic augmented pass of the official
  train transform on the current-task train split. The clean eval-transform
  sensitivity pass uses the same split.
- No adapter was trained or reconstructed. The Stage A-2 checkpoints contain no
  adapter state.
