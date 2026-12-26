# C061 — Reciprocal LEBT routing basis (RRB)

Candidate card (variant A, `variant_candidates[0]` = C061, worktree `evolve_C061_01_6e01556d_g1`,
base `d7dbe41fac218d1867ecbde38b1081034fa0ddba` = C015 `7dfec324` + harness sync).
Direction: D (discriminative LEBT routing-basis dynamics), autonomously refined to the
A-map/D-map basis reciprocity defect found by source audit.

## 1. Problem and hypothesis

**Problem.** H6-AR (C015) passes the 10ep screen (P0 +1.44/+0.469/+1.73, 8/10;
P3 +1.94/+0.909/+0.74, 16/20) but fails 30ep (P0 5/10, P3 13/20, P0 d_F_last -0.43),
and the canonical decomposition shows the recurring failure is *cross-task interference*:
within-task `taw` gains are positive on every task (mean dtaw +2.35 P0 / +3.98 P3 at 10ep)
while the cross-task gap `tag - taw` change is negative (mean dgap -0.91 P0 / -2.04 P3),
cancelling the gains on the failing terminal tasks (P0 t5/t9, P3 t8/t13/t14/t19).

**Source defect.** At every boundary `LEBTController.build()` constructs two spectral
gates for the two LEBT transport maps:

* new→old map `D_g(x) = x + (D(x) - x) P_D`, gated in the **old-space class-discriminative
  basis** `U_old` (eigenbasis of the stored class-mean scatter `S_b`):
  `P_D = U_old diag(M_D) U_old^T`, `M_D = floor_D + (1-floor_D) core + bridge_D bridge`,
  `core = ca_old (1 - ov_old)`, `bridge = ca_old ov_old`, `ca_old` = consolidation of
  `v_old = diag(U_old^T C_slow U_old)`.
* old→new map `A_g(x) = x + (A(x) - x) P_A`, gated in an **unsupervised new-space
  co-activation basis** `U_new` (hypergraph Laplacian eigenbasis of current-task features,
  variance-ordered): `P_A = U_new diag(M_A) U_new^T`, `M_A = floor_A + (1-floor_A) ca_new`,
  `ca_new` = consolidation of `v_new = diag(U_new^T C_slow U_new)`.

The two bases are independent rotations (`U_new` is never tied to `U_old`). Meanwhile the
backbone anchor is governed by `P_D` alone: `D_g`'s identity bypass `(I - P_D)` pulls new
features to the frozen old frame on every non-consolidated mode, so the frame is *allowed
to move only along the consolidated old-space modes* `U_old` where `D_g = D_mlp`.
Because `A_g` is gated in the unrelated basis `U_new`, the old prototypes are transported
in directions that do not coincide with the directions in which the frame moves, and the
cycle residual `A_g(D_g(x)) - x` is projected onto `U_new` (and weighted by
`W_cyc_new = ca_new / mean(ca_new)`) instead of `U_old`: the fixed-point condition
`A_g ∘ D_g = id` cannot hold on the consolidated subspace.

**Hypothesis (C061, RRB).** The old→new transport map must be gated in the *same*
consolidated old-space discriminative basis as the new→old map. Setting
`U_new := U_old` (hence `v_new = v_old`, `ca_new = ca_old`, `M_A = floor_A + (1-floor_A) ca_old`,
`P_A = U_old diag(M_A) U_old^T`, `W_cyc_new = W_cyc`) makes `A_g` and `D_g` spectrally
reciprocal: both act with full strength exactly on the consolidated old-space modes and
both are damped to the same identity floor (`floor_A = floor_D = 0.15`) on the plastic
complement. Old prototypes then follow the frame change in the subspace where the frame
is actually allowed to move, and the cycle closes on that subspace. This should reduce
per-hop prototype misalignment — which compounds with the number of LEBT hops (P3 has 15,
P0 has 5) — and therefore reduce cross-task interference (dgap) and lift terminal coverage
on both protocols with one shared configuration.

## 2. Historical evidence (why this is not a repeat)

* C015 (parent, `7dfec3241f23`): 10ep STAGE_PASSED, 30ep ALGORITHM_GATE_FAILED. Its APG
  support prior / `P_old` weighting and the separability gate were active but did not
  change the transport covariance trajectory (C015 archive, C058 archive).
