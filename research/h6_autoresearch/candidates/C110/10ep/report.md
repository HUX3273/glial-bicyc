# H6 10ep single-seed screening — 6389063a75e3

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6389063a75e360162c69e0bb32b3248bd0ca0dcd`  branch: `HEAD`
- manifest sha256: `478887cab7cac826857405f4b27a2451c35a6592e778c12ba64dd5026695e0ce`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `e63215af2616f018d7169bc5850407721a8837e304ce17c0a0f73f997ffa468a`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-1.3994); P0.d_A_last not > 0 (-1.4500); P0.d_F_last not > 0 (-5.5200); P3.d_A_inc not > 0 (-3.1593); P3.d_A_last not > 0 (-2.0000); P3.d_F_last not > 0 (-33.0800); coverage P0 seed0 3/10 < 8/10 (80%); coverage P3 seed0 4/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 16.080 | 28.694 | 15.760 | 3/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -1.450 | -1.399 | -5.520 | - |
| 1-seed mean delta | mean | -1.450 | -1.399 | -5.520 | 3/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [3]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 5.420 | 17.788 | 45.860 | 4/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -2.000 | -3.159 | -33.080 | - |
| 1-seed mean delta | mean | -2.000 | -3.159 | -33.080 | 4/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [4]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
