# H6 30ep single-seed confirmation — 3bd0838a4602

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `3bd0838a4602f2e61729b3f0d49fc40e2821ad29`  branch: ``
- manifest sha256: `889741d9967d27e31f137df340d9f954bb0319cf037f327ed130fc74229ab735`
- config sha256: `450f82758e13cb1ae1a7b826f5ea3196aeff78d3cf5e078020a81b67b7b083f5`  result sha256: `89233e8bbdd9f0bd2e0fdac7941584665a6afa863cf1a36d560f37245148b377`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_30ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B long-horizon research (P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3 on last 30% tasks, d_F_last>=-1.0pp non-inferiority, no catastrophic degradation, identity/integrity OK). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: Channel B tail exploration pass (formal Channel A unmet: P3.d_F_last not > 0 (-0.1400); coverage P3 seed0 13/20 < 16/20 (80%))

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 35.660 | 47.759 | 8.590 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.560 | +1.011 | +0.540 | - |
| 1-seed mean delta | mean | +1.560 | +1.011 | +0.540 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.820 | 35.940 | 11.340 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.680 | +0.985 | -0.140 | - |
| 1-seed mean delta | mean | +1.680 | +0.985 | -0.140 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
