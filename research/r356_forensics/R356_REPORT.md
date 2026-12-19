# R356 — A-Transport Onset Forensics (Offline)

**Stop code: `INCONCLUSIVE_ARTIFACTS_MISSING`** (for the candidate-specific transport
mechanism). R355 candidate adapter/router/Gaussian state was not saved; the candidate A
map cannot be reconstructed. The analyses possible from raw matrices and reference R346
capsules are reported below.

---

## Stage 0 — identity and artifact inventory

### 0.1 R355 training source identity

- Actual training source commit: `a243f4520eaa18bf49075e4fec2a737a02694b84`
  (R355 Stage 0 follow-up). It differs from implementation commit
  `13eb94b4c5ad1aec4de3c3407a91b0286544f70e` only in
  `src/approach/h6_adapter_metric.py` (5 insertions, 4 deletions): precision-bank feature
  iteration changed from DataLoader to direct dataset indexing to avoid DataLoader RNG
  consumption. No algorithmic change.
- Source manifest: `a420597184a0...` (49 files), clean tree, commit recorded as
  `a243f452...` in `run_record.json` and `source_manifest.json`.
- R355 consists of the two 10ep runs under `runs/R355_RMAR_on_s0/` (P0 and P3, seed 0).

### 0.2 `FSCCL74_IDENTITY_WARN` resolution (benign recompute-schema mismatch)

- Recorded `run_config_hash`: `f2a0f1879a137ac3...`
- Recomputed `run_config_hash`: `d7ded4b7c6526e9e...`
- Exact cause (verified by replaying the runner's config construction at commit
  `a243f452`):
  - Recorded hash = `config_hash(FROZEN_H6_EFF + {GLIA_FSCCL61_PURE_BASE:"1",
    GLIA_H6_VARIANT:"QMC-GC", GLIA_H6_A_RMAR:"on"})` = `f2a0f1879a137ac3...` (matches).
  - Recomputed hash in `identity_audit` uses `cand_keys`, which (i) omits
    `GLIA_H6_A_RMAR` (and the other R353/R354 candidate keys) and (ii) uses a
    differently-spelled key `GLIA_FSSCL61_PURE_BASE` instead of
    `GLIA_FSCCL61_PURE_BASE`; it equals `config_hash(FROZEN + {GLIA_FSSCL61_PURE_BASE:"1",
    GLIA_H6_VARIANT:"QMC-GC"})` = `d7ded4b7c6526e9e...` (matches).
- The recorded hash is correct and reproducible from the actual resolved config; the
  recompute path is a schema bug in `identity_audit`, advisory only. Identity is not
  qualified. No rerun needed.

### 0.3 R355 artifact inventory

- Total 50 files / 2,287,908 bytes across the two R355 run directories (P0 and P3):
  20 `.json`, 20 `.txt`, 10 `.jsonl`.
- `models/` directories exist but are **empty** in both runs (`save_models=false` in
  saved args). No `.pth` / `.pt` / `.ckpt` / `.npz` / `.npy` / `.pkl` / capsule files.
- Therefore: **no per-task adapter checkpoints, no optimizer state, no saved Gaussian
  means/covariances, no capsule files** for R355. Stage 1B candidate adapter-state
  reconstruction is **not possible**. Not reconstructed by rerunning training.
- Available per-boundary R355 data: `diag/rmar_s0.jsonl` (precision-bank spectra, tasks
  5–9 P0, 5–19 P3), `diag/pgq_s0.jsonl`, `diag/pgq_eval_s0.jsonl`, `diag/lebt_s0.jsonl`,
  `diag/apg_s0.jsonl`, telemetry, results matrices.

### 0.4 R346 capsule config compatibility

- R346 capsule runs: source commit `b84ecc31fa92`, config hash `c161a2f7f5f7`.
- R351 QMC-GC reference runs: source commit `5b8a1513211a`, config hash `c161a2f7f5f7`.
- **Config hash identical**; source commits differ (R346 includes the capsule hotfix).
  R346 verification already showed canonical `acc_tag` SHA256 and metrics identical to
  the R343 capture-off reference. Treated as a **config-compatible baseline reference**
  for qualitative transport behavior only; its metrics are not pooled with R355/R351.
- Capsule set: `r346_stage0b_attempt2/capsules/{P0,P3}`: 9 P0 boundaries (task 1–9),
  19 P3 boundaries (task 1–19), all complete. Tasks 1–4 have no `P_A` (unwrapped adapter;
  LEBT onset at task 5); tasks ≥5 have `P_A`, `U_new`, `U_old`.

