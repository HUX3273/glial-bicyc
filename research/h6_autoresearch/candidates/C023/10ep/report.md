# H6 10ep single-seed screening — aaf23f6dde2a

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `aaf23f6dde2a2361e1e280255affb47380debaf5`  branch: `ar/C023-10ep`
- manifest sha256: `db18b406c0dacc8b7af734df02cc8979d7fa50deae447f407aefaaca77be5b29`
- config sha256: `d0a07de8d39c88de1db9df9209e24301091d9b1150dbbc86ff916adbafd2cdf6`  result sha256: `ae70170fea3cbf2aa46ca2c217978304f7a2ebec0e6e6694baccde9278b79a3c`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.940 | 30.561 | 8.510 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.410 | +0.467 | +1.730 | - |
| 1-seed mean delta | mean | +1.410 | +0.467 | +1.730 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.030 | 21.828 | 12.210 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.610 | +0.881 | +0.570 | - |
| 1-seed mean delta | mean | +1.610 | +0.881 | +0.570 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
