# H6 10ep single-seed screening — 7218be86dade

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `7218be86dadeaac8152d015c6e9313711eac375b`  branch: `HEAD`
- manifest sha256: `31f34a1b21e83737018b9bee8abee1a2a1340054a3714c6f3342f1330df4405f`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `98a08269137f7955a11009f4b6d7bca1e8659a4d5695f3e5d2013148570ff89d`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_A_inc not > 0 (-0.0731); P3.d_A_last not > 0 (-0.1300); P3.d_F_last not > 0 (-0.2200); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.090 | 30.276 | 8.730 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.560 | +0.183 | +1.510 | - |
| 1-seed mean delta | mean | +0.560 | +0.183 | +1.510 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 7.290 | 20.874 | 13.000 | 9/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.130 | -0.073 | -0.220 | - |
| 1-seed mean delta | mean | -0.130 | -0.073 | -0.220 | 9/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [9]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
