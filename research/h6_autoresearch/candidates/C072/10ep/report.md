# H6 10ep single-seed screening — d7d403bd03bb

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `d7d403bd03bb68b5027f1f502379e749b00e293b`  branch: `HEAD`
- manifest sha256: `3e1391995bdfae341f6a342c0cdf14aa8f2d77de12a820754eeb275c0ea0948e`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `ef0d33004a839efe26fa588f80154947a573b4491095490b2c51e659bb5d3ee8`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-0.2000); P3.d_F_last not > 0 (-0.9100); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.550 | 30.561 | 10.440 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.020 | +0.468 | -0.200 | - |
| 1-seed mean delta | mean | +1.020 | +0.468 | -0.200 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.100 | 22.110 | 13.690 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.680 | +1.162 | -0.910 | - |
| 1-seed mean delta | mean | +1.680 | +1.162 | -0.910 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
