# H6 200ep two-seed validation — f738b7b8a973

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `f738b7b8a973fb97667955c3337cc58919d65eb0`  branch: ``
- manifest sha256: `77297bbf35941657701960c00a163fac01b58fcb3542bd3ab6dbf5b30af02548`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `0d2c504a8144fd7fa2fa369d614401db6900803ba25d03dbd26e9d04afb52e72`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: coverage P0 seed1 6/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%); coverage P3 seed1 11/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 54.760 | 66.980 | 14.890 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.710 | +1.173 | +1.840 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 55.110 | 67.501 | 14.400 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +2.200 | +1.583 | +2.050 | - |
| 2-seed mean delta | mean | +1.955 | +1.378 | +1.945 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8, 6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 44.180 | 58.494 | 15.260 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.460 | +0.696 | +6.380 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 43.540 | 58.950 | 16.760 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.150 | +0.792 | +5.730 | - |
| 2-seed mean delta | mean | +0.805 | +0.744 | +6.055 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13, 11]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
