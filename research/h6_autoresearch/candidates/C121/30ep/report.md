# H6 30ep single-seed confirmation — d6e0243b3989

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `d6e0243b3989899d993bd13eeac412f2c5faa7be`  branch: ``
- manifest sha256: `3fdb5e31a664a7be9d5d70a78d77d2c3f2679cdb158bddca91b431e1b48223f3`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `bf4caaa3c197920269431a3f242ee803f15a3a2a8f944524597e53fdf18e1525`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_30ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B long-horizon research (P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3 on last 30% tasks, d_F_last>=-1.0pp non-inferiority, no catastrophic degradation, identity/integrity OK). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: P0.d_F_last not > 0 (-0.1200); coverage P0 seed0 7/10 < 8/10 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.420 | 47.858 | 9.250 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.320 | +1.110 | -0.120 | - |
| 1-seed mean delta | mean | +1.320 | +1.110 | -0.120 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 22.450 | 36.432 | 10.690 | 18/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.310 | +1.477 | +0.510 | - |
| 1-seed mean delta | mean | +2.310 | +1.477 | +0.510 | 18/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [18]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
