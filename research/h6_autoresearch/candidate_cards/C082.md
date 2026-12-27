# Candidate C082

- status: `stage10_failed`  stage_status: `GUARD_FAILED`
- direction: `autonomous (state-statistics gauge): gauge-balanced LEBT sufficient statistics (`  gate_policy: `v3_strict`
- parent: `C074` (C082)  parent_sha: `3e2b536147e6`
- branch: `ar/C082-10ep`  candidate_code_sha: `f51e37762ae0afc1c8e590f9e2eb938c23cc2602`
- hypothesis: The boundary transport re-estimates each stored old-class covariance from the mapped QMC cloud at every hop, so the covariance trace follows the local Jacobian of A_g (~1.09-1.10x per LEBT hop) and a class born at task s reaches task t with a covariance gauge ~1.1^(t-s) (up to ~4x at t=15 on P3). The readout is gauge-free (norm_cov normalises each class by its own diagonal), but the ACTIVE cross-class covariance averages of the LEBT/APG state are not: the slow-Ca mean covariance Sig = mean_c covs_raw_c (which drives C_slow, the consolidation/overlap profiles and hence M_A, M_D, P_A, P_D, W_cyc) and the within-class term w_j = mean_c q_j^T Sigma_c q_j of the APG support confidence (which drives pold_w and the free-gain channel). Weighting by the un-normalised traces lets the oldest classes dominate these averages as boundaries accumulate. Replacing each class covariance by its unit-mean-diagonal shape Sigma~_c = Sigma_c/(tr(Sigma_c)/S) inside those two averages removes the age bias without any new parameter, leaving stored state, masks' definitions, losses and readout untouched.
- created_utc: None  updated_utc: 2026-12-27T15:47:41Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `f51e37762ae0` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `f51e37762ae0` |

- gate_verdict: **GUARD_FAILED**  pass: False  score: 1.1738
- deltas: `{"P0": {"d_A_inc": 0.7363730158730206, "d_A_last": 1.7799999999999976, "d_F_last": 1.6799999999999997}, "P3": {"d_A_inc": 0.8961924472156717, "d_A_last": 1.5099999999999998, "d_F_last": 0.4399999999999995}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.7363730158730206, "P0.d_A_last": 1.7799999999999976, "P0.d_F_last": 1.6799999999999997, "P3.d_A_inc": 0.8961924472156717, "P3.d_A_last": 1.5099999999999998, "P3.d_F_last": 0.4399999999999995}`

## Failure reason
10ep compliance guard failed: mechanism_evidence

