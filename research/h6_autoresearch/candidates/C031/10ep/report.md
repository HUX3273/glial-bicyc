# H6 10ep single-seed screening — 671664cc791e

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `671664cc791eddff391b555152c2a9d694346cf0`  branch: `ar/C031-10ep`
- manifest sha256: `60cdc290e602e50c214576ea30d32857e2877ae08af55c55ea8d1b3fd88e21c7`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `05561c21d9b1ce9a89e59d06183de42438c837e4ee4e9bb94a2916bc2091d636`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.940 | 30.552 | 8.500 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.410 | +0.458 | +1.740 | - |
| 1-seed mean delta | mean | +1.410 | +0.458 | +1.740 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.110 | 21.859 | 12.320 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.690 | +0.912 | +0.460 | - |
| 1-seed mean delta | mean | +1.690 | +0.912 | +0.460 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
