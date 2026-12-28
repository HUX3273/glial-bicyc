# H6 10ep single-seed screening — 6a7d402fc618

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6a7d402fc6188e788eda54839644c934d500e605`  branch: `HEAD`
- manifest sha256: `6f601ce9f5034ac30ccc9092da9bfe4c6340c97e86089a7a6e26571586bf2741`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `994c6cbe8e7a88bf8c64e86b6c633daeeb415d0ad5042da916c149211593f2f7`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.070 | 30.290 | 8.290 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.540 | +0.196 | +1.950 | - |
| 1-seed mean delta | mean | +1.540 | +0.196 | +1.950 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.330 | 21.859 | 12.440 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.910 | +0.912 | +0.340 | - |
| 1-seed mean delta | mean | +1.910 | +0.912 | +0.340 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
