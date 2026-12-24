# H6 10ep single-seed screening — 3847c595e032

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `3847c595e032c198d013200038b9063b2bf1dfbc`  branch: `ar/C028-10ep`
- manifest sha256: `d56a64f4e9025bb068cb7c2fecb5265241e6c6d8e5cbc804e3517d3d8c5f3261`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `f581ae28f3f587e8eac4f8ab0519585042ad1ffb0734c82ba953c591e510909c`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-0.1700); P3.d_A_inc not > 0 (-1.7549); P3.d_A_last not > 0 (-1.9400); P3.d_F_last not > 0 (-11.5600); coverage P3 seed0 8/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.380 | 30.703 | 10.410 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.850 | +0.609 | -0.170 | - |
| 1-seed mean delta | mean | +1.850 | +0.609 | -0.170 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 5.480 | 19.192 | 24.340 | 8/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -1.940 | -1.755 | -11.560 | - |
| 1-seed mean delta | mean | -1.940 | -1.755 | -11.560 | 8/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [8]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
