<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C031's active-path decision-margin QMC correction did not recover C015's coverage. Source audit exposes a different, previously untested state defect: before LEBT onset, QMC-GC transports means/covs but leaves covs_raw at stale coordinates. The later LEBT Fisher basis and old-state diagnostics then mix transported means with birth-frame raw covariance. C032 writes exactly Cov(Y) to covs_raw on this missing pre-onset path, matching the routed path's frame invariant without changing any training loss, mapped cloud, readout covariance or evaluator.","activation_counts":["pgq","lebt"],"effect_counters":{"c032_synchronous_raw_moment_closure.calls":1,"c032_synchronous_raw_moment_closure.written":1,"c032_synchronous_raw_moment_closure.changed":1,"c032_synchronous_raw_moment_closure.stale_before":1,"c032_synchronous_raw_moment_closure.finite_after":1,"c032_synchronous_raw_moment_closure.write_error_sum":1},"falsifier":"Implementation evidence is invalid if any H6-AR pre-onset adapt boundary lacks c032_synchronous_raw_moment_closure, if calls != n_old, written != calls, finite_after != calls, or write_error_sum != 0. An identity adapter is a declared no-op; nonzero changed/stale_before is required only for a non-identity transport. With genuine closure active, any non-positive v3_strict signed delta, P0 coverage below 8/10, P3 below 16/20, or a later 30ep/two-seed 200ep failure falsifies the algorithmic sufficiency claim rather than licensing a threshold sweep."} -->

# C032 — Synchronous raw-moment closure before LEBT onset

- **Candidate / parent:** C032 on C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`; assigned isolated base `bd4f542113f514daf36d2ccd4cb551b0a50cba35` has no algorithm-source or test difference from C015.
- **Chosen direction:** `C/transport_composition: synchronous raw-moment closure`. This follows the non-binding transport clue, but replaces its proposed higher-order residual with a source-verified missing state write.
- **Single mechanism:** on the pre-onset QMC-GC path only, store the unshrunk covariance of the same transported cloud whose mean and shrunk covariance are already stored. No A/D loss, optimizer, QMC design, routing mask, APG operator, canonical readout or evaluation arithmetic changes.

## C031 postmortem and independent failure model

C031 failed the official 10ep seed0 screen only on P3 terminal coverage, 13/20 rather than 16/20. Its P0 signed deltas were `+1.410/+0.457901/+1.740` with coverage 8/10; P3 deltas were `+1.690/+0.911807/+0.460` with coverage 13/20. Thus all six aggregates remained positive without satisfying the independent task-level requirement. This is an observation, not a causal explanation.

The immutable C031 and C015 matrices show that C031 did not improve on its parent: P3 terminal accuracy decreased on 13 tasks relative to C015 and increased on five, with mean change -0.25 points; diagonal acquisition changed by only +0.09 points on average. P0 mean terminal change was -0.03 points and mean diagonal change was exactly zero. C031 therefore changed retention without delivering the proposed coverage repair. Its bundle retains only generic `apg/lebt/pgq/pgq_eval` counts, not the designed per-class accepted/rejected margin records. The intended nonlinear residual decrease cannot be certified, so I reject this implementation as a strict improvement but do not claim a measured margin-residual causal trajectory. C032 does not retune its inverse step, acceptance threshold, margin geometry or A-map loss.

The source audit identifies a distinct failure model in the inherited parent. `Appr._adapt_unrouted_quadrature` calls `QuadratureState.map_class`, obtains `Y=A(X)`, then stores `mean(Y)` in `means` and `shrink(Cov(Y))` in `covs`, but never updates `covs_raw`. In contrast, `_adapt_routed` explicitly stores the same `cov_raw_new` in `covs_raw`, with the comment that Fisher `S_w` and `S_b` must share a frame. `LEBTController` likewise states that `covs_raw` must always describe the current feature frame. At subsequent boundaries, `LEBTController.build` consumes `means[:n_old]` with `covs_raw[:n_old]` to form its normalized covariance spectrum, whitened-centre Fisher basis, C_slow, routing masks and diagnostics. The APG support-prior path consumes the current `covs`, which C032 deliberately leaves unchanged. The observed defect is therefore a mixed-frame state tuple; its causal contribution to C031's coverage loss remains a hypothesis to test, not an established explanation.

## Scientific hypothesis and mathematical derivation

At each pre-onset boundary, let `X_c = mu_c + Z L_c^T` be the existing deterministic QMC design for old class `c`, and let `Y_c=A_g(X_c)` be its detached nonlinear pushforward. The parent computes

`mu'_c = (1/N) sum_i Y_ci`,

