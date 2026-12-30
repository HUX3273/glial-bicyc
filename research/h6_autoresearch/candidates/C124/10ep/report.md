# H6 10ep single-seed screening — 2e94b3fe0a0d

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `2e94b3fe0a0d960e2f21d27e88576060195865a1`  branch: `HEAD`
- manifest sha256: `348a40dc1402e5c75cd5a6dc309fc77bbdb7684948d1cd1a6893fc1289a8f38a`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `e43a48487b6afd27886f5d6f2808bcdfae8ecfc51488efe17c2362fe7ee0547a`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: P0.d_A_inc not > 0 (-5.5543); P0.d_A_last not > 0 (-4.6500); P3.d_A_inc not > 0 (-2.8252); P3.d_A_last not > 0 (-0.7400); P3.d_F_last not > 0 (-0.0500); coverage P0 seed0 1/10 < 8/10 (80%); coverage P3 seed0 7/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 12.880 | 24.539 | 10.230 | 1/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -4.650 | -5.554 | +0.010 | - |
| 1-seed mean delta | mean | -4.650 | -5.554 | +0.010 | 1/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [1]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 6.680 | 18.122 | 12.830 | 7/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.740 | -2.825 | -0.050 | - |
| 1-seed mean delta | mean | -0.740 | -2.825 | -0.050 | 7/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [7]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
