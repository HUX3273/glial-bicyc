# C058 — OSCC research evidence (sources, history, numbers)

All sources read-only from the base worktree `ce092b7b40d464d1533fd7a17292101258183f4c`
(C015 lineage `7dfec3241f23` + harness sync) and the immutable evidence branch
`autoresearch-evidence` / `autoresearch-lifecycle/verify`.

## 1. Source locations (base worktree)

| fact | location |
|---|---|
| backbone joint loss: `lambda_bi*(L_new2old+L_old2new) + lambda_cycle*(L_cycle_new+L_cycle_old) + lambda_pair*L_pair` | `src/approach/bicyc.py:302-335`, `bicyc_lebt.py:1024-1224` (`_distill_routed`) |
| frozen weights `lambda_bi=2.95`, `lambda_cycle=2.0`, `lambda_pair=0.05`, `alpha=1.0`, `beta=1.0` | `fsccl74/run_h6_reset.py:420-431`, `glia61/config.py:24-27` |
| boundary refit loss in LEBT path: `MSE(A_g(z_old), z_new) + alpha*loss_ac + support_weight*affine_anchor` (no cycle term, no old-prototype geometry term) | `bicyc_lebt.py:1323-1448` (`_adapt_routed`) |
| boundary refit loss in pre-onset path: `MSE(adapter(z_old), z_new) + alpha*loss_ac + support_weight*affine_anchor` | `bicyc_lebt.py:768-802` (`_adapt_unrouted_quadrature`) |
| affine support anchor weight `n_centres / n_pairs` (0.01-0.04) and linear teacher fitted on current-task pairs | `src/approach/h6_affine_support.py:13-65` |
| frozen distiller available as `self.distiller_module` (deep copy at end of every backbone task) | `bicyc_apg.py:1079-1080`, `bicyc.py:496-497` |
| routed map `A_g(x)=x+(A(x)-x)P_A`, `D_g(x)=x+(D(x)-x)P_D`; `P_A/P_D` built at `pre_train_process` | `lebt_controller.py:433-446`, `2506-2517`; `bicyc_lebt.py:529-530` |
| `P_D = U_old diag(M_D) U_old^T`, `M_D in [0.15, 1]` | `lebt_controller.py:1007-1031` |
| QMC-GC pushforward of every stored Gaussian through `A_g` at each boundary | `bicyc_lebt.py:1490-1552` (routed), `819-870` (unrouted) |
| H6-AR config entry | `glia61/config.py:354-361` |

## 2. Historical candidate evidence (immutable records)

- **C015 10ep** (`7dfec3241f23`): STAGE_PASSED, P0 +1.44/+0.469/+1.73 cov 8/10; P3
  +1.94/+0.909/+0.74 cov 16/20. Terminal deltas P0
  `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8, 0.2, 0.4, -2.0]`; P3
  `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6, 1.2, 0.4, 8.8, -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]`.
- **C015 30ep** (evidence branch `C015/30ep/result.json`): ALGORITHM_GATE_FAILED on
  `P0.d_F_last -0.43`, P0 coverage 5/10, P3 coverage 13/20. P0 terminal deltas
  `[1.7, -0.8, 1.4, -1.7, 0.6, -1.2, -2.2, 2.7, 0.2, -0.5]`; P3
  `[1.0, -3.4, -4.0, -0.2, -2.0, -1.6, 2.4, -1.8, 2.4, 5.2, 0.0, 0.4, -0.6, 5.8, 3.6, 0.2, 8.2, 3.2, 5.6, 2.6]`.
  Early P3 tasks t1..t5 (born before LEBT onset, transported through 18-19 boundaries)
  lose 3.4/4.0/0.2/2.0/1.6 pp at 30ep while all were positive at 10ep.
- **C051 30ep** (SRWA): P0 -0.15/+0.229/-0.35 cov 5/10; P3 +1.53/+0.363/+0.67 cov 13/20.
- **C055 10ep** (`10c5dc0b95cd`): only failure P0 coverage 7/10; P3 +1.64/+0.971/+0.33 cov 16/20.
- **C056 10ep** (`7218be86dade`): P0 +0.56/+0.183/+1.51 cov 7/10; P3 -0.13/-0.073/-0.22 cov 9/20.
- **Trace growth** (archive C054/C015): C015 30ep within-class covariance trace P0
  273.6->605.2 (2.2x, 9 boundaries), P3 325.8->1984.6 (6.1x, 19 boundaries); per-hop factor
  1.092 vs 1.100.
- **R358 forensics** (direction brief): 30ep boundary A steps 255 (P0) vs 120 (P3);
  boundaries 9 vs 19; transport ops 450 vs 950.

## 3. Novelty check (mechanism-level, 7-field comparison)

Closest historical mechanisms and why OSCC is distinct:

- **C028** (frozen-D inverse-consistent QMC projection) applies a *post-pushforward
  projection of the transported cloud samples* `Y=A_g(X)` toward `D_g(Y)=X` inside the
  quadrature state write; it modifies the transport state after the map is fixed. OSCC
  instead changes the *boundary refit objective of the map itself* by a penalty evaluated
  on probes drawn from the stored old-class Gaussians, so the map used for every later
  boundary and every class is regularised; no state write is touched.
- **C027 / C056** change the autograd connectivity of the backbone-training cycle loss
  (`L_cycle_new`) on current-task pairs; **C045** changes the Jacobian of `D_g` inside
  `L_new2old`. OSCC adds a new support-level term only in the boundary refit
  (`_adapt_routed` / `_adapt_unrouted_quadrature`) and leaves the backbone loss untouched.
- **C042** removes `alpha*loss_ac` from the boundary refit; **C044** averages boundary
  iterates; **C020/C025/C037** carry optimizer state. OSCC keeps the optimizer and the
  existing loss terms and adds one cycle-closure penalty whose weight is the frozen
  config's own `lambda_cycle/lambda_bi`.
- The existing H6-AR affine support anchor (`h6_affine_support.py`) anchors adapter
  *values* at class centers to a linear teacher fitted on current-task pairs with weight
  `n_old/n_pairs ~ 0.01-0.04`. OSCC is nonlinear, uses the frozen distiller as the
  inverse reference, and is evaluated on the full Gaussian support (mean and covariance)
  with weight `lambda_cycle/lambda_bi = 0.678`.
- Not in any do-not-repeat family: not a readout covariance/precision edit, not a
  L_new2old anchor dose/geometry edit, not a QMC moment closure or post-pushforward state
  override, not a LEBT mask/APG basis edit.

## 4. Evidence boundary

All cited metrics are single-seed (seed 0) stage results produced by the Controller's
official evaluator; they are screening/confirmation evidence, not cross-seed robustness.
No GPU training was run by the Worker.
