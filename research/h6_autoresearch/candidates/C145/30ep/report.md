# H6 30ep single-seed confirmation — 85d748baf73f

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `85d748baf73fea079d183dca6af7524904ec3354`  branch: ``
- manifest sha256: `a7f3327f02d87575237d9fae08ec7ca6a41b485433b6821136959419a9b38ea6`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `eb5a914432710b08320bb8b57a8661b5e2a6364b99e6eb99015fe3a058dd4e76`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_30ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B long-horizon research (P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3 on last 30% tasks, d_F_last>=-1.0pp non-inferiority, no catastrophic degradation, identity/integrity OK). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: P3.d_F_last not > 0 (-0.4700); coverage P3 seed0 11/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.710 | 47.894 | 8.610 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.610 | +1.147 | +0.520 | - |
| 1-seed mean delta | mean | +1.610 | +1.147 | +0.520 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.530 | 35.711 | 11.670 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.390 | +0.756 | -0.470 | - |
| 1-seed mean delta | mean | +1.390 | +0.756 | -0.470 | 11/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [11]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
