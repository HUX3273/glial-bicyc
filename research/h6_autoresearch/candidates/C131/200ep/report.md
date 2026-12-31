# H6 200ep two-seed validation — 7f4e8d9ebcef

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `7f4e8d9ebcefb4ea68c31b87a91651b57e2b892c`  branch: ``
- manifest sha256: `3499b6dc7cbeb699939eca43127dc004f4842ca1bd6ad14e0bb4eca7a4abe176`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `151b00254cdc41064024d435587bcbce801101d140c5cc4b906db711815e8369`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: coverage P0 seed1 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%); coverage P3 seed1 11/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 54.630 | 66.962 | 15.120 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.580 | +1.155 | +1.610 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 55.110 | 67.516 | 14.440 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +2.200 | +1.598 | +2.010 | - |
| 2-seed mean delta | mean | +1.890 | +1.377 | +1.810 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8, 7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 44.430 | 58.530 | 15.160 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.710 | +0.732 | +6.480 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 43.640 | 59.018 | 16.880 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.250 | +0.860 | +5.610 | - |
| 2-seed mean delta | mean | +0.980 | +0.796 | +6.045 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13, 11]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
