# H6 10ep single-seed screening — ef8aefd15798

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `ef8aefd15798877573367f492ba99365395a65df`  branch: `ar/C007-10ep`
- manifest sha256: `96b69d87cc13f2a003529f15281d8e7172640ca4ed97d3abd0c4cde1c8c8c074`
- config sha256: `009eb0217a4ca6ab24164791a772250c36ed66bcf9d4a9d288c43f226e50220d`  result sha256: `4810da5f78638e56fad503fead4e2a1493bbcdf2d213183866aa3e59f7ba8c30`
- gate verdict: **STAGE_PASSED**  gate rule: v2_screening_v3seed0: integrity OK AND no catastrophic degradation AND at least 1 of 6 P0/P3 seed0 mean signed deltas > 0 (single-seed screening evidence)
- gate reasons: integrity OK, not catastrophic, sufficient positive signal

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.920 | 30.533 | 8.520 | 7/7 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.390 | +0.440 | +1.720 | - |
| 1-seed mean delta | mean | +1.390 | +0.440 | +1.720 | 7/7 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.100 | 21.859 | 12.440 | 14/14 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.680 | +0.912 | +0.340 | - |
| 1-seed mean delta | mean | +1.680 | +0.912 | +0.340 | 14/14 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
