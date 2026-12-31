# H6 30ep single-seed confirmation — b2fe1798b6be

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `b2fe1798b6bed167cc01240413e9137fc8d0af37`  branch: ``
- manifest sha256: `77297bbf35941657701960c00a163fac01b58fcb3542bd3ab6dbf5b30af02548`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `e28d4d49774a34b4fbf3b583e5bf779de6f2b87c276da403dae60c857d59533b`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_30ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B long-horizon research (P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3 on last 30% tasks, d_F_last>=-1.0pp non-inferiority, no catastrophic degradation, identity/integrity OK). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: P3.d_F_last not > 0 (-0.0400); coverage P3 seed0 12/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.630 | 47.827 | 8.580 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.530 | +1.080 | +0.550 | - |
| 1-seed mean delta | mean | +1.530 | +1.080 | +0.550 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.540 | 35.779 | 11.240 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.400 | +0.824 | -0.040 | - |
| 1-seed mean delta | mean | +1.400 | +0.824 | -0.040 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
