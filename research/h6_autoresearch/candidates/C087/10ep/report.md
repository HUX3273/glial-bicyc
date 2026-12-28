# H6 10ep single-seed screening — 17520ad75308

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `17520ad753080ede99f11604fa6e367a0e6df60c`  branch: `HEAD`
- manifest sha256: `c24f18e5090568431a278386b198907c6bddc889bfa3e7216be03bb0c0500890`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `4ca9fc5b20e179b863cc71a14a28e479e1bfe2bd24dc18162ff1caa92c27a959`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.320 | 30.828 | 8.590 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.790 | +0.734 | +1.650 | - |
| 1-seed mean delta | mean | +1.790 | +0.734 | +1.650 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.130 | 21.896 | 12.250 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.710 | +0.949 | +0.530 | - |
| 1-seed mean delta | mean | +1.710 | +0.949 | +0.530 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
