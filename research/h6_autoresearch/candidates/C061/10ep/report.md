# H6 10ep single-seed screening — 58969ef08ad1

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `58969ef08ad1efa823c0dcd625f75c9f652a44e9`  branch: `HEAD`
- manifest sha256: `62f991e99ac48f39b8c415c2b9509d97fa21c3be9a2f0068cbf9fd788afdd667`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `222cd3eaac26262e706a9260f04ced641ff411aa8dba4618aaee2ff1e7284548`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P3.d_F_last not > 0 (-1.2900); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.090 | 30.207 | 9.220 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.560 | +0.113 | +1.020 | - |
| 1-seed mean delta | mean | +0.560 | +0.113 | +1.020 | 5/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 7.910 | 21.213 | 14.070 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.490 | +0.265 | -1.290 | - |
| 1-seed mean delta | mean | +0.490 | +0.265 | -1.290 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
