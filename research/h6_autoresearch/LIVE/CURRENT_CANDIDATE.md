# Candidate C012

- status: `stage10_running`  stage_status: `INFRA_RETRYING`
- direction: `lebt_basis_geometry`  gate_policy: `v3_strict`
- parent: `C009` (C012)  parent_sha: `5fac8b01e595`
- branch: `ar/C012-10ep`  candidate_code_sha: `3e9b82384c21b1b4a3575c119544f8a9ac865124`
- hypothesis: The C007/C009 'whitened_centers_fisher' old-space LEBT basis was never actually dispatched from build_full_discriminative_basis (the old basis remained the raw centred scatter of stored class centres), and the C007 helper's SVD mixed the A-orthonormal Fisher-eigenvector columns relative to the eigen-energy weights. Wiring the stored-statistics whitened Fisher geometry through an eigen-order-preserving QR gives an orthonormal old-space routing basis whose top-k columns span the true top-k Fisher discriminative subspace and whose soft-mask energy aligns with those columns; this should stabilise old-class transport and lift P0/P3 terminal coverage under v3_strict.
- created_utc: 2026-12-23T06:44:49Z  updated_utc: 2026-12-23T07:31:37Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 1 | `` |
| P3_s0 | P3 | 0 | RETRYING | 1 | `` |