`Sigma_raw,c' = (1/(N-1)) sum_i (Y_ci-mu'_c)(Y_ci-mu'_c)^T`,

`Sigma_c' = R_shrink(Sigma_raw,c')`.

C032 adds the missing tuple component

`Sigma_raw,c <- Sigma_raw,c'`,

using exactly the same `Y_c` and unbiased `torch.cov` estimator as the existing routed path. It does not add a moment model, fit a different closure, inject skewness, rescale covariance, or change `Sigma_c'`. When the transported raw covariance is already stored, the additional assignment is exactly idempotent. Under an identity map and a finite QMC design, `Cov(Y)=Cov(Z)` generally differs from the original birth covariance by a small quadrature tolerance, while `means` and `covs` remain bit-identical to the parent; the raw-moment write therefore removes a small closure inconsistency as well. Under a non-identity map it removes the larger frame mismatch without assuming that mismatch is harmful.

For the next LEBT build, the relevant statistics become coherent:

`S_b = (1/C) sum_c (mu'_c - mu_bar')(mu'_c - mu_bar')^T`,

`S_w = (1/C) sum_c Sigma_raw,c'`.

The existing `whitened_centers_fisher` operator, C_slow trace, APG support confidence and readout retain their original formulas. No class count, task index, protocol identity, future statistic, replay or new loss coefficient enters the closure.

## Causal path and non-redundancy

1. **Stability / terminal coverage:** routing and Fisher separability are computed from a mean/within-scatter pair in one coordinate system, rather than mixing transported class centres with stale within-class scatter. This may reduce early/intermediate task retention loss; it is not a claim of guaranteed improvement.
2. **Plasticity:** current-task CE, anti-collapse, bidirectional and cycle losses, adapter gradients and optimizer state are untouched. There is no additional old-class penalty or exposure gate that could directly trade acquisition for retention.
3. **Protocol invariance:** the write occurs once per transported old class whenever the existing pre-onset state path is defined; its timing is inherited from H6 state dispatch, not from a new task-index or protocol rule.
4. **Long horizon:** synchronous raw moments should prevent the pre-onset defect from seeding later LEBT bases and C_slow, after which the existing routed closure propagates the corrected state. The mechanism-relevant prediction is lower early/task-age terminal loss at 30ep and two-seed 200ep, measured from the canonical terminal task matrices, not inferred from raw covariance trace or short-term aggregate gains.
5. **Non-redundancy:** this is one missing sufficient-statistic assignment. It does not repeat C016's scalar gauge, C026's centre closure, C028/C031's inverse projections, C029/C030's objective geometry, covariance shrinkage, momentum carry, APG projector changes, basis replacement or cycle-gradient restoration.

## Predicted effects and falsification

1. Every H6-AR pre-onset `adapt` record must include `c032_synchronous_raw_moment_closure` with `calls=n_old`, `written=calls`, `finite_after=calls` and `write_error_sum=0`. For non-identity maps, `changed` and `stale_before` quantify real state changes; `max_abs_stale_before_sum` measures their magnitude. QMC controls must emit no C032 record and preserve their parent state writes.
2. CPU integration tests must show `covs_raw[c] == Cov(Y_c)` exactly up to floating-point tolerance, unchanged `means/covs` arithmetic, unchanged disabled-control behaviour, no gradient graph on the stored state, and fail-closed handling of non-finite mapped clouds.
3. The strict 10ep prediction is all six positive signed deltas with P0 coverage at least 8/10 and P3 at least 16/20. C031's reduced P3 task coverage must not be accepted as success merely because its aggregates are positive.
4. At 30ep and 200ep, the prediction is improved early/task-age terminal retention alongside preserved acquisition. Any later strict failure falsifies sufficiency for long-horizon protocol generalization. A mixed-frame measurement alone is not evidence of benefit.
5. If genuine non-identity writes occur but coverage worsens, reject this exact closure repair rather than sweeping a covariance coefficient. If the write is absent, invalid or only exercised under identity maps, classify the experiment as inconclusive about the mechanism.

