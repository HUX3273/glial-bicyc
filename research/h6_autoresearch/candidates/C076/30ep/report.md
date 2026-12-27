# H6 30ep single-seed confirmation — 6cbba1d98c55

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6cbba1d98c55f1ba7178ab6be4ef6823d5005454`  branch: ``
- manifest sha256: `8ea23b9105a453d7cdf09dab09cdefa68948c0d0cb88820f313306a895f3b532`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `ce01529c87929363e3fae46f82c8217d65ead270482fb19e68c0b4b289963d4b`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_confirmation_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-0.3500); coverage P0 seed0 7/10 < 8/10 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.260 | 47.922 | 9.480 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.160 | +1.175 | -0.350 | - |
| 1-seed mean delta | mean | +1.160 | +1.175 | -0.350 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 22.430 | 36.093 | 10.720 | 18/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.290 | +1.138 | +0.480 | - |
| 1-seed mean delta | mean | +2.290 | +1.138 | +0.480 | 18/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [18]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
