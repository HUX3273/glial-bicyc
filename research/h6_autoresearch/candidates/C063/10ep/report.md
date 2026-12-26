# H6 10ep single-seed screening — 25ec89a9a704

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `25ec89a9a704e3b3f77e9a18cecd8b865737e5f3`  branch: `HEAD`
- manifest sha256: `b33381012c81bedb7a65f2305871f090b2eb65e0f8240ac9a7e6935fac6b96bb`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `e02f4487104190dc1f28cef8325fac8ca8cfd7c34aaad8400fd3ff4d25a6a05c`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.890 | 30.540 | 8.550 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.360 | +0.447 | +1.690 | - |
| 1-seed mean delta | mean | +1.360 | +0.447 | +1.690 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.080 | 21.839 | 12.340 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.660 | +0.892 | +0.440 | - |
| 1-seed mean delta | mean | +1.660 | +0.892 | +0.440 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
