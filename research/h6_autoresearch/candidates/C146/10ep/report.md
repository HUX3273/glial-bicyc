# H6 10ep single-seed screening — 4aa0d88af1e4

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `4aa0d88af1e467927cdbda898fcbeb92bf8154cc`  branch: `HEAD`
- manifest sha256: `e740f2364664dfa3ef78ea75228ab63a76613ecd349e55c6c42ea6c6489f400b`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `b1eef25613f8a0af5a93b1f39cdd341a3ab2273818ee540eb3a70b7ac495c25b`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: coverage P3 seed0 14/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.190 | 30.985 | 8.770 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.660 | +0.892 | +1.470 | - |
| 1-seed mean delta | mean | +2.660 | +0.892 | +1.470 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.860 | 22.304 | 12.020 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.440 | +1.357 | +0.760 | - |
| 1-seed mean delta | mean | +2.440 | +1.357 | +0.760 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
