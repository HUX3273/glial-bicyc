# H6 10ep single-seed screening — 6269463618e5

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6269463618e5d3f01990f39cbf901099f41d8c39`  branch: `HEAD`
- manifest sha256: `2c84d692825bf98d18eb32f8dd73381bd89f5d674d78212e4463a3bc02e1a5d7`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `5364c2731029536c89aab1a2084344e2f04d3f48f4012b03e044c220564f56fb`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_A_inc not > 0 (-0.0668); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.860 | 30.605 | 10.190 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.330 | +0.511 | +0.050 | - |
| 1-seed mean delta | mean | +1.330 | +0.511 | +0.050 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 7.950 | 20.881 | 11.650 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.530 | -0.067 | +1.130 | - |
| 1-seed mean delta | mean | +0.530 | -0.067 | +1.130 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
