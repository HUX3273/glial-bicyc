# H6 10ep single-seed screening — 8093fe68a0ed

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `8093fe68a0edf387ae27ce76a1b64125c921d8eb`  branch: `HEAD`
- manifest sha256: `c9cd680ba8670a203dfd7d254fc4da45b67ed5cbc4deb689c9d777b8e0dab6c9`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `41792610691c6a5123592bd70ef6b052d56800979d06c571c798824763cc4b6f`
- gate verdict: **STAGE_PASSED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.970 | 30.563 | 8.450 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.440 | +0.469 | +1.790 | - |
| 1-seed mean delta | mean | +1.440 | +0.469 | +1.790 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.120 | 21.826 | 12.090 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.700 | +0.878 | +0.690 | - |
| 1-seed mean delta | mean | +1.700 | +0.878 | +0.690 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
