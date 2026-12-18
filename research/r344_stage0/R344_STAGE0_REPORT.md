# R344 Stage 0 — QMC-GC source identity and code-path audit (read-only)

**Status:** Stage 0 complete, all checks pass. No training, no optimizer/backward, no baseline run.
**Source:** `executor/h6-autoresearch` HEAD `d27b45281d8af9df4adf8e6bc91c6c0265e84646` (PR #34 merged fast-forward from `d39fb64`), clean tree, source manifest SHA256 `84030c0e7d4f581fe107576692a8c3cb10e1528bb6ef92e5571c3d0e167d6ddb`.

## 1. Pin and delta from Stage-1 training commit

The only commits from `f551ff286ca76bd6be0d065ab558b39d344a41f9` (all valid R343 training runs) to current HEAD are the post-run telemetry-only correction (`3ba8bd0`) and the R343 log (`d39fb64`) plus the R344 Brain taskbook (`d27b452`). Focused function-source hashes confirm **unchanged**: `make_quadrature_design`, `safe_cholesky_pgq`, `cloud_shape_stats`, `QuadratureState.__init__`, `cloud_from_gaussian`, `map_class`, `state_sha256`. The only code change is in `telemetry_scores` (`means[:n]`→`means[:n_early]`) and the trained-stage index in `maybe_record_eval_telemetry`; canonical evaluation and transport mathematics are untouched. Full diff excerpt: `outputs/unrouted_vs_official.diff`; audit JSON: `outputs/stage0_audit.json`.

## 2. Only training-path difference from B0: sample rule

Static call-graph audit (`stage0_audit.json`, all true):
- `_adapt_unrouted_quadrature` and official `bicyc.Appr.adapt_distributions` share adapter warm-start, `_build_mlp`, `get_adapter_optimizer`, `self.nepochs // 2`, `F.mse_loss`/`loss_ac`, `clip_grad_norm_(...,1.0)`, `shrink_cov(cov_new,self.shrink)`, and the same state-write ordering; the H6-local copy does **not** write `covs_raw` on the unwrapped path, matching official semantics. The single difference is `QuadratureState.map_class` replacing `_safe_mvn(...).sample((N,))`.
- `_adapt_routed` retains both the official sampling branch and the `_pgq.map_class` branch; covariance processing, `covs_raw` write, hop counters and APG/L CBT routing remain unchanged.
- No other training-path difference was found; no silent patch was applied.

## 3. No persistent cloud in QMC-GC

Synthetic N=10000/S=64 audit: mode `qmc_gaussian_closure`, `len(state.clouds)==0` before and after two consecutive map calls; both regenerated inputs have identical SHA256 from the same run-seed Z; mapped clouds finite and `requires_grad=False`; global Python/NumPy/Torch RNG unchanged. No parameter/buffer/optimizer state mutation occurs in the cubature mapping.

## 4. Optional frozen-map calibration

`NOT_AVAILABLE`: R343 artifacts contain no task-local adapter or Gaussian snapshots (`*.pt`/`*.pth`/state `*.npz`). No reconstruction or invented calibration was performed; this does not block Stage 2 per R344 §4.4.

## 5. Baseline availability

- P0 B0-H6WEIGHT 30ep seeds 0/1/2: 3/3 registered in `research/BASELINE_REGISTRY.csv` and `EXPERIMENT_REGISTRY.csv`, exact identities verified earlier (R341 Stage 0), reuse only — no rerun.
- P3 B0-H6WEIGHT 30ep seeds 0/1/2: **0/3 registered** in the three executor research registries. A server-side `gate0_canonical_20261213/baseline_registry.csv` does contain R330 replay rows, but they are not registered in the executor handoff; per R344 §5 explicit authorization, three new matched P3 B0 30ep runs will be launched with the same clean source commit and frozen H6WEIGHT config. Existing dirs are preserved untouched.
- Tests: **76/76 OK** on the pinned source (`outputs/stage0_tests.log`).

## 6. Handoff

Stage 0 passes; no code-path discrepancy, no persistent cloud, no training. Proceed to the exact 9-run 30ep matrix: QMC-GC P0/P3 × seeds 0/1/2 (6) + new matched P3 B0-H6WEIGHT seeds 0/1/2 (3); P0 B0 reused. No 200ep.
