# H6 10ep single-seed screening — fb8c6940be1f

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `fb8c6940be1fbfbb8638206e83d233ab4d0f524a`  branch: `HEAD`
- manifest sha256: `8193deefa96b150589ad6c24a1a898ae063c7e3bc652815ec571175ce1cb1086`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `42f27f926e06de1bc4461f95b8059b12dedbd60f9ff7734bbeec0d6ba70ad1e1`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.200 | 30.783 | 8.710 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.670 | +0.690 | +1.530 | - |
| 1-seed mean delta | mean | +1.670 | +0.690 | +1.530 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.920 | 21.895 | 12.300 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.500 | +0.948 | +0.480 | - |
| 1-seed mean delta | mean | +1.500 | +0.948 | +0.480 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
