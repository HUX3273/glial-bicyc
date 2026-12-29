# H6 10ep single-seed screening — af9d604fdabb

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `af9d604fdabb68bf51831fd80f1ae8f2fe51ba72`  branch: `HEAD`
- manifest sha256: `860e83a6cbfc00add3d46b1dd0d8dade8affb4a6eee8591a0921a6c444ac2381`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `5bd9befe0caec83b945f4ed9fb477322cf16785dd5d53528cf228bb398f0aa63`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 12/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 20.190 | 31.917 | 9.460 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.660 | +1.824 | +0.780 | - |
| 1-seed mean delta | mean | +2.660 | +1.824 | +0.780 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.460 | 22.022 | 12.350 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.040 | +1.074 | +0.430 | - |
| 1-seed mean delta | mean | +1.040 | +1.074 | +0.430 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
