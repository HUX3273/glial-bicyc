# H6 10ep single-seed screening — b193c62deb5d

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `b193c62deb5d95e931d7b07233fb1a2a1ff95574`  branch: `HEAD`
- manifest sha256: `d1ec9bf03680dfb5e770c6952635f15a846d1e68f96810c1e72947c01e035f20`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `fcedbd43b272a0829f79839810c28ed692d18d8cab8d1462976a1ff6a4c7d5f1`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: P0.d_A_inc not > 0 (-1.0549)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.010 | 29.039 | 8.930 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.480 | -1.055 | +1.310 | - |
| 1-seed mean delta | mean | +0.480 | -1.055 | +1.310 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.740 | 22.180 | 12.320 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.320 | +1.233 | +0.460 | - |
| 1-seed mean delta | mean | +2.320 | +1.233 | +0.460 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
