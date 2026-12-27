# H6 10ep single-seed screening — 6588746eee75

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6588746eee7560dad3c11cd1565f4b69831d4674`  branch: `HEAD`
- manifest sha256: `670bfaff5e7c3215e55c1ce7c7dbb52d5eab4fe4c887b3c960cee98bf3e63020`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `fcd20f3084f5ace2ce07f584d01c1ddeab84a1e393bdfad738537bf94e6afe27`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-24.5179); P0.d_A_last not > 0 (-11.9600); P3.d_A_inc not > 0 (-11.5468); P3.d_A_last not > 0 (-3.2100); coverage P0 seed0 0/10 < 8/10 (80%); coverage P3 seed0 3/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 5.570 | 5.576 | 0.210 | 0/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -11.960 | -24.518 | +10.030 | - |
| 1-seed mean delta | mean | -11.960 | -24.518 | +10.030 | 0/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [0]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 4.210 | 9.401 | 4.810 | 3/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -3.210 | -11.547 | +7.970 | - |
| 1-seed mean delta | mean | -3.210 | -11.547 | +7.970 | 3/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [3]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
