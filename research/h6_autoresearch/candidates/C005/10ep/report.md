# H6 10ep two-seed screening — b5fbe4b52064

- stage: `10ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `b5fbe4b52064a20b081bfd24b495bf7666c7d00d`  branch: `ar/C005-10ep`
- manifest sha256: `63d0929dd163918b8bfc8c872e374366731270801bfa834fbcba0de926839f4e`
- config sha256: `220343fe8877e3185134da8a73050c76842b91e8cf34e018d3a25feaf652f138`  result sha256: `11a77c96f9213afc14d88a822a3a44b2c3ee366c829d189c2bd4275f59cdeda0`
- gate verdict: **STAGE_PASSED**  gate rule: v2_screening: integrity OK AND no catastrophic degradation AND at least 1 of 6 protocol-metric 2-seed-mean deltas > 0
- gate reasons: integrity OK, not catastrophic, sufficient positive signal

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.690 | 30.524 | 8.670 | 6/7 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.160 | +0.430 | +1.570 | - |
| B0-H6WEIGHT | 1 | 17.830 | 30.253 | 10.040 | - |
| Candidate | 1 | 18.710 | 30.412 | 9.570 | 6/7 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.880 | +0.159 | +0.470 | - |
| 2-seed mean delta | mean | +1.020 | +0.295 | +1.020 | 6/7 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6, 6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.030 | 21.830 | 12.290 | 13/14 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.610 | +0.883 | +0.490 | - |
| B0-H6WEIGHT | 1 | 7.250 | 21.204 | 13.070 | - |
| Candidate | 1 | 7.760 | 21.262 | 11.970 | 13/14 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.510 | +0.058 | +1.100 | - |
| 2-seed mean delta | mean | +1.060 | +0.470 | +0.795 | 15/14 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13, 13]

## Statistical caveat
Two seeds (0 and 1) satisfy the pre-registered engineering acceptance rule.
They do **not** by themselves establish statistical significance or
robustness across the full random-seed distribution; both individual
seeds, paired deltas and complete acc_tag matrices are reported so the
evidence can be audited without hiding single-seed regressions.