* C049 (FMRP) and C022 (SNR mask) re-scored the *profile* `ca_old/ov_old` or `e_old` inside
  the old-space basis; C050 swapped the D-map branch polarity; C012/C007 replaced the
  old-space basis with a whitened Fisher basis; C017 aligned `U_old` across boundaries;
  C052 rotated the APG projector. None of them touched `U_new` / `P_A` / `W_cyc_new`.
* C010 attenuated `M_A` on overlapped modes using `ov_new` (still in the hypergraph basis).
* C045 (bypass-detached `D_g`) removed the backbone anchor on plastic modes: P0 coverage
  rose to 9/10 (t9 +1.2) but P3 collapsed to 14/20 — consistent with prototypes failing to
  follow a released frame when the transport map is gated in an unrelated basis.
* No candidate in C001–C060 changed the A-map routing basis `U_new`. This is the first
  test of A/D spectral reciprocity.

## 3. Mathematics

At boundary `t` let `{mu_c}_{c=1..n_old}` be the stored old-class means and
`S_b = (1/n_old) sum_c (mu_c - mu_bar)(mu_c - mu_bar)^T = U_old Lambda U_old^T` (descending).
Let `C_slow <- tau C_slow + (1-tau) Sig_n`, `Sig_n = mean_c covs_raw[c] / tr(Sig_n)`.

Parent:
```
v_old = diag(U_old^T C_slow U_old) >= 0 ,      ca_old = Consolidation(v_old / sum v_old)
v_new = diag(U_new^T C_slow U_new) >= 0 ,      ca_new = Consolidation(v_new / sum v_new)
M_A   = floor_A + (1 - floor_A) ca_new ,       P_A = U_new diag(M_A) U_new^T
M_D   = floor_D + (1 - floor_D) ca_old (1 - ov_old) + bridge_D ca_old ov_old
P_D   = U_old diag(M_D) U_old^T
```
C061:
```
U_new := U_old   =>   v_new = v_old  =>  ca_new = ca_old (identical inputs & operator)
M_A   = floor_A + (1 - floor_A) ca_old ,       P_A = U_old diag(M_A) U_old^T
W_cyc_new = ca_new / mean(ca_new) = W_cyc = ca_old / mean(ca_old)
```

Consequences (proved algebraically, unit-tested):

1. **Spectral reciprocity.** `P_A` and `P_D` are simultaneously diagonal in `U_old`:
   `M_A - M_D = (1 - floor_A) ca_old - [(1 - floor_D) ca_old (1-ov_old) + bridge_D ca_old ov_old]`.
   With the frozen `floor_A = floor_D = 0.15`, `bridge_D = 0.55` this equals
   `0.30 * ca_old * ov_old >= 0`, so `P_A >= P_D` in the Loewner order and both have spectrum
   inside `[0.15, 1]`.
2. **Cycle consistency on the consolidated subspace.** On a mode `j` with `ca_old_j -> 1`
   and `ov_old_j -> 0`, `M_D_j -> 1` and `M_A_j -> 1`, so `D_g = D_mlp` and `A_g = A_mlp`
   act on the same coordinate; the parent instead projected `(A(D(x)) - x)` onto `U_new`.
3. **Same identity floor on the complement.** On plastic modes (`ca_old_j -> 0`) both maps
   become `0.85 x + 0.15 MLP(x)`; in the parent `A_g` had a floor in `U_new` coordinates.
4. **No new hyper-parameters, no task/protocol information.** `U_old`, `ca_old` are the
   parent's own boundary-local stored-statistic objects; the change is a pure basis
   substitution for `P_A`, `W_cyc_new`, `ca_new`.

Diagnostics recorded per boundary in `lebt_s0.jsonl`:
`c061_reciprocal_basis`, `c061_reciprocal_applied`, `c061_parent_basis_overlap`
(mean over `U_old` columns of the max |cosine| with the parent hypergraph basis; quantifies
how different the two bases were), `c061_ca_new_minus_ca_old_max` (must be 0),
`c061_pa_minus_reciprocal_max` (must be ~0), plus the parent's `M_A_mean`, `P_A_trace`,
`P_D_trace`, `lebt_old_sig_trace`, `lebt_old_between_trace`.

## 4. Mechanism path and code mapping

* `src/approach/h6_invariant_ops.py`: `H6InvariantConfig.use_reciprocal_routing_basis: bool = False`
  (appended last; legacy default off -> bit-identical parent).
* `src/approach/glia61/config.py`: enabled only on the `H6-AR` entry
  (`use_reciprocal_routing_basis=True`); `FROZEN_H6_EFF` untouched, config hash still
  `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`.
