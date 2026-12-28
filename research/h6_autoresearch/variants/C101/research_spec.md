# C101 — PVQ: Pooled-View Query Readout of the Canonical Classifier

- **candidate_id**: `C101` (variant_key **A**, `variant_worktrees[0]`)
- **base commit**: `4ec168c2c4ebd968e782191fa9a85cae0dc082bf` (C074 `3e2b5361` + harness sync `b54ff770`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: evolve (failed reference C100; sibling failure C099)

---

## 1. Scientific question and hypothesis

H6-AR's stored class memory is a **two-view pooled Gaussian**.  In
`bicyc.Appr.create_distributions` (bicyc.py:550-595) every training image of a
class contributes both clean-view features `f(x)` and `f(flip(x))` to one
per-class buffer; the stored prototype is the pooled mean
`mu_c = mean_{pool} z` and the stored covariance is the pooled covariance
`Sigma_c = cov_{pool} z`.  At evaluation the canonical readout
(`bicyc.Appr.eval`, reached through `patch_eval_official` in
`fsccl74/run_h6_reset.py:81-101`) L2-normalises the query and the stored
prototype and scores `q_c(u) = (u - m_c)^T P_c (u - m_c)` with
`m_c = normalize(mu_c)` and `P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))`.

The C074 base (TTFC) scores each query by the mean of that quadratic form
over the query's two **separately L2-normalised** views:

```
s_c^{TTFC}(x) = 0.5 [ q_c(u_+) + q_c(u_-) ],
u_+ = normalize(f(x)),  u_- = normalize(f(flip(x))).
```

For any symmetric PSD `P_c` the exact identity

```
0.5 [q_c(u_+) + q_c(u_-)] = q_c(u_bar) + 0.25 (u_+ - u_-)^T P_c (u_+ - u_-),
u_bar = (u_+ + u_-)/2
```

shows two residuals that TTFC leaves in the query estimator:

1. **Class-dependent flip-chord penalty.**  TTFC adds
   `0.25 delta^T P_c delta` with `delta = u_+ - u_-` on top of the pooled
   score.  Its leading term is `0.25 d_c^T P_c d_c / ||mu_c||^2`, where
   `d_c` is the class's systematic flip displacement: classes whose flip
   moves features strongly (or whose precision is large along the flip axis)
   are penalised systematically, independent of where the query is.
2. **Non-commuting estimator conventions.**  TTFC normalises each view
   *before* averaging (mean of normalised views), whereas the stored
   prototype is normalise(mean of raw two-view features).  The two
   operations do not commute when the two views have different feature
   norms; the mismatch is a class-dependent angular bias on the pool axis.

**Hypothesis (PVQ).**  The readout-consistent query statistic for a pooled
two-view Gaussian memory is the L2-normalised **pooled raw query feature**

```
z_pool(x) = 0.5 (f(x) + f(flip(x))),   u_pool(x) = z_pool(x) / ||z_pool(x)||,
s_c^{PVQ}(x) = q_c(u_pool(x)),
```

scored once with the unchanged stored prototypes and precision matrices.
PVQ (i) uses exactly the prototype's averaging-then-normalising convention;
(ii) eliminates the class-dependent flip-chord penalty; (iii) pools the two
views' within-view noise before the quadratic form (the mean is the
sufficient statistic of two equal-covariance Gaussian observations), which
reduces the expected true-class score noise relative to wrong-class scores
while still cancelling the systematic view offset exactly (the midpoint of
the view means equals the pooled mean).  It is parameter-free, eval-only,
protocol-agnostic and reduces bit-for-bit to the parent readout (and to
TTFC) whenever `f(flip(x)) == f(x)`.

**Why this is not a variant of an already-falsified family.**
C074 TTFC averages *scores* over separately normalised views; C076 VMMP
models a two-component view mixture with two transported components;
C060 VMWB changed the *birth moment* estimator; C071/C072/C046/C054/C043
edit additive priors, the origin, or the metric matrix.  PVQ changes none of
these objects: prototypes `m_c`, covariances, `covs_inverted`, transport,
training and prototypes are untouched; the object is the **query feature
pooling** `z_pool = 0.5(z_+ + z_-)` before normalisation, which no candidate
in C001–C100 implements (C074's own spec explicitly considered and rejected
a fused query vector).  C101 does not propose a new loss, mask, transport
or state write.

**Cross-protocol argument.**  Both protocols build every class prototype by
pooling two views in `create_distributions` and evaluate queries with the
same readout; the pooling rule is identical for every class, stage and
protocol (no task index, no class count, no protocol literal, no scalar),
and acts on every stage including the pre-onset tasks t0–t4, so it is
orthogonal to the boundary-transport channel.  It targets the recurring
cross-task arbitration losses documented for the C074 base: P3 t8/t13
(relative retention) and t14/t19 (acquisition), P0 t5/t9.

