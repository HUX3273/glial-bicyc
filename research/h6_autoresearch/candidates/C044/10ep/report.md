# H6 10ep single-seed screening — a91dcbaba189

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `a91dcbaba1897d6bbad0490452296edc5dc5fae9`  branch: `HEAD`
- manifest sha256: `b97a0547b3066d67af9dda0028eba0b81867b96f1ad6f56b0a2496c77e846795`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `1bdc89fdb1b08e26c22d39b926ec5c81347eefb649326ca0c1971e0ba7f3737f`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_A_inc not > 0 (-0.2732); P3.d_F_last not > 0 (-2.9200); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 12/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.600 | 30.391 | 8.650 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.070 | +0.298 | +1.590 | - |
| 1-seed mean delta | mean | +1.070 | +0.298 | +1.590 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 7.460 | 20.674 | 15.700 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.040 | -0.273 | -2.920 | - |
| 1-seed mean delta | mean | +0.040 | -0.273 | -2.920 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
