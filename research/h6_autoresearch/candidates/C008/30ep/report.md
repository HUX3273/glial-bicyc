# H6 30ep single-seed confirmation — 62a490453733

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `62a49045373393febba2f62e9998c1d801bf4950`  branch: ``
- manifest sha256: `0e8907c2fc2996414bc97f6a4d1bf9310da50f0b773027bbc99574bb8fda393e`
- config sha256: `d46a33b969f87c5a49221e1e9cb4ad6332b88a7c72040ea06a1ef1128d7d2a94`  result sha256: `d451057f4f8ea3a9f826283edb105587f3354dcd4392124ff5c56edd2ee78447`
- gate verdict: **STAGE_PASSED**  gate rule: v2_confirmation_v3seed0: integrity OK AND no catastrophic degradation AND at least 4 of 6 P0/P3 seed0 mean deltas > 0 AND mean terminal coverage >= 50% on P0 and P3 (single-seed confirmation evidence)
- gate reasons: integrity OK, not catastrophic, sufficient positive signal

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 34.030 | 46.997 | 9.530 | 5/7 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.070 | +0.250 | -0.400 | - |
| 1-seed mean delta | mean | -0.070 | +0.250 | -0.400 | 5/7 |

- seed-direction consistency: A_last=same_negative A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.530 | 35.283 | 10.780 | 12/14 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.390 | +0.328 | +0.420 | - |
| 1-seed mean delta | mean | +1.390 | +0.328 | +0.420 | 12/14 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
