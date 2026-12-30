# H6 200ep two-seed validation — 443217c7f49f

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `443217c7f49f08dd53243633c3630ddef948071c`  branch: ``
- manifest sha256: `2d575e680003647812c1573b154ee76ddef7af988aefce705a27c2e8403a09b9`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `f2a88baa6aea628dae47c697e65cc43337341399282d5d6525e743f6ed18af02`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_200ep_final_acceptance: Channel A ONLY (integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND every seed's terminal task coverage >= 8/10 P0 and >= 16/20 P3; any tie fails). No Channel B exemption; failed formal gate is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED and TailD/TailI/TailR/TailCoverage are reported.
- gate reasons: coverage P0 seed0 6/10 < 8/10 (80%); coverage P0 seed1 5/10 < 8/10 (80%); coverage P3 seed0 10/20 < 16/20 (80%); coverage P3 seed1 11/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 53.390 | 66.752 | 15.800 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.340 | +0.945 | +0.930 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 53.140 | 67.134 | 15.720 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.230 | +1.217 | +0.730 | - |
| 2-seed mean delta | mean | +0.285 | +1.081 | +0.830 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6, 5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 43.430 | 58.127 | 18.190 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.710 | +0.329 | +3.450 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 44.260 | 58.802 | 17.590 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.870 | +0.644 | +4.900 | - |
| 2-seed mean delta | mean | +0.790 | +0.487 | +4.175 | 10/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [10, 11]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.
