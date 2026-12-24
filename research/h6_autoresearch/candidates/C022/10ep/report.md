# H6 10ep single-seed screening — e2e023c48c10

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `e2e023c48c10bc861f9f9b3aec6d05e53f31793a`  branch: `ar/C022-10ep`
- manifest sha256: `9c982371f5fdfb71061de0e369b8ac9048de1694fdfe37bf4d4deb02e0b72269`
- config sha256: `d0a07de8d39c88de1db9df9209e24301091d9b1150dbbc86ff916adbafd2cdf6`  result sha256: `921665d70676ef1605d38de12777995ea43df82e44a501eb213a89e6e72f90fe`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P3 seed0 15/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.760 | 30.463 | 8.740 | 9/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.230 | +0.369 | +1.500 | - |
| 1-seed mean delta | mean | +1.230 | +0.369 | +1.500 | 9/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 8.380 | 21.472 | 12.520 | 15/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.960 | +0.525 | +0.260 | - |
| 1-seed mean delta | mean | +0.960 | +0.525 | +0.260 | 15/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [15]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
