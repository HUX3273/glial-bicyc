# H6 10ep single-seed screening — 39ccebad4ef8

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `39ccebad4ef8eb6af202d18602d157245ca5801f`  branch: `ar/C014-10ep`
- manifest sha256: `9b4e2bc0d0ef7801df783ec8f03ab452da46849b5ef39b06b915c1e1989b3014`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `f54bf7134cf842c4561433c0be3ff4fac20752055cc50a2954d21fbb25db2a27`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.950 | 30.552 | 8.480 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.420 | +0.459 | +1.760 | - |
| 1-seed mean delta | mean | +1.420 | +0.459 | +1.760 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.100 | 21.843 | 12.290 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.680 | +0.896 | +0.490 | - |
| 1-seed mean delta | mean | +1.680 | +0.896 | +0.490 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
