# C146 CFA — Class-conditional centroid-free backbone anchor

Variant B (worktree `variant_worktrees[1]`, candidate `C146`) of task
`evolve_C145_01_d135051f`.  Parent chain: base `391d29f6c` (= C120 `98630fa47`
+ harness `24678f06be47`); the documented development-parent stack C122 AVP +
C131 MGO is ported verbatim from `ar/C131-10ep` before the new mechanism is
added (see §6).

## 1. Problem and hypothesis

### 1.1 Observed failure (raw task evidence)

* Failed reference C144 (BTCD): 200ep `ALGORITHM_GATE_FAILED` on **coverage
  only** (P0 `[6,7]/10`, P3 `[12,12]/20`) with all six 2-seed mean signed
  deltas positive (P0 +1.0773/+1.3450/+0.9250; P3 +1.0399/+1.5200/+6.8400).
* Sibling C143 (CRB): 30ep confirmation gate failed with P0
  +1.8809/+2.0900/**-4.6700** and P3 +2.1132/+2.2200/**-7.7100** (coverage
  8/10, 11/20): lifting the newborn readout constant is a zero-sum
  acquisition-for-retention trade.
* Per-task shape (recomputed from the 200ep evidence matrices this round):
  terminal deltas are strongly positive on early tasks and negative on the
  last ones; the newborn **diagonal** delta grows with LEBT hop count
  (C131 P3 s0 t5 -0.8 .. t19 -20.6; C144 s0 -1.0 .. -21.6).  The newborn class
  recovers +5..+11 pp one boundary later (C144 s0 t14 +8.0, t15 +7.6,
  t18 +9.6) while B0 decays, so the late-task terminal accuracy is decided at
  birth plus this recovery.
* Offline probe of the archived C074 200ep P3 s0 t19 state this round:
  deployed newborn accuracy 0.488, own cosine 0.483 vs max over 95 old
  prototypes 0.471 (48 % of newborn queries captured by old classes);
  newborn prototypes sit at cosine 0.692-0.894 from their nearest old
  prototype while old-old cosine is 0.593; the aged readout class constant is
  0.864 vs newborn ~1.0.
* Source facts (base `391d29f6c`):
  - On LEBT-active tasks the only backbone-reaching distillation term in
    `bicyc_lebt.Appr._distill_routed` is
    `L_new2old = F.mse_loss(D_g(z_new), z_old)` (`lambda_bi = 2.95`); the
    other KD terms (`L_old2new`, `L_cycle_new`, `L_cycle_old`, `L_pair`)
    have detached targets and reach only the adapter/distiller.
  - `train_backbone` passes the batch's local targets (`targets -
    task_offset[t]`) to `distill_bidirectional`; the labels are therefore
    available at the anchor.
  - The anchor residual `r_i = D_g(z_new_i) - z_old_i` decomposes exactly
    (orthogonally, per class) into a class-centroid component and a
    within-class component.
  - C138 BCA (already tried, 200ep) removed the **within-class** component
    from the backbone after mastery (removed share 0.84, dose 0.90) and the
    run collapsed: P0 -1.638/-8.395/-14.180, P3 -5.864/-13.945/-19.995,
    coverage 2/10 and 4-5/20.  Its telemetry also measured the within-class
    share at 0.92-0.94 of the anchor.
  - Because the frozen old model never saw the current task's classes, it
    maps their images onto arbitrary old-class regions: the pre-transport
    alignment of stored old prototypes with the current task's old-frame
    centroids is 0.689 (C144 telemetry `btcd_align_old`; post-transport 0.556).

### 1.2 Core hypothesis (falsifiable)

**The class-centroid component `L_cc` of the backbone anchor is the half that
pins each new class onto the old model's arbitrary (captured) placement; the
within-class component `L_within` is the half the stored Gaussian state and
the boundary transport need.**  The anchor therefore constrains the new
clusters to the old regions from which they should escape, while the readout
competition is decided by a 0.006-0.01 margin.  Releasing only the centroid
component on the backbone after CE mastery — keeping the full anchor for the
distiller and keeping the within-class anchor on the backbone — should free
the new clusters' placement (letting CE / the anchor's within-class geometry
place them off the captured positions) without the frame collapse that C138
measured.

### 1.3 Relation to the closest historical mechanisms (dedup)

| prior | object | difference |
| --- | --- | --- |
| C138 BCA | removed `L_within` from the backbone after mastery (kept `L_cc`) | CFA is the exact orthogonal complement: keeps `L_within`, removes `L_cc`.  C138's collapse identifies the within-class anchor as load-bearing and leaves the centroid half untested. |
| C129 / C131 / C083 / C045 | gate / bypass of the D map (`P_D`) | these change the *map* `D_g`, not the residual's class decomposition. |
| C094 MRAA / C102 WCA / C100 MSKD / C119 RHA | anchor metric / moment / shape changes | they act on pair residuals or batch moments, not on the class-centroid/within-class split. |
| C064 time-varying anchor strength | scalar dose over the task | CFA removes one *component* of the anchor (a subspace of the residual space), not a scalar dose. |
| C051 XPAS / C092 CMG | per-sample / margin weighting or competition loss | different objects (sample weights / extra losses). |
| C047–C056 | anchor geometry / cycle consistency | no label-conditional decomposition. |

Verdict: a new intervention (class-conditional centroid release on the
backbone), explicitly not a re-submission of C138 (which failed with the
opposite component).

## 2. Mathematical derivation

Notation: batch of `B` current-task samples with local labels `y_i` (the
batch's own CE targets), features `z_new_i` (backbone), old-model features
`z_old_i` (frozen, detached), routed distiller
`D_g(x) = x + (D(x) - x) P_D` (possibly gate-opened by MGO), residual
`r_i = D_g(z_new_i) - z_old_i in R^S`, `S = 64`.

Exact orthogonal decomposition (per class `c`, with `n_c` samples,
`rbar_c = (1/n_c) sum_{i in c} r_i`):

    r_i = rbar_{c(i)} + (r_i - rbar_{c(i)}) ,   rbar . (r_i - rbar) = 0 per class
    L_inst  = (1/B) sum_i ||r_i||^2 / S = L_cc + L_within
    L_cc    = (1/B) sum_i ||rbar_{c(i)}||^2 / S
    L_within= (1/B) sum_i ||r_i - rbar_{c(i)}||^2 / S

Mastery dose (same ramp as C138 BCA and C131 MGO; mastery-integrated CE
epochs `D` tracked by the base MGO module):

    g(D)  = min(1, (D / 20)^2)        (g(10) = 0.25, g(20) = 1, capped at 1)

Effective anchor (`z_new` carries the backbone gradient; `z_new.detach()`
keeps the distiller parameters in the graph):

    L_eff = L_within(z_new)
          + (1 - g) * L_cc(z_new)
          + g      * L_cc(D_g(z_new.detach()) - z_old.detach())

Properties:

1. **g = 0 -> exact parent.** `L_eff = L_within + L_cc = L_inst`
   (`F.mse_loss(D_g(z_new), z_old)`, identical to the bit).
2. **g = 1 -> centroid-free backbone.** `dL_eff/dz_new = dL_within/dz_new`;
   the centroid part's backbone gradient is removed.  The distiller still
   receives the *full* anchor gradient, because
   `L_within(z_new) + L_cc(D_g(z_new.detach()) - z_old.detach())` has the same
   parameter-gradient as `L_inst` (both are the same function of `D_g`'s
   parameters with `z_new` treated as input data).
3. **0 < g < 1 interpolation.** The backbone gradient is
   `dL_within/dz + (1-g) dL_cc/dz`, linear in `g`.
4. **Gradient in the residual space.** Writing `J_i = dD_g(z_new_i)/dz_new_i`
   and `P_cc` the per-class mean operator,
   `grad_i = (2/B) J_i^T [ (1-g) rbar_{c(i)} + (r_i - rbar_{c(i)}) ] / S`:
   the centroid direction is attenuated monotonically to zero, the
   within-class direction is untouched.
5. **No task id / protocol literal / future information**: `y_i` are the
   batch's own CE targets, `D` from the task's own CE trajectory.

## 3. Mechanism path

1. `bicyc_apg.train_backbone` stashes the batch's local targets in
   `self._h6_cur_targets` before `distill_bidirectional` (flag-gated).
2. `bicyc_lebt._distill_routed` default anchor branch replaces
   `F.mse_loss(z_old_hat, z_old)` by `h6_c146_cfa.anchor_loss(...)` when the
   flag is on; dose from `mastery_dose(self._mgo_D)`.
3. Per-batch statistics accumulate; `post_train_process` emits one
   `h6_c146_cfa` record per task through `self._apg_emit`.

## 4. Code mapping

| file | change |
| --- | --- |
| `src/approach/h6_c146_cfa.py` (new) | `flag_enabled`, `mastery_dose`, `class_decomposition`, `anchor_loss`, `reset_task`, `accumulate`, `telemetry_record` |
| `src/approach/bicyc_lebt.py` | import; `_distill_routed` default anchor branch calls `anchor_loss` when the flag is on |
| `src/approach/bicyc_apg.py` | import; `train_backbone` stashes `self._h6_cur_targets = targets` |
| `src/approach/bicyc_lebt_apg.py` | import; `pre_train_process` resets the accumulator; `post_train_process` emits telemetry |
| `src/approach/h6_invariant_ops.py` | `use_c146_centroid_free_anchor: bool = False` (appended last) |
| `src/approach/glia61/config.py` | flag set `True` on `H6-AR` only |
| `tests/test_h6_c146_cfa.py` (new) | T1–T6 |

Ported development-parent stack (verbatim from `ar/C131-10ep`): as in C145.

## 5. Invariants

* Dose `g = 0` returns the exact parent MSE (identical gradient to
  `F.mse_loss(D_g(z_new), z_old)`).
* `L_cc + L_within == mean_i ||r_i||²` (exact identity, unit-tested).
* At `g = 1` the distiller parameter gradient equals the parent anchor's
  distiller gradient; the backbone gradient equals the within-class-only
  gradient.
* Telemetry is write-only and numeric; the accumulator resets after each
  emission.

## 6. Why this base

Same as C145: base `391d29f6c` plus the verbatim C131 stack (C122 AVP + C131
MGO), the strongest 200ep configuration of the lineage (P0 `[8,7]`, P3
`[13,11]`, 10ep/30ep STAGE_PASSED).  Porting it unchanged keeps the new
activation decomposition as the only differential object and preserves the
screening profile.

## 7. Verification Contract

* **Unit (CPU):** T1 flag; T2 dose ramp; T3 exact decomposition and
  degenerate-label handling; T4 gradient identities at g = 0, g = 1 (backbone
  = within-class only; distiller = full anchor) and g = 0.5 interpolation,
  plus missing-target fallback; T5 accumulator/telemetry and reset; T6 source
  wiring.
* **Server CPU (independent dir, SHA256, AST):** new tests + 19-module
  regression.
* **Formal (Controller):** 10ep seed 0, 30ep seed 0, 200ep seeds [0,1] under
  the live `task.gates`.
* **Telemetry to read first:** `cfa_active`, `cfa_batches_delta`,
  `cfa_decomposed_batches_delta`, `cfa_centroid_share_delta` (share of the
  anchor carried by the centroid component), `cfa_removed_share_delta`
  (g × share), `cfa_dose_delta`, `cfa_l_inst/cc/within_delta`,
  `cfa_mastery_epochs_delta`.

## 8. Falsification / failure conditions

1. **Inert / miswired:** `cfa_active == 0` or `cfa_batches_delta == 0` on any
   cell; or the `g = 0` path differs from the parent anchor arithmetic.
2. **Untestable:** `cfa_removed_share_delta == 0` on every 200ep LEBT cell
   (the centroid component or the dose is empty).
3. **Premise false:** active at 200ep (`cfa_removed_share_delta >= 0.2`,
   `cfa_dose_delta >= 0.9`) without any improvement of the late newborn
   diagonal / post-birth recovery relative to C131/C144.
4. **Harmful:** any 10ep signed delta <= 0 or 10ep coverage below 8/10 / 16/20;
   `d_F_last <= 0` at 30ep/200ep; P3 coverage below the C131 baseline
   `[13,11]`; or a collapse of the C138 type (anchor too weak).

## 9. Experiment plan (Controller-owned)

| stage | seeds | purpose | stop rule |
| --- | --- | --- | --- |
| 10ep | 0 | screen; mean dose small (~0.05), parent profile must pass | fail if any delta <= 0 or coverage < 8/10 / 16/20 |
| 30ep | 0 | partial release (task-mean dose ~0.2, final ~0.7) | live gate |
| 200ep | 0,1 | full release (`g = 1` by epoch ~90; mean dose ~0.9) | Channel A only |
