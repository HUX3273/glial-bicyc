# Candidate C026

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `C/transport_composition: nonlinear QMC Jensen-mean closure`  gate_policy: `v3_strict`
- parent: `C015` (C026)  parent_sha: `7dfec3241f23`
- branch: `ar/C026-10ep`  candidate_code_sha: `e17aab53bcdf5b41f554ab1d110deca33378c1b9`
- hypothesis: Repeated QMC-GC writes E_QMC[A(X)] into each old-class mean. For nonlinear A this differs from A(mu) by a curvature-dependent Jensen residual, which is re-Gaussianised and can compound across boundaries. C026 tests whether removing only that first-moment increment reduces old-centre composition drift and terminal coverage loss while preserving nonlinear covariance/support information and current-task plasticity. This is a curvature-free closure hypothesis, not an assertion that A(mu) is the exact probabilistic mean for general nonlinear A.
- created_utc: 2026-12-24T03:22:48Z  updated_utc: 2026-12-24T03:59:57Z

