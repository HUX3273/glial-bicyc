# H6 10ep single-seed screening — 52d1328fc20b

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `52d1328fc20b522088bc17ab5641c3e2dfcfb487`  branch: `HEAD`
- manifest sha256: `61d597be4827bf7f4e2aa9399d6e470f9998a09b8852737ea7cf9a8c0a27a306`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `a1dd65e902c087cbb7c9dfa8172eee3e61db95826e04a56da0aadad524a5e0f1`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 6/10 < 8/10 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.760 | 30.414 | 8.090 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.230 | +0.320 | +2.150 | - |
| 1-seed mean delta | mean | +1.230 | +0.320 | +2.150 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.330 | 21.861 | 11.430 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.910 | +0.913 | +1.350 | - |
| 1-seed mean delta | mean | +1.910 | +0.913 | +1.350 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
