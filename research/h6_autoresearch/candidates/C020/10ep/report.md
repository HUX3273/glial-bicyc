# H6 10ep single-seed screening — 1ab247e5d006

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `1ab247e5d0069ed1f376a0cc2827978831476437`  branch: `ar/C020-10ep`
- manifest sha256: `046f735256cc227ceeb706ee832992a2f9209b472f0e9e627cba37087be60df5`
- config sha256: `d0a07de8d39c88de1db9df9209e24301091d9b1150dbbc86ff916adbafd2cdf6`  result sha256: `411e78a0190e99ecd1171a5189aca1c53b901a3b8774750d098ec3c8a1559373`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.920 | 30.548 | 8.530 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.390 | +0.454 | +1.710 | - |
| 1-seed mean delta | mean | +1.390 | +0.454 | +1.710 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.080 | 21.845 | 12.320 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.660 | +0.897 | +0.460 | - |
| 1-seed mean delta | mean | +1.660 | +0.897 | +0.460 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
