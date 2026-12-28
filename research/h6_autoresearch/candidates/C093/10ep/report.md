# H6 10ep single-seed screening — a951d35178db

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `a951d35178dbac8d5bd0c2b079936d4b230e1f2d`  branch: `HEAD`
- manifest sha256: `8225d570c0a03d40c50811bd5c6afaafde13a3281bd63b79418bf9535504f873`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `621b29cb6ec955a7038fcf9497856993abef6f88c00d6d6d740b2a0063edb80e`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-1.9737); P0.d_A_last not > 0 (-2.3200); P3.d_A_inc not > 0 (-3.1964); P3.d_A_last not > 0 (-2.4300); coverage P0 seed0 1/10 < 8/10 (80%); coverage P3 seed0 6/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 15.210 | 28.120 | 9.860 | 1/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -2.320 | -1.974 | +0.380 | - |
| 1-seed mean delta | mean | -2.320 | -1.974 | +0.380 | 1/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [1]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 4.990 | 17.751 | 11.490 | 6/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -2.430 | -3.196 | +1.290 | - |
| 1-seed mean delta | mean | -2.430 | -3.196 | +1.290 | 6/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [6]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
