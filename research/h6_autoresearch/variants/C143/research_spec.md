# C143 CRB — cohort-referenced radial parity of the newborn covariance

## 0. Candidate card markers
- candidate_id: C143 (variant A, variant_index 0)
- kind: evolve (this attempt = task attempt 2 after Controller rejection of attempt 1 for non-numeric `effect_counters` in the candidate card; science, code and tests re-implemented in the fresh attempt-2 worktree)
- failed reference: C142 (TRI), sibling: C141 (PRN); both 30ep seed0 ALGORITHM_GATE_FAILED
- parent / development base: worktree_base `f891b292a349df6fb075b4d0cf00d4db6b33f56c` (tree-identical to C120 `5012e8776c` + harness `24678f06be47`); C131 development stack (C122 AVP + C131 MGO) ported verbatim from `ar/C131-10ep` `32e8ad6e7`
- binding manual research requirements: none (`task.manual_research` is null)
- direction clue followed: false (`task.direction_id = C` is binding false and was not used to choose this mechanism)

## 1. Problem and failure context
C142 (TRI, tangent-radial covariance isotropy at every write) and sibling C141 (PRN, `P_c -> P_c / s_c` readout rescaling) both passed the 10ep screen and failed the 30ep seed-0 confirmation gate:

- C142 30ep: P0 `d_A_inc +1.198, d_A_last +1.340, d_F_last -2.250`, coverage 8/10; P3 `+1.483, +1.960, -3.010`, coverage 11/20 (gate reasons: P0/P3 `d_F_last not > 0`, P3 coverage 11/20 < 16/20).
- C141 30ep: P0 `-3.680, -0.310, -10.810`, coverage 7/10; P3 `-1.183, +1.020, -9.880`, coverage 11/20.

Offline evidence on the archived C076 200ep P3 seed0 task-19 state (carried in the snapshot): the deployed L2-normalised Mahalanobis readout `d_c(u) = (u-m_c)^T P_c (u-m_c)` contains the query-independent class constant `s_c = m_c^T P_c m_c`; aged classes sit at `s_c` median 0.864 while newborn classes sit at ~1.00, and the radial/tangential covariance variance ratio is 2.062 (aged) vs 1.23-1.64 (newborn). Median newborn decision margin is 0.006, so the ~0.14 class-constant offset is first-order. Removing the aged constant from the ranking (C141) or flattening all radial structure (C142) lifts acquisition but destroys 2-11 pp of `d_F_last` at 30ep: the aged radial tolerance is a retention asset.

## 2. Core hypothesis
The cohort asymmetry of `s_c` can be equalised from the **newborn side only**: at class birth, write each newborn covariance with the aged cohort's own measured median radial/tangential ratio. Aged rows remain bit-identical, so the retention surplus is preserved while the newborn cohort loses its ~0.14 score handicap. Because the reference is a state statistic accumulated over boundary transports, the dose grows with horizon (budget-monotone).

