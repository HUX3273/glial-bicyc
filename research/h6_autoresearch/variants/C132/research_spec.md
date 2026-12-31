# C132 VSP — held-out validation-split estimation of newborn prototypes

## 1. Problem and failure context

Evolve round for the failed reference **C129 (MGBR)** (sha `f994be89b379…`,
200ep `ALGORITHM_GATE_FAILED`) and sibling **C130 (SCTW)** (sha
`92599602ee7f…`, 200ep `ALGORITHM_GATE_FAILED`), both delivered on the C122
(AVP) development-parent lineage.  Worktree base `a12bb192` = C120 + harness
(content-identical to `1777e158` in `src/` and `tests/`); C122 AVP is ported
verbatim as the documented development parent, exactly as in C129/C130.

Raw 200ep facts (seeds `[0,1]`, P0 = 10x10, P3 = 20x5):

* **C129**: all six 2-seed mean deltas positive (P0 `+1.240/+1.160/+0.420`;
  P3 `+0.636/+0.250/+2.400`), coverage P0 `[8,7]/10`, P3 `[10,10]/20` → fails
  only on coverage.
* C129's **diagonal** (newborn-task all-class tag accuracy) delta is positive
  on the pre-LEBT tasks and negative with growing hop count on LEBT tasks
  (P3 s0 `t5..t19`: `+0.6 … -15.8`; s1 to `-23.0`), and several tasks recover
  one boundary later (P3 s0 t18 diag 46.0 → final 55.6 while B0 goes 61.8 →
  56.0).  The newborn cohort's own readout is anomalously weak **right after
  birth**.
* C130's state-side covariance-trace gauge did not help (P3 `d_A_inc -0.485`,
  `d_A_last -0.265`, coverage `[11,13]`).
* C129's bypass release was active (`mgbr_release_frac_delta=0.93`,
  `mgbr_mastery_epochs=174.6`) and still left the late-hop newborn deficit.
  A sibling candidate (C131, this round) attacks the remaining training-side
  anchor gate; C132 attacks a different object entirely.

## 2. Core hypothesis

Every stored class prototype is estimated from the backbone's features on the
task's **training split** (`bicyc.Appr.create_distributions`):

```
mu_c    = mean_{(x,y=c) in train}  f(x)   (pooled unflipped + flipped views)
Sigma_c = cov_{(x,y=c) in train}   f(x)   (same pooled two-view features)
m_c     = normalize(mu_c) ,  P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))
d_c(u)  = (u - m_c)^T P_c (u - m_c) ,  u = normalize(f(x_query)) .
```

At short budgets the training features of a task are close to the feature
distribution of unseen images from the same classes.  At long budgets the
backbone is optimised on the same 450 images per class for up to 200 epochs
with a task-local linear CE head: the training features move to satisfy the
CE margins and are partly memorised, while the features of unseen queries do
not move.  The training-split prototype `mu_c` is therefore **displaced** from
the query distribution of class c (`||mu_c - E[f(x_unseen)]|| > 0`).

The deployed readout is, after the 3x diagonal shrink and correlation
normalisation (`R_c = 0.75 I + 0.25 Corr_c`), ~75% cosine nearest-prototype
competition.  A query of the newborn class c wins only if

```
cos(u, m_c) > max_{old j} cos(u, m_j) - (class-specific metric terms).
```

A prototype displacement `delta_c` reduces `cos(u, m_c)` by roughly
`||delta_c^perp|| / ||mu_c||`, while the ~50-95 transported old prototypes
supply a dense field of competitors (`max_old cos` high).  The newborn capture
probability therefore increases with the displacement, and the displacement
grows with the number of training epochs (the memorisation / generalisation
gap) — which is why the collapse is a **200ep** effect and not a 30ep effect,
and why it is worst for the last tasks (deepest into the trained backbone).

**Hypothesis: at long budgets the newborn prototypes are displaced by
training-split memorisation; estimating the newborn Gaussian sufficient
statistics on the task's held-out validation split (`val_loader`: a 10%
per-class split of the current task's training images that the CE optimiser
never sees) removes the displacement and restores the newborn cohort's
competitiveness in the deployed readout, without touching training, transport
or the readout rule.**

## 3. Mechanism

At the end of task `t`, after the parent `create_distributions` appended the
training-split newborn rows and **before** the PGQ birth cloud is generated:

```
for each newborn class c (global label g = c + task_offset[t]):
    idx_c = { i in val split : label_i == g }
    if |idx_c| < 2: keep the parent training-split prototype (fail closed)
    F_c  = [ f(x) for x in val_c ] union [ f(flip x) for x in val_c ]  (2 x 50 = 100 rows)
    mu_c^val    = mean(F_c)
    Sigma^val   = cov(F_c)
    cov_c^val   = shrink_cov(Sigma^val, self.shrink)   (diag if strategy == "diag")
    means[row_c] = mu_c^val ; covs[row_c] = cov_c^val ; covs_raw[row_c] = Sigma^val
```

