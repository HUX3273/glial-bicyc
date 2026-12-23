# H6 10ep single-seed screening — 084581335a00

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `084581335a00096d968b776959831c47b4408406`  branch: `ar/C010-10ep`
- manifest sha256: `1a17546745a05a292cc18f58e324f6614f9f9583684ec4ed92375ed1921931bc`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `ad61a333b5aba0e4f6f75233bb40daaa4093721f1ad97f64f4dec4a013fb24d9`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.290 | 30.755 | 8.940 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.760 | +0.661 | +1.300 | - |
| 1-seed mean delta | mean | +1.760 | +0.661 | +1.300 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.170 | 21.947 | 12.730 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.750 | +0.999 | +0.050 | - |
| 1-seed mean delta | mean | +1.750 | +0.999 | +0.050 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
