# C058 — OSCC: Old-Support Cycle Closure for the boundary A-map refit

**Candidate ID:** C058 (variant B, `variant_candidates[1]`)
**Parent / base:** C015 lineage (`7dfec3241f23`) / H6-AR, worktree base `ce092b7b40d464d1533fd7a17292101258183f4c`
**Direction (non-binding clue followed):** A — boundary-local A-map dynamics / optimizer-state continuity across task boundaries
**Status:** IMPLEMENTATION_READY (all formal gates remain Controller-owned)

## 1. Problem and failure evidence

Every stored old-class Gaussian `(mu_c, Sigma_c)` is transported into the new frame at every
task boundary by the boundary-local adapter map `A_g` (QMC-GC pushforward). Old-class
terminal accuracy therefore depends on how faithfully the composite map
`G_T = A_T o ... o A_1` tracks the frame change on the *stored old-class support*.

The boundary adapter is warm-started from the adapter jointly trained during the task's
backbone training, where the adapter `A` received gradient from three terms:

- `lambda_bi = 2.95` on `L_old2new = ||A_g(z_old) - z_new.detach()||^2` (current-task pairs),
- `lambda_cycle = 2.0` on `L_cycle_new = ||A_g(stop(D_g(z_new))) - z_new.detach()||^2`
  (inverse consistency with the new->old distiller `D_g`),
- `lambda_pair = 0.05` on the angular old-prototype geometry `L_pair`.

At the boundary (`_adapt_routed` / `_adapt_unrouted_quadrature`) the refit objective keeps
only the current-task MSE (`+ alpha*loss_ac + w_s * affine-center anchor`). The cycle term
and the old-prototype geometry term are **dropped**, and the map is then refit for
`nepochs // 2` epochs at lr 0.01 with fresh momentum (up to 285 steps at 30ep P0), i.e.
more integrated LR than the whole backbone task. On the stored old-class Gaussians — the
*support the map is actually applied to* — the only constraint is a weak linear teacher
at the class centers (`w_s = n_old/n_pairs ~ 0.01-0.04`).

Evidence of long-horizon transport drift on this lineage (single seed 0):

- C015 30ep: P0 `F_last -0.43`, coverage 5/10; P3 coverage 13/20 with early tasks
  (t1 -3.4, t2 -4.0, t3 -0.2, t4 -2.0, t5 -1.6 pp) negative although all were positive at
  10ep (+2.4, +1.4, +2.0, +5.2, +0.2).
- C015 30ep within-class covariance trace grows P0 273.6->605.2 (2.2x over 9 boundaries)
  and P3 325.8->1984.6 (6.1x over 19 boundaries); per-hop factor 2.2^(1/9)=1.092 and
  6.1^(1/19)=1.100 — an almost identical ~9-10% expansion per boundary, i.e. an error
  that composes multiplicatively with hop count.
- C051 30ep (SRWA, the only non-inert 10ep pass besides the parent) repeats the collapse
  (P0 5/10, P3 13/20), so the drift is not specific to one anchor weighting.

## 2. Core hypothesis

**H-C058.** The boundary A-map refit optimises an objective that is *inconsistent with the
joint objective that shaped its warm start* and has **no constraint on the old-class
support**: on current-task pairs the jointly trained map satisfies the fixed-point
relation `D_g(A_g(z_old)) ~ z_old` (because `L_new2old` and `L_cycle_new` were trained
together), but the boundary refit drops the cycle term and is unconstrained on the stored
old-class Gaussians. The refit therefore moves `A_g` off the `D_g o A_g = id` manifold
exactly where the map is applied. Because the readout needs the transported prototype
`A_g(u)` to be the point whose new->old image under the frozen distiller is `u` (the new
backbone preserves old-class features through `D_g`, as enforced on current-task data by
`L_new2old`), closing the cycle on the old-class support — sampling `u ~ N(mu_c, Sigma_c)`
from the stored Gaussians and penalising `||D_g(A_g(u)) - u||^2` with the frozen config's
own `lambda_cycle / lambda_bi` balance — pins the transported prototypes to the
`D_g`-preimage of the stored prototypes and reduces per-hop transport drift, hence
long-horizon retention loss, without touching acquisition (backbone training is
unmodified) or the readout.

## 3. Mechanism