* `src/approach/lebt_controller.py` `LEBTController.build()`: after
  `U_new, _ = self._hypergraph_basis(Z, self.k_act)`, if the flag is on compute the
  parent-basis overlap diagnostic and set `U_new = U_old`; `v_new`, `ca_new`, `M_A`,
  `P_A`, `W_cyc_new` then follow from the existing code unchanged. Record the five
  telemetry fields in `self.records[-1]` and copy them into `glial_diag(t)`.
* No change to `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc.py`, `pgq_state.py`, the
  readout, the APG operator, the losses, `fsccl74/run_h6_reset.py` or any protected file.
* `tests/test_h6_c061_reciprocal_routing_basis.py`: config wiring, frozen-base hash,
  reciprocal identity (`U_new == U_old`, `ca_new == ca_old`, `P_A` closed form), spectral
  bounds `[0.15, 1]`, `P_A >= P_D`, parent parity when the flag is off, telemetry.

## 5. Invariants

1. Flag off -> parent arithmetic bit-identical (`U_new` = hypergraph basis, `P_A` parent
   formula, no telemetry fields).
2. `P_A` symmetric, eigenvalues in `[floor_A, 1]`; `P_D` unchanged.
3. `ca_old`, `U_old`, `M_D`, `P_D`, `C_slow`, the losses, the APG operator and the readout
   are bit-identical to the parent for the same state.
4. No task index, task position, protocol label, future information, replay, or new
   hyper-parameter enters the mechanism (only stored means/covariances and current-task
   training features already collected by `build()`).
5. `FROZEN_H6_EFF` hash and identity pins unchanged.

## 6. Verification contract

* Local/server CPU unit tests: 5 tests in `test_h6_c061_reciprocal_routing_basis.py`
  (config/H6-AR-only/frozen hash; reciprocal identity; parent parity off; `P_A >= P_D`;
  telemetry) plus the related regression modules used by the H6-AR lineage
  (`test_h6_invariant_ops`, `test_r341_pgq`, `test_h6_c015_support_pold_calibration`,
  `test_h6_c009_separability_apg_exposure`, `test_scope_inert`, `test_r346_capsules`,
  `test_h6_affine_support`, `test_apg_onset`, `test_official_metrics`, ...).
* AST parse of all changed Python files.
* Server CPU test in a fresh, precisely named temporary directory holding `git archive`
  of the base commit + the candidate payload, with per-file SHA256 verification before
  testing and directory removal afterwards.
* Formal 10ep seed0 (P0, P3) v3_strict screen by Controller; inspect `lebt_s0.jsonl`
  `c061_*` fields before interpreting metrics.

## 7. Falsification conditions

1. Mechanism did not execute: any LEBT-active boundary (`t >= 5`) lacks
   `c061_reciprocal_basis=true` and `c061_reciprocal_applied=true`, or
   `c061_ca_new_minus_ca_old_max > 1e-6`, or `c061_pa_minus_reciprocal_max > 1e-4`,
   or `c061_parent_basis_overlap` is missing. Missing telemetry invalidates the test
   rather than falsifying the hypothesis.
2. 10ep seed0 v3_strict fails: any of the six P0/P3 signed deltas <= 0, P0 terminal
   coverage < 8/10, or P3 terminal coverage < 16/20.
3. 30ep seed0 fails any signed delta or either coverage threshold; or 200ep two-seed mean
   has any signed delta <= 0 or either seed has terminal coverage < 80%.
4. Diagnostic falsifier: if the reciprocal basis is active yet the mean terminal delta of
   the old-task cohorts (tasks born before LEBT onset) does not improve relative to the
   parent's 10ep profile, the "transport/prototype misalignment" causal chain is rejected
   even if the aggregate reshuffles.

## 8. Experiment plan (Controller-scheduled; Worker runs no GPU training)

* Standard v3_strict 10ep seed0 (P0 + P3) screening; then 30ep seed0 confirmation; then
  200ep seeds [0, 1] final acceptance if the earlier stages pass.
* Read first: `lebt_s0.jsonl` `c061_*` (activation), `M_A_mean`/`P_A_trace` vs parent,
  `lebt_old_sig_trace`, `lebt_old_between_trace`; then canonical matrices
  (`acc_tag` per-task terminal deltas, coverage, six signed deltas), and the
  taw/tag decomposition (dtaw vs dgap) where available.
* Stop rule: if 10ep fails coverage or any delta, the hypothesis is falsified at the
  screening stage and no further stage is requested.
