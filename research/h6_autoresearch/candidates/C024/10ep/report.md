# H6 10ep single-seed screening — 68926c7eedda

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `68926c7eeddae12e00d5d1d3e658e440fb23cf5c`  branch: `ar/C024-10ep`
- manifest sha256: `8d40f7aa0a0f18296f543c159b62ae2d31880088a722e26e7762f7476b90dda4`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `b28b35bcb0d3d45de5379ea9701b0f486758f1f90d5b3ec340c08a4404a0c87f`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.920 | 30.551 | 8.620 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.390 | +0.458 | +1.620 | - |
| 1-seed mean delta | mean | +1.390 | +0.458 | +1.620 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.020 | 21.843 | 12.390 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.600 | +0.895 | +0.390 | - |
| 1-seed mean delta | mean | +1.600 | +0.895 | +0.390 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