## 3. Mathematical derivation
Deployed readout: d_c(u) = (u - m_c)^T P_c (u - m_c) with u = z/||z||, m_c = mu_c/||mu_c|| and P_c = inv(norm_cov(sym(shrink_cov(Sigma_c, 3)))) = 4 (R_c + 3 I)^{-1} (R_c the correlation-like matrix of Sigma_c + 3*mean(diag(Sigma_c))*I). Expanding: d_c(u) = u^T P_c u - 2 u^T P_c m_c + s_c with s_c = m_c^T P_c m_c. Let Q_c = I - m_c m_c^T, rad_c = m_c^T Sigma_c m_c and tau_c = tr(Q_c Sigma_c Q_c)/(S-1) = (tr(Sigma_c) - rad_c)/(S-1); the radial/tangential ratio is rho_c = rad_c/tau_c. Because P_c decreases with R_c, a larger rho_c lowers s_c. At class birth set rho_ref = median_{j<n_old} rho_j (aged cohort, stored covariances after this boundary's transport) and rewrite each newborn row as Sigma_c' = Sigma_c + (rho_ref tau_c - rad_c) m_c m_c^T, applying the same rank-one update to covs_raw[c]. Then m_c^T Sigma_c' m_c = rho_ref tau_c and the mean tangential variance tau_c is unchanged, so rho_c' = rho_ref; the tangential block Q_c Sigma_c Q_c, symmetry and the radial-tangential cross terms are preserved, aged rows are bit-identical, and task 0 (n_old < 2) is a strict no-op. The dose grows with the number of boundary transports (budget-monotone: ~1.2 at the first LEBT boundary to ~2.06 at task 19).

## 4. Mechanism path and code mapping
State-side, newborn-only, cohort-referenced radial re-parametrisation at class birth. New module src/approach/h6_c143_crb.py (flag_enabled, unit_direction, radial_stats, readout_precision, class_constant, apply_cohort_radial_parity, telemetry_record). In bicyc_lebt.Appr.create_distributions, after super().create_distributions appends the newborn rows and before the PGQ cloud is created from them (_pgq.on_birth), call apply_cohort_radial_parity(self.means, self.covs, self.covs_raw, num_classes_in_t) under the H6-AR flag use_c143_cohort_radial_parity and emit the h6_c143_crb telemetry record through _apg_emit. Config: H6-AR entry gains use_c143_cohort_radial_parity=True; H6InvariantConfig declares the field; env kill-switch GLIA_H6_C143_CRB=0. No training loss, gradient, transport map, readout or evaluator change. Development base: C131 stack (C120 + C122 AVP + C131 MGO) ported verbatim from ar/C131-10ep 32e8ad6e7 onto worktree base f891b292 (tree-identical to C120 + harness 24678f06be47 at src/approach).

## 5. Invariants
1. Aged rows `0..n_old-1` are never written (bit-identical).
2. Newborn tangential block `Q_c Sigma_c Q_c` is unchanged; the update is rank-one along `m_c`, so symmetry is preserved and the radial-tangential cross terms are kept.
3. For a positive delta PSD holds automatically; for a negative delta a backtracking Cholesky guard shrinks only the step magnitude until PSD holds (never produces a non-PSD covariance).
4. `n_old < 2` (including task 0) or `n_new <= 0` is a strict no-op (`crb_applied = 0`).
5. Flag off (or `GLIA_H6_C143_CRB=0`) is a bit-identical no-op; no loss, gradient, transport map, readout, evaluator or protected file is modified.
6. Telemetry counters are emitted as numeric fields in an `h6_c143_crb` record through the existing `_apg_emit` path; no task id / task count / future information enters the mechanism.

## 6. Verification contract
- Unit tests `tests/test_h6_c143_crb.py` (10 tests): flag only on H6-AR, env kill-switch, radial stats identity, tangential block/trace preservation + symmetry/PSD, newborn ratio equals aged median, no-ops for `n_old < 2` and `n_new = 0`, `s_c` parity, telemetry numeric fields, source wiring order (before `_pgq.on_birth`) and AST parse.
- Server CPU reproducible run in a fresh exact-named `/tmp/h6_c143task_c143_r*` directory from `git archive` of worktree base with only this candidate's payload files overlaid and SHA256 verified; run new tests plus the 17-module related regression.
- Formal 10ep/30ep/200ep experiments are Controller-owned; read `crb_*` telemetry and per-task diagonal/terminal profiles before aggregate deltas.

## 7. Falsification conditions and experimental plan
- Dose inactive at 200ep: crb_rho_ref is not above the newborn ratios so crb_applied ~ 0 (hypothesis untested, not confirmed).
- Active dose (crb_applied > 0, crb_sc_new_after_mean ~ crb_sc_old_median) with no improvement of the late-hop newborn diagonal (P3 t14-t19, P0 t7-t9) over the C131 parent at 30ep/200ep.
- d_F_last drops below the parent by more than 1.0 pp at 30ep (newborn radial widening captures old-class queries).
- Any negative 10ep signed delta or 10ep coverage shortfall.

Plan (Controller-scheduled): 10ep seed0 screen -> 30ep seed0 confirmation -> 200ep seeds [0,1]; matched official B0; observe `crb_active`, `crb_applied`, `crb_rho_ref`, `crb_ratio_before_mean`, `crb_ratio_after_mean`, `crb_sc_new_before_mean`, `crb_sc_new_after_mean`, `crb_sc_old_median`, `crb_delta_rad_abs_max`, plus canonical six deltas, per-task terminal coverage and the late-hop diagonal (P0 t7-t9, P3 t14-t19). Stop/fail if any gate condition in the live task config fails.
