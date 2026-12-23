# Candidate C013

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `apg_long_horizon`  gate_policy: `v3_strict`
- parent: `C009` (C013)  parent_sha: `5fac8b01e595`
- branch: `ar/C013-10ep`  candidate_code_sha: `d94fb34ceb36907c9a9bdad12ae3f2c1cd8aeda7`
- hypothesis: Native APG refresh applies a uniform free-gain plasticity channel and a uniform old-class projector after transport, which can over-protect uncertain old-class directions and under-protect well-determined ones as routed batches accumulate. Weighting both the APG refresh free-gain term and P_old by a per-direction historical-support Fisher confidence c_j = b_j/(b_j+w_j) computed from stored old-class sufficient statistics should protect well-determined historical readout directions while releasing plasticity in low-confidence directions, improving long-horizon P0/P3 terminal coverage without disabling native APG.
- created_utc: 2026-12-23T07:35:18Z  updated_utc: 2026-12-23T08:06:26Z

