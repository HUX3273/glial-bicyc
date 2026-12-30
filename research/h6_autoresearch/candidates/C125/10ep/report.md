# H6 10ep single-seed screening — 73431cbeb3c2

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `73431cbeb3c2cb27f463c1179dd15e4adf288eab`  branch: `HEAD`
- manifest sha256: `e4e086a716637d863a5bbe013019881ff0e3fda3873e933bfcbf56011becf0cd`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `ba5075dd076a23dcd20c7b03cb6abc0ebfe8c7669e9c894b556c85aa244b7c8c`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.800 | 30.952 | 7.490 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.270 | +0.858 | +2.750 | - |
| 1-seed mean delta | mean | +2.270 | +0.858 | +2.750 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.700 | 22.418 | 9.840 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.280 | +1.471 | +2.940 | - |
| 1-seed mean delta | mean | +2.280 | +1.471 | +2.940 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
