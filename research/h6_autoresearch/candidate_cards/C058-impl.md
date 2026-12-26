<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary-local A-map refit drops the joint objective's cycle-consistency term (lambda_cycle=2.0) and is unconstrained on the stored old-class Gaussians where the map is applied; adding a frozen-distiller cycle-closure penalty (lambda_cycle/lambda_bi) * mean ||D_g(A_g(u)) - u||^2 on deterministic probes drawn from the stored old-class Gaussians pins the transported prototypes to the D_g-preimage of the stored prototypes and reduces per-hop transport drift that compounds over boundaries.", "falsifier": "If diag/apg_s0.jsonl lacks a c058_support_cycle record per boundary with enabled=1, n_probes>0, calls>0 and finite cycle_res_warm/final, or cycle_res_final is not below cycle_res_warm, the mechanism is inert; if 10ep seed0 fails any of the six signed deltas or coverage (P0<8/10, P3<16/20), or old-task terminal deltas/F_last do not improve, or 30ep coverage does not exceed the parent, the hypothesis is falsified.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

# C058 — OSCC: Old-Support Cycle Closure for the boundary A-map refit (implementation card)

- **Candidate ID:** C058 (variant B)  **Parent:** C015 / H6-AR lineage  **Base:** `ce092b7b40d464d1533fd7a17292101258183f4c`
- **Direction:** A (boundary-local A-map dynamics / optimizer-state continuity across task boundaries)
- **Status:** IMPLEMENTATION_READY (formal gates are Controller-owned)

## Hypothesis (short)

During backbone training the adapter is jointly trained with the new->old distiller:
`lambda_bi=2.95` on `||A_g(z_old) - z_new||^2`, `lambda_cycle=2.0` on the cycle
`||A_g(stop(D_g(z_new))) - z_new||^2`, `lambda_pair=0.05` on the old-prototype angular
geometry. The boundary refit (`_adapt_routed` / `_adapt_unrouted_quadrature`) keeps only
the current-task MSE plus `alpha*loss_ac` and a weak linear affine anchor at class centers
(`w_s = n_old/n_pairs ~ 0.01-0.04`); the cycle term is dropped and the map is refit for
up to 285 steps. On the stored old-class Gaussians the map is therefore unconstrained and
drifts off the `D_g o A_g = id` manifold. OSCC adds the cycle fixed-point penalty on
probes drawn from the stored Gaussians, weighted by the frozen `lambda_cycle/lambda_bi`.

## Exact math

For stored `(mu_c, Sigma_c)`, `c = 1..n_old`, deterministic antithetic probes
`u_{c,l} = mu_c + z_l L_c`, `L_c = chol(Sigma_c + 1e-4*mean(diag Sigma_c) I)`, `l = 1..4`.
Boundary refit loss becomes

    L = MSE(A_g(z_old), z_new) + alpha*loss_ac + w_s*anchor
        + (lambda_cycle / lambda_bi) * mean_{c,l} ||D_g(A_g(u_{c,l})) - u_{c,l}||^2,   w = 2.0/2.95 = 0.678

with `D_g` a frozen eval copy of `self.distiller_module` wrapped with the current `P_D`
(identity before LEBT onset). Gradient on the adapter:
`dL_supp/dtheta_A = (2/P) sum_{c,l} J_Ag(u)^T J_Dg(v)^T (D_g(v) - u)`, `v = A_g(u)`,
zero at a cycle-consistent map. No new hyperparameter.

## Code map

- `src/approach/h6_c058_support_cycle.py` (new): `support_cycle_enabled`,
  `support_cycle_weight`, `make_probe_design`, `build_support_probes` (batched Cholesky with
  eigh fallback), `support_cycle_penalty`, `support_cycle_residual`.
- `src/approach/bicyc_lebt.py`: `_build_c058_context` (frozen distiller deepcopy + wrap +
  probes + weight + warm residual), `_c058_emit_boundary` (write-only), hooks in
  `_adapt_unrouted_quadrature` (raw adapter) and `_adapt_routed` (`A_g`): add
  `weight * penalty` before backward, count calls/steps, emit one `c058_support_cycle`
  record per boundary to the apg JSONL channel.
- `src/approach/h6_invariant_ops.py`: appended `use_boundary_support_cycle=False`.
- `src/approach/glia61/config.py`: `H6-AR` enables it `True`; no other variant does.
- `tests/test_h6_c058_support_cycle.py`: 10 CPU contract tests.

## Invariants

Flag off / every non-H6-AR variant: context None, no extra forward, loss and state writes
bit-identical to parent. Frozen distiller copy has `requires_grad=False` eval parameters
and the live `distiller_module` is untouched. Probes use only stored old-class Gaussians
(exemplar-free) with a fixed local generator (no global RNG). No task-index or
protocol-literal branch; applies at every boundary t >= 1.

## Verification (server CPU, independent copy)

10/10 new tests; AST rc=0; payload SHA256 0 mismatches; related regression modules pass
(`test_h6_ar_foundation` is a pre-existing base failure: it asserts H6-AR config equals
QMC-GC-C003, which the C015-lineage H6-AR entry no longer satisfies). No GPU/training run.

## Formal experiment plan (Controller-owned)

10ep seed0 v3_strict (P0+P3) -> 30ep seed0 -> 200ep seeds [0,1]. Audit
`diag/apg_s0.jsonl` for one `c058_support_cycle` record per boundary with `enabled=1`,
`calls == steps`, `n_probes == 4*n_old`, finite `cycle_res_warm/final` and
`cycle_res_final < cycle_res_warm`; compare old-task terminal deltas, `F_last` and
transported-prototype drift against the parent.

## Falsifiers

Missing/non-finite record or `calls == 0`; old-support cycle residual does not decrease;
10ep seed0 fails any signed delta or coverage; old-task terminal deltas / `F_last` do not
improve; 30ep coverage does not exceed parent (5/10 P0, 13/20 P3); 200ep mean deltas not
all > 0 or per-seed coverage < 80%.
