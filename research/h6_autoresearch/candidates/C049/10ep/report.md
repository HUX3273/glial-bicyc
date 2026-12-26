# H6 10ep single-seed screening — 011f30d245cc

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `011f30d245cc738027e623127243b9f7bf09fc50`  branch: `HEAD`
- manifest sha256: `b2313d8fa02c17f9262b2aba001435616f3a6db96766f2a8766960c52f43fa37`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `c7257891b4f79ef225af4386f807bfd5102b43baa40a3bf0ad3d7210b08fc4b2`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-0.0600); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.050 | 30.633 | 8.560 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.520 | +0.540 | +1.680 | - |
| 1-seed mean delta | mean | +1.520 | +0.540 | +1.680 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.240 | 21.956 | 12.840 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.820 | +1.008 | -0.060 | - |
| 1-seed mean delta | mean | +1.820 | +1.008 | -0.060 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
