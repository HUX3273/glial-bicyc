# H6 10ep single-seed screening — 505a1652de79

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `505a1652de797f3a58b59010db4d696d0961e23e`  branch: `HEAD`
- manifest sha256: `e63c076df762db6bbf74002b14fd3400af77394e96c4b3faa548afc00d93f8cf`
- config sha256: `c613944596c4ed08f3733f6a104d73288a5e11536a2b425da5e2eae92d41666e`  result sha256: `f6559d73a606e71528005808851185efd2bdf4d116c9e6f5eb93eec32dd40a1c`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.740 | 30.662 | 8.970 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.210 | +0.569 | +1.270 | - |
| 1-seed mean delta | mean | +1.210 | +0.569 | +1.270 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.150 | 21.871 | 12.360 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.730 | +0.924 | +0.420 | - |
| 1-seed mean delta | mean | +1.730 | +0.924 | +0.420 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
