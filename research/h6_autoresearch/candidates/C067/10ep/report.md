# H6 10ep single-seed screening — 9c3ca4a67505

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `9c3ca4a67505d3d261e2b72e465a79a32359d7d3`  branch: `HEAD`
- manifest sha256: `3dafca078dd1171c655b2b1965f3540f7ff88a4b7b9b614b0e0f0c41e04154ba`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `36e8b66785583b162d0ab24537029a6c89e8c077673868d2821d5d0806c537e7`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-0.3700); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 10/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.980 | 30.533 | 9.020 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.450 | +0.439 | +1.220 | - |
| 1-seed mean delta | mean | +1.450 | +0.439 | +1.220 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.350 | 21.387 | 13.150 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.930 | +0.439 | -0.370 | - |
| 1-seed mean delta | mean | +0.930 | +0.439 | -0.370 | 10/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [10]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
