# H6 10ep single-seed screening — 7eb00c998702

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `7eb00c99870205dc86a5b1050f6b868b77988f76`  branch: `ar/C017-10ep`
- manifest sha256: `aebc62e8316a8ff036efc0bbc6b9186a403e038c665a4559b1c393dfe3302eb7`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `57ccbf95011f41ad3044f4ba793ece7e5dc021d7a5d45f3afdf93fdc6a8c147b`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.760 | 30.500 | 8.590 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.230 | +0.407 | +1.650 | - |
| 1-seed mean delta | mean | +1.230 | +0.407 | +1.650 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.180 | 21.817 | 12.240 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.760 | +0.869 | +0.540 | - |
| 1-seed mean delta | mean | +1.760 | +0.869 | +0.540 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
