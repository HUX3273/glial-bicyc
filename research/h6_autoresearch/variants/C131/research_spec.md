# C131 MGO — mastery-gated opening of the routed distiller gate

## 1. Problem and failure context

Evolve round for the failed reference **C129 (MGBR)** (sha `f994be89b379bc…`,
200ep `ALGORITHM_GATE_FAILED`) and its sibling **C130 (SCTW)** (sha
`92599602ee7f…`, 200ep `ALGORITHM_GATE_FAILED`).  Both were delivered on the
C122 (AVP) development-parent lineage (base C120 + C122, worktree base
`a12bb192` = C120 + harness; C122 AVP re-instated verbatim here as the
documented development parent, as in C129/C130).

What the 200ep evidence actually says (seeds `[0,1]`, P0 = 10x10, P3 = 20x5):

* **C129 (C122 + MGBR)**: all six 2-seed mean deltas are positive (P0
  `d_A_inc +1.240, d_A_last +1.160, d_F_last +0.420`; P3 `+0.636, +0.250,
  +2.400`) but terminal coverage is P0 `[8/10, 7/10]`, P3 `[10/20, 10/20]`
  (gate needs P0 >= 8/10, P3 >= 16/20 on every seed).
* Per-task decomposition of C129's 200ep `acc_tag` matrices: pre-LEBT tasks
  (`t<5`) are at or above B0 (final deltas P3 s0 `+12.8/+2.6/+7.4/+10.8/+4.0`),
  while the **diagonal** (newborn-task, all-class tag) delta turns negative at
  the LEBT-active tasks and grows with the hop count: P3 s0 `t5..t19` diag
  `+0.6/-1.8/+2.6/-2.6/-5.0/-1.4/-2.8/-6.8/-5.6/-8.0/-12.2/-6.6/-10.0/-15.8/-11.4`.
  Several tasks recover one boundary later (e.g. P3 s0 t18 diag 46.0 -> final
  55.6 while B0 drops 61.8 -> 56.0), i.e. the newborn cohort's own readout is
  anomalously weak right after birth.
* **C129 mechanism telemetry (200ep)**: the MGBR release was **active**
  (`mgbr_active=1`, `mgbr_release_frac_delta = 0.93`, `mgbr_mastery_epochs =
  174.6`, `mgbr_bypass_dim ~ 31.7-32.9`) yet the late-hop newborn diagonal
  stayed 10-23 pp below B0.  Releasing the *identity-bypass Jacobian* alone did
  not free the backbone.
* **C130 (SCTW)** rescaled the transported old-class covariance trace to the
  measured feature-scale ratio `r`; it was worse on P3 (`d_A_inc -0.485`,
  `d_A_last -0.265`, coverage `[11,13]`), i.e. a state-side cohort gauge is not
  the binding channel.

## 2. Core hypothesis (new relative to C129/C130)

The routed new->old distiller is

```
D_g(x) = x + (D(x) - x) P_D ,   P_D = U_old diag(M_D) U_old^T ,
M_D = floor_D + (1 - floor_D) core + bridge_D bridge ,  floor_D = 0.15 ,
```

so on the ~52 modes of the non-discriminative complement (`M_D ~ 0.15`)

```
D_g(x) = 0.85 x + 0.15 D(x) .
```

C129 gated only the *bypass Jacobian* `(I - P_D)` with a straight-through
factor `m`, leaving the forward map `D_g` and the distiller gate `P_D`
untouched.  After its release, `m -> 0.2`, the input Jacobian is

```
dD_g^m/dx = m (I - P_D) + J_D P_D ,
```

but the **anchor loss value is unchanged**: `L_new2old = ||D_g(z_new) - z_old||²`.
On the complement the residual `(z_old - 0.85 z_new)` must be absorbed by the
0.15-weighted distiller branch, so

```
0.15 D(z_new) ~ z_old - 0.85 z_new  =>  D(z_new) ~ (z_old - 0.85 z_new)/0.15 ~ 6.7 x residual .
```

The distiller's output layer therefore grows ~`1/floor_D = 6.7x` and its input
Jacobian `J_D` grows by the same factor; the backbone gradient term
`0.15 J_D^T (D_g(z_new) - z_old)` stays **O(1)** even when `m -> 0`.  The pin
persists through the learned map instead of the identity bypass, and the large
off-manifold outputs also corrupt the boundary transport that re-uses the same
distiller family.  **Hypothesis: the binding bottleneck at long budgets is the
distiller gate `P_D` itself (the 0.15 floor), not only the identity bypass; it
must be opened after the task's CE has been mastered so that the distiller can
absorb the frame drift with O(1) weights, as the official free-MLP BiCyC
distiller does.**

## 3. Mechanism

Let `l_b` be the current-task CE loss of batch `b` (the `base_loss` argument of
`_distill_routed`), `B` the batches per epoch, and

