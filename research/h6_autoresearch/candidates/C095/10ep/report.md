# H6 10ep single-seed screening — e82121891343

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `e8212189134311e53db6343a5d1b9993b510f834`  branch: `HEAD`
- manifest sha256: `f90eb2e15640d4b7a7c8c8ce6f64cc3d1f061c2cfe68929f8fe880f1f49c1d2f`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `435bca47a1c652b77fa2261a588b7510926c33f68b3a8ba2a93d89e5554b5ad7`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.310 | 30.836 | 8.510 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.780 | +0.742 | +1.730 | - |
| 1-seed mean delta | mean | +1.780 | +0.742 | +1.730 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.110 | 21.898 | 12.080 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.690 | +0.951 | +0.700 | - |
| 1-seed mean delta | mean | +1.690 | +0.951 | +0.700 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
