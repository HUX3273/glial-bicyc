# H6 10ep single-seed screening — dba21753357e

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `dba21753357e6c5d1c9dc970b527bfce083a8097`  branch: `HEAD`
- manifest sha256: `65dfeeac2996a713cec3a672e65dc294baedfc06b9235b48d9298be1e5be7a8d`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `be1d3583d2e06495a26a8dceeeade1cabdd2c0b18d6503120c6087d89e23c821`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_A_inc not > 0 (-0.6610); P3.d_A_last not > 0 (-1.4500); P3.d_F_last not > 0 (-2.2500); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 8/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.550 | 30.635 | 9.260 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.020 | +0.541 | +0.980 | - |
| 1-seed mean delta | mean | +1.020 | +0.541 | +0.980 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 5.970 | 20.286 | 15.030 | 8/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -1.450 | -0.661 | -2.250 | - |
| 1-seed mean delta | mean | -1.450 | -0.661 | -2.250 | 8/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [8]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
