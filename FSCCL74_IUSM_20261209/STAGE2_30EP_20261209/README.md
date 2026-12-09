# FSCCL-74 Stage 2 — IUSM 30ep Paired Validation

**Verdict:** `IUSM_INCREMENTAL_GATE = NO-GO_30EP`; `BENCHMARK_REFERENCE = BENCHMARK_REFERENCE_ADVANTAGE` (H6_eff/IUSM whole-config vs official B0, observational). 200ep is separately authorized by Brain with the RESET arm retained.  
**Scope:** CIFAR-100 B0-Inc10, strict exemplar-free, 10 tasks × 30 epochs, seeds 0/1/2, official `acc_tag`.  
**Mechanism:** transfer only the 62 H6 ResNet backbone SGD momentum buffers across task boundaries; no loss, hyperparameter, data, probe, or H6 architecture change.

## Contents

- `summary.md` — main report, pre-registered gate, six-run table, per-task matrix, official BiCyc B0 30ep same-seed reference, historical H6 30ep comparison, lifecycle audit, and final verdict.
- `RUN_PROVENANCE.md` — commit/config identity, PIDs/GPUs, pre-start failures, GPU0→GPU1 restart provenance.
- `COMMANDS.md` — exact server commands used for the six runs, restart, aggregation, and checks.
- `code/CODE_DIFF_76a4f5e_to_e7b2946.patch` — only change from the 10ep implementation: `summary["stage"]` derives from `--nepochs`.
- `code/run_iusm_30ep.py` — exact 30ep runner at `e7b2946`; `bicyc_iusm.py` is unchanged from PR #26.
- `code/aggregate_iusm_30ep.py` — 30ep aggregator with official B0 and historical H6 comparison.
- `code/launch_iusm_30ep.sh` — launcher (note: formal s2 was moved to GPU1; see provenance).
- `controls/h6eff_30ep_per_seed_results.json` — archived H6 30ep per-seed source.
- `controls/official_b0_30ep/` — archived official BiCyC B0 30ep `acc_tag` and `_meta` files for seeds 0/1/2.
- `RESULTS/analysis_fsccl74_iusm_30ep_20261209/` — `RUNS.csv`, `PAIRED.csv`, `PER_TASK.csv`, `PER_SEED_TASK.csv`, `HISTORICAL_H6.csv`, `HISTORICAL_PER_TASK.csv`, `OFFICIAL_B0_30EP.csv`, `OFFICIAL_PER_TASK.csv`, `OFFICIAL_COMPARISON.csv`, `OFFICIAL_B0_30EP.json`, `GATE.json`, `summary.json`, figures and `SHA256SUMS`.
- `RESULTS/RUN_20261209/fsccl74_iusm_30ep_artifacts.tgz` — 212-entry mirror of formal run directories' non-state files and pre-start failure evidence; `iusm_states/*.pt` and model checkpoints are excluded and remain on the server.
- `RESULTS/RUN_20261209/fsccl74_iusm_30ep_analysis.tgz` — packaged analysis directory.

## Quick result

| Arm | A_last | A_inc | Forget |
|---|---:|---:|---:|
| H6-RESET | 34.5033 | 43.2467 | 8.7433 |
| H6-IUSM | 34.5033 | 43.3500 | 8.8467 |
| Δ (IUSM − RESET) | **+0.0000** | **+0.1033** | **+0.1033（worse）** |
| Official BiCyc B0 30ep | 33.4600 | 42.3000 | 8.8400 |
| IUSM − Official B0 | **+1.0433** | **+1.0500** | **+0.0067** |

A_last mean is exactly tied with H6-RESET; only 1/3 paired seeds improves A_last (s0 −0.18, s1 −0.14, s2 +0.32); Forget worsens. Three of five pre-registered criteria fail, so the IUSM incremental verdict is **NO-GO_30EP**, not mixed. This does not change the separate benchmark observation below.

| Verdict object | Result |
|---|---|
| IUSM vs H6-RESET | `NO-GO_30EP` |
| H6_eff/IUSM whole-config vs official B0 | `BENCHMARK_REFERENCE_ADVANTAGE` |
| H6_eff long-term | `PENDING_200EP` |

Against the official BiCyc B0 30ep reference (same data/task/epoch/eval/seeds, but official code and official hyperparameters), both H6-RESET and H6-IUSM are higher on A_last and A_inc; IUSM's Forget is essentially tied (+0.0067). This is an observed difference between the whole H6_eff configuration and the official B0 configuration, not an IUSM gain over H6; because hyperparameters differ, it is not a clean mechanism ablation. The 200ep authorization is separate and keeps the RESET arm; it does not pre-judge GO.

## Source identity

- Code branch: `fsccl74-iusm-30ep`
- Code PR: `https://github.com/HUX3273/glial-bicyc/pull/27` (stacked on #26; 1 file / +1 / −1)
- Formal run commit: `e7b2946509eefe699e0246096dbd840a49a40476`
- 10ep parent: `76a4f5eed7e73c8bbc16b001fcd32f20dfa2b4af`
- Base config hash: `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`
- Baseline run config: `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6`
- Candidate run config: `b5aa234e6b051474e2efc50797964a34142aad946645e7934e979e13556675db`
- Source manifest: `ae5bb09585d86bb17f338f9320c492110e66277225a5f40c9a46362ae9fe18e5`, 134 files
- All six formal runs: `COMPLETED`, same commit.

## Audit notes

1. `requested_config.json` is empty in all six runs because Stage-1C `apply_policy61()` overwrote it; `effective_config.json` / `env.json` / `runtime_identity.json` carry the authoritative config. `GLIA_IUSM=1` is visible in `env.json` and `runtime_identity.json` for candidates.
2. Historical H6 30ep is reproduced exactly by H6-RESET: all three seeds and all three metrics match, max absolute difference 0.0. The historical comparison is therefore the same clean pairing, not an approximate control.
3. H6-IUSM s2 was originally assigned GPU 0; the run was stopped after about 2 minutes due to the known GPU-0 >1h prohibition, preserved under `failed_pre_gpu0_restart/`, and relaunched on GPU 1 with the same code/config/seed. The formal s2 is the GPU-1 run.
4. The first shell-level launch failure (`failed_pre_relaunch/`) is preserved; it never produced a complete acc_tag and is excluded from formal results.
