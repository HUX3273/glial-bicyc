# H6 200ep two-seed validation — 98630fa47059

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `98630fa470593443708fd9c676bf51085263d65a`  branch: ``
- manifest sha256: `6d133384d18f3dcb5d05c662614af864afe02bdb99a0010dd05d81844da9b44a`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `d86d293dbc1789dda73ce9a6981228d9600ed7af02cd4e335fe5c2e6698eb775`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: P0.d_A_inc not > 0 (-1.9204); P0.d_A_last not > 0 (-11.4650); P0.d_F_last not > 0 (-16.3150); P3.d_A_inc not > 0 (-9.2157); P3.d_A_last not > 0 (-11.3000); P3.d_F_last not > 0 (-15.6450); coverage P0 seed0 2/10 < 8/10 (80%); coverage P0 seed1 1/10 < 8/10 (80%); coverage P3 seed0 0/20 < 16/20 (80%); coverage P3 seed1 1/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 38.410 | 63.140 | 36.480 | 2/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -14.640 | -2.667 | -19.750 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 44.620 | 64.743 | 29.330 | 1/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -8.290 | -1.174 | -12.880 | - |
| 2-seed mean delta | mean | -11.465 | -1.920 | -16.315 | 2/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [2, 1]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 31.380 | 48.236 | 37.860 | 0/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -11.340 | -9.562 | -16.220 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 32.130 | 49.288 | 37.560 | 1/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -11.260 | -8.870 | -15.070 | - |
| 2-seed mean delta | mean | -11.300 | -9.216 | -15.645 | 1/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [0, 1]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
