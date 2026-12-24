# Candidate C023

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `apg_long_horizon`  gate_policy: `v3_strict`
- parent: `C015` (C023)  parent_sha: `7dfec3241f23`
- branch: `ar/C023-10ep`  candidate_code_sha: `aaf23f6dde2a2361e1e280255affb47380debaf5`
- hypothesis: APG's persistent activity covariance K is measured in the feature coordinates of the preceding encoder but consumed after the backbone changes. Resetting K and cached P at each nonempty old-class boundary, while preserving the transported Gaussian support prior and C015 old-class projector, removes stale-coordinate spectral exposure without weakening support protection or current-task fitting. Unlike C018, no approximate A-map Jacobian transports K; unlike C022, LEBT geometry is untouched.
- created_utc: 2026-12-24T00:16:31Z  updated_utc: 2026-12-24T00:38:22Z

