# FSCCL-74 — IUSM Evidence Index

**10ep verdict:** `PASS_10EP`  
**30ep verdict:** `IUSM_INCREMENTAL_GATE = NO-GO_30EP`；`BENCHMARK_REFERENCE = BENCHMARK_REFERENCE_ADVANTAGE`  
**200ep verdict:** `Gate A = BENCHMARK_ADVANTAGE`；`Gate B = NO-GO_200EP`；`H6_eff 长期配置 = PENDING_BRAIN_DECISION`

**Scope of this README:** the original 10ep pilot evidence. 30ep and 200ep are separate subdirectories and are not retroactively merged into the 10ep verdict.

## Stage index

- `STAGE2_30EP_20261209/` — 30ep six-run paired validation and official B0 reference; IUSM mechanism NO-GO, whole-config benchmark advantage separated.
- `STAGE3_200EP_20261209/` — 200ep six-run paired validation; Gate A benchmark advantage, Gate B NO-GO, full evidence and provenance.

## Contents

- `summary.md` — the main report, including the pre-registered gate, per-task table, official s0 context and audit caveats.
- `COMMANDS.md` — exact server commands and protocol.
- `CODE_DIFF.patch` — full code diff of the four new files against Stage-1C base `3955183`.
- `code/` — copies of the exact formal-run implementation plus the analysis aggregator. Formal runs used commit `76a4f5eed7e73c8bbc16b001fcd32f20dfa2b4af`.
- `controls/` — frozen Stage-1C config, archived H6 10ep summary and official B0 s0 `acc_tag`.
- `RESULTS/analysis_fsccl74_iusm_10ep_20261209/` — `RUNS.csv`, `PAIRED.csv`, `PER_TASK.csv`, `OFFICIAL_S0.csv`, `GATE.json`, `summary.json`, figures and `SHA256SUMS`.
- `RESULTS/RUN_20261209/fsccl74_artifacts.tgz` — 159-entry mirror of the six run directories' non-state files. Optimizer state tensors are intentionally excluded; the full `iusm_states/*.pt` files remain on the server.

## Source identity

- Code branch: `fsccl74-iusm`
- Formal run commit: `76a4f5eed7e73c8bbc16b001fcd32f20dfa2b4af`
- Base: `39551839304512364f7c60a84333333b8ea42dc5`
- All six formal runs report the same commit and `COMPLETED`.

## Quick result

| Arm | A_last | A_inc | Forget |
|---|---:|---:|---:|
| H6-RESET | 19.013 | 27.663 | 8.650 |
| H6-IUSM | 19.410 | 27.873 | 8.463 |
| Δ | +0.397 | +0.210 | −0.187 |

All four pre-registered criteria pass; 3/3 paired seeds improve `A_last`. `A_last` gain is small (+0.397), so this is a 10ep screen pass only.

## Known audit notes

1. `requested_config.json` is empty because `apply_policy61()` overwrote it after the runner wrote the request. `effective_config.json` is the complete frozen H6_eff config and was used for identity.
2. The first pre-fix IUSM launch failed with `AttributeError: 'ResNet' object has no attribute 'model'`. The fixed resolver is in `bicyc_iusm.py`; failed directories are preserved on the server under `failed_pre_fix/`.
3. Official BiCyC has only a single 10ep seed-0 run in the archive. The official comparison is therefore directional, not a 3-seed claim.
