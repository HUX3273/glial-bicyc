# H6 10ep single-seed screening — a2b55c392c62

- stage: `10ep`  variant: `H6-AR`  seeds: `[0]`
- code SHA: `a2b55c392c626437f06307f33cab905424fbac75`  branch: `HEAD`
- manifest sha256: `41a643c5ad681e89c38174d4b727671edfb0e51083d580b29d3b152b594b9969`
- config sha256: `dec6f93c4a3790220fcefa5a4fb5abe206d6e53a5277d381faa8d5914ce2ee8d`  result sha256: `3c8443e936624492e82fe64ab451c1c6d81659c12f7f299d9e427ef9c6fd2fd7`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_screening_v3seed0: integrity OK AND all six P0/P3 seed0 signed deltas strictly > 0 (A_last,A_inc > B0; F_last < B0) AND terminal task coverage >= 80% on P0 (>=8/10) and P3 (>=16/20); any tie or negative delta fails
- gate reasons: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 17.530 | 30.094 | 10.240 | - |
| Candidate | 0 | 18.830 | 30.549 | 8.710 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.300 | +0.456 | +1.530 | - |
| 1-seed mean delta | mean | +1.300 | +0.456 | +1.530 | 6/8 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 7.420 | 20.947 | 12.780 | - |
| Candidate | 0 | 9.020 | 21.874 | 12.430 | 13/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +1.600 | +0.927 | +0.350 | - |
| 1-seed mean delta | mean | +1.600 | +0.927 | +0.350 | 13/16 |

- seed-direction consistency: A_last=same_positive A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [13]

## Statistical caveat
Single-seed evidence (seed 0 only). Under the stage-dependent seed policy,
10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1
is not run at these stages and this result is **not** cross-seed robustness
or statistical-significance evidence. The paired deltas and complete
acc_tag matrices are provided for audit and the mechanism interpretation
must remain conditional on the single seed.
