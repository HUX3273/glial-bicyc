# H6 30ep single-seed confirmation — ef8aefd15798

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `ef8aefd15798877573367f492ba99365395a65df`  branch: ``
- manifest sha256: `96b69d87cc13f2a003529f15281d8e7172640ca4ed97d3abd0c4cde1c8c8c074`
- config sha256: `009eb0217a4ca6ab24164791a772250c36ed66bcf9d4a9d288c43f226e50220d`  result sha256: `e4712de1e080d8a7e4b3b004ead83d32663cd717927c4fbd97650b8f972b2def`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v2_confirmation_v3seed0: integrity OK AND no catastrophic degradation AND at least 4 of 6 P0/P3 seed0 mean deltas > 0 AND mean terminal coverage >= 50% on P0 and P3 (single-seed confirmation evidence)
- gate reasons: catastrophic coverage P0=0.40 < 0.50; P0 coverage 0.40 < 0.50

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 33.980 | 47.009 | 9.540 | 4/7 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.120 | +0.261 | -0.410 | - |
| 1-seed mean delta | mean | -0.120 | +0.261 | -0.410 | 4/7 |

- seed-direction consistency: A_last=same_negative A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [4]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.450 | 35.248 | 10.860 | 12/14 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.310 | +0.294 | +0.340 | - |
| 1-seed mean delta | mean | +1.310 | +0.294 | +0.340 | 12/14 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [12]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
