# Candidate C106

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Boundary-local A-map dynamics: two-view pooled boundary-refit pairs (2VBR)`  gate_policy: `v3_strict`
- parent: `C074` (C106)  parent_sha: `3e2b536147e6`
- branch: `ar/C106-10ep`  candidate_code_sha: `dc3cbc1edcabb9b059d8b51dea75a7bae82a0c9a`
- hypothesis: Every stored prototype (old transported or newborn) is a two-view pooled statistic: create_distributions builds class means and covariances from the concatenation of f(x) and f(flip(x)), and the transported old prototypes are pushed through the boundary A-map. The boundary A-map (bicyc_lebt._adapt_routed and the pre-onset copy _adapt_unrouted_quadrature) and its paired ridge-affine teacher (_h6_affine_support_teacher) are regressed on single-view pairs (f_old(x), f_t(x)). The regression's source/target functionals are therefore single-view features while the objects they transport are two-view functionals; the view-specific component of each paired covariate acts as covariate noise (errors-in-variables attenuation) and the fitted map is not the map between the pooled statistics the prototypes represent. Pooling both sides of every boundary-refit pair over the two views, z^2v = 0.5(f(x) + f(flip x)) with the exact flip used by create_distributions, aligns the regression functional with the pooled prototype functional and halves the view-noise variance of the paired covariates at unchanged mean.
- created_utc: None  updated_utc: 2026-12-29T00:22:16Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `dc3cbc1edcab` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `dc3cbc1edcab` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0031
- deltas: `{"P0": {"d_A_inc": 0.7023849206349269, "d_A_last": 1.8900000000000006, "d_F_last": 0.8000000000000007}, "P3": {"d_A_inc": 1.036364648938953, "d_A_last": 1.58, "d_F_last": 0.009999999999999787}}`
- coverage: `{"P0": "9/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.7023849206349269, "P0.d_A_last": 1.8900000000000006, "P0.d_F_last": 0.8000000000000007, "P3.d_A_inc": 1.036364648938953, "P3.d_A_last": 1.58, "P3.d_F_last": 0.009999999999999787}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `dc3cbc1edcab` | keep_or_complete | 1.0031 | ALGORITHM_GATE_FAILED | native Executor candidate |