At each boundary `t >= 1` (both `_adapt_unrouted_quadrature` and `_adapt_routed`, no
task-index branch), when `H6InvariantConfig.use_boundary_support_cycle` is True:

1. Build a frozen copy of the task's new->old distiller (`self.distiller_module`, eval,
   `requires_grad=False` on its parameters) and wrap it with the current LEBT `D` mask
   (`ctl.wrap(D_frozen, "D")`; identity wrapper when `P_D is None`, i.e. before onset).
2. Build `M = 4` deterministic antithetic probes per stored old class from the stored
   Gaussian: `u_{c,l} = mu_c + z_l L_c`, `L_c = chol(Sigma_c + 1e-4 * mean(diag Sigma_c) I)`,
   `z_l` from a fixed local generator (zero-mean antithetic pairs; no global RNG use).
   Total `n_old * 4` probes (<= 380).
3. During the refit loop add to the existing loss:
   `w * mean_{c,l} ||D_g(A_g(u_{c,l})) - u_{c,l}||^2`, with
   `w = lambda_cycle / lambda_bi` (`2.0 / 2.95 = 0.678`), i.e. the exact relative weight
   the frozen joint objective gives the cycle term against the MSE term that the refit
   keeps at weight 1.
4. After the loop emit one `c058_support_cycle` record (warm residual before the refit,
   final residual after, weight, probe count, calls, steps) into the existing apg JSONL
   channel.

Nothing else changes: no optimizer change, no state write change, no readout change, no
backbone change, no new hyperparameter.

## 4. Mathematical derivation

Let `u ~ N(mu_c, Sigma_c)` be a stored old-class feature in the old frame. The new
backbone `f_t` is trained so that on current-task data `D_g(f_t(x)) ~ f_{t-1}(x)`
(`L_new2old`) and `A_g(f_{t-1}(x)) ~ f_t(x)` (`L_old2new`), hence
`D_g(A_g(f_{t-1}(x))) ~ f_{t-1}(x)` on the current-task support (the joint optimum
satisfies the cycle there). On the old-class support the same relation is what the
normalised Mahalanobis readout needs: if the new backbone maps old-class inputs `x` to
`f_t(x)` with `D_g(f_t(x)) ~ f_{t-1}(x)`, the transported prototype `v_c = A_g(u_c)`
should satisfy `D_g(v_c) = u_c`.

The boundary refit minimises `J_b(A) = E_x ||A_g(z_old) - z_new||^2 + alpha L_ac + w_s
E_c ||A_g(mu_c) - T_aff(mu_c)||^2`. Its gradient on the old-class support is only
`w_s * (A_g(mu_c) - T_aff(mu_c))`, where `T_aff` is a ridge-linear teacher fitted on
current-task pairs and `w_s = n_old / n_pairs ~ 0.01-0.04`. Adding

    L_supp(A) = mean_{c,l} ||D_g(A_g(u_{c,l})) - u_{c,l}||^2

with weight `w = lambda_cycle / lambda_bi` gives, by the chain rule,

    d L_supp / d theta_A = (2 / P) sum_{c,l} J_{A_g}(u_{c,l})^T J_{D_g}(v_{c,l})^T (D_g(v_{c,l}) - u_{c,l})

where `v = A_g(u)`. At a cycle-consistent map the residual vanishes; otherwise the
gradient pulls `v` along the frozen distiller's input Jacobian toward `D_g^{-1}(u)`.
Because `D_g = I + (D - I) P_D` is a perturbation of identity whose spectrum lies in
`[floor_D, 1] = [0.15, 1]` on the old-class basis, `J_{D_g}` is bounded and the fixed point
is well conditioned. The antithetic probe design has exact zero mean
(`mean_l z_l = 0`), so the penalty is unbiased for the Gaussian average of the quadratic
residual; `E_u ||D_g(A_g(u)) - u||^2` is dominated by the map's local linearisation error
on the support, not by a center shift.

Relative weight: in the joint objective the adapter receives `lambda_bi * grad
L_old2new + lambda_cycle * grad L_cycle_new`; the refit keeps the MSE term at weight 1,
so `w = lambda_cycle / lambda_bi` preserves the frozen config's cycle:MSE balance without
a new tuned constant.

Predicted sign: `L_supp` decreases during the refit and across boundaries relative to the
parent; the transported old-class means drift less; old-task terminal accuracy and
`F_last` improve at 10ep/30ep (most on P3, 19 boundaries); newest-task acquisition is
unchanged because the backbone loss is untouched.

