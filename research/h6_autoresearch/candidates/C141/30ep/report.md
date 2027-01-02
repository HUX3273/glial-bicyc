# H6 30ep single-seed confirmation — 3c5a7afd9ed2

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `3c5a7afd9ed20b0c15fe736836d768a3f670f000`  branch: ``
- manifest sha256: `f4d9f18172a1d586231f8945cab4aba602f29c5b4502a70e8cb9e08c28a1d98d`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `78dc7b1fae6211806632ae10781886210bf72bfe2544b17fb66b0563fffab36b`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v4_dual_channel_30ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B long-horizon research (P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3 on last 30% tasks, d_F_last>=-1.0pp non-inferiority, no catastrophic degradation, identity/integrity OK). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: P0.d_A_inc not > 0 (-3.6799); P0.d_A_last not > 0 (-0.3100); P0.d_F_last not > 0 (-10.8100); P3.d_A_inc not > 0 (-1.1832); P3.d_F_last not > 0 (-9.8800); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 11/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 33.790 | 43.068 | 19.940 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.310 | -3.680 | -10.810 | - |
| 1-seed mean delta | mean | -0.310 | -3.680 | -10.810 | 7/8 |

- seed-direction consistency: A_last=same_negative A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.160 | 33.772 | 21.080 | 11/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.020 | -1.183 | -9.880 | - |
| 1-seed mean delta | mean | +1.020 | -1.183 | -9.880 | 11/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_negative F_last=same_negative
- per-seed terminal coverage: [11]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
