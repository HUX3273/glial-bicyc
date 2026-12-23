# Candidate C016

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `transport_composition`  gate_policy: `v3_strict`
- parent: `C015` (C016)  parent_sha: `7dfec3241f23`
- branch: `ar/C016-10ep`  candidate_code_sha: `1bb0b11cc14f75e7fe03ae6ace0679b1cccb4a23`
- hypothesis: The deployed per-class normalized Mahalanobis readout is exactly invariant to a positive scalar covariance multiple, so repeated QMC-GC closure can accumulate scalar covariance-scale drift as an unobservable gauge artifact that nevertheless feeds an enlarged sampling cloud into the nonlinear A_g map at the next boundary. Holding each old class's covariance trace fixed at its birth value for the covariance passed to the next closure should reduce accumulated transport feedback and old-class decision drift, improving terminal coverage while leaving stored readout/LEBT/APG covariance shapes and current-task plasticity untouched.
- created_utc: 2026-12-23T12:21:35Z  updated_utc: 2026-12-23T12:39:31Z