## 5. Code map

- `src/approach/h6_c058_support_cycle.py` (new): `support_cycle_enabled`,
  `make_probe_design`, `build_support_probes`, `support_cycle_weight`,
  `support_cycle_penalty`, `support_cycle_residual`.
- `src/approach/bicyc_lebt.py`: `_build_c058_context` helper and small hooks in
  `_adapt_unrouted_quadrature` and `_adapt_routed` (build context after the warm start /
  after `A_g` is built; add `weight * penalty` to the loss; emit the boundary record
  after the loop). All hooks are gated by the H6-AR flag.
- `src/approach/h6_invariant_ops.py`: appended `use_boundary_support_cycle: bool = False`.
- `src/approach/glia61/config.py`: `H6-AR` enables it `True`; no other variant does.
- `tests/test_h6_c058_support_cycle.py`: CPU contract tests.

## 6. Invariants

- Legacy and every non-H6-AR variant: flag False -> no context, no extra forward, no
  telemetry; loss and state writes bit-identical to parent.
- The frozen distiller copy is eval-mode with `requires_grad=False` parameters; the live
  `self.distiller_module` is never mutated; the adapter gradient path is unchanged
  otherwise.
- Probes are built only from stored old-class Gaussians (exemplar-free, no images, no
  labels, no future information) with a fixed local generator; no global RNG consumed.
- No task-index or protocol-literal branch; applies at every boundary t >= 1 with old
  classes (both pre-onset and LEBT-active paths).

## 7. Verification contract

1. Unit: probe design is deterministic, zero-mean, shape `(M, S)`; probes reproduce the
   class means exactly (antithetic) and their empirical covariance matches `Sigma_c`
   within sampling tolerance; empty inputs return None.
2. Unit: `support_cycle_penalty` equals `||delta||^2` for a translation map with identity
   distiller; zero for identity/identity; gradient flows into the adapter parameters and
   is finite/non-zero; frozen distiller parameters receive no gradient.
3. Unit: `support_cycle_weight(2.0, 2.95) = 2.0/2.95`, zero/degenerate handling.
4. Wiring: `Appr._build_c058_context` via `Appr.__new__` returns weight/probes/warm
   residual for H6-AR flag on, None for flag off or missing distiller; record fields of
   `_c058_emit_boundary` are finite and include `cycle_res_warm`, `cycle_res_final`,
   `cycle_res_reduction`, `weight`, `n_probes`, `calls`, `steps`, `enabled`.
5. Mini-fit: on a synthetic 8-D problem where the current-task distribution differs from
   the old support, fitting a small adapter with the penalty yields a strictly lower
   old-support cycle residual than the same fit without it.
6. Server CPU independent-copy: payload SHA256 0 mismatches, AST rc=0, new tests pass,
   related regression modules pass (excluding the pre-existing `test_h6_ar_foundation`
   config-equality failure present at the base commit).

## 8. Falsification conditions

- **Dispatch invalid**: no `c058_support_cycle` record per boundary, or `n_probes == 0`,
  or `cycle_res_final` non-finite, or a non-H6-AR variant changes its loss.
- **Mechanism prediction fails**: old-support cycle residual does not decrease relative to
  the warm start / parent, or transported-prototype drift does not decrease, or old-task
  terminal deltas / `F_last` do not improve.
- **10ep gate**: any of the six P0/P3 signed deltas <= 0, P0 coverage < 8/10, or P3
  coverage < 16/20.
- **30ep/200ep**: 30ep coverage does not exceed the parent (P0 5/10, P3 13/20) or 30ep P0
  `F_last` stays <= 0; 200ep seeds [0,1] mean deltas not all > 0 or per-seed coverage
  < 80%.

## 9. Experimental plan (Controller-owned)

10ep seed0 (v3_strict, P0+P3) -> 30ep seed0 -> 200ep seeds [0,1]. Audit
`diag/apg_s0.jsonl` for one `c058_support_cycle` record per boundary with `enabled=1`,
`calls == boundary_steps`, `n_probes == 4 * n_old`, finite `cycle_res_warm/final`, and
`cycle_res_final < cycle_res_warm`; track old-task terminal deltas, `F_last`, and the
transported-prototype drift against the parent. Stop at the first failed gate; never
tune the weight per protocol.