---

## 2. Historical evidence basis (facts, numbers, references)

- Parent C074 TTFC 10ep seed0 v3_strict PASS: P0 `+1.990/+0.767/+1.740`,
  coverage 8/10 (uncovered t5 -0.4, t9 -1.7); P3 `+1.780/+0.924/+0.680`,
  coverage 16/20 (uncovered t8 -0.8, t13 -2.6, t14 -1.0, t19 -3.0; t11 tie
  0.0 covered).  Evidence `7fe1d03e`.
- Parent C074 fails long horizon: 30ep P0 `+1.36/+1.198/-0.23` cov 7/10, P3
  `+2.41/+1.192/+0.52` cov 14/20; 200ep P0 A_last -0.16 cov 6/10, P3 F_last
  +5.19 (worse) cov 9–10/20 with T11–T19 immediate deficit ≈ -16 pp
  (`research/analysis/C074_200ep_taskwise_acquisition_posttraining_analysis.md`).
- C076 VMMP (two-component view mixture, transport+readout) 10ep PASS P0
  8/10 P3 16/20; 30ep P3 18/20 cov, P0 d_F_last -0.35 cov 7/10 (`ea46f2e8`,
  `63c974e3`).  C076's 10ep per-task deltas are nearly identical to C074's,
  showing view-model changes can preserve the trajectory while moving thin
  cells.
- C060 VMWB (unflipped-mean + within-view covariance *at birth*) 10ep FAIL:
  P0 cov 7/10, P3 cov 14/20 — fixes the prototype side, not the query side.
- Readout-side candidates on the C015 parent: C071 log-volume FAIL
  catastrophic (0/10, 3/20); C072 centroid FAIL (7/10, 15/20, F negative);
  C046 precision-trace equalisation FAIL (6/10, 16/20); C054 tangent
  projection FAIL (8/10, 15/20); C043 pooled correlation FAIL (4/10, 14/20).
  These edit the metric matrix or additive priors; PVQ edits the query
  feature convention only.
- Source facts (base `4ec168c2`):
  - `bicyc.py:550-595` `create_distributions`: pools `self.model(images)`
    and `self.model(torch.flip(images, dims=(3,)))` into one per-class
    buffer; `mu = class_features.mean(dim=0)`, `cov_raw = torch.cov(...)`.
  - `bicyc.py:682-742` `eval`: single `features = self.model(images)`;
    `is_normalization=True` (runner `--normalize`) normalises features and
    means; `dist = diff^T covs_inverted diff`; `argmin`.
  - `bicyc.py:700-735` C074 TTFC branch: `two_view_dist` over the two
    normalised views.
  - `fsccl74/run_h6_reset.py:81-101` `patch_eval_official`: LEBT-active
    stages evaluate with `bicyc.Appr.eval` — the canonical `acc_tag` path.
  - `glia61/config.py:354-362`: H6-AR enables TTFC
    (`use_two_view_flip_consistent_readout=True`).

---

## 3. Mathematical derivation

### 3.1 Stored memory convention

For class `c`, let the pooled training sample be `{z_i^+ = f(x_i), z_i^- =
f(flip x_i)}_{i=1..n}` (n = 500 CIFAR-100 train images → 1000 features).
The stored state is

```
mu_c   = (1/2n) sum_i (z_i^+ + z_i^-)
Sigma_c = cov_pool({z_i^+, z_i^-})
```

and the readout prototype is `m_c = normalize(mu_c)`.

### 3.2 The three query rules and their exact relation

Let `q_c(u) = (u - m_c)^T P_c (u - m_c)` with `P_c` symmetric PD.

```
parent : s_c^{P}(x)   = q_c(u_+)                                      [u_+ only]
TTFC   : s_c^{T}(x)   = 0.5 [q_c(u_+) + q_c(u_-)]
PVQ    : s_c^{V}(x)   = q_c( normalize( 0.5 (z_+ + z_-) ) )
```

Write `delta = u_+ - u_-` and `u_bar = (u_+ + u_-)/2`.  Because the linear
terms cancel in pairs,

```
s_c^{T}(x) - q_c(u_bar) = 0.25 delta^T P_c delta  >= 0.
```

The two differences between `q_c(u_bar)` and `s_c^{V}` are the
normalisation order: `u_bar = 0.5(normalize(z_+) + normalize(z_-))` vs
`u_pool = normalize(0.5(z_+ + z_-))`.  By the triangle inequality they
coincide whenever `||z_+|| = ||z_-||`; otherwise their difference is
`O(| ||z_+|| - ||z_-|| | / ||z_pool||)` and has zero mean on a symmetric
view distribution only after pooling raw features first.

