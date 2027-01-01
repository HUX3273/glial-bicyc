# H6 10ep single-seed screening — b430145c172c

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `b430145c172c9826c0780b704d70de2278690436`  branch: `HEAD`
- manifest sha256: `7285e69bec5c035fc553c9b274340e8321e635a281b74951463c80ce7c0b8380`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `4cda0187e2f8564674ff6d7a285dd6bfe4af44baab8975e5aef7c405d83925a6`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: coverage P3 seed0 15/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.230 | 31.064 | 8.560 | 10/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.700 | +0.970 | +1.680 | - |
| 1-seed mean delta | mean | +2.700 | +0.970 | +1.680 | 10/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [10]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.830 | 22.284 | 11.920 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.410 | +1.337 | +0.860 | - |
| 1-seed mean delta | mean | +2.410 | +1.337 | +0.860 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
