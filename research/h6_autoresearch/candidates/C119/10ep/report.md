# H6 10ep single-seed screening — 8dd3d15f5e3d

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `8dd3d15f5e3d5a8f259b492520c6e1388ffc147a`  branch: `HEAD`
- manifest sha256: `f9dca5d520b07c2374bfa29464fda0cad009ef2bf04c543ce5a20c0ff87391fa`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `def4b58fa07169a20dad4c3652b6dd769fe32744afd53f1f43d9211fa5886620`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.240 | 30.810 | 8.640 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.710 | +0.716 | +1.600 | - |
| 1-seed mean delta | mean | +1.710 | +0.716 | +1.600 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.080 | 21.890 | 12.230 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.660 | +0.943 | +0.550 | - |
| 1-seed mean delta | mean | +1.660 | +0.943 | +0.550 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
