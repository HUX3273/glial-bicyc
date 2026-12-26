# H6 10ep single-seed screening — 0a743e5134d4

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `0a743e5134d425094f936f57bdcfdf9cf4a0d65e`  branch: `HEAD`
- manifest sha256: `013a9207a374eb651f47de2ee9190f7ab09b30ca720adf766bf893dcedc8f15a`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `977bb2845952990154a7b47f962f2076f9415350e9775f02fe88b42097d3c700`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-0.4900); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 10/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 17.840 | 30.271 | 9.820 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.310 | +0.177 | +0.420 | - |
| 1-seed mean delta | mean | +0.310 | +0.177 | +0.420 | 5/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.240 | 21.726 | 13.270 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.820 | +0.778 | -0.490 | - |
| 1-seed mean delta | mean | +0.820 | +0.778 | -0.490 | 10/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [10]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
