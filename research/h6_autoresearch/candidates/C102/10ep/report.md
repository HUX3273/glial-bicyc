# H6 10ep single-seed screening — 33db17df462f

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `33db17df462f68aece479bc28680c5efe02a3f12`  branch: `HEAD`
- manifest sha256: `c8bfb158ea03d58724d1c4cab06b9d3fd09df91ebeca9906597952fd196b805c`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `bc6d8dfdadddbf8867229dd85f930a1a9e18cca42e8fdf8cbc6d3d5e6a1bf200`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-0.1300); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.750 | 30.947 | 8.540 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.220 | +0.854 | +1.700 | - |
| 1-seed mean delta | mean | +2.220 | +0.854 | +1.700 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.610 | 22.025 | 12.910 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.190 | +1.078 | -0.130 | - |
| 1-seed mean delta | mean | +1.190 | +1.078 | -0.130 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
