# H6 200ep two-seed validation — 6fee63b88c02

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `6fee63b88c0202e0731d9bb79c1ad974e7a09511`  branch: ``
- manifest sha256: `7a433c405846cb1257e0ff6dda7590196ef79d98687610bedf71a5c5011de4b2`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `81b9df85630d1a7efb80d269de14bcfd121d8a2bb1c6c64757551396e7f7eeba`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P0 seed1 7/10 < 8/10 (80%); coverage P3 seed0 10/20 < 16/20 (80%); coverage P3 seed1 12/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 53.560 | 66.674 | 16.390 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.510 | +0.868 | +0.340 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 54.790 | 67.461 | 14.750 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +1.880 | +1.544 | +1.700 | - |
| 2-seed mean delta | mean | +1.195 | +1.206 | +1.020 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7, 7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 43.340 | 58.445 | 18.520 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.620 | +0.647 | +3.120 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 42.990 | 58.676 | 18.590 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.400 | +0.518 | +3.900 | - |
| 2-seed mean delta | mean | +0.110 | +0.582 | +3.510 | 12/16 |

- seed-direction consistency: A_last=mixed A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [10, 12]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
