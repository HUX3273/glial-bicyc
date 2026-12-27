# H6 10ep single-seed screening — c6455cdf17a3

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `c6455cdf17a3f9c69c1bc4acf73c7c61df342e82`  branch: `HEAD`
- manifest sha256: `9dc7ca06dd311c36cc61eeaf1133b628bd0931a2dde29ee5fa02ccb8b7eb4684`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `2a68977ade20985216764bb58139c376d7aa7bdb1fc0bea658f0ab6265b45832`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-0.6600); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.150 | 30.795 | 9.500 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.620 | +0.702 | +0.740 | - |
| 1-seed mean delta | mean | +1.620 | +0.702 | +0.740 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.960 | 21.813 | 13.440 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.540 | +0.866 | -0.660 | - |
| 1-seed mean delta | mean | +1.540 | +0.866 | -0.660 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
