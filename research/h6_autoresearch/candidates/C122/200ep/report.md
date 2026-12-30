# H6 200ep two-seed validation — 4befe30fe9cf

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `4befe30fe9cf7be8c81ec36f68a35e951c78aa6d`  branch: ``
- manifest sha256: `eec394bb9e6fa1720ff4ec245a10c3eb1086064943380b1248b394358751575d`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `5e17de54ce9e0c580e57d89b76aabd94498a5d91cc8ec66f7637c3b49e859d19`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: P3.d_A_last not > 0 (-0.4300); coverage P0 seed0 6/10 < 8/10 (80%); coverage P0 seed1 6/10 < 8/10 (80%); coverage P3 seed0 8/20 < 16/20 (80%); coverage P3 seed1 11/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 53.350 | 66.695 | 15.400 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.300 | +0.889 | +1.330 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 53.080 | 67.069 | 15.430 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.170 | +1.152 | +1.020 | - |
| 2-seed mean delta | mean | +0.235 | +1.020 | +1.175 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6, 6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 42.470 | 57.645 | 18.210 | 8/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.250 | -0.153 | +3.430 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 42.780 | 58.371 | 18.080 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.610 | +0.213 | +4.410 | - |
| 2-seed mean delta | mean | -0.430 | +0.030 | +3.920 | 12/16 |

- seed-direction consistency: A_last=same_negative A_inc=mixed F_last=same_positive
- per-seed terminal coverage: [8, 11]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
