# H6 10ep single-seed screening — 968a0f5edbf3

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `968a0f5edbf3c52bb428c5e6746280d3880197a1`  branch: `ar/C021-10ep`
- manifest sha256: `ceae618a455975d46bea1d26ebc7b3e9d528e2e92e77e0d68ffb1e49308cf554`
- config sha256: `d0a07de8d39c88de1db9df9209e24301091d9b1150dbbc86ff916adbafd2cdf6`  result sha256: `85d8f41453bbc61ecf01b75a6cec0b6d39ff355b3afad761e426fb6202657fea`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-0.2605); P0.d_F_last not > 0 (-5.5500); P3.d_F_last not > 0 (-6.7800); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 10/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 17.910 | 29.833 | 15.790 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.380 | -0.261 | -5.550 | - |
| 1-seed mean delta | mean | +0.380 | -0.261 | -5.550 | 5/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 7.820 | 21.120 | 19.560 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.400 | +0.172 | -6.780 | - |
| 1-seed mean delta | mean | +0.400 | +0.172 | -6.780 | 10/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [10]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
