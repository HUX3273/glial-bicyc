# H6 10ep single-seed screening — 1bb0b11cc14f

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `1bb0b11cc14f75e7fe03ae6ace0679b1cccb4a23`  branch: `ar/C016-10ep`
- manifest sha256: `2f7cf2bf57fbbf50e346c992f4603364a604690d10d74245f3c39acb35fc4c7d`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `810c1f1a3ea6f859beea16820a33f0d4961ed597814e39a906354123d5a3e67f`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 12/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.770 | 30.310 | 9.430 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.240 | +0.217 | +0.810 | - |
| 1-seed mean delta | mean | +1.240 | +0.217 | +0.810 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.350 | 21.289 | 11.500 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.930 | +0.342 | +1.280 | - |
| 1-seed mean delta | mean | +0.930 | +0.342 | +1.280 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
