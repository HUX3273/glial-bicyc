# H6 10ep single-seed screening — d4e936ecf6aa

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `d4e936ecf6aa0556794b95736477594f6fb6d74e`  branch: `ar/C029-10ep`
- manifest sha256: `25aedd3e5aa3a2bbb940974eadfadb9759f20c06b5f1ae42ab508f5abadf762f`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `de5fa1b8193e32b76e9f996f0d338e8143c9ddd7b4ca5c001fc2151fad2cb88b`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_A_last not > 0 (-0.0300); P3.d_F_last not > 0 (-6.2400); coverage P3 seed0 8/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.390 | 30.903 | 8.830 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.860 | +0.809 | +1.410 | - |
| 1-seed mean delta | mean | +1.860 | +0.809 | +1.410 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 7.390 | 21.273 | 19.020 | 8/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.030 | +0.326 | -6.240 | - |
| 1-seed mean delta | mean | -0.030 | +0.326 | -6.240 | 8/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [8]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
