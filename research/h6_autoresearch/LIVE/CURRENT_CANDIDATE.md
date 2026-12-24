# Candidate C032

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `C/transport_composition: synchronous raw-moment closure`  gate_policy: `v3_strict`
- parent: `C015` (C032)  parent_sha: `7dfec3241f23`
- branch: `ar/C032-10ep`  candidate_code_sha: `bfb30903025057e1a1683ecf45e2d8ba07811b37`
- hypothesis: Pre-onset QMC-GC transports means and covariances but leaves covs_raw at stale coordinates, causing later LEBT Fisher and C_slow computations to mix current means with stale within-class scatter. Writing exactly the unbiased covariance of the same transported cloud into covs_raw should restore a coherent sufficient-statistic tuple and improve terminal retention without suppressing plasticity. This is a falsifiable mechanism hypothesis, not a demonstrated accuracy claim.
- created_utc: 2026-12-24T09:52:18Z  updated_utc: 2026-12-24T10:38:51Z

