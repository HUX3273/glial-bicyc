# H6 200ep two-seed validation — 92599602ee7f

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `92599602ee7f75d86e7c43773a0a02b53c1b5410`  branch: ``
- manifest sha256: `4d32543b73e991a5922e2c24b615d604dd2e0e59f5b92216b1fd7306cfbfed6e`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `3b7446b2f6d8816de1f3d66d4d4aac472140b2ed6d1cb1f5048f7a81104d402f`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: P0.d_A_last not > 0 (-0.2250); P3.d_A_inc not > 0 (-0.4845); P3.d_A_last not > 0 (-0.2650); coverage P0 seed0 5/10 < 8/10 (80%); coverage P0 seed1 5/10 < 8/10 (80%); coverage P3 seed0 11/20 < 16/20 (80%); coverage P3 seed1 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 52.860 | 66.557 | 15.950 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.190 | +0.750 | +0.780 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 52.650 | 66.971 | 15.950 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.260 | +1.054 | +0.500 | - |
| 2-seed mean delta | mean | -0.225 | +0.902 | +0.640 | 5/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [5, 5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 42.160 | 57.243 | 19.240 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.560 | -0.555 | +2.400 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 43.420 | 57.744 | 17.490 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.030 | -0.414 | +5.000 | - |
| 2-seed mean delta | mean | -0.265 | -0.485 | +3.700 | 12/16 |

- seed-direction consistency: A_last=mixed A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [11, 13]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
