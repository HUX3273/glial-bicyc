# H6 30ep single-seed confirmation — 5fac8b01e595

- stage: `30ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `5fac8b01e595bef63de7927a7129881fb005834d`  branch: ``
- manifest sha256: `9459ee4dfc20ba21ac224f5fa94566d88fe609d46601227663172f6aefbc62be`
- config sha256: `d46a33b969f87c5a49221e1e9cb4ad6332b88a7c72040ea06a1ef1128d7d2a94`  result sha256: `0e762f43339bd1124ffa9e37a9e164de3f82d1686261f375d8a3bdcfe1ddaa7a`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v2_confirmation_v3seed0: integrity OK AND no catastrophic degradation AND at least 4 of 6 P0/P3 seed0 mean deltas > 0 AND mean terminal coverage >= 50% on P0 and P3 (single-seed confirmation evidence)
- gate reasons: catastrophic coverage P0=0.40 < 0.50; P0 coverage 0.40 < 0.50

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 34.100 | 46.748 | 9.130 | - |
| Candidate | 0 | 34.020 | 47.005 | 9.440 | 4/7 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.080 | +0.258 | -0.310 | - |
| 1-seed mean delta | mean | -0.080 | +0.258 | -0.310 | 4/7 |

- seed-direction consistency: A_last=same_negative A_inc=same_positive F_last=same_negative
- per-seed terminal coverage: [4]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 20.140 | 34.955 | 11.200 | - |
| Candidate | 0 | 21.550 | 35.261 | 10.750 | 14/14 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.410 | +0.306 | +0.450 | - |
| 1-seed mean delta | mean | +1.410 | +0.306 | +0.450 | 14/14 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
