# H6 10ep single-seed screening — e15c7d1de77a

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `e15c7d1de77ac4e04d2696d5739d369c924338f6`  branch: `ar/C038-10ep`
- manifest sha256: `bc537065441e64fe47ef46352748f8c784c107122f3aaafd5c32eef6bf3fb8b7`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `2185348e114c76800f31c9d270992e5c8663fea8a4ac64d1cb0fe4f375c789a4`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.690 | 30.415 | 9.120 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.160 | +0.321 | +1.120 | - |
| 1-seed mean delta | mean | +1.160 | +0.321 | +1.120 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.840 | 21.752 | 12.680 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.420 | +0.804 | +0.100 | - |
| 1-seed mean delta | mean | +1.420 | +0.804 | +0.100 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
