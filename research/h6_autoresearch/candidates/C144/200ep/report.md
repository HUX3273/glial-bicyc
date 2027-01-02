# H6 200ep two-seed validation — 3bd0838a4602

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `3bd0838a4602f2e61729b3f0d49fc40e2821ad29`  branch: ``
- manifest sha256: `889741d9967d27e31f137df340d9f954bb0319cf037f327ed130fc74229ab735`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `d8ccb3d06b7bd64177beaadc48e8f3cbb5d4f6cd2f5303011dcfde8e89fb09ad`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: coverage P0 seed0 6/10 < 8/10 (80%); coverage P0 seed1 7/10 < 8/10 (80%); coverage P3 seed0 12/20 < 16/20 (80%); coverage P3 seed1 12/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 53.620 | 66.504 | 16.740 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.570 | +0.698 | -0.010 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 55.030 | 67.374 | 14.590 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +2.120 | +1.457 | +1.860 | - |
| 2-seed mean delta | mean | +1.345 | +1.077 | +0.925 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=mixed
- per-seed terminal coverage: [6, 7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 44.410 | 58.773 | 14.760 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.690 | +0.975 | +6.880 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 44.740 | 59.262 | 15.690 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +1.350 | +1.104 | +6.800 | - |
| 2-seed mean delta | mean | +1.520 | +1.040 | +6.840 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [12, 12]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
