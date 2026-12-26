# C063 — evidence and source map (Drift-Ratio Parameter Anchor)

## 1. Source positions (base `8a1d211f` = C015 `7dfec324` + harness sync)

| Object | Location | Fact |
|---|---|---|
| Backbone training loop | `src/approach/bicyc_apg.py:815` `train_backbone` | per-batch `total_loss.backward()` at line 970, `clip_grad_norm_(flat_params, 1.0)` at line 978; `self._apg_epoch = int(epoch)` at line 882; LR schedule `MultiStepLR` milestones `(0.3, 0.6, 0.9) * nepochs` via `bicyc.get_optimizer` (`src/approach/bicyc.py:664-671`) |
| LEBT routed KD | `src/approach/bicyc_lebt.py:1024` `_distill_routed`; `kd = lam_bi*(L_new2old+L_old2new) + lambda_cycle*(...) + lambda_pair*L_pair` at lines 1216-1218 | the only feature-space stability anchor; no parameter-space term anywhere |
| Boundary adapter refit | `src/approach/bicyc_lebt.py:1226` `_adapt_routed` (and `:712` `_adapt_unrouted_quadrature`) | refits adapter for `nepochs//2` epochs on current-task pairs, then transports every stored old-class Gaussian through `A_g` |
| QMC-GC transport | `src/approach/pgq_state.py:388` `map_class`, `bicyc_lebt.py:1496-1541` | re-Gaussianises each old class from `N=10000` mapped points at every boundary; per-hop nonlinear distortion |
| APG operator | `src/approach/bicyc_lebt_apg.py:566-593` `_current_operator` | `P = 0.25*(0.9I + 0.1 P_APG) + 0.75*P_old`, `P_old = I - 0.5*exposure*Q diag(w) Q^T` (C051 postmortem fact) |
| H6-AR config | `src/approach/glia61/config.py:354-361` | `H6-AR` entry; `FROZEN_H6_EFF` at lines 20-48 hashes to `2d93f81d...b287` |
| H6 config dataclass | `src/approach/h6_invariant_ops.py:28-148` | last field `use_apg_support_refresh`; new fields must be appended at the end to keep positional layout |
| Pre/post hooks | `src/approach/bicyc_lebt_apg.py:212` `pre_train_process`, `:419` `post_train_process` | `_apg_emit` writes JSONL to `diag/apg_s0.jsonl`; `post_train_process` is called after `train_loop` (includes adapt + create) |

## 2. Historical evidence cited

- C015 10ep seed0 (v3_strict passed): P0 +1.44/+0.469/+1.73, coverage 8/10; P3
  +1.94/+0.909/+0.74, coverage 16/20 (`verify/7dfec3241f23/result.json`).
- C015 30ep seed0 (failed): P0 +0.02/+0.268/-0.43, coverage 5/10; P3
  +1.35/+0.346/+0.28, coverage 13/20 (C015 knowledge archive; C051 postmortem
  cites the same parent numbers).
- C051 30ep P0 per-task diag deltas on LEBT-era tasks: t5 -0.4, t6 -3.3, t7
  -0.4, t8 -1.4, t9 -1.2 (all five below B0) — peak deficit grows with budget.
- C015 30ep covariance trace grew P0 273.6 -> 605.2 and P3 325.8 -> 1984.6 with
  flat between-class scatter (C015 archive / C053 design record).
- Canonical readout: `bicyc.py:699-700` normalized Mahalanobis with
  `covs_inverted = inv(norm_cov(shrink_cov(covs, 3)))` (`bicyc.py:360-365`).
- All 62 prior candidates act on feature/state space (LEBT masks, APG operator,
  QMC moments, readout covariance, boundary adapter optimizer, anchor dose).
  None adds a parameter-space drift term on the backbone; the do-not-repeat list
  in `RESEARCH_KNOWLEDGE.md` forbids boundary-adapter optimizer/momentum carry
  (C005/C020/C025/C037/C044), not a backbone weight-space anchor.

## 3. Evidence boundaries

- The hypothesis is a mechanism claim about *compounding parameter drift*; the
  available postmortems only report feature/covariance drift (trace growth) and
  peak deltas, not parameter-space displacement trajectories. Therefore the
  candidate's own `h6_c063_drift_anchor` telemetry (`drift`, `radius`,
  `penalty_calls`, `last_penalty`) is the primary activation evidence.
- No prior experiment measured `||theta_t - theta_{t-1}||/||theta_{t-1}||`; the
  reference radius is therefore self-calibrated from the observed trajectory
  rather than taken from a literature constant.
- Claimed benefit is restricted to the LEBT-active regime (`lebt_active`,
  t >= 5 on both protocols); pre-LEBT behavior is bit-identical to C015.

## 4. Falsifier linkage

The card's `H6_MECHANISM_EVIDENCE` block declares `activation_counts`
(`lebt`, `apg`, `pgq`) that must remain non-zero in `diag_counts`, and the
candidate-specific records are emitted into `diag/apg_s0.jsonl` as
`event == "h6_c063_drift_anchor"`. A run where those records show
`penalty_calls == 0` on routed tasks, or `radius` missing at t>=2, is an invalid
test of the hypothesis rather than a falsification.
