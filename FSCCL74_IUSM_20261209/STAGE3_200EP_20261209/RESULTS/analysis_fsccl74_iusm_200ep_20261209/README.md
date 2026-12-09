# FSCCL-74 Stage 3 — IUSM 200ep Paired Validation

**Gate A:** `BENCHMARK_ADVANTAGE` (H6_eff/IUSM whole-config vs Official BiCyC B0; observational, `strict_same_hyperparameters=false`)  
**Gate B:** `NO-GO_200EP` (IUSM vs same-seed H6-RESET; 62 backbone momentum buffers only)  
**Scope:** CIFAR-100 B0-Inc10, strict exemplar-free, 10 tasks × 200 epochs, seeds 0/1/2, official `acc_tag`, 6 formal runs.

## Contents

- `summary.md` — full report with both gates, per-seed deltas, per-task matrix, lifecycle and identity audit.
- `GATE.json` / `summary.json` — machine-readable verdicts and metrics.
- `GATE_PREREGISTRATION.md` / `.json` / `.SHA256` — criteria locked before any completed 200ep summary.
- `PER_SEED.csv`, `PER_SEED_TASK.csv`, `PAIRED_DELTA.csv`, `PER_TASK.csv`
- `OFFICIAL_COMPARISON.csv`, `HISTORICAL_H6_COMPARISON.csv`, `ACC_TAG_MANIFEST.csv`
- `IUSM_SAVE_RESTORE.csv`, `STATE_CHECKSUMS.csv`, `RESET_STATE_AUDIT.csv`
- `fig_metrics.png`, `fig_per_task.png`, `fig_paired_delta.png`, `fig_stability_plasticity.png`
- `SHA256SUMS` — final evidence manifest.

## Quick result

| Arm | A_last | A_inc | Forget | cur9 |
|---|---:|---:|---:|---:|
| Official B0 (5 seeds) | 52.066 | 66.854 | 16.431 | 60.680 |
| H6-RESET | 53.317 | 67.593 | 15.863 | 59.067 |
| H6-IUSM | 53.423 | 67.593 | 15.744 | 59.267 |
| IUSM − RESET | 0.107 | -0.000 | -0.119 | 0.200 |

Gate A and Gate B are deliberately separate. See `summary.md` for the full caveats (official 5 vs candidate 3 seeds; official hyperparameters differ; official A_inc task-book conflict; historical H6 JSON vs `acc_tag` discrepancy; IUSM s2 rerun2 provenance).
