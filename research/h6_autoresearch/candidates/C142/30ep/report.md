# H6 30ep single-seed confirmation — 2c923832515f

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `2c923832515f55a9634f34105efac9fe77a068c9`  branch: ``
- manifest sha256: `111d41e41046bd3342a2bafb18c954d79f762c60809a8869b35d631608354964`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `f6bad3f1a4e6f84dd66bccf29cc2aba489a03ffa73d6ee3fef18fb3752990904`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_30ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B long-horizon research (P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3 on last 30% tasks, d_F_last>=-1.0pp non-inferiority, no catastrophic degradation, identity/integrity OK). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: P0.d_F_last not > 0 (-2.2500); P3.d_F_last not > 0 (-3.0100); coverage P3 seed0 11/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.440 | 47.945 | 11.380 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.340 | +1.198 | -2.250 | - |
| 1-seed mean delta | mean | +1.340 | +1.198 | -2.250 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 22.100 | 36.437 | 14.210 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.960 | +1.483 | -3.010 | - |
| 1-seed mean delta | mean | +1.960 | +1.483 | -3.010 | 11/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [11]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
