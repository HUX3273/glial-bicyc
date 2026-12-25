# H6 10ep single-seed screening — 6363456743f9

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `6363456743f9af3b463bdd3808fd7addaac9eec6`  branch: `HEAD`
- manifest sha256: `9de3a5addf8bee817f4f2711b70e850fe67b8b112c43c21c1c6ab5b4c6a299c8`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `47e0b5263476d82fdcaaf6c9edc9d011385d4a6bb38aa821f23687961e2f9d94`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-3.8300); coverage P3 seed0 12/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.180 | 30.593 | 9.790 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.650 | +0.499 | +0.450 | - |
| 1-seed mean delta | mean | +1.650 | +0.499 | +0.450 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.310 | 22.296 | 16.610 | 12/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.890 | +1.348 | -3.830 | - |
| 1-seed mean delta | mean | +1.890 | +1.348 | -3.830 | 12/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
