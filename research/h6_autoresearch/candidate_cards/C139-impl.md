# C139 EBPC — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The newborn prototype direction stored at class birth is the two-view pooled mean on the task's training split; at long budgets that split is memorised (train accuracy saturates ~87% by epoch ~20 in C074 200ep telemetry) and the direction is biased relative to the unseen-query distribution, so newborn test queries are captured by transported old prototypes (13.4% -> 50.2%). The task's own held-out validation split measures the bias; an empirical-Bayes shrinkage m* = normalize((1-w) m_tr + w m_val) with w = tau^2/(tau^2 + noise) (tau^2 pooled positive-part method of moments over the task's new classes, noise from tr(Sigma) - m^T Sigma m over n_val and n_tr samples, prototype norm preserved, stored covariance untouched) removes the bias when it exceeds noise and is an exact identity otherwise.", "falsifier": "ebpc_active == 0 or ebpc_val_classes == 0 or ebpc_val_samples == 0 anywhere; or at 200ep ebpc_tau_sq == 0 and ebpc_w_max == 0 (memorisation-bias premise rejected); or ebpc_w_max > 0 with ebpc_angle_move_max > 0 at 200ep without late-task diagonal/terminal improvement relative to C137/C131 200ep; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or d_F_last <= 0 at 30ep/200ep without a coverage gain.", "activation_counts": ["lebt", "pgq", "apg", "ebpc_active"], "effect_counters": {"ebpc_classes": 1.0, "ebpc_val_classes": 1.0, "ebpc_val_samples": 1.0, "ebpc_gap_sq_max": 1e-16, "ebpc_w_max": 0.0}} -->

## Hypothesis

Candidate task after the 200ep failures of C137 (P0 `+1.378/+1.955/+1.945`
cov `[8,6]/10`, P3 `+0.744/+0.805/+6.055` cov `[13,11]/20`) and C138
(P0 `-1.638/-8.395/-14.180`, P3 `-5.864/-13.945/...`). The failure is a
newborn acquisition deficit: terminal deltas are strongly positive on early
tasks (C137 P3 s0 t0 `+17.0`) and negative on late ones (t16..t19
`-8.2/-15.6/-6.6/-20.2`); diagonal deltas fall with hop count after the
LEBT onset (`-16.2 ... -23.8` on P3 t14..t18).

The deployed readout is `bicyc.Appr.eval` (`patch_eval_official`) with
`P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))`. At the deployed conditioning
(C137 200ep: newborn correlation cond `3.48/3.62` vs aged median `4.56/5.03`)
this is an almost isotropic cosine nearest-prototype rule, so the decision
input is the stored prototype *direction*. For a newborn class that direction
is the two-view pooled mean of the current model's features on the task's
**training** split, which the 200-epoch backbone memorises (train accuracy
~87% from epoch ~20). **Hypothesis C139:** the newborn prototype direction is
biased by training-split memorisation; the bias is measurable on the task's
own held-out validation split and an empirical-Bayes shrinkage toward the
held-out direction removes it when it exceeds sampling noise.

## Mechanism

```
mu_tr,c = mean over train_c of the two-view pooled features (n_tr = 1000)
mu_val,c= mean over val_c  of the two-view pooled features (n_val = 100)
m_tr = mu_tr/||mu_tr|| ,  m_val = mu_val/||mu_val|| ,  Delta_c = m_val - m_tr
perp_c  = tr(Sigma_c) - m_tr^T Sigma_c m_tr
noise_c = perp_c/(n_val ||mu_tr,c||^2) + perp_c/(n_tr ||mu_tr,c||^2)
tau^2   = (1/n_new) sum_k max(0, ||Delta_k||^2 - noise_k)
w_c     = tau^2 / (tau^2 + noise_c)                 (0 when tau^2 = 0)
m*_c    = normalize((1 - w_c) m_tr + w_c m_val)
mu*_c   = m*_c ||mu_tr,c||                          (norm preserved)
```

Only the newborn rows of `self.means` are replaced. The stored covariance
(1000 samples) and `covs_raw` are untouched, so the 100-sample held-out
covariance noise that hurt C132 never enters. `w_c` is the posterior ratio of
bias variance to bias-plus-noise variance: near identity when there is no
detectable gap, approaching 1 at long budgets. No task index, no class count,
no protocol literal, no test-split access, no tuned coefficient.

## Code changes

* `src/approach/h6_c139_ebpc.py` (new): `flag_enabled`,
  `collect_val_two_view_means`, `apply_ebpc`, `telemetry_record`.
* `src/approach/bicyc_lebt.py`: import; in `create_distributions` right after
  `super().create_distributions(...)` and before the PGQ/QMC-GC birth block,
  collect the held-out two-view sums over the task's `val_loader`, take
  `n_tr` from `trn_loader.dataset.labels`, apply `apply_ebpc` and emit one
  `h6_c139_ebpc` record via `_apg_emit` (all guarded; any exception leaves
  the parent state).
* `src/approach/h6_invariant_ops.py`: appended flag
  `use_ebpc_newborn_prototype_correction` (default False).
* `src/approach/glia61/config.py`: enables the flag on `H6-AR` only.
* Development-parent port (documented, verbatim from the C137 tree):
  `src/approach/h6_c122_avp.py`, `src/approach/h6_c131_mgo.py`, their
  wiring and tests. The base C120 enables the single-shot VPL closure whose
  30ep/200ep retention collapsed; C122 AVP is its verified replacement and
  C131 (C122 + MGO) is the strongest 200ep base (coverage P0 `[8,7]`, P3
  `[13,11]`, all six deltas positive).
* `tests/test_h6_c139_ebpc.py` (new, 10 tests).

## Verification

Local and independent server CPU runs (fresh /tmp directory per candidate,
payload SHA256 verified, AST parse, new tests + 19-module related regression
+ cleanup). Formal 10ep/30ep/200ep experiments are Controller-owned; no GPU
training is run here.

## Falsifiers

Inert counters; `tau^2 == 0` at 200ep (premise false); active (`w > 0`,
nonzero angle move) without late-task diagonal/terminal improvement at
200ep; any 10ep delta <= 0 or 10ep coverage shortfall; `d_F_last <= 0` at
30ep/200ep with no coverage gain; invariant violation (norm not preserved,
old rows/covariances changed).
