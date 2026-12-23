# H6 10ep single-seed screening — 77ecf575e83b

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `77ecf575e83b3a62577eb897299c5866f43bf2cb`  branch: `ar/C019-10ep`
- manifest sha256: `7213aef98867ced4e54efa38d3e988a96b37c8f888805f65f090b90a83783f5c`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `28b9b6c2905c92111899ef7eeffae7951c29c6cc52af6e44dcdd972fd1cd9c48`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-0.6756); P0.d_A_last not > 0 (-0.2500); P0.d_F_last not > 0 (-9.4800); P3.d_A_inc not > 0 (-1.3682); P3.d_A_last not > 0 (-1.7500); P3.d_F_last not > 0 (-21.4700); coverage P0 seed0 4/10 < 8/10 (80%); coverage P3 seed0 4/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 17.280 | 29.418 | 19.720 | 4/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.250 | -0.676 | -9.480 | - |
| 1-seed mean delta | mean | -0.250 | -0.676 | -9.480 | 4/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [4]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 5.670 | 19.579 | 34.250 | 4/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -1.750 | -1.368 | -21.470 | - |
| 1-seed mean delta | mean | -1.750 | -1.368 | -21.470 | 4/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [4]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
