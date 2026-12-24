# Candidate C028

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `C/transport_composition: frozen-D inverse-consistent QMC projection`  gate_policy: `v3_strict`
- parent: `C015` (C028)  parent_sha: `7dfec3241f23`
- branch: `ar/C028-10ep`  candidate_code_sha: `3847c595e032c198d013200038b9063b2bf1dfbc`
- hypothesis: The old-class QMC state recursion contains support-specific inverse inconsistency: the parent stores moments of Y=A_g(X) even when the already trained routed D_g does not map Y back to X under the existing old-cycle metric. A single frozen-D linearised Gauss-Newton correction, accepted only when the true nonlinear old-support residual strictly decreases, should reduce recursive transport error without changing backbone/adapter learning or suppressing new-class acquisition. Unlike C027, no model parameter receives a new cycle gradient; unlike C026, the nonlinear QMC pushforward remains the initialization and empirical moments rather than A(mu) are retained.
- created_utc: 2026-12-24T05:36:03Z  updated_utc: 2026-12-24T05:59:49Z

