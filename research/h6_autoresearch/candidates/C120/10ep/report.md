# H6 10ep single-seed screening — 98630fa47059

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `98630fa470593443708fd9c676bf51085263d65a`  branch: `HEAD`
- manifest sha256: `6d133384d18f3dcb5d05c662614af864afe02bdb99a0010dd05d81844da9b44a`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `4974506e7660db3a4136e29bf9bb9850f71cd85029d5e8993247464cfbe84c86`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: P3.d_F_last not > 0 (-0.1200); coverage P3 seed0 13/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.790 | 30.700 | 8.360 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.260 | +0.607 | +1.880 | - |
| 1-seed mean delta | mean | +2.260 | +0.607 | +1.880 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.840 | 22.769 | 12.900 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.420 | +1.822 | -0.120 | - |
| 1-seed mean delta | mean | +2.420 | +1.822 | -0.120 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
