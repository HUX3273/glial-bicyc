# H6 200ep two-seed validation — 9b87ed1cefcb

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `9b87ed1cefcbf5fd7156f514e2e8c90f204ec413`  branch: ``
- manifest sha256: `1a01da3a04a4af0c9c823087a1620d80ed8adbde0f64c371f3448fb90aa4516f`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `4a24c18d5f4d8f3a9e1ea614fc43b1c3da94a16ec05d213ef287855c31ccc001`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: P3.d_A_inc not > 0 (-0.0072); P3.d_A_last not > 0 (-0.3800); coverage P0 seed0 6/10 < 8/10 (80%); coverage P0 seed1 6/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%); coverage P3 seed1 10/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 53.170 | 66.649 | 15.560 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.120 | +0.842 | +1.170 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 52.970 | 67.077 | 15.600 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.060 | +1.160 | +0.850 | - |
| 2-seed mean delta | mean | +0.090 | +1.001 | +1.010 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6, 6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 42.610 | 57.686 | 18.050 | 9/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.110 | -0.112 | +3.590 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 42.740 | 58.256 | 18.710 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.650 | +0.098 | +3.780 | - |
| 2-seed mean delta | mean | -0.380 | -0.007 | +3.685 | 11/16 |

- seed-direction consistency: A_last=same_negative A_inc=mixed F_last=same_positive
- per-seed terminal coverage: [9, 10]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
