# H6 10ep single-seed screening — af0f3e6c171b

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `af0f3e6c171b0929b9eb5e330b6021d13c405520`  branch: `HEAD`
- manifest sha256: `613c4effea720de8422d6ba0ffa4d0ee2e054fa352cf588592f314075b6bcf5e`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `46e1b606960e8b8e0ec19d8ec7f26f1873ea6be0f6c51f9ff5d037e3deff68b2`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-1.3300); P3.d_F_last not > 0 (-3.1500); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 12/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.880 | 30.802 | 11.570 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.350 | +0.708 | -1.330 | - |
| 1-seed mean delta | mean | +1.350 | +0.708 | -1.330 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.580 | 21.959 | 15.930 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.160 | +1.012 | -3.150 | - |
| 1-seed mean delta | mean | +2.160 | +1.012 | -3.150 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
