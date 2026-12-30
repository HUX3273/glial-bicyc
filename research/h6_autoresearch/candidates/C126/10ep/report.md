# H6 10ep single-seed screening — db16338d501b

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `db16338d501bbac1f4f08fe79c2b2ec1fb70663d`  branch: `HEAD`
- manifest sha256: `17b5f4156ab23c99b4fc56299e62227f1d9fbacad74294d05a1c6b8df4e76fb0`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `4770f4eb484469e85b9648e4840aa092beb822f92b07688af5e7b39dfbdb49fa`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: P0.d_A_inc not > 0 (-1.1396); P3.d_A_inc not > 0 (-0.4265); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 12/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 17.640 | 28.954 | 5.220 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.110 | -1.140 | +5.020 | - |
| 1-seed mean delta | mean | +0.110 | -1.140 | +5.020 | 5/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 7.870 | 20.521 | 7.390 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.450 | -0.427 | +5.390 | - |
| 1-seed mean delta | mean | +0.450 | -0.427 | +5.390 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
