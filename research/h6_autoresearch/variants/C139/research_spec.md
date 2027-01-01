# C139 EBPC — empirical-Bayes held-out bias correction of newborn prototypes

Task: `candidate_C139_01_0f682485` (generation 1, variant A, candidate `C139`).
Base: `worktree_base_sha = f9b4d9f0414c9feaf17ddbe0f98d496fe287f4ee`
(= C120 `98630fa47` + harness sync `24678f06be47`).
Task parent: **C120** (sha `98630fa470593443708fd9c676bf51085263d65a`).
Context references: C137 (stage200_failed) and sibling C138 (stage200_failed)
from the previous round; the strongest 200ep configuration of the lineage is
C131 (C120 + C122 AVP + C131 MGO), coverage P0 `[8,7]/10`, P3 `[13,11]/20`,
all six deltas positive.

> This is a `kind = "candidate"` task: `output_schema.postmortem_fields` is
> empty and `task.manual_research` is absent (`null`). No manual-research
> requirements apply; the shared `failure_context` (C137 / C138) is treated
> as historical evidence to reason about, not as an evolve postmortem
> deliverable.

## 1. Problem and hypothesis

### 1.1 What the 200ep evidence establishes

Across the whole C074 -> C122 -> C131/C135/C136/C137/C138 lineage the 200ep
gate fails in the same shape:

* all six 2-seed mean deltas are positive for the strongest members
  (C131 P0 `+1.377/+1.890/+1.810`, P3 `+0.796/+0.980/+6.045`; C137 P0
  `+1.378/+1.955/+1.945`, P3 `+0.744/+0.805/+6.055`);
* the per-task *terminal* deltas (`acc_tag[k-1][i] - b0[k-1][i]`) are
  strongly positive on the early tasks (C137 P3 s0 `+17.0/+9.6/+8.4/+13.4/
  +14.8/+5.0/+8.2/+3.2/+2.0/+3.6`) and negative on the late ones
  (`t16..t19 = -8.2/-15.6/-6.6/-20.2`, P0 s1 `t6..t9 = -0.5/-2.8/-0.7/-2.5`);
