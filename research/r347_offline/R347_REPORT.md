# R347 — Capsule semantic audit and DSP offline feasibility

**Verdict: `FAIL_GRADIENT_PATH`.** No training, no optimizer.step, no DSP loss implementation, no 10ep/30ep/200ep, no B0, no Ca/QMC-GC change.

## 1. Stage 0A — forensic audit and schema repair

- Parent `23c98f20`; PR #37 merged fast-forward to `1914b3e`. Schema repair commit recorded in `research/ITERATION_LOG.md`; 85/85 tests pass.
- All 28 R346 sidecars (P0 9, P3 19) verified: every manifest SHA256 matches the raw `.pt` bytes. All 28 have `old_means/old_covs` shaped as **post-task all-seen** state, confirming the `finish_capture` overwrite. `task00` exact state absent in both protocols → boundary t=1 marked `PRESTATE_UNAVAILABLE`; no inverse-A reconstruction.
- Source audit confirms the official `train_loop` writes means/covs only during adaptation and current-class creation; `pre_train_process` builds LEBT state without retransporting Gaussian statistics, so task `t-1` post-task Gaussian = task `t` pre-adaptation state for `t>=2`.
- `src/approach/r346_capsule.py` v2 schema: `pre_adapt_means/covs`, `pre_covs_inverted`, `pre_class_ca_states`; separate `post_task_means/covs`, `post_covs_inverted`, `post_class_ca_states`. Real run seed (`GLIA_H6_RUN_SEED`), protocol (from task count), source commit, config/source hashes stored explicitly. `manifest.complete` now requires semantic fields, expected pre/post shapes, class ordering, paired coverage, finite tensors and hashes. New tests prove no overwrite, distinct shapes, seed provenance, and incomplete-capsule rejection; capture-off/on invariance unchanged.

## 2. Stage 0B — teacher reliability and score-profile deviation

26 valid boundaries (P0 tasks 2–9, P3 tasks 2–19; task1 unavailable). Exact QMC-GC support nodes and reconstructed wrapped A map used; A fingerprint matches; Z hash matches; no degenerate score vectors (centered RMS ≈0.28–0.30).

- Profile MSE (1/C normalized) above the predeclared 1e-3 floor at **all 26 boundaries** (mean 0.109): the deployed score profile does drift on held-out old Gaussian support.
- Teacher top-1 ≥ student at 23/26 boundaries. At **P3 tasks 7, 12, 15** the teacher is slightly but reliably worse (bootstrap CI upper <0; deficits 1.1–2.9 pp). This is not a systematic global teacher failure, but those boundaries were excluded from gradient analysis.
- Old-to-new takeover and top-1 agreement are reported per boundary in `outputs/stage0b_boundary_metrics.csv`; pointwise gamma/2 condition holds in 0% of queries, so average profile preservation cannot guarantee per-point top-1 preservation.

## 3. Stage 0C — A-only gradient feasibility

23 gradient boundaries. Student post-moment reconstruction with the full QMC design matched saved post means to ≤4e-6. Gradients are finite, nonzero, and only on A parameters; backbone/D are not instantiated as trainable.

- Median `||g_DSP||/||g_A0|| = 0.40` (range 0.08–5.15); median cosine ≈0.029 (range −0.141–0.266) — mostly orthogonal to the existing paired-feature objective.
- Both query-path and statistics-path gradients are nonzero, confirming the closed-loop student-statistics path is differentiable.
- Held-out directional derivative along −g_DSP is **mixed**: 12/23 negative, 11/23 positive, median ≈−1.1e-8 and magnitudes ≤3e-5. It does not consistently reduce held-out profile error. Per taskbook this is `FAIL_GRADIENT_PATH`.

## 4. Interpretation and handoff

The support-mismatch hypothesis is not refuted: score profiles do drift above numerical floor and the drift has a usable A-only gradient. But the gradient direction does not reliably improve held-out error, and three P3 boundaries have a teacher slightly worse than the student. Per pre-registered stop codes, DSP is **not ready for implementation**; do not tune the coefficient to rescue it. No benchmark training was run. Return to Brain with per-boundary CSVs, raw hashes and JSON; current R346 capsules remain immutable, future capsules use v2 schema.