```
l_ref = (1/B) sum_{b in first epoch} l_b                  (frozen after B batches)
l_ema <- 0.95 l_ema + 0.05 l_b
mu_b  = clamp(1 - l_ema / l_ref, 0, 1)                    (task mastery in [0,1])
D     = sum_b mu_b / B                                    (mastery-integrated epochs)
m(D)  = clamp((D - D0) / W, 0, 1)^2 ,  D0 = 10, W = 20
P_D^(m) = (1 - m) P_D + m I
D_g^(m)(x) = x + (D(x) - x) P_D^(m) .
```

* `m = 0` while `D <= 10`: the parent `LEBTSpectralTransport(distiller, P_D)`
  object is used directly (bit-identical).  A 10-epoch task can accumulate at
  most 9 mastery-epochs (its first epoch is the frozen reference), so the 10ep
  screening regime is an **exact no-op**.
* `m = 1` for `D >= 30`: `P_D^(1) = I` and `D_g^(1)(x) = D(x)`, the official
  free-MLP distiller.  The anchor's backbone gradient becomes
  `J_D^T (D(z_new) - z_old)`, which vanishes as `D` fits, and `D` absorbs the
  frame drift with O(1) weights.  `D` reaches `D = 30` after ~37 epochs at
  200ep (ramp from epoch ~12), i.e. the release covers the long
  post-saturation phase (~82% of the batched steps), and at 30ep it reaches
  `m ~ 0.8-0.9` in the late epochs only.
* Single object change: only the gate of the new->old map `D_g`.  CE,
  `loss_ac`, APG routing, cycles, `L_pair`, the boundary adapter `A_g`, the QMC
  state write, prototype creation and the deployed readout are untouched.
* Protocol-generic: `m` is a function of the task's own CE trajectory; no task
  id, task count, protocol literal, future information or stored-state label is
  used.  No new parameters; no state is written.

### Mathematical properties

1. `D_g^(m)` is a convex combination of `D_g` and `D`:
   `D_g^(m) = (1-m) D_g + m D`, hence `P_D^(m)` symmetric PSD with
   `tr(P_D^(m)) - tr(P_D) = m (S - tr(P_D)) = m * bypass_dim >= 0`, and the
   bypass stiffness `1 - M_D^(m) = (1-m)(1-M_D)` decreases monotonically to 0.
2. Input Jacobian `dD_g^(m)/dz = (I - P_D^(m)) + J_D P_D^(m)`: at `m = 1`
   the direct pin vanishes exactly (`I - I = 0`) and only the learned
   `J_D` remains.
3. Parameter gradients of `D` are the parent gradients evaluated with the same
   loss; only the linear read-out weight of the residual `(D(x)-x)` changes
   from `P_D` to `P_D^(m)`.
4. `D_g^(0)` is the parent object (no extra ops, bit-identical forward and
   backward).

## 4. Code mapping

* New `src/approach/h6_c131_mgo.py`: `flag_enabled`, `reset_task`,
  `open_fraction`, `bypass_dimension`, `gate_trace_delta`, `update`,
  `GateOpenedTransport`, `open_gate_map`, `telemetry_delta`,
  `telemetry_record`.
* `src/approach/bicyc_lebt.py`:
  * import `h6_c131_mgo`;
  * `pre_train_process`: reset per-task mastery state with
    `B = len(trn_loader.dataset) // trn_loader.batch_size`;
  * `_distill_routed`: `m = h6_c131_mgo.update(self, base_loss, ctl.P_D)`
    after `ctl.glial_step`; `D_g = ctl.wrap(distiller, "D")` unchanged for
    `m == 0`, else `D_g = h6_c131_mgo.open_gate_map(ctl, distiller, m)`;
  * `create_distributions`: emit `h6_c131_mgo` telemetry via `self._apg_emit`.
* `src/approach/h6_invariant_ops.py`: `use_mastery_gated_distiller_gate`
  (appended last, default False).
* `src/approach/glia61/config.py`: enabled on the `H6-AR` entry only.
* `tests/test_h6_c131_mgo.py`: contract tests T1-T7.
* C122 AVP ported verbatim as development-parent base (see
  `research_evidence.md`): `h6_c122_avp.py`, two call sites in `bicyc_lebt.py`,
  `use_alternating_varpro`/`varpro_alt_rounds`, H6-AR entry,
  `tests/test_h6_c122_avp.py`.

## 5. Invariants

* Forward value of every other loss term, of the boundary adapter, of the QMC
  state write and of the deployed readout is unchanged.
* `m == 0` is exactly the parent: same wrapper object, same arithmetic, same
  RNG consumption.
* `P_D^(m)` is symmetric, PSD, with eigenvalues in `[0.15, 1]`; at `m = 1` it
  is the identity.
* Telemetry counters are numeric and unique per task (`*_delta` keys reset per
  emission, max-aggregation friendly).

## 6. Verification contract

1. `flag_enabled` true only for the H6-AR config with the flag, false for
   default/legacy/other variants and under `GLIA_H6_MGO=0`.
