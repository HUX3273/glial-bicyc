# H6 10ep single-seed screening — 0165607eed31

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `0165607eed31c4cd35f2b40e906abdf78641bf65`  branch: `HEAD`
- manifest sha256: `5c3fa424497745717a261ab65755633681c67fd6dc6053cbddd5fa8fd58d26c5`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `9c2d4f29be62dec991826ebf04a3f4c8a60c7850b03c750ced5612ede0aa0227`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-4.1175); P0.d_A_last not > 0 (-8.2000); P0.d_F_last not > 0 (-8.9100); P3.d_A_inc not > 0 (-6.4370); P3.d_A_last not > 0 (-5.0400); P3.d_F_last not > 0 (-15.6500); coverage P0 seed0 2/10 < 8/10 (80%); coverage P3 seed0 1/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 9.330 | 25.976 | 19.150 | 2/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -8.200 | -4.117 | -8.910 | - |
| 1-seed mean delta | mean | -8.200 | -4.117 | -8.910 | 2/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [2]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 2.380 | 14.510 | 28.430 | 1/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -5.040 | -6.437 | -15.650 | - |
| 1-seed mean delta | mean | -5.040 | -6.437 | -15.650 | 1/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [1]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
