# H6 10ep single-seed screening — aec7be4a4e4f

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `aec7be4a4e4f2d59ff76f2e94641ee3ddd8b8a00`  branch: `ar/C040-10ep`
- manifest sha256: `4a4949942d9da424f65a2a96930149883ac3ab7ed0f8b9e0398ff6cfac8784cf`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `b901d594b8320743d4d7e7909400e2ad06bb1ccc9c2f057f8282e9ab1e169fa9`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.820 | 30.545 | 8.600 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.290 | +0.451 | +1.640 | - |
| 1-seed mean delta | mean | +1.290 | +0.451 | +1.640 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.060 | 21.840 | 12.370 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.640 | +0.893 | +0.410 | - |
| 1-seed mean delta | mean | +1.640 | +0.893 | +0.410 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
