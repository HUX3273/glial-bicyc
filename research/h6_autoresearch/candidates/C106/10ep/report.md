# H6 10ep single-seed screening — dc3cbc1edcab

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `dc3cbc1edcabb9b059d8b51dea75a7bae82a0c9a`  branch: `HEAD`
- manifest sha256: `72406b64a73342d6901946077984c56d923ea2cea2769eb65136aa0cb7c601a0`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `6696c89ca3d5437294b7610ab5a0e84dbd23f5b98b20b444f87caa6ba169b1f5`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 14/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.420 | 30.796 | 9.440 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.890 | +0.702 | +0.800 | - |
| 1-seed mean delta | mean | +1.890 | +0.702 | +0.800 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.000 | 21.984 | 12.770 | 14/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.580 | +1.036 | +0.010 | - |
| 1-seed mean delta | mean | +1.580 | +1.036 | +0.010 | 14/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [14]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
