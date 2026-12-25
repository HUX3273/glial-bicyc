# H6 10ep single-seed screening — 8e809b25315a

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `8e809b25315a11488a2a79fc79344867e0b01e15`  branch: `HEAD`
- manifest sha256: `f9cd0ed50057ceb8ab1a1beeb425dd6f4306d6929cf9e010ec0c303634493d5e`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `91c9831a9654c3afc8dced3dcf3d59342969f8a062609b8954b5e91e9d4c8be1`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-0.1503); P0.d_F_last not > 0 (-2.1900); P3.d_A_inc not > 0 (-0.6716); P3.d_A_last not > 0 (-0.9500); P3.d_F_last not > 0 (-10.1000); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 6/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.080 | 29.943 | 12.430 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.550 | -0.150 | -2.190 | - |
| 1-seed mean delta | mean | +0.550 | -0.150 | -2.190 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 6.470 | 20.276 | 22.880 | 6/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.950 | -0.672 | -10.100 | - |
| 1-seed mean delta | mean | -0.950 | -0.672 | -10.100 | 6/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [6]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