* the per-task *diagonal* delta (`acc_tag[i][i] - b0[i][i]`, the immediate
  acquisition of the task's own classes) is positive/neutral on the
  pre-LEBT tasks and negative from the LEBT onset (C137 P3 s0 `t14..t19 =
  -16.2/-15.8/-12.6/-22.4/-23.8/-20.2`), i.e. the deficit is *newborn
  acquisition*, not retention;
* terminal coverage is `[8,6]` on P0 and `[13,11]` on P3, short of the
  per-seed `8/10` and `16/20` requirement, although the average row accuracy
  and the forgetting surplus are large.

The deployed readout (`bicyc.Appr.eval` via `patch_eval_official`) is

```
u        = normalize(f(x))
m_c      = normalize(mu_c)
d_c(u)   = (u - m_c)^T P_c (u - m_c) ,   P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))
```

with the 3x-mean-diagonal ridge. Since `shrink_cov(Sigma, 3) = Sigma +
3 mean(diag Sigma) I` and `norm_cov` divides by the per-dimension standard
deviations, `P_c = 4 (R_c + 3 I)^{-1}` where `R_c` is the class correlation
matrix, with `sum eig(R_c) = S = 64`. Because the deployed correlation
condition numbers of both cohorts are only ~3.5-5 after that ridge (C137
200ep telemetry: `cnct_kappa_new_mean_before = 3.48/3.62`,
`cnct_kappa_ref = 4.56/5.03`), the precision matrices deviate from the
identity by roughly +-15-20% and the readout is an almost isotropic cosine
nearest-prototype rule on the unit sphere. The covariance-shape channels
(C126 tempering, C130 trace gauge, C133/C135 linearised covariance write,
C137 cohort conditioning) therefore had little readout leverage, consistent
with their 200ep outcomes.

What is left as the readout's decision input is the *prototype direction*
`m_c`. For the newborn classes it is estimated, at every task end, as the
two-view pooled mean of the current model's features **on the task's
training split**:

```
mu_tr,c = (1/n_tr) sum_{x in train_c} 0.5 (f(x) + f(flip x)) ,  m_tr,c = mu_tr,c/||mu_tr,c||
```

The current backbone is trained 200 epochs on exactly that split with only
the anchor and `loss_ac` as regularisers (C074 200ep telemetry: training
accuracy saturates at ~87% by epoch ~20 and stays there to epoch 199). The
prototype direction is therefore a *memorised-split* estimate, while the
queries it must classify are features of unseen images. This is the
"memorization gap" channel the C136 postmortem explicitly left open
("the remaining channel is the feature-distribution mismatch between
training-split prototypes and test queries; consider a calibrated held-out /
robust newborn prototype estimator with a short-budget-safe dose").

### 1.2 Hypothesis C139

The newborn prototype direction is biased by training-split memorisation.
That bias is *measurable without test labels*: the task's held-out
validation split (the `val_loader` already handed to
`create_distributions`; 10% of the training images per class, unseen by the
CE) yields an unbiased but noisier estimate of the same two-view pooled mean
direction `m_val,c`. An empirical-Bayes shrinkage between the two directions,
whose weight is the estimated bias variance over bias-plus-noise, removes
the memorisation bias *when it exceeds the sampling noise* and is an exact
identity otherwise — a self-dosing correction that is near-inert in the
short-budget regime (where no memorisation gap exists) and acts at long
budgets (where the gap is large).

The hypothesis is falsified if the measured train-held-out angular gap at
200ep is within its own sampling noise (`tau^2 = 0`, mechanism inert), or if
it is large (`w > 0`, the stored direction actually moves) without any
improvement of the late-task terminal / diagonal deltas.

## 2. Mathematical derivation

Let class `c` be a newborn class of task `t`, stored mean `mu_tr,c`, stored
covariance `Sigma_c` (`n_tr` two-view training samples; `n_tr = 2 * 500 =
1000` on P0/P3), and held-out mean `mu_val,c` from `n_val` two-view
validation samples (`n_val = 2 * 50 = 100`). Write `m_tr = mu_tr/||mu_tr||`,
`m_val = mu_val/||mu_val||` and `Delta = m_val - m_tr`.

**Angular observation model.** For features `z = mu + eps`, `eps ~ (0,
Sigma)` around a class mean direction `m`, the normalised sample mean has

```
Var(normalize(zbar)) ~ (I - m m^T) Sigma (I - m m^T) / (n ||mu||^2) ,
```

because `normalize(zbar) - m = (I - m m^T)(zbar - mu)/||mu|| + O(||zbar-mu||^2)`.
The trace of the projected covariance is

```
tr((I - m m^T) Sigma (I - m m^T)) = tr(Sigma) - m^T Sigma m =: perp .
```

Both estimates carry sampling noise (they use disjoint images; the flip
views of one image are correlated, so this slightly under-estimates the true
noise, a conservative bias toward acting):

```
noise_c = perp_c / (n_val ||mu_tr,c||^2) + perp_c / (n_tr ||mu_tr,c||^2) .
```

**Empirical-Bayes weight.** Model `Delta_c = b_c + eps_c` with
`eps_c ~ (0, noise_c/d I)` and a task-level prior `b_c ~ (0, tau^2 I)`
(all newborn classes of the task share the same model and therefore the same
memorisation regime). The posterior mean of `b_c` is
`(tau^2/(tau^2 + noise_c)) Delta_c`. Estimating `tau^2` by the positive-part
method of moments across the task's `n_new` new classes,

```
tau^2 = (1/n_new) sum_k max(0, ||Delta_k||^2 - noise_k) ,
w_c   = tau^2 / (tau^2 + noise_c)                  (0 when tau^2 = 0),
m*_c  = normalize( (1 - w_c) m_tr,c + w_c m_val,c ),
mu*_c = m*_c * ||mu_tr,c|| .
```

**Properties.**

1. *Exact identity* when `tau^2 = 0` or `w_c = 0` (parent state
   bit-identical). Under the null `||Delta||^2/noise ~ chi^2_63/63` has mean
   1, so `max(0, ||Delta||^2 - noise)` is positive with probability ~0.54 per
   class and the pooled `tau^2` is positive with probability ~0.98 for
   `n_new = 5` (higher for P0 `n_new = 10`): the estimator applies a small
   weight even when there is no bias, and the weight tends to one as the
   memorisation gap grows.
2. *Scale invariance*: `||Delta||^2` is dimensionless and `noise_c` is
   invariant to `mu -> s mu`, `Sigma -> s^2 Sigma`; a global rescaling of
   the feature space leaves `w_c` unchanged (verified in tests).
3. *Direction-only, norm-preserving*: the correction is a convex combination
   of two unit vectors followed by re-normalisation; `||mu*_c|| = ||mu_tr,c||`
   exactly, so downstream scale-sensitive consumers of `self.means` are
   unchanged in norm. The stored covariance and `covs_raw` are untouched:
   the 1000-sample training covariance has far lower variance than the
   100-sample held-out covariance, which is what made C132's full val-split
   replacement noisy at 10ep.
4. *No task index, no class count, no protocol literal, no future task*:
   only `self.means`, `self.covs`, the task's own `val_loader` and the
   task's own train labels (for `n_tr`) enter.
5. *Dose*: at 10ep the memorisation gap is small relative to the noise floor
   (noise ~ `perp/(n_val||mu||^2) ~ 1/n_val ~ 0.01` in `1 - cos` units),
   so `w` is small (~0.05-0.25); at 200ep the gap grows with the
   memorisation of the training split and `w` approaches 1.

## 3. Mechanism path and code mapping

| step | location | content |
| --- | --- | --- |
| hook | `bicyc_lebt.Appr.create_distributions` (after `super().create_distributions`, before the PGQ/QMC-GC birth block) | read `n_seen`, `n_old`, `n_new`, `task_offset[t]`, `trn_loader.dataset.labels` |
| held-out features | `h6_c139_ebpc.collect_val_two_view_means(self.model, val_loader, device, n_new, offset, S)` | one deterministic pass over the task's `val_loader`; both views `f(x)`, `f(flip x)`; per-class sums/counts in float64 |
| correction | `h6_c139_ebpc.apply_ebpc(self.means, self.covs, n_old, n_new, sums, counts, n_tr, task=t)` | modifies the newborn rows of `self.means` in place |
| telemetry | `h6_c139_ebpc.telemetry_record(stats, t)` emitted via `_apg_emit` | one `h6_c139_ebpc` record per task |
| flag | `H6InvariantConfig.use_ebpc_newborn_prototype_correction`, enabled on `H6-AR` only; `GLIA_H6_EBPC=0` kill switch | `flag_enabled(cfg)` |

The flag-off path is bit-identical to the parent (no val pass, no state
write). The held-out pass runs once per task end over 250 (P3) / 500 (P0)
images and restores the model's prior `training` mode.

## 4. Invariants

* Only rows `n_old .. n_old+n_new-1` of `self.means` are written; rows of
  the old cohort, `self.covs`, `self.covs_raw`, `covs_inverted`,
  `task_offset`, the LEBT/APG state and the training path are unchanged.
* `torch.isfinite` is checked on every estimate; degenerate rows (zero norm,
  missing held-out counts, non-finite) keep the parent row
  (`ebpc_fallback_classes`).
* `w_c in [0, 1]`; the corrected direction lies on the geodesic between the
  training and held-out directions; `||mu*_c|| = ||mu_tr,c||`.
* No use of the test split, no labels outside the task's own training labels
  and validation split, no task index in the decision, no protocol literal.

## 5. Verification contract

* `tests/test_h6_c139_ebpc.py` (10 tests): flag/env kill switch; H6-AR config
  enables the flag; two-view held-out collection matches a direct
  computation and ignores out-of-range labels; exact identity when the gap is
  zero; correction moves the direction toward the held-out mean, preserves
  the norm, leaves old rows untouched and reports positive `w`/angle/cos
  gain; scale invariance of `w` and `tau^2`; fail-closed on a degenerate row
  and on missing held-out samples; telemetry record shape; wiring presence
  in `bicyc_lebt.py`.
* Related regression (server CPU, independent directory): C122 AVP, C131
  MGO, C074 TTFC, `h6_invariant_ops`, `r341_pgq`, `scope_inert`,
  `h6_c120_vpl`, `h6_c015`, `h6_c009`, `h6_affine_support`, `r346_capsules`,
  `r342_1_readout_parity`, `r352_readout_scope`, `r343_stage1_wiring`,
  `official_metrics`, APG onset/refresh/subspace, `lamb_inert`.
* Stage plan (Controller-owned): 10ep seed0, 30ep seed0, 200ep seeds [0,1],
  v4_dual_channel gates as in `task.gates`; the candidate never runs GPU
  training itself.

## 6. Falsification conditions

1. Miswired / inert: `ebpc_active == 0`, `ebpc_val_classes == 0` or
   `ebpc_val_samples == 0` on any cell; or the `tau^2 == 0` path differs from
   the parent `self.means`.
2. Premise false: at 200ep `ebpc_tau_sq == 0` (the train-held-out gap stays
   within sampling noise) — then the memorisation-bias premise is rejected
   for this readout.
3. Active but ineffective: `ebpc_w_max > 0` and `ebpc_angle_move_max > 0` at
   200ep while the late-task terminal / diagonal deltas do not improve
   relative to the C131 reference (`t14..t19` P3, `t7..t9` P0).
4. Harmful: any of the six 10ep signed deltas <= 0, or 10ep coverage
   P0 < 8/10 / P3 < 16/20; or `d_F_last <= 0` at 30ep/200ep with no coverage
   gain; or the old-task terminal surplus collapses.
5. Invariant violation: norm not preserved, old rows or covariances modified,
   or a task-index / protocol / test-split dependence introduced.

## 7. Relation to prior attempts (novelty)

* C132 VSP replaced the newborn mean **and** covariance by the val-split
  estimate unconditionally and failed 10ep on P0 `d_A_inc = -1.05` (the
  100-sample covariance is noisy and the correction is not dose-aware).
  C139 keeps the 1000-sample covariance, corrects only the direction, and
  uses an empirical-Bayes weight whose dose is derived from the measured gap
  versus noise (exact identity when there is no detectable bias).
* C060 (view-mismatched birth estimator), C074 TTFC, C101 PVQ, C076 VMMP are
  view-convention estimators of the *same* training-split features; they do
  not use held-out data and do not address memorisation bias.
* C071 (log-volume), C046 (precision trace), C124 (hubness), C137 (cohort
  conditioning) edit the readout *metric*; C139 leaves the metric, the
  covariance and the old cohort untouched and edits only the newborn
  prototype *direction*.
* The mechanism is state-side and eval-relevant only: it does not modify the
  training objective, the anchor, the APG routing, the transport or the
  readout code.
