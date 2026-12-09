# FSCCL-74 — Implicit Update-State Memory (IUSM) 10ep Pilot

**Date:** 2026-12-09  
**Stage:** 10ep only  
**Verdict:** **PASS_10EP**  
**Next:** same mechanism, paired 30ep validation — **not started in this round** (execution boundary explicitly forbids 30ep/200ep).

---

## 1. Question

Does carrying the H6 backbone's SGD optimizer state across task boundaries improve real CIFAR-100 B0-Inc10 continual-learning metrics, without any explicit damage proxy, controller, old-sample replay, or extra hyper-parameter?

Only one mechanism change was made:

- `H6-RESET`: exact H6_eff; optimizer state is discarded at every task boundary.
- `H6-IUSM`: exact H6_eff; backbone momentum buffers are restored into the new optimizer at each task boundary.

Classifier heads, criterion, distiller, adapter and scheduler state are not carried. The optimizer class, learning rate, momentum, weight decay and schedule are unchanged.

Code identity: `76a4f5eed7e73c8bbc16b001fcd32f20dfa2b4af` on branch `fsccl74-iusm`. All six runs recorded the same `runtime_commit`. The shared source manifest contains 134 files with hash `ce6ec23fac515f72a1cb63bdb9a10c5c8d0ef339239b18e84e016587b3f04c5e`. Baseline `run_config_hash=c97379ecb865...`; candidate `run_config_hash=b5aa234e6b05...`; base H6_eff config hash `2d93f81d692d...`.

## 2. Main result

Six completed runs, seeds 0/1/2, 10ep, official `acc_tag`, strict exemplar-free.

| Arm | A_last (mean ± sd) | A_inc (mean ± sd) | Forget (mean ± sd) |
|---|---:|---:|---:|
| H6-RESET | **19.013 ± 0.553** | **27.663 ± 0.533** | **8.650 ± 0.085** |
| H6-IUSM | **19.410 ± 0.365** | **27.873 ± 0.520** | **8.463 ± 0.188** |
| Δ (IUSM − RESET) | **+0.397** | **+0.210** | **−0.187** |

Paired seeds:

| Seed | ΔA_last | ΔA_inc | ΔForget |
|---|---:|---:|---:|
| 0 | +0.210 | +0.340 | +0.130 |
| 1 | +0.290 | +0.100 | −0.190 |
| 2 | +0.690 | +0.190 | −0.500 |

All pre-registered criteria pass:

- `A_last` three-seed mean improves: **yes**.
- `A_inc` three-seed mean improves: **yes**.
- `Forget` does not worsen: **yes**.
- At least 2/3 paired seeds improve `A_last`: **3/3**.
- No obvious local catastrophe: per-task final delta range **−0.07 to +0.87**; only task 0 is marginally negative (−0.07).
- Same source commit for all six completed runs: **yes**.

The improvement is real but **small**: +0.397 points in `A_last`. Against the historical two-seed H6 10ep mean (A_last 19.395, A_inc 28.015, Forget 8.620), IUSM is +0.015 `A_last`, **−0.142 `A_inc`**, and −0.157 `Forget`. The three-seed gate passes because the new seed-2 baseline is lower; this is not a clean improvement over the old two-seed H6 on every metric. The 30ep paired stage remains necessary, and the result must not be presented as a strong gain.

## 3. Per-task behaviour

Mean final accuracy delta (IUSM − RESET), tasks 0–9:

`−0.07, +0.10, +0.40, +0.00, +0.80, +0.60, +0.10, +0.87, +0.60, +0.57`

Mean diagonal (`A_inc` per task) delta:

`0.00, −0.07, 0.00, +0.37, +0.47, +0.10, +0.60, −0.17, +0.23, +0.57`

The candidate does not buy its final mean by sacrificing one old task. The largest single-task final regression is 0.07 points on task 0; gains are concentrated on tasks 4–9. Task 7 has a small diagonal regression (−0.17) while its final accuracy improves (+0.87), which is consistent with better retention rather than better initial fitting.

## 4. Official BiCyC context

Only a **single-seed** official B0 10ep run exists in the archive, so this is a directional check, not a three-seed official comparison.