---

## Stage 1A — first-onset temporal diagnosis (raw matrices)

R355 matrices: `research/r355_rmar/outputs/canonical_cells_full.json`. Matched B0-H6WEIGHT
10ep seed0 cells: same file (R351_B0_s0).

- **Pre-onset rows 0–4 (tasks 1–5) are bit-identical to the same-source R351 QMC-GC
  control on both P0 and P3**; the first exact divergence is row index 5 (1-based task 6,
  the first RMAR-on boundary).
- Row 5 → row 6 old-task change and difference-in-differences (pp):
  - **P0** old tasks 1–5: R355 change `[-12.4, -8.5, -3.3, -6.9, -7.6]`; B0 change
    `[-3.6, -1.8, -1.3, -2.9, -2.5]`; **DiD `[-8.8, -6.7, -2.0, -4.0, -5.1]`**.
    New task 6: R355 39.9 vs B0 25.3 → **+14.6**.
    Row-6 R355 − B0 by task 1–6: `[-8.3, -7.1, -1.2, -3.9, -4.9, +14.6]`.
  - **P3** old tasks 1–5: R355 change `[-10.4, -11.6, -9.6, -11.4, -21.2]`; B0 change
    `[-4.0, -4.6, -3.0, -2.6, -4.4]`; **DiD `[-6.4, -7.0, -6.6, -8.8, -16.8]`**.
    New task 6: R355 46.6 vs B0 26.8 → **+19.8**.
    Row-6 R355 − B0 by task 1–6: `[-7.4, -10.6, -10.0, -8.8, -11.6, +19.8]`.
- **Answer Q1: Yes.** The catastrophic forgetting is temporally localized to the first
  RMAR-on A-adaptation boundary on both protocols, with an immediate old-task loss and a
  large new-task gain.

---

## Stage 1B — candidate adapter-state reconstruction

**Unavailable.** R355 saved no adapter checkpoints, router state, or Gaussian states
(`models/` empty, `save_models=false`). Candidate-specific A-map reconstruction,
wrapped-A forward parity, candidate mean/covariance/Bures/margin measurements are all
unobservable. No reconstruction by rerunning training (forbidden).

---

## Stage 1C — baseline H6 A-transport from R346 capsules (reference only)

Reconstructed `A_g(x)=x+(MLP(x)-x)P_A` for tasks ≥5 (unwrapped MLP for tasks 1–4;
wrapped-A fingerprints matched in R346 verification). Pre-adapt old state at boundary `t`
= previous capsule's post-task state; post state = capsule `t` old rows (for `t≥2`;
task 1 has no prior capsule). Full per-boundary data in
`outputs/capsule_analysis.json` and `outputs/capsule_analysis_extra.json`.

Summary (P0 boundaries t=2..9; P3 t=2..19):

| quantity | P0 range / mean | P3 range / mean |
|---|---|---|
| old mean displacement ‖Δμ‖ | 5.93–9.74 / 7.40 | 5.98–16.43 / 10.45 |
| relative mean displacement ‖Δμ‖/‖μ‖ | 0.391–0.674 / 0.505 | 0.275–0.684 / 0.473 |
| covariance rel. Frobenius error | 0.198–0.564 / 0.351 | 0.222–0.678 / 0.342 |
| Bures covariance distance | 3.30–6.04 | 5.14–8.07 |
| readout margin Δ (post−pre) | −0.046..+0.029 / −0.011 | −0.043..+0.009 / −0.011 |
| fraction classes with margin decrease | 0.32–1.00 | 0.27–0.90 |
| current-task pair residual median | 3.18–4.07 / 3.51 | 4.95–8.07 / 6.56 |
| Qbar energy ratio on old Δμ (1 = isotropic) | 0.593–0.836 / 0.685 | 0.273–0.749 / 0.415 |

Observations:
- Reference H6 A transport **already** produces substantial old-class mean displacement
  and covariance change at every boundary, and a small mean readout-margin decrease
  (more than half the classes lose margin at most boundaries).
- Margin decomposition: precision-only contribution is slightly positive on average
  (P0 +0.009, P3 +0.006), while mean-only contribution is ~0 (P0 −0.000, P3 −0.005);
  the total is small and noisy. Mean transport is the dominant driver of the (small)
  margin degradation; covariance distortion is large in Frobenius/Bures terms but does
  not systematically reduce margins.
