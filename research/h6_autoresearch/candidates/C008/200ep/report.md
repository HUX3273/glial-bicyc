# H6 200ep two-seed validation — 62a490453733

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `62a49045373393febba2f62e9998c1d801bf4950`  branch: ``
- manifest sha256: `0e8907c2fc2996414bc97f6a4d1bf9310da50f0b773027bbc99574bb8fda393e`
- config sha256: `d46a33b969f87c5a49221e1e9cb4ad6332b88a7c72040ea06a1ef1128d7d2a94`  result sha256: `75b4209e5715d29b63e9904de8ecf60a3e43ef0b627754aa653accfd912b73c6`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v2_final_acceptance_v3twoseed: integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0
- gate reasons: P0.d_A_inc not > 0 (-0.2543); P0.d_A_last not > 0 (-1.4750); P3.d_A_inc not > 0 (-0.8933); P3.d_A_last not > 0 (-0.7200)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 51.520 | 65.541 | 15.640 | 3/7 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -1.530 | -0.266 | +1.090 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 51.490 | 65.675 | 15.450 | 4/7 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -1.420 | -0.242 | +1.000 | - |
| 2-seed mean delta | mean | -1.475 | -0.254 | +1.045 | 5/7 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [3, 4]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 41.920 | 56.865 | 16.240 | 10/14 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.800 | -0.933 | +5.400 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 42.750 | 57.305 | 16.290 | 11/14 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.640 | -0.853 | +6.200 | - |
| 2-seed mean delta | mean | -0.720 | -0.893 | +5.800 | 11/14 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [10, 11]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
