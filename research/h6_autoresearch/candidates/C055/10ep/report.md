# H6 10ep single-seed screening — 10c5dc0b95cd

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `10c5dc0b95cd76346fff1963a0f6f15f02df00a2`  branch: `HEAD`
- manifest sha256: `5469a623e5e03bbb60ba36e06b2f5381ecaf342eedc028e5f3f64812fc5efc3a`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `de5917ee0b03c8f9ed4284957ab5816490b79326ba122ca77f44d45307374bc1`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 7/10 < 8/10 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 19.010 | 30.653 | 8.720 | 7/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.480 | +0.559 | +1.520 | - |
| 1-seed mean delta | mean | +1.480 | +0.559 | +1.520 | 7/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [7]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.060 | 21.918 | 12.450 | 16/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.640 | +0.971 | +0.330 | - |
| 1-seed mean delta | mean | +1.640 | +0.971 | +0.330 | 16/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [16]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
