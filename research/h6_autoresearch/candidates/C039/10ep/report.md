# H6 10ep single-seed screening — 0d53e79455da

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `0d53e79455da5545c7373b1584c6bffeec69aa24`  branch: `ar/C039-10ep`
- manifest sha256: `58000c989fe412383c211d3d094a94c322766fc1f88397db8096047682f28a4a`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `f7b9a910d4521646332d646cccd0664facb43c5d539dcd5cd8baf22e18cea618`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.020 | 30.614 | 8.590 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.490 | +0.520 | +1.650 | - |
| 1-seed mean delta | mean | +1.490 | +0.520 | +1.650 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.180 | 21.921 | 12.260 | 17/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.760 | +0.974 | +0.520 | - |
| 1-seed mean delta | mean | +1.760 | +0.974 | +0.520 | 17/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [17]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
