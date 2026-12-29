# H6 30ep single-seed confirmation — 98630fa47059

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `98630fa470593443708fd9c676bf51085263d65a`  branch: ``
- manifest sha256: `6d133384d18f3dcb5d05c662614af864afe02bdb99a0010dd05d81844da9b44a`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `66d3ae15a006f549e585c71484b998f8348f4e064dc0033d78c9d8aa0c5edda1`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_30ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B long-horizon research (P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3 on last 30% tasks, d_F_last>=-1.0pp non-inferiority, no catastrophic degradation, identity/integrity OK). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: P0.d_A_last not > 0 (-0.8200); P0.d_F_last not > 0 (-4.3900); P3.d_F_last not > 0 (-1.6800); coverage P0 seed0 3/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 33.280 | 47.087 | 13.520 | 3/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.820 | +0.339 | -4.390 | - |
| 1-seed mean delta | mean | -0.820 | +0.339 | -4.390 | 3/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [3]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 22.100 | 35.838 | 12.880 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.960 | +0.883 | -1.680 | - |
| 1-seed mean delta | mean | +1.960 | +0.883 | -1.680 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
