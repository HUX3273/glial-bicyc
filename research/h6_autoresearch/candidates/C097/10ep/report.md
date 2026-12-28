# H6 10ep single-seed screening — ff3b4d0e093d

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `ff3b4d0e093d71e6799f605802d3e44504ee87c5`  branch: `HEAD`
- manifest sha256: `8259096696462f1367c72d480832d1f861eee356848f2e376af3d1fb53d4b393`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `1c1ea473861c6cca9034f57fc8ce5dd43dc55176bfeb40c9df1353bfdff924bc`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.200 | 30.817 | 8.750 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.670 | +0.724 | +1.490 | - |
| 1-seed mean delta | mean | +1.670 | +0.724 | +1.490 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.380 | 22.001 | 12.310 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.960 | +1.053 | +0.470 | - |
| 1-seed mean delta | mean | +1.960 | +1.053 | +0.470 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
