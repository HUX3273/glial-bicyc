# H6 10ep single-seed screening — 8a7d44ee8efd

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `8a7d44ee8efddfcb657e25663abad41c904ec1bd`  branch: `HEAD`
- manifest sha256: `8fcd54606cc128317355e119e580ec2d2f82d6a07e8cc2082c6c0df7b4eaa984`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `cc492ad658a2ed61cf8896519264f4b0f8972d9aca8b7bb5ed156e6a51eb2578`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.910 | 30.525 | 8.570 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.380 | +0.431 | +1.670 | - |
| 1-seed mean delta | mean | +1.380 | +0.431 | +1.670 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.120 | 21.810 | 12.190 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.700 | +0.863 | +0.590 | - |
| 1-seed mean delta | mean | +1.700 | +0.863 | +0.590 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
