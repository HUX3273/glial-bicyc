# H6 10ep single-seed screening — 0139ce87b95e

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `0139ce87b95e7436532dd2304e896f9d42917be1`  branch: `HEAD`
- manifest sha256: `0e19042436524c9d330c613922a0e19c09cf6c7d4d7ba0a2488ed868813f6626`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `670cabd8d7c472fd8b8a9baaf2948410124f403ce23f515b18158637f58d0ff2`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.000 | 30.545 | 8.050 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.470 | +0.451 | +2.190 | - |
| 1-seed mean delta | mean | +1.470 | +0.451 | +2.190 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.650 | 21.766 | 11.780 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.230 | +0.818 | +1.000 | - |
| 1-seed mean delta | mean | +1.230 | +0.818 | +1.000 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
