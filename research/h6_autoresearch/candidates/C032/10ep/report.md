# H6 10ep single-seed screening — bfb309030250

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `bfb30903025057e1a1683ecf45e2d8ba07811b37`  branch: `ar/C032-10ep`
- manifest sha256: `a87dbe2c488c1a3ce47a8f6a8e214d10c86615601de59f0490470212288b6a9c`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `729d7bae28d709af25e8b6984991eb2adfdf1db3d83e57779ff8a1e428b9ad46`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.010 | 30.648 | 8.610 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.480 | +0.554 | +1.630 | - |
| 1-seed mean delta | mean | +1.480 | +0.554 | +1.630 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.030 | 22.001 | 12.520 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.610 | +1.054 | +0.260 | - |
| 1-seed mean delta | mean | +1.610 | +1.054 | +0.260 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
