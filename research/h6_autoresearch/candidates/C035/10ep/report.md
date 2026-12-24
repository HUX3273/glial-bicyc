# H6 10ep single-seed screening — 5dbac51ba52e

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `5dbac51ba52e30faeefcef7210dc7f1f765ca75a`  branch: `ar/C035-10ep`
- manifest sha256: `e47024bf198a5927a45144edbbeb02e57176852f4aa11424f7dcde38d3301fca`
- config sha256: `16412d0db90a321e01268e5b979c38664cfd060c9eed5bef90588fe0e2e462d5`  result sha256: `3351d0e85042ce797f199b192b6df73778beff8cfceb1783b63e30f226cfb682`
- gate verdict: **STAGE_PASSED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.970 | 30.563 | 8.510 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.440 | +0.469 | +1.730 | - |
| 1-seed mean delta | mean | +1.440 | +0.469 | +1.730 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.360 | 21.857 | 12.040 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.940 | +0.909 | +0.740 | - |
| 1-seed mean delta | mean | +1.940 | +0.909 | +0.740 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