### 3.3 Expected score of the true class

Let the true class have view-conditional means `mu^± = mu ± d/2` and shared
within-view covariance `Sigma_w`.  For a query from class `c`:

- TTFC: `E[s_c^{T}] = tr(P_c Sigma_w)/||mu||^2 + (d^T P_c d)/(4 ||mu||^2)`
  plus the wrong-class terms; the second term is a class-dependent constant
  penalty proportional to the flip displacement.
- PVQ: `z_pool = mu + 0.5(eps_+ + eps_-)` has covariance
  `Sigma_w/2` and zero systematic offset (`0.5(mu^+ + mu^-) = mu`), so

```
E[s_c^{V}] = 0.5 tr(P_c Sigma_w)/||mu||^2 + O(||d||^4)
```

The query-noise contribution of the true class is halved and the
class-dependent `d`-chord penalty is removed.  For a wrong class `k` the
mean separation terms are unchanged by view averaging (both rules cancel
the systematic offset in the mean).  The result is a sharper, class-neutral
margin for the true class — the property needed on the thin arbitration
cells (P3 t8/t13/t14/t19; P0 t5/t9).

### 3.4 Properties / invariants

1. `f(flip x) = f(x)` for all x ⇒ `dist_PVQ = dist_TTFC = dist_parent`
   bit-for-bit (V4).
2. No training path, prototype, covariance, `covs_inverted`, transport or
   metric matrix is touched: the change is exactly one evaluation-time
   estimator convention (query only).
3. Scale-invariant in the same way as the parent: `normalize` removes any
   positive feature rescaling.
4. Parameter-free; no task index, class count or protocol literal; the same
   rule applies to every class and stage.

---

## 4. Mechanism path and code mapping

- New `src/approach/h6_c101_pvq.py`:
  - `flag_enabled(cfg)`: True iff `cfg.use_pooled_view_query_readout` and
    `GLIA_H6_PVQ != "0"` (kill switch).
  - `parent_single_view_dist(z, means, covs_inverted, normalize)`: exact
    parent quadratic form.
  - `pooled_view_stats(z_pos, z_neg, z_pool)`: `pvq_queries`,
    `pvq_pool_shift_mean` = mean `||u_pool - 0.5(u_+ + u_-)||`,
    `pvq_pool_shift_rel`, `pvq_flip_dist_mean` = mean `||u_+ - u_-||`.
  - `pooled_two_view_dist(z_pos, z_neg, means, covs_inverted, normalize)`:
    returns `(dist_pvq, dist_ttfc, stats)`; `dist_pvq` is
    `q_c(normalize(0.5(z_+ + z_-)))`; `dist_ttfc` is the paired TTFC score;
    stats add `pvq_changed_count`, `pvq_changed_frac`.
