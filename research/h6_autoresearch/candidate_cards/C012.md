# Candidate C012

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `lebt_basis_geometry`  gate_policy: `v3_strict`
- parent: `C009` (C012)  parent_sha: `5fac8b01e595`
- branch: `ar/C012-10ep`  candidate_code_sha: `3e9b82384c21b1b4a3575c119544f8a9ac865124`
- hypothesis: The C007/C009 'whitened_centers_fisher' old-space LEBT basis was never actually dispatched from build_full_discriminative_basis (the old basis remained the raw centred scatter of stored class centres), and the C007 helper's SVD mixed the A-orthonormal Fisher-eigenvector columns relative to the eigen-energy weights. Wiring the stored-statistics whitened Fisher geometry through an eigen-order-preserving QR gives an orthonormal old-space routing basis whose top-k columns span the true top-k Fisher discriminative subspace and whose soft-mask energy aligns with those columns; this should stabilise old-class transport and lift P0/P3 terminal coverage under v3_strict.
- created_utc: 2026-12-23T06:44:49Z  updated_utc: 2026-12-23T07:34:45Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 2 | `3e9b82384c21` |
| P3_s0 | P3 | 0 | ARCHIVED | 2 | `3e9b82384c21` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -0.1301
- deltas: `{"P0": {"d_A_inc": -0.036932539682538845, "d_A_last": -0.38000000000000256, "d_F_last": 0.23000000000000043}, "P3": {"d_A_inc": -0.32348913607891916, "d_A_last": -0.5800000000000001, "d_F_last": 0.3099999999999987}}`
- coverage: `{"P0": "4/10", "P3": "8/20"}`
- vector: `{"P0.d_A_inc": -0.036932539682538845, "P0.d_A_last": -0.38000000000000256, "P0.d_F_last": 0.23000000000000043, "P3.d_A_inc": -0.32348913607891916, "P3.d_A_last": -0.5800000000000001, "P3.d_F_last": 0.3099999999999987}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-0.0369); P0.d_A_last not > 0 (-0.3800); P3.d_A_inc not > 0 (-0.3235); P3.d_A_last not > 0 (-0.5800); coverage P0 seed0 4/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 2 | `3e9b82384c21` | keep_or_complete | -0.1301 | ALGORITHM_GATE_FAILED | native Executor candidate |

