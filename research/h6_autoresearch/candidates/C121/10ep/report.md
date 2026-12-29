# H6 10ep single-seed screening — d6e0243b3989

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `d6e0243b3989899d993bd13eeac412f2c5faa7be`  branch: `HEAD`
- manifest sha256: `3fdb5e31a664a7be9d5d70a78d77d2c3f2679cdb158bddca91b431e1b48223f3`
- config sha256: `42689f89d2b07b7c0b3ec1d2969d01403128524e0b8966060b33aa2ad108c598`  result sha256: `638b1850ff26c3c5a5c5b7d0dcb2c48f646bdd877e7fcf6d4ad796d9d952c841`
- gate verdict: **STAGE_PASSED**  gate rule: v4_dual_channel_10ep: Channel A formal (integrity OK AND all six P0/P3 seed0 signed deltas > 0 AND per-protocol coverage >= 8/10 P0, >= 16/20 P3; ties fail) OR Channel B tail exploration (P0/P3 TailD>0 and TailCoverage>=2/3 on last 30% tasks, no catastrophic degradation, full task I/R/D preserved). Channel B pass is exploratory, not formal performance acceptance.
- gate reasons: strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.720 | 30.847 | 8.350 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.190 | +0.754 | +1.890 | - |
| 1-seed mean delta | mean | +2.190 | +0.754 | +1.890 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.430 | 22.260 | 11.590 | 17/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +2.010 | +1.313 | +1.190 | - |
| 1-seed mean delta | mean | +2.010 | +1.313 | +1.190 | 17/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [17]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
