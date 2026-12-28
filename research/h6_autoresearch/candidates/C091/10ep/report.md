# H6 10ep single-seed screening — dfd61c3e5a77

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `dfd61c3e5a774e24caab17d530ed86ff437a1b5a`  branch: `HEAD`
- manifest sha256: `bfde2a2a4e92d532ddfb91c65cff338dc71ed22089840e37105ea217f21c6ffd`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `239c720c8a5cedd3724a55ed1bcfe64ebddb891d0737d00c705a615fbb0971e2`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.460 | 30.899 | 8.710 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.930 | +0.805 | +1.530 | - |
| 1-seed mean delta | mean | +1.930 | +0.805 | +1.530 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.490 | 21.633 | 12.720 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.070 | +0.686 | +0.060 | - |
| 1-seed mean delta | mean | +1.070 | +0.686 | +0.060 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
