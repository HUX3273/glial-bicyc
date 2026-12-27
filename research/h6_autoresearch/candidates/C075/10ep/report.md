# H6 10ep single-seed screening — ef8a149bf8db

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `ef8a149bf8db341507d0d44408f1c7b51c1e5357`  branch: `HEAD`
- manifest sha256: `cdcc45959bf74bf6fa35edaa54c970f0fb18c0d70d13f93639059647d4ae7797`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `dd76b12379b314a6c4aa6fe16a017117bb2fb26f710e640bd0656598a955b00f`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.390 | 30.840 | 8.550 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.860 | +0.747 | +1.690 | - |
| 1-seed mean delta | mean | +1.860 | +0.747 | +1.690 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.990 | 21.837 | 12.270 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.570 | +0.890 | +0.510 | - |
| 1-seed mean delta | mean | +1.570 | +0.890 | +0.510 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
