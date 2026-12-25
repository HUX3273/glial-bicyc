# H6 10ep single-seed screening — d7aef4ab181d

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `d7aef4ab181d619e3519b168532bf6148a91dcdd`  branch: `ar/C037-10ep`
- manifest sha256: `3b5209d3215edba427c71dd8760e9f7e70cf4bd800362354cb6d0398e3f7ea0f`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `9253c063d73fc40dfe0cf54e2d5e3eade3579139ebb11437fe6c229302a666c7`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.730 | 30.490 | 8.640 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.200 | +0.397 | +1.600 | - |
| 1-seed mean delta | mean | +1.200 | +0.397 | +1.600 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.070 | 21.787 | 12.200 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.650 | +0.839 | +0.580 | - |
| 1-seed mean delta | mean | +1.650 | +0.839 | +0.580 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
