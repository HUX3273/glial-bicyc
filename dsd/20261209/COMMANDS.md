# FSCCL-DSD Gate 0 — Execution Commands

All commands run on the Linux GPU host as user `hxz`.  
Working directory:

`/data/hxz/official_repro/BiCyc_official30_v1/fsccl_dsd_gate0_20261209`

Environment:

```bash
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:$LD_LIBRARY_PATH
export CUDA_VISIBLE_DEVICES=1
PY=/home/hxz/miniconda3/envs/jittor_env/bin/python
```

## 1. Identity verification (already passed)

```bash
$PY code/verify_identity.py > logs/identity.log 2>&1
echo EXIT=$?
```

Result: `RUNTIME_IDENTITY.json` status `PROCEED`, errors `0`.

## 2. DSD extraction

This step is forward-only over current-task train inputs. It performs no optimizer
step, no adapter reconstruction, and no old-task image forward.

```bash
$PY code/dsd_gate0.py > logs/extraction.log 2>&1
echo EXIT=$?
```

Expected output: `results/DSD_ALL.csv` with 405 rows (135 cells × epochs 10/20/50)
and `results/DSD_ALL_30EP.csv` with 135 separate rows.

The extraction logs task-level lines and a final `[done]` line.

## 3. Statistics and pre-registered gate

```bash
$PY code/aggregate_dsd.py > logs/aggregation.log 2>&1
echo EXIT=$?
```

Produces `results/GATE_SUMMARY.json`, all held-out tables, bootstrap tables,
and the final `NO-GO` verdict.

## 4. Final file-level audit

```bash
$PY code/final_audit.py > logs/final_audit_stdout.log 2> logs/final_audit_stderr.log
echo EXIT=$?
```

Result: `FINAL_AUDIT.json` status `PROCEED`, errors empty.

## 5. Figures

```bash
$PY code/make_figures.py > logs/figures.log 2>&1
echo EXIT=$?
```

## 6. Checksums

```bash
find . -path './.git' -prune -o -path '*/__pycache__' -prune -o \
  -name 'SHA256SUMS' -prune -o -type f -print0 \
  | sort -z | xargs -0 sha256sum > SHA256SUMS
```

Verify:

```bash
sha256sum -c SHA256SUMS
```

## Note on data access

The extraction constructs the official task loaders and accesses only
`loaders[seed][0][new_task].dataset` for each current task. It does not iterate
old-task train/validation/test loaders. The old-task margin target is inherited
from the existing Stage A-2 `offline_readout.json`; it is not recomputed.
