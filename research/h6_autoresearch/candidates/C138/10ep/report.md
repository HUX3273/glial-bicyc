# H6 10ep single-seed screening — 8e04aeb6ca03

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `8e04aeb6ca03b2c574866e8b2678e16b04aeb235`  branch: `HEAD`
- manifest sha256: `3f65637f5f2a37785840c20c3d0f6a6e77fafac0dddf69801b5c74b9c81a4586`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `6b4fd75794bab849d08f96d04f28e9ca201d95a6f635db9b084b24ed04230990`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: coverage P3 seed0 15/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.070 | 30.990 | 8.900 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.540 | +0.896 | +1.340 | - |
| 1-seed mean delta | mean | +2.540 | +0.896 | +1.340 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.790 | 22.306 | 12.090 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.370 | +1.359 | +0.690 | - |
| 1-seed mean delta | mean | +2.370 | +1.359 | +0.690 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
