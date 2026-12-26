# H6 10ep single-seed screening — b7cf3414f9ed

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `b7cf3414f9ed4652a25f09ebe9a9e787836a9ccc`  branch: `HEAD`
- manifest sha256: `e11ad3480adb6bb8758e370dea4371f78602632e24ad8dcd4e8342ae12d0c799`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `59b27b31ed2448be9497e60dfec8ee6244d23faea189e8c39bd52a42ca8f42fe`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.590 | 30.406 | 9.870 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.060 | +0.312 | +0.370 | - |
| 1-seed mean delta | mean | +1.060 | +0.312 | +0.370 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.720 | 21.513 | 12.710 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.300 | +0.566 | +0.070 | - |
| 1-seed mean delta | mean | +1.300 | +0.566 | +0.070 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
