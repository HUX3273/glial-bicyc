# H6 10ep single-seed screening — b19f9be15545

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `b19f9be15545218b8bad0b6f23497793c8005fe6`  branch: `HEAD`
- manifest sha256: `c03ce01caef6d2aef79dcb84ecb0d6961fd4141a55b6a0382502df896cb6daba`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `be11e941bd9efbb0bb41f934f6dd13b732f62b49419636bc52a1c24682c3ebbc`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-0.0800); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.300 | 30.841 | 8.590 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.770 | +0.747 | +1.650 | - |
| 1-seed mean delta | mean | +1.770 | +0.747 | +1.650 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.620 | 21.715 | 12.860 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.200 | +0.768 | -0.080 | - |
| 1-seed mean delta | mean | +1.200 | +0.768 | -0.080 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
