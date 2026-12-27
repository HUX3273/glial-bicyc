# H6 30ep single-seed confirmation — 3e2b536147e6

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `3e2b536147e670a70c746673df5307fc30363518`  branch: ``
- manifest sha256: `d459c6495caec7159ab98de3b7f348e1f41f875173a7df6f96794eb7f183ac3c`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `561fa640c09bbc80d6578e93b67a3698c48ccc43826d77185200e496e81108d9`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_confirmation_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-0.2300); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.460 | 47.946 | 9.360 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.360 | +1.198 | -0.230 | - |
| 1-seed mean delta | mean | +1.360 | +1.198 | -0.230 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 22.550 | 36.147 | 10.680 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.410 | +1.192 | +0.520 | - |
| 1-seed mean delta | mean | +2.410 | +1.192 | +0.520 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
