# H6 10ep single-seed screening — 7dfec3241f23

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `7dfec3241f237c271ae61f773497d01d52c36b6f`  branch: `ar/C015-10ep`
- manifest sha256: `45d896dc92d4b1b1478ebe302f932083534caae7f817e6591cad09fb06b0c1c5`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `afd30f829bb0640fe0f954119758939db89771d0f07c22c01a95df4ae86d02ba`
- gate verdict: **STAGE_PASSED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.970 | 30.563 | 8.510 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.440 | +0.469 | +1.730 | - |
| 1-seed mean delta | mean | +1.440 | +0.469 | +1.730 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.360 | 21.857 | 12.040 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.940 | +0.909 | +0.740 | - |
| 1-seed mean delta | mean | +1.940 | +0.909 | +0.740 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
