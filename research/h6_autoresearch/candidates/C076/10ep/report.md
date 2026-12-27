# H6 10ep single-seed screening — 6cbba1d98c55

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6cbba1d98c55f1ba7178ab6be4ef6823d5005454`  branch: `HEAD`
- manifest sha256: `8ea23b9105a453d7cdf09dab09cdefa68948c0d0cb88820f313306a895f3b532`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `d47d5577c486de1f2e487da26b49d8a67ff7a36e3aa2cc591fe8560fdcc475ac`
- gate verdict: **STAGE_PASSED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.470 | 30.861 | 8.470 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.940 | +0.767 | +1.770 | - |
| 1-seed mean delta | mean | +1.940 | +0.767 | +1.770 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.190 | 21.921 | 12.190 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.770 | +0.974 | +0.590 | - |
| 1-seed mean delta | mean | +1.770 | +0.974 | +0.590 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
