# H6 10ep single-seed screening — 6662ec3bc01a

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6662ec3bc01a15577ea9603753f8c0db9e70ea7c`  branch: `ar/C034-10ep`
- manifest sha256: `9bee78265335421cfcb5d2b6461d409873b5835c708b01391018a52f0870453c`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `24c41ac430c045d024813eb8e778af1d6554643161e21221c100ff8353b12221`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.840 | 30.515 | 8.530 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.310 | +0.421 | +1.710 | - |
| 1-seed mean delta | mean | +1.310 | +0.421 | +1.710 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.990 | 21.803 | 12.510 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.570 | +0.856 | +0.270 | - |
| 1-seed mean delta | mean | +1.570 | +0.856 | +0.270 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
