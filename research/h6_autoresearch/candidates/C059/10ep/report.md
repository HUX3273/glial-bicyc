# H6 10ep single-seed screening — 098e865b1b19

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `098e865b1b19b8a2aa53cd553d409bbaf7559455`  branch: `HEAD`
- manifest sha256: `94b837f5e1fb71c140f250fa0b5d01ee83351c3d6be9e87acc77520293213212`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `2cc5ca1ef83c3cf1b36c82586b062c7d8adeee74dcbfd5c15114f4632b6d990b`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-0.3900); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.760 | 30.458 | 8.900 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.230 | +0.364 | +1.340 | - |
| 1-seed mean delta | mean | +1.230 | +0.364 | +1.340 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.890 | 21.593 | 13.170 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.470 | +0.646 | -0.390 | - |
| 1-seed mean delta | mean | +1.470 | +0.646 | -0.390 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