The val transform is the deterministic evaluation-side transform already used
by the parent (`val_loader.dataset.transform`), the forward pass runs in
`model.eval()` under `torch.no_grad()`, and the split is consumed by plain
batching (no DataLoader workers) so no RNG is consumed and the training
trajectory is bit-identical.

Online measurement at every birth (telemetry): the cosine and relative norm
gap between the parent training-split prototype and the val-split prototype,
and the paired split-half val mean cosine (noise floor of the val estimate
itself: even vs odd val image indices, both views pooled).

Properties:

* The validation split is a held-out sample of the **same** current-task
  training distribution; no evaluation-split data, no old-task data, no labels
  other than the current task's own labels, no task id / protocol constant.
* The readout metric `P_c`, the means' two-view pooled convention, the
  boundary transport, the CE head, the training losses and the eval rule are
  unchanged; only where the newborn sufficient statistics are estimated from
  changes.
* Budget-monotone: the train/val prototype gap grows with the number of
  training epochs, so at 10ep the replacement is close to the parent (small
  gap + 100-sample val noise) and at 200ep it acts on a memorised prototype.
* Fail-closed: missing val fields, empty val split or `< 2` val images for a
  class keep the parent prototype and are counted in `vsp_fallback`.

## 4. Mathematical derivation of the capture margin

Let `u` be a query feature of newborn class c (unit vector), `m_c^tr =
normalize(mu_c^tr)` the training-split prototype, `m_c^val = normalize(mu_c^val)`
the held-out prototype, and `m_j` (`j` in old cohort) the transported old
prototypes.  Write `mu_c^tr = mu_c^* + delta_c` with `E[mu_c^val] = mu_c^*`
(unbiased for the unseen-feature mean) and `||delta_c||` the memorisation
displacement.  For small angles,

```
cos(u, m_c^tr) = cos(u, m_c^*) - <u, delta_c^perp> / ||mu_c^*|| + O(||delta||^2) .
```

Because the readout is dominated (75% weight after the 3x shrink, `R_c = 0.75
I + 0.25 Corr_c`) by the cosine term, the capture event for a query is

```
capture  <=>  min_{old j} d_j(u) < d_c(u)  ~  cos(u, m_c) < max_j cos(u, m_j) ,
```

and the displacement shifts the boundary by `-<u, delta_c^perp>/||mu_c^*||`.
Averaging over the query distribution of class c:

```
P(capture)  ~  Phi( (max_j cos(u, m_j) - cos(u, m_c^*)) / s_u )  evaluated at a
              margin shifted by  -||delta_c^perp|| / ||mu_c^*|| .
```

Replacing `mu_c^tr` by `mu_c^val` removes `delta_c` and leaves only the
val-split sampling error with standard deviation `~ ||Sigma_c||^{1/2} / sqrt(100)`
in the tangent plane, which is measured online (`vsp_noise_cos_mean`) and can
be compared directly with the measured gap (`vsp_gap_cos_mean`).  Both are
cosines, so "the displacement exceeds the estimator noise" means
`1 - vsp_gap_cos_mean > 1 - vsp_noise_cos_mean`.  The premise is supported only
if that inequality holds at 200ep and the newborn diagonal rises after the
replacement.

## 5. Code mapping

* New `src/approach/h6_c132_vsp.py`: `flag_enabled`, `class_two_view_features`,
  `estimate_class_stats`, `replace_newborn_prototypes`.
* `src/approach/bicyc_lebt.py`: import `h6_c132_vsp`; in
  `create_distributions` immediately after `super().create_distributions(...)`
  and **before** the PGQ `on_birth` loop (so the birth cloud matches the
  state), call `h6_c132_vsp.replace_newborn_prototypes(self, t, val_loader,
  num_classes_in_t)` and emit its record through `self._apg_emit`.
* `src/approach/h6_invariant_ops.py`: `use_validation_split_prototypes`
  (appended last, default False).
* `src/approach/glia61/config.py`: enabled on `H6-AR` only.
* `tests/test_h6_c132_vsp.py`: contract tests T1-T5.
* C122 AVP ported verbatim as development-parent base (`h6_c122_avp.py`, two
  call sites, flags, H6-AR entry, `tests/test_h6_c122_avp.py`).

## 6. Invariants

* Training path bit-identical: no loss, no gradient, no RNG consumption, no
  optimizer/LR change; the hook runs inside the existing `@torch.no_grad()`
  `create_distributions` after the backward pass of the task.
* Old rows of `means`, `covs`, `covs_raw` untouched; only the `n_new` newborn
  rows are rewritten before they are ever used.
