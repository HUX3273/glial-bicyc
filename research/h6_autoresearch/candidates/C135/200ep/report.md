# H6 200ep two-seed validation — edc747cb52b0

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `edc747cb52b0b336ddd2fe0195e6792f65e40969`  branch: ``
- manifest sha256: `29a14d59808d44a14e37b46fc369d1acbf3ae5ca94a21df3e69e60f1d3915d03`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `8143e282028756521cc7c705a9b9c9454521e24dfb1fefc97edd9da53f87820e`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: P3.d_A_inc not > 0 (-0.2720); P3.d_A_last not > 0 (-0.7550); coverage P0 seed0 6/10 < 8/10 (80%); coverage P0 seed1 6/10 < 8/10 (80%); coverage P3 seed0 8/20 < 16/20 (80%); coverage P3 seed1 11/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 53.050 | 66.609 | 15.690 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.000 | +0.802 | +1.040 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 53.000 | 67.018 | 15.520 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.090 | +1.101 | +0.930 | - |
| 2-seed mean delta | mean | +0.045 | +0.951 | +0.985 | 6/8 |

- seed-direction consistency: A_last=mixed A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6, 6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 41.980 | 57.263 | 18.930 | 8/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.740 | -0.535 | +2.710 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 42.620 | 58.149 | 18.500 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.770 | -0.009 | +3.990 | - |
| 2-seed mean delta | mean | -0.755 | -0.272 | +3.350 | 10/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [8, 11]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