2. `open_fraction(D)`: exactly 0 for `D <= 10`, `0.0625/0.25/0.5625` at
   `D = 15/20/25`, exactly 1 for `D >= 30`, monotone, NaN-safe.
3. `update`: reference is the mean of the first-epoch losses only; 10ep-like
   schedule (`17 x 10` batches) never leaves `m = 0`; 200ep-like schedule
   (`8 x 200` batches) reaches `m = 1`, `open_frac > 0.8`, `m_mean > 0.8`,
   `mastery_epochs > 150`.
4. `GateOpenedTransport`: forward equals the parent map at `m = 0`, equals the
   bare distiller at `m = 1`, equals `x + (D(x)-x) @ ((1-m)P + mI)` in
   between; autograd Jacobian equals `(I - P_m) + P_m J_D^T` in row-vector
   convention; parameter gradients equal those of the same expression.
5. `open_gate_map` returns the cached parent wrapper at `m == 0` and the
   gate-opened wrapper otherwise; trace identity
   `tr(P_m) - tr(P) = m * bypass_dim`.
6. Telemetry numeric fields and delta reset; source wiring.

## 7. Predicted effects

* **10ep (seed 0)**: exact no-op (`D <= 9`), canonical metrics bit-identical
  to the C122 AVP parent → 10ep gate behaviour preserved.
* **30ep (seed 0)**: gate opens in the late epochs (`m ~ 0.8-0.9`); expected
  to behave like a late-budget free-MLP anchor: newborn diagonal at or above
  the C129/C122 level, retention (F_last) slightly reduced but positive (TTFC
  cushion: C074 F_last surplus +0.83 P0 / +5.19 P3; C129 +0.42 / +2.40).
* **200ep (seeds 0,1)**: the distiller absorbs the frame drift in the ~160
  post-mastery epochs instead of the 0.15-gated branch re-pinning the backbone;
  predicted late-hop newborn diagonal lift vs C129 (P3 t14-t19) of at least
  +3-8 pp, enough to move terminal coverage from P3 10/20 toward >= 16/20 and
  P0 7-8/10 toward 8-10/10 while keeping all six mean deltas positive.
* **Long horizon**: the opening dose is monotone in mastery-integrated time,
  so longer budgets asymptote at the free-MLP anchor; the mechanism cannot
  become *more* restrictive at longer budgets.

## 8. Falsification conditions

* `mgo_active == 0` or `mgo_batches_delta == 0` on any 200ep cell.
* `mgo_open_frac_delta == 0` on every 200ep LEBT-active task (the mastery ramp
  never fires → untestable, not support).
* Gate opened (`mgo_open_frac_delta > 0.5`, `mgo_m_last_delta >= 0.5`) without
  newborn (diagonal) improvement relative to the C129 200ep profile.
* Retention collapse: `d_F_last <= 0` on either protocol at 30ep/200ep.
* Any 10ep signed delta <= 0, coverage P0 < 8/10 or P3 < 16/20.

## 9. Experiment plan (Controller-scheduled; Worker runs no GPU training)

* 10ep seed0 (P0, P3): must be bit-identical to C122/C129 on the reachable
  path; verify `mgo_open_frac_delta == 0`.
* 30ep seed0 (P0, P3): check `mgo_open_frac_delta > 0`, coverage and F_last.
* 200ep seeds `[0,1]` (P0, P3): read `mgo_*` telemetry first, then the
  per-task diagonal/final deltas, then the six mean deltas and coverage.
* Stop conditions: any 10ep delta <= 0 or coverage miss; 30ep retention
  collapse (`d_F_last <= 0`); 200ep coverage not improved over C129.

## 10. History and novelty

Closest prior mechanisms:

* **C129 MGBR** (failed reference): straight-through gate on the *bypass
  Jacobian* `(I-P_D)` only, forward map unchanged, gate `P_D` unchanged.
  MGO changes the *gate* `P_D` itself (`P_D^(m) = (1-m)P_D + mI`) and thus the
  **forward map** (`D_g^(1) = D`), with a different failure explanation
  (residual absorption through a 0.15-gated branch) and different telemetry
  (`mgo_gate_trace_delta` measures the opened gate trace).
* **C045 / C083**: detached the bypass (C045) or opened the gate on the
  current task's online between-class subspace `Q` (C083) *at all times* and
  failed the 10ep screen; MGO is a mastery-gated, all-mode opening with an
  exact short-budget dead zone.
* **C050 PSST**: swapped the branch weights `x P_D + D(x)(I-P_D)` at all
  times (failed 10ep); different map and no gating.
* **C128 SRDH / C119 RHA / C064**: reweight or reshape the anchor loss value;
  MGO leaves the loss value and weights untouched and changes where the
  residual must be absorbed.
* **C094 MRAA / C100 Bures-Wasserstein / C102 WCA / C103 margin anchor**:
  alternative anchor targets/metrics, all at all times; MGO is a gate-opening
  on the existing routed map gated by task mastery.

## 11. Manual research requirements

`task.manual_research` is absent (no binding manual requirements this round).
