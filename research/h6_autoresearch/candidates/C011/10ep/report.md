# H6 10ep single-seed screening — 65fee95bb532

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `65fee95bb5325aa1ebcc91593894e1c94230e8cc`  branch: `ar/C011-10ep`
- manifest sha256: `1228de282535eb3120a9ac410799d544d5887b2cee5764cf5abdcd0adbc284a7`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `2003c1508ccf0c073976655528ff4e563b5f97d404b236dd58d11f46913117d6`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.830 | 30.523 | 8.510 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.300 | +0.429 | +1.730 | - |
| 1-seed mean delta | mean | +1.300 | +0.429 | +1.730 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.120 | 21.871 | 12.260 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.700 | +0.923 | +0.520 | - |
| 1-seed mean delta | mean | +1.700 | +0.923 | +0.520 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