## Implementation grounding and verification

- `src/approach/bicyc_lebt.py`: real `_adapt_unrouted_quadrature -> QuadratureState.map_class -> mean/covariance writes -> pgq.record_task` path; write `cov_raw_new` into `covs_raw` only when enabled and serialize per-boundary activation/effect counters. The existing routed path and both A/D training loops remain unchanged.
- `src/approach/h6_invariant_ops.py`: default-off `use_synchronous_raw_moment_closure` field.
- `src/approach/glia61/config.py`: enable the mechanism only for registered `H6-AR`; `QMC-GC`, `QMC-GC-C003`, `PGQ` and legacy remain off.
- `tests/test_h6_c032_synchronous_raw_closure.py`: real-method integration for raw/shrunk moment identity, JSONL telemetry, disabled-control parity, fail-closed non-finite state and configuration scope.

The prescribed verification target is an independent server `git archive` of `bd4f542113f514daf36d2ccd4cb551b0a50cba35` overlaid with all candidate files and SHA256 verification. Run CPU tests in `/home/hxz/miniconda3/envs/jittor_env/bin/python`: C032, C015, R341 PGQ, R343 wiring and the two dispatch-only H6 AR foundation tests, followed by compilation and import/config dispatch checks. No worker-launched training or long GPU occupancy is allowed. The Controller alone runs the registered v3_strict 10ep P0/P3 seed0 screen and any promoted stages.

Round-1 verification found and corrected a test fixture that supplied incompatible old/new feature shapes. Round-2 isolated a fixture-reference error in the covariance oracle: the QMC source is `X=mu+Z L^T`, so a translation-only pushforward has covariance `L Cov(Z)L^T`, not `Cov(Z)`. The test now uses that exact factorized reference and enforces a rank-two `[batch,channels]` model output, eliminating broadcasting. Round 3 confirmed the raw covariance assertion and exposed the remaining test-oracle error: the actual call is `shrink_cov(cov_raw_new, self.shrink)` with `self.shrink=0`, hence `alpha1=0` and only the unconditional `1e-8 I` numerical regularizer is added. Round 4 passed those numerical checks and removed a redundant bitwise-equality assertion: `Cov(Z @ L.T)` and `L @ Cov(Z) @ L.T` have different floating-point reduction orders and need only satisfy the declared numerical tolerance. The test now checks the raw/shrunk tensors by tolerance, preserves genuinely exact disabled/no-op checks, audits every telemetry counter, and supplies informative failure messages. These were test-fixture defects; the algorithm's stored `Cov(Y)` computation and non-finite fail-closed behaviour are retained.

Round 1 also confirmed that the legacy `test_variant_registered_and_equal_to_clean_foundation` assertion is incompatible with the already-inherited C015 configuration (`whitened_centers_fisher` and APG support refresh), even when C032 is removed. That historical test is left unchanged rather than falsifying the foundation contract or altering protected scope. C032 instead carries a focused evolution-aware config regression: after removing exactly `use_synchronous_raw_moment_closure`, the H6-AR configuration is identical to the inherited C015 configuration; the two unrelated AR foundation dispatch tests remain in the verification set.

## Research notes

Charter SHA256 and protocol `protocol-603da8a05f5a` matched. All 39 files in snapshot `ms_7de5388feeac531b`, four core hashes and `history_ref` validated. C031 raw matrices/report/diagnostics were read from immutable evidence commit `e94a878f1a9e6a7c121b0d5cff7266b5f8e4c503`; C015 comparison matrices came from evidence commit `9eb9dcb0cda0`. The actual source consumers in `bicyc_lebt.py`, `lebt_controller.py`, `bicyc_lebt_apg.py` and canonical runner/evaluator path were audited. No protected harness, evaluator, dataset, B0, Gate, Controller or queue file is modified.
