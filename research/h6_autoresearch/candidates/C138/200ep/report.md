# H6 200ep two-seed validation — 8e04aeb6ca03

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `8e04aeb6ca03b2c574866e8b2678e16b04aeb235`  branch: ``
- manifest sha256: `3f65637f5f2a37785840c20c3d0f6a6e77fafac0dddf69801b5c74b9c81a4586`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `4fa0745678af21f38fbd98451dcd51476f95d23801627f49b6b212116a169a15`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: P0.d_A_inc not > 0 (-1.6379); P0.d_A_last not > 0 (-8.3950); P0.d_F_last not > 0 (-14.1800); P3.d_A_inc not > 0 (-5.8638); P3.d_A_last not > 0 (-13.9450); P3.d_F_last not > 0 (-19.9950); coverage P0 seed0 2/10 < 8/10 (80%); coverage P0 seed1 2/10 < 8/10 (80%); coverage P3 seed0 5/20 < 16/20 (80%); coverage P3 seed1 4/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 45.430 | 64.179 | 29.740 | 2/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -7.620 | -1.627 | -13.010 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 43.740 | 64.269 | 31.800 | 2/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -9.170 | -1.649 | -15.350 | - |
| 2-seed mean delta | mean | -8.395 | -1.638 | -14.180 | 2/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [2, 2]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 27.840 | 51.382 | 43.360 | 5/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -14.880 | -6.416 | -21.720 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 30.380 | 52.846 | 40.760 | 4/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -13.010 | -5.312 | -18.270 | - |
| 2-seed mean delta | mean | -13.945 | -5.864 | -19.995 | 5/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [5, 4]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
