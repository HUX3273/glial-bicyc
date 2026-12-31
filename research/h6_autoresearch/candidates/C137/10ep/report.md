# H6 10ep single-seed screening — b2fe1798b6be

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `b2fe1798b6bed167cc01240413e9137fc8d0af37`  branch: `HEAD`
- manifest sha256: `77297bbf35941657701960c00a163fac01b58fcb3542bd3ab6dbf5b30af02548`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `a5c0dc287f93c8067f0ada67c6fde08a3b3e28e479ffc44c8093b0476cf1583d`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: coverage P3 seed0 14/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.110 | 30.983 | 8.840 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.580 | +0.889 | +1.400 | - |
| 1-seed mean delta | mean | +2.580 | +0.889 | +1.400 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.830 | 22.306 | 12.110 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.410 | +1.359 | +0.670 | - |
| 1-seed mean delta | mean | +2.410 | +1.359 | +0.670 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
