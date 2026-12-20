# R362 Executor Report — QMC-GC-DS 10ep Screen

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 code/identity checks passed. Stage 1 P0 passed all
four gates; P3 failed both `F_last` and 70% terminal coverage. Per taskbook, **stop and report**;
no tuning in place, no Stage 2 30ep run, no 200ep, no algorithm modification.

**Candidate branch:** `brain/r362-qmc-gc-decision-transport`, exact HEAD
`117a722c2a9de29a10d0d6d4fce9a71b251d11c9`, clean worktree. Server worktree:
`/data/hxz/fsccl74_h6_autoresearch/repo_r362`.

---

## Stage 0 — code and identity validation (no GPU)

- Targeted unit tests: `Ran 3 tests ... OK`.
- Full suite: `Ran 122 tests ... OK` (only pre-existing ResourceWarnings from an old file-read test).
- Effective variant config: `quadrature_state_mode=qmc_gaussian_closure`,
  `use_qmc_decision_transport_loss=True`, `use_continuous_gate=False`,
  `use_drift_refresh=False`. Runner defaults: `lambda_bi=2.95`, `margin_arm=off`,
  `a_support_probes=off`, `a_rmar=off`.
- Integration verified in both `_adapt_unrouted_quadrature()` and `_adapt_routed()`: the new
  objective is computed only inside the existing adapter-training loop and applied through
  `backward_with_decision_budget()` before the existing gradient clip/optimizer step.
- Dynamic checks (`stage0_verification.json`):
  - adapter gradients finite; decision-gradient fraction exactly **0.25**;
  - no gradient to backbone parameters, old means/covs, teacher precision, or current features;
  - private QMC support generator leaves global Torch RNG state unchanged;
  - `_official_scores()` matches the official normalized Mahalanobis construction with max
    absolute difference **0.0** (shape 16×5).
- First launch attempt failed immediately because the server worktree was dirty from Stage 0
  scratch files; all artifacts preserved as `_ABORTED_dirty_tree` / `*_attempt1.log`, worktree
  cleaned, and the two runs relaunched from the exact clean HEAD. No algorithm source was edited.

---

## Stage 1 — 10ep seed0 screen

Candidate config hash `a4ab00ba8fbf`. Candidate runs: P0 `R362_DS10_P0_s0` (GPU1, rc=0, 805.2s), P3 `R362_DS10_P3_s0` (GPU2, rc=0,
1,929.1s). Baseline: existing official B0-H6WEIGHT 10ep seed0 cells from R351 (identity:
`lambda_bi=2.95`, class-order hash `88fdb256…`, CIFAR data MD5s recorded in `b0_identity.json`),
not rerun.

| protocol | metric | candidate | B0 | gate |
|---|---|---:|---:|---|
| P0 | A_last | 19.21 | 17.53 | PASS (+1.68) |
| P0 | A_inc | 30.533 | 30.094 | PASS (+0.439) |
| P0 | F_last | 9.70 | 10.24 | PASS (−0.54) |
| P0 | terminal positive tasks | **7/10** | — | PASS (≥7) |
| P3 | A_last | 8.15 | 7.42 | PASS (+0.73) |
| P3 | A_inc | 21.356 | 20.947 | PASS (+0.409) |
| P3 | F_last | **16.92** | 12.78 | **FAIL (+4.14)** |
| P3 | terminal positive tasks | **10/20** | — | **FAIL (<14)** |

P0 terminal per-task deltas (pp): `[+2.5, −0.5, +1.4, 0.0, +3.0, +2.1, +4.8, +2.2, +2.5, −1.2]`
→ 7 strictly positive, including Task 6 (+2.1) and Task 9 (+2.5).
P3 terminal deltas (pp): `[−2.8, −2.0, −0.6, −1.4, +2.2, −1.6, +6.8, +0.6, −1.2, +5.2, −5.0, −0.4, +2.8, −3.0, −2.6, +0.8, +6.0, +2.8, +6.4, +1.6]`
→ 10 strictly positive; several early/mid tasks regress strongly (e.g. −5.0 at Task 11).

`P_w` was not emitted by `official_metrics.py` in this code version; it is treated as the
derived quantity `A_last + F_last` and is not an independent gate.

---

## Stop decision

Taskbook rule: if either protocol fails Stage 1, stop and report; do not tune this candidate in
place. P0 passes, P3 fails on retention and coverage. Therefore:
- **Stage 2 (30ep three seeds) not started.**
- **Stage 3 (200ep) not started.**
- No candidate parameter, loss dose, QMC support size, or configuration was changed.

Return to Brain with the complete Stage 0/1 evidence. The candidate is not rejected globally
(P0 improved), but it is not eligible for the 30ep stage under the registered gate.

---

## Deliverables preserved

- `research/r362_forensics/R362_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/manifest_stage1*.json`, scripts under `runs/`.
- Raw run dirs, full canonical matrices, logs, manifests remain on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R362_DS10_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R362_DS10_P3_s0/...`;
  logs in `/data/hxz/fsccl74_h6_autoresearch/r362_runs/logs/`.
- Failed first attempt preserved separately as documented above.
