# H6 30ep two-seed validation — b5fbe4b52064

- stage: `30ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `b5fbe4b52064a20b081bfd24b495bf7666c7d00d`  branch: ``
- manifest sha256: `63d0929dd163918b8bfc8c872e374366731270801bfa834fbcba0de926839f4e`
- config sha256: `220343fe8877e3185134da8a73050c76842b91e8cf34e018d3a25feaf652f138`  result sha256: `75cf2716ed75705916a5783e0b5fe3370135bd37cda99ffd72672681a0bc6ebf`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v2_confirmation: integrity OK AND no catastrophic degradation AND at least 4 of 6 mean deltas > 0 AND mean terminal coverage >= 50% on both P0 and P3
- gate reasons: catastrophic coverage P0=0.40 < 0.50; P0 coverage 0.40 < 0.50

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 33.890 | 46.970 | 9.500 | 4/7 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.210 | +0.222 | -0.370 | - |
| B0-H6WEIGHT | 1 | 34.720 | 47.654 | 9.750 | - |
| Candidate | 1 | 34.350 | 47.477 | 10.560 | 4/7 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.370 | -0.178 | -0.810 | - |
| 2-seed mean delta | mean | -0.290 | +0.022 | -0.590 | 4/7 |

- seed-direction consistency: A_last=same_negative A_inc=mixed F_last=same_negative
- per-seed terminal coverage: [4, 4]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.500 | 35.228 | 10.690 | 14/14 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.360 | +0.273 | +0.510 | - |
| B0-H6WEIGHT | 1 | 20.050 | 34.291 | 11.150 | - |
| Candidate | 1 | 20.610 | 34.734 | 11.590 | 11/14 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.560 | +0.443 | -0.440 | - |
| 2-seed mean delta | mean | +0.960 | +0.358 | +0.035 | 13/14 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=mixed
- per-seed terminal coverage: [14, 11]

## Statistical caveat
Two seeds (0 and 1) satisfy the pre-registered engineering acceptance rule.
They do **not** by themselves establish statistical significance or
robustness across the full random-seed distribution; both individual
seeds, paired deltas and complete acc_tag matrices are reported so the
evidence can be audited without hiding single-seed regressions.
