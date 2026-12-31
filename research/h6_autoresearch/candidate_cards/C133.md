# Candidate C133

- status: `stage10_failed`  stage_status: `GUARD_FAILED`
- direction: `state-side boundary moment transport: linearized (affine-regression) covariance `  gate_policy: `v4_dual_channel`
- parent: `C120` (C133)  parent_sha: `98630fa47059`
- branch: `ar/C133-10ep`  candidate_code_sha: `b9e037fc78bfb655c2971eb7f00ecb0121d6a272`
- hypothesis: The residual 200ep late-hop newborn deficit of the C122/C131 lineage is a hop-cumulative state-side pathology of the stored old-class Gaussian field created by the boundary moment write. At every boundary the deployed transport map A_g pushes each old-class Gaussian through a nonlinear 64->2048->64 GELU adapter fitted on current-task pairs, and the parent re-estimates the covariance from the mapped QMC cloud (Sigma' = Cov(A_g(X))). For a nonlinear map Cov(Y) = Cov(Y,X) Sigma^{-1} Cov(X,Y) + Cov(Y - T(X)): the second term is a PSD curvature residual independent of the class's own shape, and adding it at every hop is an isotropising blur. C074 200ep P3 telemetry shows the stored old-class within-class trace grows x1.13 per hop (lebt_old_sig_trace 123.1 at t5 -> 686.3 at t19) while the between-class scatter grows only x1.03 per hop (85.9 -> 131.5), so the old-class field's SNR collapses 0.698 -> 0.192 and the stored covariance condition-number median falls 395 -> 80. In the L2-normalised Mahalanobis readout a flattened old correlation shape gives tr(P_c)/S = mean 1/lambda_i(C_c) -> 1, i.e. smaller quadratic distances on generic queries than the fresh, sharp newborn Gaussian (cond 300-700 from 900 memorised train features), so the newborn loses its own queries to old prototypes: newborn->old capture rises 13.4% (stage 1) -> 36.6% (stage 10) -> 50.2% (stage 17) (C074 200ep pgq_eval). The linear part of the push-forward (affine regression over the class's own Gaussian support) removes the curvature residual and keeps the stored shape under the local map.
- created_utc: 2026-12-31T09:01:56Z  updated_utc: 2026-12-31T10:44:00Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b9e037fc78bf` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b9e037fc78bf` |

- gate_verdict: **GUARD_FAILED**  pass: False  score: 1.5869
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.364168722058814, "d_A_last": 2.4700000000000006, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.364168722058814, "P3.d_A_last": 2.4700000000000006, "P3.d_F_last": 0.6899999999999995}`

## Failure reason
10ep compliance guard failed: mechanism_evidence

