# H6 10ep single-seed screening — 2c923832515f

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `2c923832515f55a9634f34105efac9fe77a068c9`  branch: `HEAD`
- manifest sha256: `111d41e41046bd3342a2bafb18c954d79f762c60809a8869b35d631608354964`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `7e4dd4eb99afcd8cee3ad5edfb635e12fb6a2defdc9236da387bf0a1dcac4079`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: P0.d_F_last not > 0 (-0.2500); P3.d_F_last not > 0 (-0.8700); coverage P3 seed0 15/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.650 | 30.830 | 10.490 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.120 | +0.736 | -0.250 | - |
| 1-seed mean delta | mean | +2.120 | +0.736 | -0.250 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.780 | 22.089 | 13.650 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.360 | +1.142 | -0.870 | - |
| 1-seed mean delta | mean | +2.360 | +1.142 | -0.870 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
