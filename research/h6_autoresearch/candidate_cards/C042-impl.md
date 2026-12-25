# C042 — Variance-Unbiased Transport Operator Fitting (Pure-Transport Adapter Loss)

## Scientific Hypothesis
Stored old-class Gaussians are transported at every boundary by QMC pushforward through
the SGD-fitted adapter map `A_g`. The parent adapter objective mixes pointwise transport
regression `MSE(A_g(z_old), z_new)` with the representation anti-collapse regularizer
`alpha * loss_ac`, whose Cholesky-diagonal variance floor pushes low-scale mapped
directions upward regardless of the transport target. Under repeated boundary composition
this injects hop-dependent anisotropic variance, distorting the readout-visible
correlation matrix `R_c = corr(shrink_cov(cov, 3))` (C015 30ep raw within-class trace grew
2.2x on P0 and 6.1x on P3 while between-class scatter stayed flat and old SNR halved).
Removing `loss_ac` strictly from the two boundary adapter-fitting loops while leaving
backbone training, affine support anchoring and QMC-GC moment writes untouched yields a
variance-unbiased transport map.

## Difference from Closed Historical Mechanisms
- Not C016 scalar covariance gauge (which cannot change canonical normalized readout).
- Not C019 affine `W Σ W^T` or C021 local-Jacobian covariance substitution: both QMC cloud
  pushforward and `torch.cov` moment write are kept bit-identical; only the adapter SGD
  objective loses one term.
- Not C001–C004 affine support anchor reparameterization: `_h6_affine_support_teacher` and
  `support_anchor_loss` remain active and unchanged.
- Not C037/C005/C025 adapter optimizer/momentum variants: optimizer, warm-start and LR
  schedule unchanged.
- Not C040 APG blend decay (near-identity perturbation of `P`): C042 changes state
  covariance geometry through the map-fitting loss, and is verified to alter mapped
  covariance in a toy fit.

## Mathematical Mechanism
Both `_adapt_unrouted_quadrature` (pre-onset boundaries) and `_adapt_routed` (LEBT-active
boundaries) fit `adapter` by SGD on current-task pairs. Parent loss:
`L_parent(θ) = MSE(A_g(z^-), z^+) + alpha * loss_ac(A_g(Z^-), beta)` (+ tiny affine anchor),
where `loss_ac(Y, β) = -mean_k clamp(σ_k^Chol(Cov(Y)), max=β)` with `alpha=1.0, β=1.0`.
C042 uses `L_pure(θ) = MSE(A_g(z^-), z^+)` (+ same anchor), i.e. drops the negative-definite
variance-floor gradient on smallest Cholesky scales. No post-hoc rescaling of `self.covs`,
no change to `means` write (`mean(A_g(X))`), no change to `torch.cov` or `shrink_cov`.
Governed by one boolean `use_pure_transport_adapter_fit` (True only in H6-AR).

## Boundary Telemetry
When active, each boundary emits `c042_pure_transport_adapter_fit` into
`diag/apg_s<seed>.jsonl` via `_apg_emit` with `phase` (`unrouted`/`routed`), `n_old`,
`skipped_ac_steps`, `outer_epochs`, `effective_alpha_ac: 0.0`, `mapped_chol_std_mean`,
`cov_trace_before`, `cov_trace_after`, `cov_trace_ratio`, `between_trace_after`,
`snr_after`, and cumulative `c042_boundaries_active`.

## Changed Files
- `src/approach/h6_invariant_ops.py` (config field)
- `src/approach/glia61/config.py` (enable in H6-AR only)
- `src/approach/bicyc_lebt.py` (`_pure_transport_adapter_fit_enabled`, boundary telemetry
  helpers, gated `loss_ac` in both adapter loops)
- `research/h6_autoresearch/variants/C042/` (four research files)
- `research/h6_autoresearch/candidate_cards/C042-impl.md`
- `tests/test_h6_c042_pure_transport.py`

## Falsifiable Predictions and Gate Plan (Controller-scheduled)
- 10ep seed0 (`v3_strict`): coverage `>= 8/10` P0 and `>= 16/20` P3 with six positive
  signed deltas. Falsified otherwise.
- Boundary telemetry must show `skipped_ac_steps > 0` where `alpha = 1.0 > 0`, and a
  per-hop `cov_trace_ratio` closer to 1 than parent behavior (C015 30ep 2.2x/6.1x).
- Long-horizon (if promoted): 30ep seed0 `d_F_last > 0` with coverage >=8/10 / >=16/20,
  and 200ep seeds `[0,1]` two-seed acceptance. Falsified by P0 30ep `d_F_last <= 0` again.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Applying the representation anti-collapse Cholesky-diagonal loss loss_ac inside boundary transport-adapter fitting injects variance-floor bias into pushforward maps that compounds across transport hops and distorts old-class readout correlation shape; removing loss_ac strictly from adapter fitting while preserving pure pair MSE, support anchors and QMC-GC pushforward yields variance-unbiased transport maps and improves long-horizon and per-task terminal coverage.", "falsifier": "Pure-transport adapter fitting is active with skipped_ac_steps > 0 and reduced training pair MSE, yet per-hop covariance trace ratios do not move toward 1 or 10ep coverage stays below P0 8/10 or P3 16/20 (and 30ep d_F_last does not stay positive).", "activation_counts": ["apg", "pgq"], "effect_counters": {}} -->

## Engineering Verification Record

- Worktree `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/worktrees/evolve_C041_01_ec750c39_v2_g1`,
  detached at base `8d02c33f52c9a61e3924dad9af0e6237fdbb2c82`. Diff vs base includes
  `src/approach/bicyc_lebt.py` (gated anti-collapse in both adapter loops, telemetry
  helpers), `src/approach/glia61/config.py`, `src/approach/h6_invariant_ops.py`, plus
  candidate card, four research files and tests.
- Local AST parse OK for all changed Python files; JSON keys validated for
  `scientific_fields.json`. Added helpers/methods contain no guard-forbidden tokens
  (asserted by `test_added_helpers_have_no_forbidden_tokens`).
- Server CPU (jittor_env python, `CUDA_VISIBLE_DEVICES=''`), round 1 in fresh
  `/tmp/h6_c042_ec750c39_g1_c042_r1`: base `8d02c33f` archive + 9 payload files, 0 SHA256
  mismatches; AST OK; new suite **9/9 OK** (`test_h6_c042_pure_transport`, including a
  deterministic numeric demonstration that `loss_ac` inflates low-variance mapped
  covariance relative to pure pair-MSE fitting while pure fitting still learns);
  regression set (all other test modules except the two pre-existing-broken base modules)
  → **153/153 OK**. Remote temp dir removed after the round.
- Base snapshot check (8d02c33f): `test_h6_autoresearch_reliability.py` and
  `test_h6_ar_foundation.py` are already broken at base (15 total failures/errors);
  C042 introduces no new failures on the previously passing regression set.
- Logs and manifest: `D:/Desktop/H6 generalization/_evidence_evolve_C041_01_ec750c39/server_test_C042_g1_r1.json`.
- No formal GPU training was launched by the Worker. Canonical 10ep/30ep/200ep formal
  experiments, Gate verdicts and Evidence archiving are Controller-side only.
