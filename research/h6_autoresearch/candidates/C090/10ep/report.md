# H6 10ep single-seed screening — ad5b29e22730

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `ad5b29e22730286cdecf4c6f6ba0e282ed52087b`  branch: `HEAD`
- manifest sha256: `afe64897c6e4b496a8184f23a89a8127f5a29c63e5e04df8bfd69cb0467028c1`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `5cc0273f1178e4626f198d0f6cabb30ef384dd875c7a8c77c16716a6cf28b584`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.320 | 30.776 | 8.760 | 8/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.790 | +0.682 | +1.480 | - |
| 1-seed mean delta | mean | +1.790 | +0.682 | +1.480 | 8/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [8]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.970 | 21.816 | 12.740 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.550 | +0.868 | +0.040 | - |
| 1-seed mean delta | mean | +1.550 | +0.868 | +0.040 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
