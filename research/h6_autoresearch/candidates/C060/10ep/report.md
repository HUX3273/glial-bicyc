# H6 10ep single-seed screening — 76967ced9bb5

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `76967ced9bb56a8edecc406db883d3cac46c3323`  branch: `HEAD`
- manifest sha256: `c2e28627432ebc338f543f113ad6b4289b41b18c24ade1e5797c148bb3e8058d`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `5bdb923a8b7e2f27ffe8be61a32f35cf6b788572d82d2ea893ab01669ef1e3ef`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.900 | 30.516 | 8.500 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.370 | +0.422 | +1.740 | - |
| 1-seed mean delta | mean | +1.370 | +0.422 | +1.740 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.910 | 21.802 | 12.560 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.490 | +0.855 | +0.220 | - |
| 1-seed mean delta | mean | +1.490 | +0.855 | +0.220 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
