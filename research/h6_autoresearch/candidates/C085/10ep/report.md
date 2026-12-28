# H6 10ep single-seed screening — 8e773461b9a7

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `8e773461b9a73fc1d46ac5b50dfd94d581be817e`  branch: `HEAD`
- manifest sha256: `bd7b7068d8bffc7adb214c9c85c0947f920ab7a9aafb0ed6b59c91eb7814e1d3`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `43855db7110aa6899156faf63846f815317bcb91bf2b7a7946637f945e3c7e9d`
- gate verdict: **STAGE_PASSED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.310 | 30.830 | 8.560 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.780 | +0.736 | +1.680 | - |
| 1-seed mean delta | mean | +1.780 | +0.736 | +1.680 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.930 | 21.844 | 12.340 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.510 | +0.896 | +0.440 | - |
| 1-seed mean delta | mean | +1.510 | +0.896 | +0.440 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
