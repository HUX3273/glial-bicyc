# C132 VSP — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "At long budgets the newborn class prototypes stored by create_distributions are displaced by training-split memorisation (the CE head moves training features for 200 epochs while unseen-query features stay put); the displaced prototype loses the 75%-cosine readout competition to the 50-95 transported old prototypes, producing the hop-growing newborn diagonal collapse at 200ep (C129 P3 s0 diag -8.0/-12.2/-6.6/-10.0/-15.8/-11.4 at t14..t19). Estimating the newborn Gaussian sufficient statistics on the task's held-out validation split (val_loader, 50 images/class of the current task's own training data never seen by the CE optimiser) removes the displacement; the gap grows with epochs while the val noise floor is budget-independent.", "falsifier": "vsp_active == 0 or vsp_classes == 0 anywhere; or 1 - vsp_gap_cos_mean <= 1 - vsp_noise_cos_mean on every 200ep LEBT-active task; or replacement active (vsp_classes == n_new, vsp_fallback == 0) without newborn diagonal improvement relative to C129 200ep; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or retention collapse at 30ep/200ep.", "activation_counts": ["lebt", "apg"], "effect_counters": {"vsp_active": 1.0, "vsp_classes": 1.0, "vsp_samples": 1.0}} -->

## Hypothesis

C129 (MGBR, bypass release active in 93% of batches) and C130 (SCTW) both
fail the 200ep coverage gate while all six mean deltas are positive (C129:
P0 `[8,7]/10`, P3 `[10,10]/20`).  The per-task pattern is a **newborn
acquisition deficit** that grows with hop count and recovers one boundary
later on several tasks (C129 P3 s0 t18 diag 46.0 → final 55.6 while B0 goes
61.8 → 56.0), i.e. the newborn class's own readout is weak right after birth.

`create_distributions` stores each newborn class's Gaussian from the
backbone's features on the task's **training split**.  At 200ep the backbone
is optimised on the same 450 images per class with a task-local linear CE head;
the training features are memorised (moved to satisfy the CE margins) while
the features of unseen queries are not.  The stored prototype `mu_c^tr` is
therefore displaced from the query distribution by `delta_c`.  The deployed
readout (`P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))`, i.e. 75% cosine +
25% correlation shape) compares the query against 50-95 transported old
prototypes; a displacement lowers `cos(u, m_c)` and drops the newborn class
below the old cohort.  The displacement grows with the number of training
epochs, which is why the collapse is a 200ep effect.

**Fix: estimate the newborn Gaussian sufficient statistics on the task's
held-out validation split** (`val_loader`, 50 images per class of the same
current task's training data, never seen by the CE optimiser), with the same
two-view pooling, shrink and diag processing.  This is a zero-cost held-out
estimate of the query-side class Gaussian.

## Mechanism

```
for each newborn class c (global label g = c + task_offset[t]):
    idx = validation images with label g           (50 images, both views)
    F   = [f(x) for x in idx] + [f(flip x) for x in idx]         (100 x S)
    mu_c^val     = mean(F)
    Sigma_c^val  = cov(F)
    covs[row]    = shrink_cov(Sigma_c^val, self.shrink)  (diag if strategy diag)
    covs_raw[row]= Sigma_c^val ; means[row] = mu_c^val
```

Runs inside `create_distributions`, immediately after
`super().create_distributions(...)` and **before** the PGQ birth block, under
`torch.no_grad()` in `model.eval()`, with plain batching (no DataLoader, no
RNG consumption).  Old rows are untouched; `< 2` validation images or missing
fields keep the parent training-split row (fail-closed).

Telemetry per task: `vsp_active`, `vsp_classes`, `vsp_fallback`,
`vsp_samples`, `vsp_gap_cos_mean/min` (cosine between train-split and
val-split prototype before replacement), `vsp_gap_rel_mean` (relative norm
gap), `vsp_noise_cos_mean` (paired split-half val mean cosine = estimator
noise floor).  Premise test: `1 - gap_cos > 1 - noise_cos` at 200ep.

## Code changes

- `src/approach/h6_c132_vsp.py` (new): `flag_enabled`,
  `class_two_view_features`, `estimate_class_stats`,
  `replace_newborn_prototypes`.
- `src/approach/bicyc_lebt.py`: import; replacement hook in
  `create_distributions` between the parent call and the PGQ birth loop;
  telemetry emitted through `self._apg_emit`.
- `src/approach/h6_invariant_ops.py`: `use_validation_split_prototypes`
  (appended last, default False).
- `src/approach/glia61/config.py`: enabled on H6-AR only.
- `tests/test_h6_c132_vsp.py` (new): T1-T5.
- C122 AVP ported verbatim as the documented development-parent base
  (`h6_c122_avp.py`, two call sites, `use_alternating_varpro` /
  `varpro_alt_rounds`, H6-AR entry, `tests/test_h6_c122_avp.py`).

## Verification

CPU contract tests `tests/test_h6_c132_vsp.py` (5 tests): flag on H6-AR only;
newborn rows equal the two-view pooled validation-split mean / cov / raw cov
against an independent reference forward while old rows stay byte-identical,
deterministic and RNG-free; telemetry gap statistics; fail-closed fallbacks
and diag strategy; source wiring (hook before the PGQ birth block).  Server
CPU verification runs the new tests plus the related regression modules in a
fresh isolated directory; formal 10ep/30ep/200ep stages are scheduled by the
Controller.
