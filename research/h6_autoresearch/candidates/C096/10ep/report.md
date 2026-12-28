# H6 10ep single-seed screening — 33bb31f15a9a

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `33bb31f15a9aa3e07a30e3204c59f443d1f16f37`  branch: `HEAD`
- manifest sha256: `b827446caf3cdedf7a743e18978eb63b3eae4c5e4e238196b2bf216b506159b4`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `7b1e0d72597fac1be8ef9c9602fd6d33679d7bd6e814634217b7761b9ee88693`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.390 | 30.850 | 8.490 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.860 | +0.756 | +1.750 | - |
| 1-seed mean delta | mean | +1.860 | +0.756 | +1.750 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.000 | 21.888 | 12.190 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.580 | +0.941 | +0.590 | - |
| 1-seed mean delta | mean | +1.580 | +0.941 | +0.590 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
