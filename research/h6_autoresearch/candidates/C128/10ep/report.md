# H6 10ep single-seed screening — 443217c7f49f

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `443217c7f49f08dd53243633c3630ddef948071c`  branch: `HEAD`
- manifest sha256: `2d575e680003647812c1573b154ee76ddef7af988aefce705a27c2e8403a09b9`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `b15d34848aee38dd3f671929be550c8d2308bdfab3c3c588052c6219efa6bf3e`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.220 | 31.048 | 8.900 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.690 | +0.954 | +1.340 | - |
| 1-seed mean delta | mean | +2.690 | +0.954 | +1.340 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 10.070 | 22.294 | 11.860 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.650 | +1.347 | +0.920 | - |
| 1-seed mean delta | mean | +2.650 | +1.347 | +0.920 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
