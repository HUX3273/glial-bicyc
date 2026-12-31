# H6 10ep single-seed screening — b9e037fc78bf

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `b9e037fc78bfb655c2971eb7f00ecb0121d6a272`  branch: `HEAD`
- manifest sha256: `6305bb540745db39ee8377e504e52713f8ccb40cc3d284a8c73352a41f78d1d5`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `6f555ec02688cc095558701dd308d0809064a42cb807971779c5d80b7412977a`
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
