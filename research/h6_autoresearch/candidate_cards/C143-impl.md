# C143 CRB — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Cohort asymmetry of the readout class constant s_c (aged radial inflation -> s_c ~ 0.86 vs newborn ~ 1.00) is the binding newborn handicap at 200ep, and it can be equalised by writing the newborn covariance with the aged cohort's median radial/tangential ratio without touching aged rows.", "falsifier": "If crb_applied > 0 and crb_sc_new_after_mean matches crb_sc_old_median at 200ep but the late-hop newborn diagonal does not improve, or if d_F_last degrades by more than 1.0 pp at 30ep, the hypothesis is falsified.", "activation_counts": ["crb_active", "crb_applied", "crb_rho_ref"], "effect_counters": {"crb_ratio_before_mean": 1e-06, "crb_ratio_after_mean": 1e-06, "crb_sc_new_before_mean": 1e-06, "crb_sc_new_after_mean": 1e-06, "crb_sc_old_median": 1e-06, "crb_delta_rad_abs_max": 1e-09}} -->

## Hypothesis
The late-hop newborn acquisition deficit at 200ep is driven by the cohort asymmetry of the
query-independent readout class constant `s_c = m_c^T P_c m_c` (aged 0.864 vs newborn ~1.00;
median newborn margin 0.006). Equalise it from the newborn side only at class birth.

## Mechanism
In `bicyc_lebt.Appr.create_distributions`, after the official `super().create_distributions`
appends the newborn rows and before `_pgq.on_birth`, compute the aged cohort's median
radial/tangential covariance ratio `rho_ref` and rewrite each newborn row
`Sigma_c' = Sigma_c + (rho_ref*tau_c - rad_c) m_c m_c^T` (same rank-one update to `covs_raw[c]`).
Aged rows stay bit-identical; task 0 is a strict no-op. New module `src/approach/h6_c143_crb.py`;
H6-AR flag `use_c143_cohort_radial_parity`; env kill-switch `GLIA_H6_C143_CRB=0`; telemetry
`h6_c143_crb` via `_apg_emit`.

## Why it can generalise across protocols
The dose `rho_ref` is the aged cohort's own hop-accumulated statistic (protocol-adaptive: ~1.2 at
the first LEBT boundary to ~2.06 at task 19; measured aged ratio 2.14 P3 vs 6.61 P0), and the
rewrite is expressed in scale-free ratios and the unit prototype direction, with no task id,
task count or protocol parameter.

## Tests and verification
`tests/test_h6_c143_crb.py` (10 tests: TestFlag, TestRadialMath, TestCohortParity,
TestTelemetryAndWiring). Server CPU run in fresh exact-named `/tmp/h6_c143task_c143_r*` with
SHA256-verified payload, new tests + 17-module related regression; formal 10ep/30ep/200ep
Controller-scheduled. Read `crb_*` telemetry and per-task diagonal/terminal profiles.
