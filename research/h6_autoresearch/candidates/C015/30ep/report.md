# H6 30ep single-seed confirmation — 7dfec3241f23

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `7dfec3241f237c271ae61f773497d01d52c36b6f`  branch: ``
- manifest sha256: `45d896dc92d4b1b1478ebe302f932083534caae7f817e6591cad09fb06b0c1c5`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `cd51643f4262c8c678e5ce741cd353ce51c6e3ab42c8a0604102a64daff4c748`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_confirmation_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_F_last not > 0 (-0.4300); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 34.120 | 47.016 | 9.560 | 5/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.020 | +0.268 | -0.430 | - |
| 1-seed mean delta | mean | +0.020 | +0.268 | -0.430 | 5/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [5]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.490 | 35.301 | 10.920 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.350 | +0.346 | +0.280 | - |
| 1-seed mean delta | mean | +1.350 | +0.346 | +0.280 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
