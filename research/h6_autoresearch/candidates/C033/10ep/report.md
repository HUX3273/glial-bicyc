# H6 10ep single-seed screening — 696e31158e54

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `696e31158e54846dc65f31251bd2b582de1203c1`  branch: `ar/C033-10ep`
- manifest sha256: `5bdd168338659ca50fae55338de8f9d6dea87ea63519397b4e621c45ac547b48`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `3a09ba34686ba288dfb1d1bde53f8d7cdce0982aa5beb0276fbbcad08f7be2c9`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.020 | 30.613 | 8.490 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.490 | +0.519 | +1.750 | - |
| 1-seed mean delta | mean | +1.490 | +0.519 | +1.750 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.920 | 21.852 | 12.450 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.500 | +0.905 | +0.330 | - |
| 1-seed mean delta | mean | +1.500 | +0.905 | +0.330 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
