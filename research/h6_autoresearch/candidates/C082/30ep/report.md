# H6 30ep single-seed confirmation — f51e37762ae0

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `f51e37762ae0afc1c8e590f9e2eb938c23cc2602`  branch: ``
- manifest sha256: `3165a1e122402a14c6de22fefdae5ba9b4c35bd47bbfd0c509c35535c42a4616`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `1e29e1f3210b5e70c5223635ebbdf0a18ba270415bb2e6bfa6ea6b21c231de9c`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_confirmation_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-0.3300); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.250 | 47.931 | 9.460 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.150 | +1.184 | -0.330 | - |
| 1-seed mean delta | mean | +1.150 | +1.184 | -0.330 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 22.430 | 36.157 | 10.760 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.290 | +1.202 | +0.440 | - |
| 1-seed mean delta | mean | +2.290 | +1.202 | +0.440 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
