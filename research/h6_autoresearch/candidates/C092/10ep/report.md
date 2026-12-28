# H6 10ep single-seed screening — 0ebde93260a2

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `0ebde93260a2868c885c633983e1916d2ac64b02`  branch: `HEAD`
- manifest sha256: `da955dbb0bb87e15e5fd0d5cbbc8b9d201f90d337b513fb2087c3ed5db10c28d`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `369f85c4bf3734c14c5012f7b7127208f610a584d13fcaf9c1a5faad8ca7f613`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.240 | 30.836 | 8.930 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.710 | +0.743 | +1.310 | - |
| 1-seed mean delta | mean | +1.710 | +0.743 | +1.310 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.970 | 21.889 | 12.510 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.550 | +0.942 | +0.270 | - |
| 1-seed mean delta | mean | +1.550 | +0.942 | +0.270 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
