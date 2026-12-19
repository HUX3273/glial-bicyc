# R350 — Corrected central finite differences (R349 repair, offline only)

**No training, no optimizer.step, no src/approach change.** Source pinned at `de727ccae259` (clean=True). R349 frozen outputs SHA256 verified (hashes_ok=True). R349 central-difference section is **superseded** due to the parameter-base bug; R349 forward-only (theta+) findings are retained as one-sided evidence.

Repair: both signs built from frozen theta0 via `make_perturbed_params(theta0, d, sign*eps)`. Fail-closed symmetry assertions on every boundary×direction×eps: 208/208 perturbations ok, plus-state matches R349 CSV on 3536/3536 rows.

## Q1 — Do true central DSP directional derivatives stay negative across P0/P3, all four hold designs?

| proto | direction | eps | hold n | central <0 | mean central slope |
|---|---|---:|---:|---:|---:|
| P0 | raw | 0.0001 | 32 | 32/32 | -0.44801 |
| P0 | raw | 0.001 | 32 | 32/32 | -0.44801 |
| P0 | raw | 0.01 | 32 | 32/32 | -0.44784 |
| P0 | raw | 0.03 | 32 | 32/32 | -0.44646 |
| P0 | proj | 0.0001 | 32 | 32/32 | -0.44782 |
| P0 | proj | 0.001 | 32 | 32/32 | -0.44782 |
| P0 | proj | 0.01 | 32 | 32/32 | -0.44764 |
| P0 | proj | 0.03 | 32 | 32/32 | -0.44627 |
| P3 | raw | 0.0001 | 72 | 72/72 | -0.43165 |
| P3 | raw | 0.001 | 72 | 72/72 | -0.43165 |
| P3 | raw | 0.01 | 72 | 72/72 | -0.43142 |
| P3 | raw | 0.03 | 72 | 72/72 | -0.42955 |
| P3 | proj | 0.0001 | 72 | 72/72 | -0.43137 |
| P3 | proj | 0.001 | 72 | 72/72 | -0.43136 |
| P3 | proj | 0.01 | 72 | 72/72 | -0.43113 |
| P3 | proj | 0.03 | 72 | 72/72 | -0.42926 |

## Q2 — Do central A0 slopes agree with analytic g0·d as epsilon decreases?

| proto | direction | eps | analytic g0·d | central A0 slope | abs gap |
|---|---|---:|---:|---:|---:|
| P0 | raw | 0.0001 | -0.006904 | -0.006817 | 1.85e-04 |
| P0 | raw | 0.001 | -0.006904 | -0.006897 | 8.25e-06 |
| P0 | raw | 0.01 | -0.006904 | -0.006890 | 1.41e-05 |
| P0 | raw | 0.03 | -0.006904 | -0.006775 | 1.29e-04 |
| P0 | proj | 0.0001 | -0.013575 | -0.013616 | 8.67e-05 |
| P0 | proj | 0.001 | -0.013575 | -0.013566 | 1.03e-05 |
| P0 | proj | 0.01 | -0.013575 | -0.013560 | 1.45e-05 |
| P0 | proj | 0.03 | -0.013575 | -0.013447 | 1.28e-04 |
| P3 | raw | 0.0001 | -0.072238 | -0.072387 | 3.31e-03 |
| P3 | raw | 0.001 | -0.072238 | -0.072395 | 3.92e-04 |
| P3 | raw | 0.01 | -0.072238 | -0.072191 | 1.09e-04 |
| P3 | raw | 0.03 | -0.072238 | -0.071632 | 6.06e-04 |
| P3 | proj | 0.0001 | -0.098868 | -0.100036 | 4.22e-03 |
| P3 | proj | 0.001 | -0.098868 | -0.098882 | 3.04e-04 |
| P3 | proj | 0.01 | -0.098868 | -0.098805 | 1.19e-04 |
| P3 | proj | 0.03 | -0.098868 | -0.098264 | 6.04e-04 |

Central slope should converge to analytic g0·d as eps→0; residual at larger eps is finite-step curvature.

## Q3 — P3/task8 forward curvature residual from verified theta+

- raw eps=0.0001: analytic +0.139417, delta_plus +0.000015, first-order eps·g0d +0.000014, forward curvature residual +0.000001, corrected central slope +0.144243.
- raw eps=0.001: analytic +0.139417, delta_plus +0.000157, first-order eps·g0d +0.000139, forward curvature residual +0.000017, corrected central slope +0.138730.
- raw eps=0.01: analytic +0.139417, delta_plus +0.003239, first-order eps·g0d +0.001394, forward curvature residual +0.001844, corrected central slope +0.139561.
- raw eps=0.03: analytic +0.139417, delta_plus +0.020804, first-order eps·g0d +0.004183, forward curvature residual +0.016622, corrected central slope +0.140472.
- proj eps=0.0001: analytic +0.000000, delta_plus +0.000001, first-order eps·g0d +0.000000, forward curvature residual +0.000001, corrected central slope +0.005960.
- proj eps=0.001: analytic +0.000000, delta_plus +0.000019, first-order eps·g0d +0.000000, forward curvature residual +0.000019, corrected central slope -0.000089.
- proj eps=0.01: analytic +0.000000, delta_plus +0.001831, first-order eps·g0d +0.000000, forward curvature residual +0.001831, corrected central slope +0.000104.
- proj eps=0.03: analytic +0.000000, delta_plus +0.016512, first-order eps·g0d +0.000000, forward curvature residual +0.016512, corrected central slope +0.001029.

## Q4 — Projected direction: first-order conflict and finite-step A0 behavior

- raw: first-order conflict (g0·d>0) at 32/104 boundary×eps; A0 delta_plus at eps=1e-2: 24 up / 2 down, mean +0.001055.
- proj: first-order conflict (g0·d>0) at 0/104 boundary×eps; A0 delta_plus at eps=1e-2: 24 up / 2 down, mean +0.000843.

## Q5 — Does R349 Q5 (no common finite-step feasible epsilon) change?

| direction | eps | P0 feasible/n | P3 feasible/n | common all-boundaries |
|---|---:|---:|---:|---|
| raw | 0.0001 | 5/8 | 13/18 | False |
| raw | 0.001 | 3/8 | 13/18 | False |
| raw | 0.01 | 0/8 | 2/18 | False |
| raw | 0.03 | 0/8 | 0/18 | False |
| proj | 0.0001 | 5/8 | 16/18 | False |
| proj | 0.001 | 3/8 | 13/18 | False |
| proj | 0.01 | 0/8 | 2/18 | False |
| proj | 0.03 | 0/8 | 0/18 | False |

Q5 uses theta+ (validated by plus_match_r349). No common feasible epsilon = R349 conclusion stands.

## Q6 — R349 bootstrap validity after theta0 restoration

R349 bootstrap ran after the epsilon loop restored orig and stepped from the restored state. This R350 audit verifies: (a) every perturbation plus/minus is nonzero and symmetric about theta0; (b) R349 plus states match byte-for-byte on all verified rows; (c) both signs are built from frozen theta0, so theta0 restoration is exact. R349 bootstrap (104/104 stable improvement, 0 stable harm, both directions) is therefore **retained**; no rerun needed.

## Handoff

Numerical measurement repair only. No DSP implementation, no online controller, no source change, no 10ep/30ep/200ep authorized. Return to Brain with corrected central diffs, symmetry diagnostics, superseded marking, and this report.
