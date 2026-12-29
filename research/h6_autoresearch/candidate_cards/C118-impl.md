# C118 — CSWR: old-support covariate-shift weighting of the boundary A-map refit (implementation card)

- **cid**: C118
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `9d4ac14ece884f642771785a7a7ad73f0dbcfb71` (C074 `3e2b5361` + harness sync `33ac4806`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

The boundary A-map refit minimizes unweighted pair MSE on current-task pairs
`q_t`, but the fitted map is applied to stored old-class Gaussians
`p_old=(1/C)sum_c N(mu_c,Sigma_c)` (covariate shift / support extrapolation).
Reweighting each real pair by the bounded density-ratio responsibility
`w(z)=p_old(z)/(p_old(z)+q_t(z)) in (0,1)` makes the self-normalized pair risk
a consistent estimator of the transport risk under the overlap distribution
`r(z) ∝ p_old q_t/(p_old+q_t)`, reducing old-support transport error and
cumulative boundary drift on 19-boundary P3 chains. No probes, new losses or
new tunable hyperparameters.

## Mathematical mechanism

```
p_old(z) = (1/C) sum_c N(z; mu_c, Sigma_c)       (stored means/covs, old frame)
q_t(z)   = N(z; m_q, S_q)                        (batch Gaussian of z_old)
w_i      = sigmoid(log p_old(z_old,i) - log q_t(z_old,i)) = p/(p+q) in (0,1)
loss_cur = sum_i w_i ||A(z_old,i)-z_new,i||^2 / sum_i w_i
E_q[w l]/E_q[w] = E_r[l],  r(z) ∝ p_old(z) q_t(z)/(p_old(z)+q_t(z))
ESS/B = (sum w)^2/(B sum w^2); fallback to uniform if sum(w)<=1e-6 B or non-finite
```

Only `loss_cur` is reweighted; support anchor, `alpha*loss_ac`, optimizer, LR
schedule, epoch count `nepochs // 2`, QMC transport and readout are unchanged.

## Code changes

- `src/approach/h6_c118_cswr.py` (new): `flag_enabled`, `_precision_logdet`,
  `OldSupportModel` (precompute precisions/logdets with jitter
  `1e-4*mean_diag+1e-8`, Cholesky + eigh fallback; `weights(z_old)` returns
  bounded weights + stats), `build_old_support_model`, `weighted_mse`,
  `WeightStatsAccumulator`, `telemetry_record`.
- `src/approach/bicyc_lebt.py`: import; both `_adapt_unrouted_quadrature` and
  `_adapt_routed` build the old-support model once per boundary from
  `old_means/old_covs`, replace `loss_cur = F.mse_loss(z_old_to_new, z_new)`
  with the weighted MSE when active (parent loss otherwise), and emit one
  `h6_c118_cswr` record per boundary via `_apg_emit`.
- `src/approach/h6_invariant_ops.py`: appended-last field
  `use_old_support_weighted_refit: bool = False`.
- `src/approach/glia61/config.py`: `use_old_support_weighted_refit=True` on the
  `H6-AR` entry only.
- `tests/test_h6_c118_cswr.py` (new): Verification Contract V1–V7 (7 tests).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Boundary-refit pair MSE on current-task features q_t is misweighted relative to the stored old-class Gaussian support p_old where A_g is applied; bounded density-ratio weights w=p_old/(p_old+q_t) make the self-normalized risk target the old/current overlap distribution and reduce old-support transport error.", "falsifier": "c118_active==0 or c118_batches==0 on any cell; degenerate uniform weights with zero logp gap and identical metrics; c118_weight_ess_frac<0.05 everywhere without gain; or any 10ep signed delta<=0 or coverage below 8/10 and 16/20.", "activation_counts": ["c118_active", "lebt", "apg"], "effect_counters": {"c118_batches": 1, "c118_weight_mean": 1e-6}} -->

## Verification Contract

V1 flag only on H6-AR + env kill switch; V2 exact weight oracle against
`torch.distributions.MultivariateNormal` log densities, strict (0,1), ~0.5 when
p_old and q_t coincide; V3 weighted_mse oracle and uniform-weight identity;
V4 synthetic covariate-shift test: weighted regression lowers old-support MSE
vs unweighted on the same pairs; V5 degenerate fallback + malformed model None;
V6 accumulator/telemetry numeric fields with `h6_c118` event; V7 source wiring
in both refit loops/config/dataclass.

## Falsifier summary

- Inert/miswired: `c118_active == 0`, `c118_batches == 0`, or degenerate
  uniform weights with zero logp gap and metrics identical to parent.
- Variance collapse: ESS fraction < 0.05 everywhere without metric gain.
- Harmful: any 10ep signed delta <= 0 or coverage P0 < 8/10 / P3 < 16/20.
