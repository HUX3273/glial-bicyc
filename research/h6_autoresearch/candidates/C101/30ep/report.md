# H6 30ep single-seed confirmation — 08d06ee8c598

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`  branch: ``
- manifest sha256: `157c801cc2ba9730b4e62a53b215930dbdba61c2bfa47c52f27e1df8896e6033`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `8815775476a01c6fd32f1cd768ccdecb3de66e2ceb3f0ea9076b5b795b956208`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_confirmation_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-0.9200); P3.d_F_last not > 0 (-0.0100); coverage P0 seed0 6/10 < 8/10 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.150 | 47.963 | 10.050 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.050 | +1.215 | -0.920 | - |
| 1-seed mean delta | mean | +1.050 | +1.215 | -0.920 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 22.730 | 36.275 | 11.210 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.590 | +1.320 | -0.010 | - |
| 1-seed mean delta | mean | +2.590 | +1.320 | -0.010 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
