# H6 10ep single-seed screening — 63e18f45e3e7

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `63e18f45e3e73aa5ff6a57f4a45bc8b8c64af229`  branch: `HEAD`
- manifest sha256: `c056166a69da157ed7e0b798f9e2c94ff70c77f8721f832a4dfe5f272468eb93`
- config sha256: `c613944596c4ed08f3733f6a104d73288a5e11536a2b425da5e2eae92d41666e`  result sha256: `9ee50eea206cadab2ba42030504371c7d16ee5cacac04b72c726889a1f022d1e`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.600 | 30.354 | 8.230 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.070 | +0.260 | +2.010 | - |
| 1-seed mean delta | mean | +1.070 | +0.260 | +2.010 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.210 | 21.826 | 12.180 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.790 | +0.879 | +0.600 | - |
| 1-seed mean delta | mean | +1.790 | +0.879 | +0.600 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
