# Candidate C118

- status: `stage10_running`  stage_status: `EXPERIMENT_INCOMPLETE`
- direction: `A / a_map_continuity: boundary-local A-map refit dynamics (covariate-shift weigh`  gate_policy: `v4_dual_channel`
- parent: `C074` (C118)  parent_sha: `3e2b536147e6`
- branch: `harness/C118-1ce95caf`  candidate_code_sha: `1ce95caf2ad88bc9982a4bdde00fe79f5f979dca`
- hypothesis: The H6-AR boundary A-map refit minimizes unweighted pair MSE on current-task features q_t, but the fitted map is applied to stored old-class Gaussians p_old = (1/C) sum_c N(mu_c, Sigma_c) which occupy a different part of the old feature space (covariate shift / support extrapolation). Reweighting each real pair by the bounded density-ratio responsibility w(z)=p_old(z)/(p_old(z)+q_t(z)) in (0,1) makes the self-normalized refit risk a consistent estimator of the transport risk under the old/current overlap distribution r(z) ∝ p_old q_t/(p_old+q_t), reducing old-support extrapolation error and cumulative boundary drift without new probes, losses or hyperparameters.
- created_utc: None  updated_utc: 2026-12-29T16:17:23Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 12 | `` |
| P3_s0 | P3 | 0 | RETRYING | 12 | `` |

