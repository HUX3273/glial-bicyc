# Candidate C116

- status: `stage10_running`  stage_status: `INFRA_RETRYING`
- direction: `Horizon-invariant convergence-gated boundary adapter refit (boundary optimizatio`  gate_policy: `v4_dual_channel`
- parent: `C074` (C116)  parent_sha: `3e2b536147e6`
- branch: `ar/C116-10ep`  candidate_code_sha: `a2bf6297db95d052c418ff218bed7ac2bf17fb83`
- hypothesis: At every task boundary H6-AR fits the boundary transport map A_g (a 64->2048->64 GELU MLP, ~131k parameters) on the current task's paired features for nepochs//2 epochs (5/15/100 at 10/30/200ep; 45/135/900 steps on P3 and 95/285/1900 on P0), so the boundary optimization size is tied to the global training budget while the fitted map is extrapolated to out-of-support stored old-class Gaussians. The boundary operator should instead be fitted to the same convergence state at every budget and protocol: a fixed horizon-invariant epoch cap (6) with a plateau stopping rule on the epoch-mean refit loss removes the budget dependence (200ep: 100 -> <=6 epochs, preventing boundary over-fit; 30ep: 15 -> <=6; 10ep: 5 -> <=6, a one-epoch perturbation of the verified C074 reference), addressing the per-boundary update-size axis of mechanism generalisation and the 30ep/200ep forgetting/coverage degradation of the H6-AR lineage.
- created_utc: None  updated_utc: 2026-12-29T12:45:35Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 12 | `` |
| P3_s0 | P3 | 0 | RETRYING | 12 | `` |

