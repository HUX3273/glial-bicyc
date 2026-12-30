# H6 10ep single-seed screening — d28ebcdc2423

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `d28ebcdc2423248e0f31db42b3bd73075e41d91b`  branch: `HEAD`
- manifest sha256: `5bed7ffd437f095d01b4ab4088f16adcc2e0c6d07a1337b0e21f9d136f7c4848`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `c2c09138efc069cc342d70dc6a995ae9dd62a152b5be96d66a3b82b5b54248ab`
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
