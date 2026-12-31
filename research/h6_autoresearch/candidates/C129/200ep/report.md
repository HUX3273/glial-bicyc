# H6 200ep two-seed validation — f994be89b379

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `f994be89b379bcbeddc46bd494caf954fc96951a`  branch: ``
- manifest sha256: `c3fca8b436be35188dd3ab5a6f53549e492035f78d7dca3a97789972edb2e4c7`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `5f0fabeada58424d5c1ffe4fb7fc8ef6d2783b946e61d86582bad4177c7c143f`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: coverage P0 seed1 7/10 < 8/10 (80%); coverage P3 seed0 10/20 < 16/20 (80%); coverage P3 seed1 10/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 54.300 | 66.862 | 16.060 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.250 | +1.055 | +0.670 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 53.980 | 67.343 | 16.280 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +1.070 | +1.426 | +0.170 | - |
| 2-seed mean delta | mean | +1.160 | +1.240 | +0.420 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8, 7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 43.320 | 58.308 | 19.230 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.600 | +0.510 | +2.410 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 43.290 | 58.920 | 20.100 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.100 | +0.762 | +2.390 | - |
| 2-seed mean delta | mean | +0.250 | +0.636 | +2.400 | 10/16 |

- seed-direction consistency: A_last=mixed A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [10, 10]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