- `src/approach/bicyc.py` (`Appr.eval`, bayes branch): import module.  When
  `h6_c101_pvq.flag_enabled(_ttfc_cfg)`, compute `z_neg =
  self.model(torch.flip(images, dims=(3,)))`, `dist, _d_ttfc, _pst =
  pooled_two_view_dist(...)`, use `dist` for `argmin`, and keep the C074
  TTFC accumulators (`_ttfc_eval_*`) plus the PVQ accumulators
  (`_pvq_eval_queries`, `_pvq_eval_changed`, `_pvq_eval_shift_sum`,
  `_pvq_eval_flip_sum`) populated.  Else if TTFC is enabled keep the
  existing TTFC branch unchanged; else the parent branch unchanged.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_pooled_view_query_readout: bool = False`.
- `src/approach/glia61/config.py`: `use_pooled_view_query_readout=True`
  added on H6-AR only (`FROZEN_H6_EFF` hash unchanged).
- `src/approach/bicyc_lebt_apg.py`: `post_train_process` emits one
  `h6_c101_pvq` record per stage via `_apg_emit` (fields `pvq_active`,
  `pvq_queries_delta`, `pvq_changed_delta`, `pvq_changed_frac_delta`,
  `pvq_pool_shift_mean_delta`, `pvq_flip_dist_mean_delta`) and prints a
  diagnostic line.
- `tests/test_h6_c101_pvq.py`: V1–V8 CPU contract tests.
- `tests/test_h6_c074_ttfc.py`: minimal adaptation — the two TTFC
  eval-integration tests construct their config with
  `dataclasses.replace(candidate_h6_config("H6-AR"),
  use_pooled_view_query_readout=False)` so they continue to isolate the
  C074 readout from the new C101 query mode.

---

## 5. Verification Contract

- V1 flag: present only on H6-AR; default `H6InvariantConfig` False;
  `GLIA_H6_PVQ=0` disables.
- V2 exactness: `pooled_two_view_dist` equals an independent float
  reference for both `normalize=True/False`; TTFC arm equals
  `0.5(q(u_+)+q(u_-))` exactly.
- V3 algebra: `0.5(q(a)+q(b)) = q((a+b)/2) + 0.25 (a-b)^T P (a-b)`
  (unnormalised quadratic form) verified numerically.
- V4 identity: `z_+ = z_-` ⇒ PVQ == TTFC == parent and
  `pvq_changed_count == 0`.
- V5 stats: `pvq_pool_shift_mean` equals the mean norm difference between
  `normalize(0.5(z_++z_-))` and `0.5(normalize(z_+)+normalize(z_-))` on
  constructed unequal-norm views; chord mean exact.
- V6 decision-change count/frac exact against manual argmin comparison.
- V7 eval integration through `bicyc.Appr.eval` on a flip-sensitive dummy
  model: PVQ accuracy equals the manual pooled-distance argmin; kill
  switch falls back to TTFC (`GLIA_H6_TTFC` on); flip-invariant model makes
  PVQ and parent agree; counters accumulate.
- V8 source wiring assertions.
- Server CPU: fresh exact-named dir `/tmp/h6_c101_task_c101_r1`, base
  `git archive 4ec168c2`, overlay of the candidate's changed files, SHA256
  verified per file, remote AST rc=0, new tests and the 15-module related
  regression list; dir removed afterwards.  Results are recorded in
  `research_evidence.md`.

---

## 6. Predicted effects, failure and falsification conditions

- **P0**: Parent C074 profile `+1.990/+0.767/+1.740`, coverage 8/10.  PVQ
  should at minimum preserve the trajectory (same prototypes/state) and
  lift the thin acquisition cells (t5/t9) through the sharper pooled query
  score; target six signed deltas > 0, coverage ≥ 8/10.  Telemetry:
  `pvq_changed_frac_delta` non-trivial, `pvq_pool_shift_mean_delta` > 0.
- **P3**: Parent `+1.780/+0.924/+0.680`, coverage 16/20 (t8/t13/t14/t19
  uncovered).  Prediction: removing the class-dependent flip-chord penalty
  and halving query noise should move at least the marginal retention cells
  (t8/t13) and acquisition cells (t14/t19) upward; target six deltas > 0
  and coverage ≥ 16/20.  Main risk: pooled features average away
  view-specific class evidence and change borderline decisions
  unfavourably on the 15–16 covered cells.
- **Long horizon**: PVQ is stateless and parameter-free; the 30ep/200ep
  behaviour is the parent trajectory observed through a cleaner query
  estimator.  It cannot fix the C074 long-horizon training drift alone; if
  query noise is a meaningful share of the terminal/gap margins, the
  improvement should persist across budgets because the estimator rule is
  identical at every stage.
- **Falsification conditions**:
  1. Inert: `pvq_changed_frac_delta == 0` on all stages (or
     `pvq_pool_shift_mean_delta == 0` and identical decisions), so the
     pooling convention is a no-op and the hypothesis is untested.
  2. Active but non-binding: non-zero changed fraction/scores yet any of
     the six P0/P3 10ep/30ep seed0 signed deltas ≤ 0 or terminal coverage
     < 8/10 (P0) / < 16/20 (P3).
  3. Query pooling destroys view-specific evidence: P3 t8/t13/t14/t19 do
     not improve while other thin cells flip negative (coverage drops
     below parent even at positive aggregates).
  4. Protocol-specific or long-horizon reversal not explainable by the
     stateless estimator (e.g. PVQ passes 10ep but P0/P3 deltas turn
     negative at 30ep while the state is unchanged).

---

## 7. Experiment plan (Controller-owned)

- 10ep seed0 P0/P3 canonical screen against matched B0 (v3_strict gates,
  live `stage_config.json` / `task.gates` authority).  Read `diag_counts`
  first: `pvq_active`, `pvq_queries_delta`, `pvq_changed_frac_delta`,
  `pvq_pool_shift_mean_delta`, `pvq_flip_dist_mean_delta`, plus the TTFC
  counters; then the per-task terminal delta vector (thin cells P0 t5/t9,
  P3 t8/t11/t13/t14/t19).
- 30ep seed0 confirmation and 200ep seeds [0,1] only if Controller promotes;
  per-stage PVQ telemetry should be stationary (no task-index dependence).
- Stop / reject if inert or any gate condition fails.
