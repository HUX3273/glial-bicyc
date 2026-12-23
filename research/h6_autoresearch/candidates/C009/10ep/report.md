# H6 10ep single-seed screening — 5fac8b01e595

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `5fac8b01e595bef63de7927a7129881fb005834d`  branch: `ar/C009-10ep`
- manifest sha256: `9459ee4dfc20ba21ac224f5fa94566d88fe609d46601227663172f6aefbc62be`
- config sha256: `d46a33b969f87c5a49221e1e9cb4ad6332b88a7c72040ea06a1ef1128d7d2a94`  result sha256: `fb0f848aa9fd5c7d1655170c99080ebbf0c3d0c33dda2f0633ceccbcad0adbe9`
- gate verdict: **STAGE_PASSED**  gate rule: v2_screening_v3seed0: integrity OK AND no catastrophic degradation AND at least 1 of 6 P0/P3 seed0 mean signed deltas > 0 (single-seed screening evidence)
- gate reasons: integrity OK, not catastrophic, sufficient positive signal

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.870 | 30.527 | 8.580 | 7/7 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.340 | +0.434 | +1.660 | - |
| 1-seed mean delta | mean | +1.340 | +0.434 | +1.660 | 7/7 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.270 | 21.832 | 12.280 | 15/14 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.850 | +0.885 | +0.500 | - |
| 1-seed mean delta | mean | +1.850 | +0.885 | +0.500 | 15/14 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
