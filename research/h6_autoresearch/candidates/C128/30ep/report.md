# H6 30ep single-seed confirmation — 443217c7f49f

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `443217c7f49f08dd53243633c3630ddef948071c`  branch: ``
- manifest sha256: `2d575e680003647812c1573b154ee76ddef7af988aefce705a27c2e8403a09b9`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `b6fc409f4de2c4bdb21cdfbe90e312f1a2a7ff7c1850ce15156b4e890ef6eef8`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_30ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B long-horizon research (P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3 on last 30% tasks, d_F_last>=-1.0pp non-inferiority, no catastrophic degradation, identity/integrity OK). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: P3.d_F_last not > 0 (-0.2400); coverage P3 seed0 13/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 36.570 | 48.154 | 8.790 | 10/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.470 | +1.407 | +0.340 | - |
| 1-seed mean delta | mean | +2.470 | +1.407 | +0.340 | 10/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [10]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 22.480 | 36.199 | 11.440 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.340 | +1.244 | -0.240 | - |
| 1-seed mean delta | mean | +2.340 | +1.244 | -0.240 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
