# Candidate C058

- status: `stage10_failed`  stage_status: `CANDIDATE_RUNTIME_ERROR`
- direction: `Direction A (followed): boundary-local A-map dynamics — old-support cycle closur`  gate_policy: `v3_strict`
- parent: `C015` (C058)  parent_sha: `7dfec3241f23`
- branch: `ar/C058-10ep`  candidate_code_sha: `b7739d2f85a8141faaa112117b663ac8ceff7f10`
- hypothesis: The boundary-local A-map refit optimises an objective inconsistent with the joint backbone-training objective that shaped its warm start and imposes no constraint on the stored old-class support where the map is actually applied. During backbone training the adapter is jointly trained with lambda_bi=2.95 on ||A_g(z_old)-z_new||^2, lambda_cycle=2.0 on the inverse-consistency cycle ||A_g(stop(D_g(z_new)))-z_new||^2 and lambda_pair=0.05 on old-prototype angular geometry, so the jointly trained map satisfies D_g(A_g(z)) ~ z on the current-task support. The boundary refit keeps only current-task MSE (+ alpha*loss_ac + a weak linear affine anchor at class centers, weight n_old/n_pairs ~ 0.01-0.04) and drops the cycle term, then moves the map with more integrated LR than the whole backbone task; on the stored old-class Gaussians the map is therefore unconstrained and drifts off the D_g o A_g = id manifold. Closing the cycle on the old-class support - sampling u ~ N(mu_c, Sigma_c) from the stored Gaussians and penalising ||D_g(A_g(u)) - u||^2 with the frozen config's own lambda_cycle/lambda_bi balance - pins the transported prototypes to the frozen distiller's preimage of the stored prototypes, reduces per-hop transport drift that compounds over boundaries (P3 19 vs P0 9), and improves long-horizon old-task retention without touching backbone acquisition.
- created_utc: None  updated_utc: 2026-12-26T09:30:01Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | FAILED_RESULT_VALIDATION | 2 | `` |
| P3_s0 | P3 | 0 | FAILED_RESULT_VALIDATION | 2 | `` |

- gate_verdict: **CANDIDATE_RUNTIME_ERROR**  pass: False  score: n/a

## Failure reason
10ep candidate runtime error (deterministic training crash): 10ep candidate runtime error (deterministic training crash): torch._C._LinAlgError: torch.linalg_cholesky: input is not positive-definite (leading minor of order 48/45) in src/approach/pgq_state.py safe_cholesky_pgq via bicyc_lebt._adapt_routed; attempt1..9 identical rc=1 across P0/P3

