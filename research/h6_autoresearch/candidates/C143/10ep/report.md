# H6 10ep single-seed screening — 6f2ef976fb8d

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6f2ef976fb8d03ad8fde46add72578a735fa0b62`  branch: `HEAD`
- manifest sha256: `f249ce86077cbfd9f52f3dabc7ee042516229c2ad99e7a6133d8a838ebcf8792`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `3b513b11c7372c05c1fb19e86e28a61996a73f2b87841095ac9fd2615d49e92c`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: P0.d_F_last not > 0 (-2.0600); P3.d_F_last not > 0 (-2.2800); coverage P3 seed0 14/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.460 | 31.607 | 12.300 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.930 | +1.513 | -2.060 | - |
| 1-seed mean delta | mean | +2.930 | +1.513 | -2.060 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.910 | 22.655 | 15.060 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.490 | +1.708 | -2.280 | - |
| 1-seed mean delta | mean | +2.490 | +1.708 | -2.280 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
