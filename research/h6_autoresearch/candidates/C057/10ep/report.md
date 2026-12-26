# H6 10ep single-seed screening — 123d95c8bcf1

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `123d95c8bcf114d537735dbd6198d316a260dcdf`  branch: `HEAD`
- manifest sha256: `87c1cc2e23329164412cbe1fa41e696d3041cb20dd52b18081775a2bfc8871b6`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `d88b0a28d0db8e5abc88f487d214b3895e31680b39a7393072ba4ee596b5ef7b`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-0.5522); P0.d_F_last not > 0 (-1.2300); P3.d_A_inc not > 0 (-2.7465); P3.d_A_last not > 0 (-1.2900); P3.d_F_last not > 0 (-11.0200); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 8/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 17.660 | 29.541 | 11.470 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.130 | -0.552 | -1.230 | - |
| 1-seed mean delta | mean | +0.130 | -0.552 | -1.230 | 5/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 6.130 | 18.201 | 23.800 | 8/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -1.290 | -2.746 | -11.020 | - |
| 1-seed mean delta | mean | -1.290 | -2.746 | -11.020 | 8/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [8]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
