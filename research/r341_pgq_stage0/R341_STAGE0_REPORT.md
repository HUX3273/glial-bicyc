# R341 Stage 0 — PGQ / QMC-GC implementation and preflight report

**Status:** Stage 0 complete. No training, no optimizer step, no backward pass, no old-image use,
no candidate promotion, no 10ep/30ep/200ep run. Awaiting Brain review before any 10ep release.

## 1. Identity and scope

- Taskbook: `research/R341_PERSISTENT_GAUSSIAN_QUADRATURE_STATE.md` (Brain branch
  `brain/r341-persistent-gaussian-quadrature` @ `cbe27f84b8fad07eb0562e2b6cf1f14259a75524`,
  PR #31 head `cbe27f84b8fad07eb0562e2b6cf1f14259a75524`).
- PR #31 was **fast-forward merged** into `executor/h6-autoresearch` (`df4a865..cbe27f8`) and pushed;
  it added only the R341 taskbook and the 80% per-task coverage gate in `research/EXPERIMENT_PROTOCOL.md`.
  No Brain branch was modified; PR #30 remains open and unmerged.
- Implementation base: executor HEAD `cbe27f84b8fad07eb0562e2b6cf1f14259a75524`.
  The implementation commit is recorded in the appended `research/ITERATION_LOG.md` entry.
- Source hashes of all changed/new files: `source_hashes.json`; exact diff: `code_diff.patch`.

## 2. What changed (single mechanism)

New module `src/approach/pgq_state.py` implements:
- `QuadratureState(mode)` with `mode=persistent` (PGQ candidate) and
  `mode=qmc_gaussian_closure` (matched non-candidate control);
- `derive_quadrature_seed(run_seed, S)` = SHA256 of `R341-PGQ|run_seed=…|S=…`, depending **only**
  on run seed and feature dimension (no task index, protocol, class age, future info);
- a deterministic scrambled-Sobol normal design `Z` (N=10000, S=64): `qmc.Sobol.random(N)` →
  `ndtri` clipped `[1e-12,1-1e-12]` → center → unbiased-cov whitening in float64 → center → float32;
- `safe_cholesky_pgq`, an exact copy of the official `_safe_cholesky` policy with explicit
  jitter/fallback reporting and fail-closed checks on non-finite inputs/results (no silent extra jitter);
- class cloud initialisation at birth `X_c = mu_c + Z L_c^T`;
- `map_class(c, mu, cov, A_g, device)`: PGQ loads the CPU float32 cloud, moves **one class** to the
  active device, applies `A_g`, moves the mapped cloud back to CPU and stores it as the next
  transport state; QMC-GC regenerates the cloud from the currently stored Gaussian, maps it and
  discards it. Both return the mapped cloud on the device for the unchanged moment write;
- per-task append-only JSONL diagnostics (`quadrature_seed`, N, S, dtype, Z SHA256, cloud count,
  state SHA256, per-class hashes, host RSS / CUDA memory, transport wall time, mapped skew/kurtosis);
- evaluation-only telemetry (`maybe_record_eval_telemetry`) computing the **existing** official
  normalized Mahalanobis scores, true-class margins, per-class counts, old-only/all-seen accuracy
  and old-vs-new confusion. No images/features stored; no gradients, BN updates or optimizer use.

Wiring (all other H6 math untouched):
- `H6InvariantConfig.quadrature_state_mode` appended last (default `"off"`);
- `candidate_h6_config` adds `PGQ` and `QMC-GC` (control) with only `use_continuous_gate=False`,
  `use_drift_refresh=False` and the new mode; all other switches remain at frozen defaults;
- `bicyc_lebt_apg.Appr.__init__` creates `QuadratureState` only for those two variants and
  fail-closes on variant/mode mismatch, missing run seed, `adaptation_strategy != full/diag`,
  or `GLIA_IUSM=1` (checkpoint resume unsupported);
- `bicyc_lebt.Appr.create_distributions` initialises new-class clouds after the inherited official
  state append; `adapt_distributions` uses `_adapt_routed` after router onset and an H6-local copy
  of the official adapter path before onset (`_adapt_unrouted_quadrature`), so persistence also
  covers tasks 1–4; the adapter training loop, losses, optimizers, covariance processing,
  `covs_raw` semantics, APG, LEBT and readout are verbatim;
- `runner` (`fsccl74/run_h6_reset.py`) sets `GLIA_H6_RUN_SEED` and PGQ diagnostic paths only for
  the two variants, and records them in `runtime_identity.json`. **B0 and legacy H6 are untouched.**

The only algorithmic difference between PGQ and QMC-GC is whether the pushed quadrature cloud is
retained across boundaries.

## 3. Resolved configuration identity

`outputs/config_check.json` (`all_ok=true`):

| variant | run_config_hash | diff vs frozen H6 base |
|---|---|---|
| legacy H6 base | `c97379ecb865e80c…` | — |
| PGQ | `7dc3b3a4f5148ba3…` | `GLIA_H6_VARIANT` only |
| QMC-GC | `c161a2f7f5f7d2fc…` | `GLIA_H6_VARIANT` only |

Resolved defaults: `N=10000`, `S=64`, `adaptation_strategy=full`, `classifier=bayes`,
`shrink=0.0`, runner passes `--normalize`, `--lambda-bi 2.95`, `--S 64`, no `--N` override.
The frozen base hash is unchanged; the candidate/control hashes differ only by the variant key.

## 4. Baseline verification (no rerun)

`outputs/baseline_identity_check.json`: **12/12** required B0-H6WEIGHT cells verified —
P0/P3 × {10ep,30ep} × seeds 0/1/2. Each run has official commit `73c9717621cf…` (clean tree),
`lambda_bi=2.95`, correct protocol/seed/nepochs/class counts, matching `acc_tag` SHA256, and
canonical `A_last/A_inc/F_last` recomputed from the raw matrix matching both `b0_summary.json`
and the baseline registry. No baseline was rerun or modified.

## 5. Tests 1–9 and regression suite

`outputs/stage0_tests.log`: **66/66 tests OK** (57 pre-existing + 9 new R341 tests).

| # | Required test | Evidence |
|---|---|---|
| 1 | task-0 PGQ/QMC-GC init hash + moments identical | `test_1…` OK; 100-class smoke birth hashes identical |
| 2 | Z zero-mean / identity-cov within predeclared tolerance; SHA256 | `test_2…` OK; N=10000/S=64: mean |max| = 8.52e-10, cov Fro dev = 8.77e-8; Z SHA256 `f542c7f9…` |
| 3 | affine map analytic moments; rank-deficient stress fails within official policy | `test_3…` OK; affine rel errors ≤1e-4; singular cov reports jitter/fallback; NaN cov raises |
| 4 | state-write parity under identity adapter | `test_4…` OK; smoke 5/5 identity pairs hash-equal |
| 5 | GELU MLP: hop-1 equal, ≥2 hops separate; Δμ, ΔΣ, Bures, skew/kurt, hashes | `test_5…` OK; hop2 Δμ=6.39e-5, cov_fro=0.0470, Bures W2=0.00481; PGQ skew 0.276 vs QMC-GC 0.117; hashes differ |
| 6 | no-training-path / no-grad | `test_6…` OK: Z/clouds/mapped tensors `requires_grad=False`, mapped `grad_fn=None`, MLP grads remain `None` |
| 7 | RNG isolation | `test_7…` OK; Python/NumPy/Torch CPU/CUDA RNG unchanged; identical seed → identical hash |
| 8 | serialization / integrity / fail-closed | `test_8…` OK; append-only JSONL has all required fields; state hash changes after map; missing cloud / bad config raises |
| 9 | disabled path regression | `test_9…` OK; legacy config mode=`off`; PGQ/QMC-GC modes correct; all 57 prior tests pass unchanged |

## 6. One task-0 / one-boundary non-training smoke

`outputs/stage0_smoke.json` and `smoke_*.jsonl` (device CPU, N=10000, S=64, 100 classes):

- Task-0 birth: 2.17 s for 100 classes; PGQ and QMC-GC cloud hashes identical for all 100 classes;
  birth mean/cov parity errors ≤1.2e-7.
- One boundary with full GELU MLP: 10.24 s total (0.102 s/class); hop-1 mapped hashes identical
  between PGQ and QMC-GC; per-task diag/state hashes recorded in append-only JSONL.
- Host RSS 264.6 → 616.3 MB (Δ≈351.7 MB) for 100 clouds + design + mapped temporaries;
  theoretical cloud bytes 256,000,000 (244 MiB) + Z 2,560,000 bytes. CUDA memory not used in
  Stage 0 smoke; Stage 1/2 diagnostics will record it per task.
- Evaluation-only telemetry on synthetic 64-D feature batches produced finite per-class margins,
  old-only/all-seen accuracy and old-vs-new confusion for both modes; no images/features stored.
- Smoke assertions all true: birth hashes identical, hop-1 hashes identical, identity-adapter
  parity, RNG isolated, telemetry finite, no training.

## 7. Fail-closed and non-changes

- Missing persistent cloud raises `RuntimeError` (unsupported mid-run resume); `GLIA_IUSM=1` with
  PGQ/QMC-GC is rejected; invalid variant/mode, missing run seed, non-finite covariance/cloud,
  and design-moment tolerance violations all raise.
- No loss, controller, predictor, detector, old-image replay, feature exemplar, test-label use,
  task-index schedule, protocol-specific coefficient or new classifier was added.
- Readout remains the existing single-Gaussian Mahalanobis path; `covs_inverted` is rebuilt only
  by the existing `train_loop` code. `lambda_bi=2.95`, all adapters/optimizers/backbones unchanged.
- Stage 0 did **not** start any 10ep/30ep/200ep run; no server GPU training job was launched.

## 8. Decision and next step

Stage 0 is complete and internally consistent: config identity is isolated to one variant key,
all 12 baselines are verified for reuse, tests 1–9 pass, and the matched control is identical to
PGQ at birth and hop 1 (so any later difference can be attributed to persistence, not QMC
integration quality). **Executor stops here and returns the evidence to Brain for the 10ep
decision.** If Brain authorises Stage 1, the plan is 12 runs (PGQ and QMC-GC × P0/P3 × seeds
0/1/2) at 10ep with exact B0-H6WEIGHT identity reuse; 200ep remains outside this taskbook.