| | A_last | A_inc |
|---|---:|---:|
| Official B0 s0 | 17.22 | 26.90 |
| H6-RESET s0 | 19.25 | 27.78 |
| H6-IUSM s0 | 19.46 | 28.12 |

H6 s0 has a per-task final-accuracy advantage over official B0 on 8 of 10 tasks. IUSM preserves that advantage on **8/8** of those tasks. Task 9 is the known exception: official 15.7, H6 14.3, IUSM 14.2. No official 3-seed 10ep baseline is available, so no 3-seed official claim is made.

## 5. Optimizer-state lifecycle audit

For every IUSM seed:

- 10 task-end saves, 9 task-start restores, plus one `restore_skipped` at task 0.
- 62 backbone parameters / 62 momentum tensors carried per boundary.
- Optimizer total: 72 parameters; the other 10 parameters belong to criterion/distiller/adapter and are deliberately excluded.
- Every restore checksum equals the saved checksum.
- Every state file exists; the restored state is keyed by stable parameter name, not by Python `id` or cross-optimizer indices.
- State tensors are float32, matching the H6 ResNet.
- `lr`, `momentum`, `weight_decay` and scheduler lifecycle remain H6's own; only momentum buffers are carried.

Example parameter names: `conv1.weight`, `layer1.0.conv1.weight`, `layer4.1.bn2.weight`, `bottleneck.weight`.

## 6. Reproduction and implementation

- `H6-RESET` seeds 0 and 1 reproduce the archived H6 10ep runs **exactly** (max absolute per-task final difference = 0.0000). Seed 2 was newly run because no archived H6 10ep seed 2 exists.
- `H6-IUSM` is implemented in the new sibling module `src/approach/bicyc_iusm.py`; no H6 file was modified.
- The dedicated runner is `fsccl74/run_iusm.py`; it uses the Stage-1C frozen H6_eff config (`apply_policy61`) and official `acc_tag` evaluation.
- No old-task images, no replay, no probe, no damage proxy, no controller, no extra hyper-parameter.

### Pre-fix incident

The first IUSM attempt failed before training with:

`AttributeError: 'ResNet' object has no attribute 'model'`

The H6 backbone is stored directly as `self.model` (a ResNet), not nested under `self.model.model`. The fix resolves the backbone module explicitly and supports both layouts. All six formal runs use the fixed commit. The failed pre-fix directories are preserved under `runs_fsccl74/iusm_10ep/failed_pre_fix/`; they were not silently deleted or counted.

### Audit note

`run_iusm.py` writes `requested_config.json` before calling `apply_policy61()`, and `apply_policy61()` overwrites that file with the empty mechanism object. Therefore `requested_config.json` is empty in the run directories. `effective_config.json` is the complete, canonical frozen H6_eff configuration and is the file used for identity. This is an artifact-plumbing issue, not a training change.

## 7. Decision

**PASS_10EP.** The implementation is valid, the state transfer is real, and the candidate clears the pre-registered 10ep gate.

Do **not** claim 200ep success. Do **not** tune this implementation. The next stage is the same-mechanism paired 30ep experiment, which is **not started** here because this round's execution boundary forbids 30ep/200ep.

## 8. Artifacts

Server analysis root: `/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl74_iusm_10ep_20261209`

- `RUNS.csv` — six runs and their summary hashes.
- `PAIRED.csv` — seed-paired deltas.
- `PER_TASK.csv` — per-task final and diagonal differences.
- `PER_SEED_TASK.csv` — 60-row long table: every arm/seed/task final and diagonal accuracy.
- `OFFICIAL_S0.csv` — official B0 s0 context and H6/IUSM per-task comparison.
- `GATE.json` — full criteria, lifecycle audit and verdict.
- `summary.json` — machine-readable summary.
- `fig_arms.png`, `fig_per_task_delta.png`.
- Run evidence: `RESULTS/RUN_20261209/fsccl74_artifacts.tgz` — a 159-entry mirror of the six run directories (configs, logs, `acc_tag`, summary, runtime identity, IUSM audit); optimizer state tensor files intentionally excluded. Full state files remain on the server.
