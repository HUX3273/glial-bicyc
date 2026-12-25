# H6 10ep single-seed screening — d79b64a78e74

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `d79b64a78e740be3b3e1e059f227a86ec4478cc6`  branch: `HEAD`
- manifest sha256: `7a525dd1cbabe24620b76c31bd164b0f6b755b47a558f11aa07dab08c66c3e02`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `c32be6b0e57fa428321949408ec4d2a68ea950a9a86ba0975a6c8b7cf22fb457`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-0.2954); P0.d_A_last not > 0 (-0.1100); P0.d_F_last not > 0 (-0.0700); coverage P0 seed0 4/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 17.420 | 29.798 | 10.310 | 4/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.110 | -0.295 | -0.070 | - |
| 1-seed mean delta | mean | -0.110 | -0.295 | -0.070 | 4/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [4]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.100 | 21.245 | 12.410 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.680 | +0.298 | +0.370 | - |
| 1-seed mean delta | mean | +0.680 | +0.298 | +0.370 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
