# H6 10ep single-seed screening — c87b30de3ce2

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `c87b30de3ce236190b4b96217e730c28733602cf`  branch: `HEAD`
- manifest sha256: `5a1aad10c1fb98adc136260093d6b5ab73c53d8ef4d7a86365e4278195f2bb56`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `f5b3c5b7976c91cb7bbb8f5f51eb1946826fd835bc949ecd26deae6ddba471c9`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-6.2800); P3.d_F_last not > 0 (-14.2200); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.610 | 31.366 | 16.520 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.080 | +1.273 | -6.280 | - |
| 1-seed mean delta | mean | +2.080 | +1.273 | -6.280 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.200 | 25.146 | 27.000 | 9/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.780 | +4.198 | -14.220 | - |
| 1-seed mean delta | mean | +1.780 | +4.198 | -14.220 | 9/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [9]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
