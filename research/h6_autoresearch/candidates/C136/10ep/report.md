# H6 10ep single-seed screening — 9b87ed1cefcb

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `9b87ed1cefcbf5fd7156f514e2e8c90f204ec413`  branch: `HEAD`
- manifest sha256: `1a01da3a04a4af0c9c823087a1620d80ed8adbde0f64c371f3448fb90aa4516f`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `7c6c01fff71598f1714460b3680fcd229de6ba9547a87871f77f7c74943c4961`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: coverage P3 seed0 15/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.130 | 30.971 | 8.820 | 10/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.600 | +0.877 | +1.420 | - |
| 1-seed mean delta | mean | +2.600 | +0.877 | +1.420 | 10/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [10]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.850 | 22.323 | 12.030 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.430 | +1.376 | +0.750 | - |
| 1-seed mean delta | mean | +2.430 | +1.376 | +0.750 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
