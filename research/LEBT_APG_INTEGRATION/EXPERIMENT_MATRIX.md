# R1-S3 Experiment Matrix

All formal runs: 30 epochs/task, 10 tasks, batch 256, seeds 1993/1994, server
crop+flip track, same CIFAR-100 split, same official logger and `acc_tag`
evaluator.

## Formal arms

| ID | approach | APG mode | β | LEBT | role |
|---|---|---|---:|---|---|
| C0 | `bicyc` | off | – | no | baseline; reused from R1-S B0 only if exact |
| C1 | `bicyc_lebt` | off | – | yes | LEBT plasticity reference; rerun on R1-S3 worktree |
| C2b1 | `bicyc_apg` | plastic | 1 | no | weak APG stability |
| C2b3 | `bicyc_apg` | plastic | 3 | no | stronger APG stability |
| C3b1 | `bicyc_lebt_apg` | transport-aware | 1 | yes | main candidate |
| C3b3 | `bicyc_lebt_apg` | transport-aware | 3 | yes | main candidate, stronger |
| C4b1 | `bicyc_lebt_apg` | isotropic | 1 | yes | dose control for C3b1 |
| C4b3 | `bicyc_lebt_apg` | isotropic | 3 | yes | dose control for C3b3 |
| C5b1 | `bicyc_lebt_apg` | naive | 1 | yes | channel-separation diagnostic |

`C4` matching: `||P_iso||_F = ||P||_F`; actual CE-gradient ratio reported as
audit. `C5` additionally routes the adapter transport update; C3/C4 do not.

## Test-only arms (not in the formal table)

| ID | purpose |
|---|---|
| C1off | `bicyc_lebt_apg --apg-mode off` vs C1; APG-off equivalence |
| C2base | `bicyc_lebt_apg` + `GLIA_VAR=base --apg-mode plastic` vs C2b1; LEBT-off equivalence |

## Run counts

- Smoke: 7 runs, seed 1993, 2 tasks, GPUs 2–5; plus a separate 2-task C5b1
  smoke on GPU 0 in `smoke_c5/`.
- Formal: 8 new configurations × 2 seeds = 16 runs, plus C0 reused from R1-S
  (9 table rows × 2 seeds). The launcher is running
  `ARMS="C1 C2b1 C2b3 C3b1 C3b3 C4b1 C4b3 C5b1"`; C0 is not rerun because the
  formal table uses the R1-S B0 run at the same archived protocol and its
  two-task smoke values match (88.1 first-task accuracy, 65.0 second-task
  `A_last`).
- Expected wall time with 4 healthy GPUs: ~3–4 h including data loading and
  evaluation.
- Third seed / 200 ep: only after Gate A; not launched in this round.

## Launcher

`scripts/run_lebt_apg_round1.sh`

```
STAGE=R1S3 SEEDS="1993 1994" \
ARMS="C1 C2b1 C2b3 C3b1 C3b3 C4b1 C4b3 C5b1" \
GPU_IDS="2 3 4 5" TRACK=server \
PYTHON_BIN=/home/hxz/miniconda3/envs/jittor_env/bin/python \
RUN_PYTHONPATH=shims:src \
RUN_LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
bash scripts/run_lebt_apg_round1.sh
```

GPU 0 is excluded because R1-S recorded two full-load
`CUDA error: an illegal instruction was encountered` failures there.
