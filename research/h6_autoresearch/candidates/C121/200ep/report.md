# H6 200ep two-seed validation — d6e0243b3989

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `d6e0243b3989899d993bd13eeac412f2c5faa7be`  branch: ``
- manifest sha256: `3fdb5e31a664a7be9d5d70a78d77d2c3f2679cdb158bddca91b431e1b48223f3`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `0dd880cd5e3f0db4d9240b38f8048c3aa92ef65523dbb54ea92120f16c91ad35`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: P0.d_A_last not > 0 (-0.7400); P3.d_A_inc not > 0 (-0.1008); P3.d_A_last not > 0 (-1.0650); coverage P0 seed0 3/10 < 8/10 (80%); coverage P0 seed1 6/10 < 8/10 (80%); coverage P3 seed0 7/20 < 16/20 (80%); coverage P3 seed1 10/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 52.080 | 66.506 | 16.560 | 3/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.970 | +0.699 | +0.170 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 52.400 | 67.049 | 15.950 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.510 | +1.132 | +0.500 | - |
| 2-seed mean delta | mean | -0.740 | +0.916 | +0.335 | 5/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [3, 6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 42.330 | 57.753 | 18.200 | 7/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.390 | -0.045 | +3.440 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 41.650 | 58.001 | 19.960 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -1.740 | -0.157 | +2.530 | - |
| 2-seed mean delta | mean | -1.065 | -0.101 | +2.985 | 9/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [7, 10]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
