# H6 10ep single-seed screening — c5e63369d135

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `c5e63369d135c5cd19f61a1c208b30d7c2d741d3`  branch: `HEAD`
- manifest sha256: `2d5a04d23f0bb59c0b681980c315b4801f70dcd719c0559b530b79b5696c18a7`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `4594a6e09f745725d778777ed1d43913b0780bb2b3b70856161ef7c3eb62cde0`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-1.0000); coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.230 | 30.620 | 9.100 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.700 | +0.526 | +1.140 | - |
| 1-seed mean delta | mean | +1.700 | +0.526 | +1.140 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.040 | 21.903 | 13.780 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.620 | +0.956 | -1.000 | - |
| 1-seed mean delta | mean | +1.620 | +0.956 | -1.000 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
