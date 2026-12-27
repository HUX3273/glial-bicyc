# H6 10ep single-seed screening — 891605f7965f

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `891605f7965fcdbdd46ae5fb3617bf9a62e1fee2`  branch: `HEAD`
- manifest sha256: `ba51e3933f02a1574839ff1e5fe11bde50b0ef481ee99cbbf62cd79134fc6725`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `e9386bcb0b943bf94e702113fa8a5947f778b9909683f8de750dd54d98882594`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-1.9800); P3.d_A_inc not > 0 (-0.3066); P3.d_A_last not > 0 (-0.2000); P3.d_F_last not > 0 (-11.0700); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 6/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.450 | 30.389 | 12.220 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.920 | +0.296 | -1.980 | - |
| 1-seed mean delta | mean | +0.920 | +0.296 | -1.980 | 5/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 7.220 | 20.641 | 23.850 | 6/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.200 | -0.307 | -11.070 | - |
| 1-seed mean delta | mean | -0.200 | -0.307 | -11.070 | 6/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [6]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
