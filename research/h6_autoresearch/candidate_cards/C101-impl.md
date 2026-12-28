# C101 — PVQ: pooled-view query readout (implementation card)

- **cid**: C101
- **variant_key**: A (`variant_worktrees[0]`)
- **base**: `4ec168c2c4ebd968e782191fa9a85cae0dc082bf` (C074 `3e2b5361` + harness sync)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR's class memory is a two-view pooled Gaussian (`create_distributions`
pools `f(x)` and `f(flip(x))` into one sample, stores the pooled mean and
covariance, and the readout normalises the stored mean).  The C074 parent
(TTFC) scores a query as `0.5[q_c(u_+) + q_c(u_-)]` over the two *separately
normalised* views.  Exact algebra gives

```
0.5[q_c(u_+) + q_c(u_-)] = q_c((u_+ + u_-)/2) + 0.25 (u_+ - u_-)^T P_c (u_+ - u_-),
```

so TTFC retains a class-dependent flip-chord penalty proportional to the
class's own view displacement and normalises views before averaging, which
does not commute with the prototype's average-then-normalise convention.

**PVQ** scores the L2-normalised pooled raw query feature once, with the
unchanged prototypes and precision matrices:

```
z_pool(x) = 0.5 (f(x) + f(flip(x))),  u_pool = normalize(z_pool),
s_c^{PVQ}(x) = q_c(u_pool(x)).
```

## Mathematical mechanism

- Cancels the systematic view offset exactly (`0.5(mu^+ + mu^-) = mu`) and
  matches the prototype's averaging-then-normalising convention.
- Removes the class-dependent chord term `0.25 delta^T P_c delta` (leading
  order `d_c^T P_c d_c / (4 ||mu_c||^2)`).
- Pools within-view query noise before the quadratic form: for two
  equal-covariance views `z_pool` has covariance `Sigma_w/2`, so the expected
  true-class noise term is halved relative to TTFC while wrong-class mean
  separation is unchanged.
- Reduces bit-for-bit to TTFC and the parent when `f(flip x) = f(x)`.
- Parameter-free, eval-only; no training path, prototype, covariance,
  `covs_inverted`, transport or metric matrix change; no task index / class
  count / protocol literal.

## Code changes

- `src/approach/h6_c101_pvq.py` (new): `flag_enabled` (`GLIA_H6_PVQ=0` kill
  switch), `parent_single_view_dist`, `pooled_view_stats`,
  `pooled_two_view_dist` (returns PVQ score, TTFC reference score, stats).
- `src/approach/bicyc.py`: import; in `Appr.eval` bayes branch add the PVQ
  branch ahead of TTFC (H6-AR enables both; PVQ takes precedence) and keep
  the C074 TTFC accumulators populated for existing telemetry.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_pooled_view_query_readout: bool = False`.
- `src/approach/glia61/config.py`: `use_pooled_view_query_readout=True` on
  `H6-AR` only; `FROZEN_H6_EFF` hash unchanged.
- `src/approach/bicyc_lebt_apg.py`: `post_train_process` emits one
  `h6_c101_pvq` record per stage (`pvq_active`, `pvq_queries_delta`,
  `pvq_changed_delta`, `pvq_changed_frac_delta`,
  `pvq_pool_shift_mean_delta`, `pvq_flip_dist_mean_delta`) via `_apg_emit`.
- `tests/test_h6_c101_pvq.py`: 11 CPU tests (V1–V8 contract).
- `tests/test_h6_c074_ttfc.py`: minimal adaptation so the two TTFC
  eval-integration tests construct `dataclasses.replace(candidate_h6_config
  ("H6-AR"), use_pooled_view_query_readout=False)` and keep isolating C074.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Stored prototypes and covariances are two-view pooled Gaussians (average raw two-view features then normalise in the readout), while C074 TTFC scores the mean of the quadratic form over separately normalised views and therefore keeps a class-dependent flip-chord penalty 0.25 delta^T P_c delta and a non-commuting normalisation order. Scoring the L2-normalised pooled raw query feature once with the unchanged prototypes/precisions matches the prototype convention, removes the class-dependent chord term, and halves the true-class query-noise score contribution, sharpening cross-task arbitration on the thin cells.", "falsifier": "pvq_changed_frac_delta == 0 or pvq_pool_shift_mean_delta == 0 on all stages (inert); or active PVQ yet any of six P0/P3 10ep/30ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or thin cells t8/t13/t14/t19 and P0 t5/t9 fail to move while other cells flip negative.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## Verification contract summary

- V1 flag only on H6-AR + env kill switch; V2 exact normalised/unnormalised
  PVQ and TTFC scores vs independent reference; V3 exact chord algebra;
  V4 identical views reduce to parent/TTFC bit-for-bit; V5 pooled-view stats
  exact on unequal-norm views; V6 changed-decision count/frac exact;
  V7 eval integration through `bicyc.Appr.eval` (PVQ accuracy, kill switch,
  flip-invariant identity, counter accumulation); V8 source wiring.
- Server CPU: fresh exact-named dir, base archive + changed-file overlay,
  SHA256 per file, remote AST, new tests + 15-module related regression;
  results in `research_evidence.md` §5 / bundle `verification_plan`.

## Falsifier summary

Inert (`pvq_changed_frac_delta == 0` / pool shift 0), active but
non-binding (any signed delta <= 0 or coverage shortfall), thin cells fail
to move while other cells flip negative, or protocol-specific / long-horizon
reversal. Formal 10ep seed0 screen, 30ep seed0 confirmation and 200ep seeds
[0,1] are Controller-owned.
