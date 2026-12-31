# H6 10ep single-seed screening — edc747cb52b0

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `edc747cb52b0b336ddd2fe0195e6792f65e40969`  branch: `HEAD`
- manifest sha256: `29a14d59808d44a14e37b46fc369d1acbf3ae5ca94a21df3e69e60f1d3915d03`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `c8827d39ccba8dfae10b4e09e7a28e47ecbe96dd7052181448e61d43ea187fa6`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: coverage P3 seed0 15/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.190 | 31.000 | 8.800 | 10/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.660 | +0.906 | +1.440 | - |
| 1-seed mean delta | mean | +2.660 | +0.906 | +1.440 | 10/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [10]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.840 | 22.272 | 12.020 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.420 | +1.325 | +0.760 | - |
| 1-seed mean delta | mean | +2.420 | +1.325 | +0.760 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
