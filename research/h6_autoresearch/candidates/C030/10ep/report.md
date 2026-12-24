# H6 10ep single-seed screening — 7d9ef798277c

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `7d9ef798277c4729b0b18de872586c9aae8400e0`  branch: `ar/C030-10ep`
- manifest sha256: `d9a142f2b27255403ddf5645704bcc8e8c5e30ba0143e9597f1e1e943c263477`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `2d6645e9d73e5da6173a5a557834746d90da502fb43c857f04b9b21bf64e60c7`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-0.6300); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.740 | 30.412 | 8.650 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.210 | +0.318 | +1.590 | - |
| 1-seed mean delta | mean | +1.210 | +0.318 | +1.590 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.920 | 21.722 | 13.410 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.500 | +0.775 | -0.630 | - |
| 1-seed mean delta | mean | +1.500 | +0.775 | -0.630 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
