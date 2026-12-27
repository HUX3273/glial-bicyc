# C074 — TTFC: Two-View Flip-Consistent Readout (implementation card)

- **cid**: C074
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `a54895bb63837afa2679bf15f9859752460f2468` (parent lineage C015 `7dfec3241f23`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR's stored class prototypes are **pooled two-view** means: `create_distributions`
writes both `f(x)` and `f(flip(x))` into the same per-class buffer
(`mu_pool = mu0 - d/2`, `d = E[f(flip x)] - E[f(x)]`, exact ANOVA in C060's
archive).  The canonical readout (`bicyc.Appr.eval`, the path
`patch_eval_official` routes every stage to) scores each query with the
**single unflipped** view `f(x)`.  Query and prototype therefore live in
different view conventions: every class with nonzero flip displacement `d_c`
carries a systematic query-prototype angular offset `-d_c/2`, plus the full
single-view query variance, in the cross-task decision competition (dtaw > 0,
dgap < 0).

## Mathematical mechanism

```
parent:  s_c(x) = d_c(u_+(x))                       u_+ = normalize(f(x))
TTFC:    s_c(x) = 0.5 * [ d_c(u_+(x)) + d_c(u_-(x)) ]   u_- = normalize(f(flip(x)))
```

`d_c` is the exact parent quadratic form `(u - m_c)^T P_c (u - m_c)` with the
same stored prototypes `m_c = normalize(mu_c)` and the same correlation metric
`P_c = covs_inverted[c]`.  The two-view mean is the readout of a two-view
pooled query — the same reduction that built the prototypes — with no cross
term and no fused-vector distance:

- reduces to the parent readout bit-for-bit when `f(flip(x)) = f(x)`;
- no new parameter, no task index, no class count, no protocol literal;
- readout-only: training trajectory, prototypes, QMC transport, covariances,
  `covs_inverted` and all hyper-parameters untouched;
- deterministic (no RNG draws; the flip is `torch.flip(images, dims=(3,))`,
  identical to `create_distributions`).

## Code changes

- `src/approach/h6_c074_ttfc.py` (new): `flag_enabled`, `two_view_features`,
  `two_view_dist`, `flip_displacement_stats`, `decision_change_stats`.
- `src/approach/h6_invariant_ops.py`: appended-last flag
  `use_two_view_flip_consistent_readout: bool = False`.
- `src/approach/glia61/config.py`: flag enabled on the `H6-AR` entry only.
- `src/approach/bicyc.py`: `from . import h6_c074_ttfc`; `Appr.eval` bayes
  branch scores `dist = two_view_dist(features, self.model(flip(images)), ...)`
  when the flag is on and accumulates query / changed-argmin / flip-distance
  counters; parent arithmetic when off.
- `src/approach/bicyc_lebt_apg.py`: import `h6_c074_ttfc`; `post_train_process`
  emits one `h6_c074_ttfc` record per stage via `_apg_emit`
  (`ttfc_active`, `ttfc_queries_delta`, `ttfc_changed_delta`,
  `ttfc_changed_frac_delta`, `ttfc_flip_dist_mean_delta`).
- `tests/test_h6_c074_ttfc.py` (new): Verification Contract V1–V7.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's stored prototypes are pooled two-view means of f(x) and f(flip(x)) while the canonical readout scores each query with the single unflipped view; the resulting -d/2 per-class view offset and single-view query noise distort the cross-task decision competition. Scoring the mean of the parent quadratic form over the query's two views aligns the query convention with the stored prototype convention, readout-only.", "falsifier": "ttfc_flip_dist_mean_delta ~ 0 or ttfc_changed_frac_delta == 0 on all stages (inert), or verified active telemetry yet any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or systematic thin-cell / acquisition regression vs the C015 parent profile.", "activation_counts": ["lebt", "apg"], "effect_counters": {}} -->

## Falsifier summary

Inert (flip displacement ≈ 0 or zero changed decisions); active but
non-binding (verified active telemetry yet six signed deltas not all > 0 or
coverage below 8/10 / 16/20); wrong-direction cohort effect; harmful
(consistent thin-cell regression vs the C015 parent profile).  Formal
10ep/30ep/200ep Gate verdicts are Controller-owned.
