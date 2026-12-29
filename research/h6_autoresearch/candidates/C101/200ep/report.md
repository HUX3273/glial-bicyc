# H6 200ep two-seed validation — 08d06ee8c598

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`  branch: ``
- manifest sha256: `157c801cc2ba9730b4e62a53b215930dbdba61c2bfa47c52f27e1df8896e6033`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `7d5cdeec35979eadf9294f60c00ecf3c84afd533c4cecb1911e2ad152680e85e`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_final_acceptance_v3twoseed: integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND per-seed terminal task coverage >= 80% for seed0 and seed1 on both P0 (>=8/10) and P3 (>=16/20); any tie fails
- gate reasons: coverage P0 seed0 6/10 < 8/10 (80%); coverage P0 seed1 6/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%); coverage P3 seed1 10/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 52.710 | 66.626 | 16.280 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.340 | +0.819 | +0.450 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 53.680 | 67.206 | 14.960 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.770 | +1.289 | +1.490 | - |
| 2-seed mean delta | mean | +0.215 | +1.054 | +0.970 | 7/8 |

- seed-direction consistency: A_last=mixed A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6, 6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 42.990 | 58.239 | 17.380 | 9/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.270 | +0.441 | +4.260 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 43.530 | 58.401 | 17.220 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.140 | +0.243 | +5.270 | - |
| 2-seed mean delta | mean | +0.205 | +0.342 | +4.765 | 10/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9, 10]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
