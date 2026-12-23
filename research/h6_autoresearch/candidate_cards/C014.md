# Candidate C014

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `open_direction`  gate_policy: `v3_strict`
- parent: `C009` (C014)  parent_sha: `5fac8b01e595`
- branch: `ar/C014-10ep`  candidate_code_sha: `39ccebad4ef8eb6af202d18602d157245ca5801f`
- hypothesis: Once genuinely dispatched on the training device, a per-direction historical-support Fisher confidence computed from stored old-class means and covariances should make native APG refresh state-aware: it should contract free-gain plasticity and weight the old-class projector strongly on well-determined old directions while releasing uncertain directions, thereby recovering at least one P0 and one P3 terminal task from C009's coverage shortfall without reducing any of the six positive signed deltas. C013 did not test this hypothesis because both a CUDA/CPU device mismatch and an einsum axis collision made the prior installation fail silently; C014 performs the valid causal test.
- created_utc: 2026-12-23T08:49:53Z  updated_utc: 2026-12-23T09:14:24Z

