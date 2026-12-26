# H6 30ep single-seed confirmation — 8093fe68a0ed

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `8093fe68a0edf387ae27ce76a1b64125c921d8eb`  branch: ``
- manifest sha256: `c9cd680ba8670a203dfd7d254fc4da45b67ed5cbc4deb689c9d777b8e0dab6c9`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `bf960369319e0d70da9684c762e17cd516ca47fdf06fa40de45e364ec4f9675e`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_confirmation_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_last not > 0 (-0.1500); P0.d_F_last not > 0 (-0.3500); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 33.950 | 46.977 | 9.480 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.150 | +0.229 | -0.350 | - |
| 1-seed mean delta | mean | -0.150 | +0.229 | -0.350 | 5/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.670 | 35.318 | 10.530 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.530 | +0.363 | +0.670 | - |
| 1-seed mean delta | mean | +1.530 | +0.363 | +0.670 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