- Class-age trend: relative mean displacement and covariance error are slightly larger
  for younger old classes (age 1: 0.54/0.35 P0; 0.55/0.34 P3) than for older classes
  (≈0.41–0.51 / 0.23–0.28), i.e. distortion is not concentrated on the oldest classes.
- **Metric alignment:** old-class mean-displacement directions carry **less than
  isotropic** energy under the trace-normalized current-task Qbar (mean 0.685 P0, 0.415
  P3; isotropic expectation 1.0). The current-task precision metric therefore
  down-weights the directions along which old means actually move, and up-weights other
  (current-task-discriminative) directions. The top old-covariance eigenvector also has
  below-average Qbar energy (0.558 P0, 0.302 P3).
- Relation to terminal task accuracy within the same verified run (R346 canonical
  terminal row): corr(relative displacement, terminal acc) = −0.261 (P0, 44 task-boundary
  pairs), −0.179 (P3, 189 pairs); corr(cov rel error, terminal acc) = +0.049 (P0),
  +0.298 (P3). Weak and inconsistent; boundary-local distortion does not strongly
  predict terminal accuracy.

---

## Stage 1D — loss/gradient evidence

**Unavailable.** R355 logs/diagnostics record only precision-bank spectra
(`qbar_eig_min/max`, `qbar_cond_max`, traces, build time) and no A-objective loss or
per-step A gradient norms; no training checkpoints exist to recover them. Marked
unavailable; no rerun of gradient/optimizer trajectory.

---

## Answers to the required questions

1. **Temporally localized to first A adaptation boundary?** Yes. Pre-onset rows identical
   to R351 QMC-GC control; first divergence at task 6 (row index 5). DiD old tasks P0
   `[-8.8,-6.7,-2.0,-4.0,-5.1]`, P3 `[-6.4,-7.0,-6.6,-8.8,-16.8]`; new task +14.6/+19.8.
2. **Does the saved A map distort old Gaussian means, covariances, or inter-class
   geometry?** For the R355 candidate: unobservable (no saved A map). For the reference
   H6 capsules: both mean displacement (relative 0.47–0.51) and covariance distortion
   (rel. Frobenius 0.34–0.35, Bures 3–8) are present; readout-margin change is small and
   slightly negative on average, driven mainly by mean displacement, with covariance
   precision-only contribution slightly positive.
3. **Already present in reference H6, or specific to R355?** Reference H6 transport
   already shows sizable old-Gaussian mean/covariance distortion and slight margin
   decreases, so the structural distortion is not unique to R355. Whether R355's
   precision weighting amplified it cannot be measured because candidate state is absent.
4. **Does current-task precision emphasize directions weakly supported/harmful on old
   Gaussians?** In the reference capsules, old-displacement directions have below-average
   energy under current-task Qbar (0.685 P0, 0.415 P3 vs isotropic 1.0); the metric
   emphasizes directions other than those along which old means move.
5. **Distinguishing loss-geometry from support-extrapolation:** On reference capsules,
   current-task paired residuals (median 3.5 P0 / 6.6 P3) are smaller than old-class
   mean displacements (7.4 / 10.5), consistent with an A fit tight on current-task pairs
   but extrapolating over old Gaussian support; the Qbar energy-ratio < 1 indicates a
   metric/direction mismatch as well. These are baseline-reference observations, not
   candidate measurements, so the two mechanisms cannot be separated for R355.
6. **Unobservable because R355 saved no candidate adapter state:** candidate adapter
   weights, `P_A`/router state, pre/post Gaussian means/covariances/precisions per
   boundary, candidate wrapped-A forward parity, candidate mean/covariance/Bures/margin
   changes, and A-objective loss/gradient norms.

## Conclusion

**`INCONCLUSIVE_ARTIFACTS_MISSING`** — R355's catastrophic forgetting is temporally
localized to the first RMAR-on boundary (raw matrices, quantified above), but the
candidate-specific A map and Gaussian state were not saved, so the mechanism cannot be
attributed from candidate tensors. Reference R346 capsules show baseline H6 transport
already distorts old means/covariances and that current-task Qbar under-weights the
old-displacement directions (energy ratio 0.69 P0 / 0.42 P3), which is consistent with
both support-extrapolation and geometry-mismatch components, but these capsules do not
represent R355 candidate state. No candidate proposal is made in this report.
