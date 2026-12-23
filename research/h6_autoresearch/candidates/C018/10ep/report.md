# H6 10ep single-seed screening — e98efa7382d4

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `e98efa7382d425c3d121eb1e4cea17ce88f2997a`  branch: `ar/C018-10ep`
- manifest sha256: `b3353a1d8765b05d480a373f82435361931e4cc33f14e7db02044add487e962b`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `10cb1d330e500011b9297dfd8c9575442f52704a661caad76dd6d4987475a014`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.920 | 30.558 | 8.560 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.390 | +0.464 | +1.680 | - |
| 1-seed mean delta | mean | +1.390 | +0.464 | +1.680 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.130 | 21.840 | 12.100 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.710 | +0.892 | +0.680 | - |
| 1-seed mean delta | mean | +1.710 | +0.892 | +0.680 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