* The two-view pooling, `shrink_cov(., self.shrink)` and `diag` processing
  match the parent exactly.
* Fail-closed on missing/insufficient validation data.
* No evaluation-split data, no old-class data, no protocol/task-id constants.

## 7. Verification contract

1. Flag true only for H6-AR with the flag; false for default/legacy/other
   variants and under `GLIA_H6_VSP=0`.
2. Replacing newborn rows: the last `n_new` rows equal the two-view pooled
   val-split mean / cov / raw cov (checked against an independent reference
   forward), old rows unchanged, deterministic and RNG-free.
3. Telemetry: `vsp_active=1`, `vsp_classes`, `vsp_samples`, `vsp_fallback`,
   `vsp_gap_cos_mean/min`, `vsp_gap_rel_mean`, `vsp_noise_cos_mean` numeric;
   gap cosines equal `cos(mu_train, mu_val)`.
4. Fail-closed: missing val fields or `< 2` val images for a class leave the
   parent row unchanged and are counted in `vsp_fallback`.
5. Source wiring: flag, H6-AR config entry, hook between the parent
   `create_distributions` and the PGQ birth loop, event name.

## 8. Predicted effects

* **10ep (seed 0)**: small measured train/val gap; val estimate noise ~0.1σ;
  10ep metrics close to the C122 parent (expected to stay within the screen
  margins: P0 10/10, P3 16/20).  If tuning is needed, the dead-zone-free design
  is kept and any drift is reported honestly.
* **30ep (seed 0)**: the gap grows; newborn diagonal at or above parent.
* **200ep (seeds 0,1)**: the newborn prototype is de-biased; predicted newborn
  (diagonal) delta lift of a few pp on the late LEBT tasks (C129 P3 s0 t14..t19
  `-8.0/-12.2/-6.6/-10.0/-15.8/-11.4`), lifting terminal coverage by ~2-4 tasks
  per seed while the retention surplus (F_last) is preserved (all prototypes,
  old and new, are evaluated on unseen queries).  Note that C132 is orthogonal
  to the anchor gate; if combined in future work the effects should add.
* **Long horizon**: the train/val gap is monotone in epochs, so the correction
  is small at short budgets and largest at 200ep — a budget-adaptive mechanism
  by construction, without any budget constant.

## 9. Falsification conditions

* `vsp_active == 0` or `vsp_classes == 0` on any cell; or the flag-off path
  differs from the parent arithmetic.
* Gap not above noise: `1 - vsp_gap_cos_mean <= 1 - vsp_noise_cos_mean`
  (measured displacement no larger than the val estimator's own noise) at
  200ep → the memorisation-displacement premise is false.
* Replacement active (`vsp_classes == n_new`) without newborn diagonal
  improvement relative to C129 200ep.
* Harmful: any of the six 10ep signed deltas <= 0 or 10ep coverage P0 < 8/10 /
  P3 < 16/20; or 30ep/200ep retention collapse; or replacement degrading the
  pre-LEBT (t<5) tasks whose prototypes were previously accurate.

## 10. Experiment plan (Controller-scheduled; Worker runs no GPU training)

* 10ep seed0 (P0, P3): confirm `vsp_classes == n_new`, `vsp_gap_cos_mean`,
  `vsp_noise_cos_mean`; six signed deltas and coverage vs parent.
* 30ep seed0: gap growth with budget; coverage.
* 200ep seeds `[0,1]`: gap vs noise floor at every task, per-task newborn
  diagonal and final deltas, coverage and the six mean deltas.
* Stop: any 10ep delta <= 0; gap <= noise at 200ep; no newborn improvement.

## 11. History and novelty

No prior candidate estimated prototypes on a held-out split (keyword search
over all 132 mechanism fingerprints: `validation`, `held-out`, `memoriz`,
`val split`, `val_loader`, `overfit` — only C044 mentions held-out in an
unrelated context; C060/C074/C076/C101/C113 changed *how* training-split
features are pooled/scored, never *which* split estimates the prototype).
Closest families and their differences:

* C060 VMWB / C076 VMMP / C101 PVQ / C113 PVQ-FNIR: change the view convention
  or the query scoring of the stored training-split Gaussian; all use the
  training split, so training-split memorisation displacement is untouched.
* C071 LVC / C126 NPCT / C046 / C124: readout-side metric/score corrections
  on the same training-split prototypes; C132 leaves the metric and score
  rule untouched and de-biases the prototype estimate itself.
* C125/C130: state-transport gauges on the old cohort; C132 touches neither
  transport nor old rows.
* C131 (this round): opens the distiller gate of the anchor map (training-side
  plasticity); C132 is a prototype-estimation (data-split) mechanism with no
  training-path change — independent causal explanation, object, path and
  falsifier.

## 12. Manual research requirements

`task.manual_research` is absent (no binding manual requirements this round).
