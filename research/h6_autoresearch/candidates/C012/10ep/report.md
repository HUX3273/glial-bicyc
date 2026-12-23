# H6 10ep single-seed screening — 3e9b82384c21

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `3e9b82384c21b1b4a3575c119544f8a9ac865124`  branch: `ar/C012-10ep`
- manifest sha256: `c78d226a24957a818b32aab75a2dfb792ce95088bb01c925572ddffe7144a291`
- config sha256: `40112043f586f8cf3b6aac2421638312ec550b5ab355c3bab769cd0f396375bf`  result sha256: `3aa3336f6ef4797505898289c8ffe17266079d4fd7fa35f97a137a4e4adde168`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: P0.d_A_inc not > 0 (-0.0369); P0.d_A_last not > 0 (-0.3800); P3.d_A_inc not > 0 (-0.3235); P3.d_A_last not > 0 (-0.5800); coverage P0 seed0 4/10 < 8/10 (80%); coverage P3 seed0 8/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 17.150 | 30.057 | 10.010 | 4/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.380 | -0.037 | +0.230 | - |
| 1-seed mean delta | mean | -0.380 | -0.037 | +0.230 | 4/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [4]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 6.840 | 20.624 | 12.470 | 8/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.580 | -0.323 | +0.310 | - |
| 1-seed mean delta | mean | -0.580 | -0.323 | +0.310 | 8/16 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_positive
- per-seed terminal coverage: [8]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
