# H6 10ep single-seed screening — 6fee63b88c02

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6fee63b88c0202e0731d9bb79c1ad974e7a09511`  branch: `HEAD`
- manifest sha256: `7a433c405846cb1257e0ff6dda7590196ef79d98687610bedf71a5c5011de4b2`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `3f3fc09e31dec6b5b549f9b624ed0a047d902c106e7a4b72bf0f1074d2724d99`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.170 | 30.981 | 8.770 | 10/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.640 | +0.887 | +1.470 | - |
| 1-seed mean delta | mean | +2.640 | +0.887 | +1.470 | 10/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [10]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.890 | 22.312 | 12.090 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.470 | +1.364 | +0.690 | - |
| 1-seed mean delta | mean | +2.470 | +1.364 | +0.690 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
