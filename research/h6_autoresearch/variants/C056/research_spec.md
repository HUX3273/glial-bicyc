# C056 — CCFG: Cycle-Closed Feature Gradient on the LEBT New-Space Cycle (Candidate B)

- **Candidate ID:** C056 (variant B, worktree index 1)
- **Parent lineage:** C015 / H6-AR (`7dfec3241f237c271ae61f773497d01d52c36b6f`), worktree base `d10a9abf20be8a63d05796aac8dc50b07b78c916`
- **Status:** research design (formal gates are Controller-owned)
- **Direction:** autonomous (no fixed direction assigned)

## 1. Problem and causal hypothesis

**Observed failure pattern.**
The canonical readout compares live backbone features `model_t(x)` against stored prototypes
`means` transported by the forward boundary map `A_g`. During task `t`, however, the live
backbone receives old-frame supervision only from `L_new2old = MSE(D_g(z_new), z_old)`, which
pulls `z_new` toward the *backward* map's preimage of `z_old`. The forward cycle residual
`L_cycle_new = mean(((A_g(D_g(z_new)) - z_new) U_new)^2 * W_cyc_new)` is computed in the
forward pass, but the inner map is detached:

    z_old_hat = D_g(z_new)                              # line 1052
    r_new     = A_g(z_old_hat.detach()) - z_new.detach() # line 1169
    L_cycle_new = (((r_new @ U_new) ** 2) * W_cyc_new).mean()

Therefore, in parent C015, `L_cycle_new` delivers gradient **only to the outer adapter `A`
weights**; its gradient w.r.t. the live backbone features `z_new` and the inner distiller `D`
weights is identically zero (locally verified: `autograd.grad` returns `[None, None, non-None]`
for `[z_new, D weights, A weights]`). The backbone is thus never told that its features may be
drifting into regions where the learned transport pair `A_g, D_g` is not invertible: the cycle
error is computed on `z_new` but only `A` is asked to chase it. Over a chain, live features
leave the fixed-point manifold of `A_g ∘ D_g` — the set of features `z` satisfying
`A_g(D_g(z)) = z` — while transported prototypes land where `A_g` puts them. This mismatch
between the backward-anchored feature frame and the forward-transported prototype frame is a
plausible driver of the LEBT-era acquisition deficit and the 30ep terminal-coverage collapse
(C015 30ep P0 5/10, P3 13/20; C051 30ep P0 5/10, P3 13/20).

**Causal hypothesis (CCFG).** The one-sided detach in `L_cycle_new` breaks the bidirectional
fixed-point condition on the representation itself. Removing only that inner detach (so
`z_old_hat = D_g(z_new)` stays attached while the target `z_new.detach()` stays detached)
keeps the forward loss value and every hyperparameter **bit-identical to parent**, while
closing the cycle gradient on all three links: backbone features `z_new`, inner distiller `D`
and outer adapter `A`. Gradient descent on this closed residual moves live features toward the
nearest fixed point of `C = A_g ∘ D_g` (`z = A_g(D_g(z))`) through the Jacobian
`(J_{A_g} J_{D_g} - I)`. Because parent explicitly trains `D_g ∘ A_g ≈ id` on old support
(`L_cycle_old`, `L_new2old`), every forward-transported old feature/prototype `A_g(u)` is
(approximately) a fixed point of `C`; CCFG therefore aligns live features with the **forward-
transported prototype locations in the new frame** rather than with raw old coordinates, and
imposes **zero gradient wherever the cycle is already consistent** — unlike `L_new2old`, whose
gradient never vanishes until `z_new` returns to `z_old`.

## 2. Mathematical derivation

Let `z = z_new` (live features), `u = z_old_hat = D_g(z)`, `r = A_g(u) - sg(z)`, and
`M_w = U_new diag(W_cyc_new) U_new^T` (symmetric PSD; `U_new` orthonormal, `W_cyc_new > 0`
mean-one). With `B` samples and `S` feature dims,

    L_cycle_new = (1 / (B S)) sum_i r_i M_w r_i^T.

- **Forward value unchanged.** Detaching `u` does not alter forward numbers; for identical
  inputs `L_closed == L_open` bit-for-bit (verified `torch.equal == True` locally). Thus the
  training loss value, all printed metrics, and every other term (`L_new2old`, `L_old2new`,
  `L_cycle_old`, `L_pair`) are unchanged; only the autograd graph of `L_cycle_new` changes.
- **Parent gradient support.** With `sg(u)` and `sg(z)`:
  `dL/dz = 0`, `dL/dtheta_D = 0`, `dL/dtheta_A != 0` (outer adapter only).
- **Closed gradient support.** With `u = D_g(z)` attached:
  `g_z = dL/dz = (2 / (B S)) (r M_w) (J_{A_g}(u) J_{D_g}(z) - I)`,
  `g_D = dL/dtheta_D = (2 / (B S)) (r M_w) J_{A_g}(u) (dD_g/dtheta_D)`,
  and `g_A = dL/dtheta_A` is identical to the parent expression because it depends only on the
  forward value of `u`, which is unchanged.
  `J_{D_g}(z) = (I - P_D) + J_D(z) P_D`; `J_{A_g}(u) = (I - P_A) + J_A(u) P_A`.
- **Fixed-point gradient property.** At any exact cycle fixed point `C(z) = A_g(D_g(z)) = z`,
  `r = 0` and hence `g_z = 0`, `g_D = 0`, `g_A = 0`: CCFG adds **no force** to features that
  the transport pair maps consistently. Contrast `L_new2old = ||D_g(z) - z_old||^2`, whose
  gradient `(2/BS)(D_g(z) - z_old) J_{D_g}(z)` is zero only at `D_g(z) = z_old`; at a
  cycle-consistent new-frame point `z = A_g(z_old) != z_old` it remains non-zero, taxing
  plasticity forever even under a perfect transport map.
- **Fixed-point manifold contains forward-transported old support.** Whenever
  `D_g(A_g(u)) = u` (trained by `L_cycle_old`), applying `A_g` gives
  `A_g(D_g(A_g(u))) = A_g(u)`, i.e. `C(A_g(u)) = A_g(u)`. Hence the fixed-point set includes
  the forward-transported old frame `A_g(u)` — exactly the coordinates where stored prototypes
  are placed by boundary transport and where live features of old classes should sit for the
  readout. CCFG pulls `z_new` toward this manifold via the local Jacobian defect
  `J_{A_g} J_{D_g} - I` without referencing `z_old` directly.
- **Scale / protocol neutrality.** `W_cyc_new` is mean-normalized to 1 in
  `LEBTController.build` (`W_old = W_old / W_old.mean()`, `W_new = W_new / W_new.mean()`), so
  the metric is dimensionless in relative mode weights; `U_new` is an orthonormal basis built
  from current-task training activity. No task index, class count, protocol label or new
  hyperparameter enters: the term uses the existing `lambda_cycle = 2.0` weight (the same
  weight as the parent `L_cycle_new` it closes). Because the forward value of `L_cycle_new`
  does not change, total KD magnitude is unchanged and the mechanism is purely a gradient
  allocation correction.

## 3. Mechanism path and code mapping

Active only on the LEBT-routed path when `H6InvariantConfig.use_cycle_closed_feature_grad`
is True (enabled for `H6-AR` only in this variant). Pre-LEBT tasks (`t < 5`, `lebt_active`
False) run `bicyc.Appr.distill_bidirectional` and are untouched (bit-identical to C015).

- **New module `src/approach/h6_c056_ccfg.py`**
  - `ccfg_enabled(cfg) -> bool`.
  - `cycle_residual(z_new, z_old_hat, A_g, close_inner)` — returns
    `A_g(z_old_hat) - z_new.detach()` if `close_inner` else
    `A_g(z_old_hat.detach()) - z_new.detach()`.
  - `new_space_cycle_loss(z_new, z_old_hat, A_g, U_new, W_cyc_new, close_inner=True)` —
    computes `(((r @ U_new) ** 2) * W_cyc_new).mean()`.
  - `cycle_relative_residual(r, z_new, eps=1e-12)` — detached
    `||r||_F / (||z_new||_F + eps)` telemetry.
- **`src/approach/h6_invariant_ops.py`**: append `use_cycle_closed_feature_grad: bool = False`
  at the end of `H6InvariantConfig`.
- **`src/approach/glia61/config.py`**: `"H6-AR"` adds `use_cycle_closed_feature_grad=True`
  only. `FROZEN_H6_EFF` and all other config entries unchanged.
- **`src/approach/bicyc_lebt.py` (`_distill_routed`)**:
  - At the new-space cycle residual construction (currently lines 1169–1171), compute
    `r_new = A_g(z_old_hat) - z_new.detach()` when `ccfg_enabled(self._h6_cfg)` else the parent
    `A_g(z_old_hat.detach()) - z_new.detach()`; keep `r_old`, `L_cycle_old`, `L_pair`, and
    `ctl.log_cycle(r_new, r_old)` unchanged (`log_cycle` is `@torch.no_grad()`).
  - Track `self._c056_last_task` and `self._c056_stats` (`calls`, `cycle_loss_sum`, `probes`,
    `rel_res_sum`, `feat_grad_sum`). On the first batch of each new task, flush the previous
    task's summary via `self._apg_emit({"event": "c056_ccfg", ...})` and reset stats.
  - Accumulate `calls` and `cycle_loss_sum` per batch. Once per epoch (`_apg_epoch` change) on
    an attached batch (`z_new.requires_grad`), compute
    `g_z = torch.autograd.grad(L_cycle_new, z_new, retain_graph=True, allow_unused=True)[0]`
    (exact backbone cycle-gradient norm; zero/None in parent, non-zero here), record relative
    cycle residual and emit a `c056_ccfg_probe` record via `_apg_emit` into `apg_s0.jsonl`.
- **Untouched**: `L_new2old`, `L_old2new`, `L_cycle_old`, `L_pair`, `D_g` / `A_g` maps and
  masks, `loss_ac` (backbone and adapter), adapter fit loop, QMC-GC transport and moment
  writes, `means` / `covs` / `covs_inverted`, APG operator `P`, evaluator.

## 4. Invariants

1. Flag off / legacy / pre-LEBT path: `r_new` uses `z_old_hat.detach()` exactly as parent and
   all arithmetic is bit-identical to C015.
2. Flag on: forward `L_cycle_new` value, `total_loss`, `kd`, and all other loss terms are
   bit-identical to parent for identical inputs; only gradients change.
3. Closed path produces non-zero gradients w.r.t. `z_new`, inner `D` weights, and outer `A`
   weights; the outer `A` weight gradient is exactly equal to the parent outer-`A` gradient.
4. Analytic `g_z` matches per-element central finite differences (float64 error < 1e-6).
5. At any exact fixed point `A_g(D_g(z)) = z`, closed loss and all its gradients are zero
   (no spurious pull on cycle-consistent features).
6. Scaling the residual by `c` scales `g_z` by `c` (true first-order residual gradient).
7. `U_new` orthonormal / `W_cyc_new` positive: loss equals manual quadratic form; no NaN on
   zero residual; no extra RNG draws; no parameter shape/state changes; no task-index or
   protocol-literal branch.

## 5. Verification Contract (CPU unit tests `tests/test_h6_c056_ccfg.py`)

1. `test_forward_bit_identical_open_vs_closed`: closed helper loss equals explicit parent
   expression bit-for-bit (`torch.equal`) and equals `new_space_cycle_loss(..., close_inner=False)`.
2. `test_parent_cycle_zero_backbone_and_inner_grad`: open path gradients w.r.t. `z_new` and
   inner `D` weights are `None`; outer `A` weight gradient non-None.
3. `test_closed_cycle_nonzero_three_way_gradients_and_same_A_grad`: closed path gradients
   non-None/non-zero for `z_new`, inner `D`, outer `A`; outer `A` gradient equal to open path
   (allclose/exact).
4. `test_analytic_grad_matches_finite_difference`: float64 per-element central difference
   matches autograd `g_z` (max abs err < 1e-6).
5. `test_exact_fixed_point_zero_loss_zero_grad`: with `D_g = identity`, `A_g = inverse`
   (invertible linear map `L` and `L^{-1}`), at `z = A_g(u)` the closed loss is 0 and `g_z`,
   `g_D`, `g_A` are 0/None; contrast parent `L_new2old` gradient at same `z` is non-zero when
   `A_g(u) != u`.
6. `test_gradient_linear_in_residual_scale`: offset `A_g` output by `c * delta`; `||g_z||`
   scales linearly in `c` (ratio ~2 when doubling residual, tolerance 5%).
7. `test_metric_quadratic_form_matches_manual`: arbitrary orthonormal `U_new` and positive
   `W_cyc_new` match manual `mean(((r @ U)^2) * W)` and invariant to sign flips of basis columns.
8. `test_ccfg_enabled_config_gating`: `H6-AR` True; `QMC-GC-C003`, `C015`, legacy/None False;
   helper flag truth table.

Server CPU verification: independent fresh temp directory per candidate, payload SHA256
verification (0 mismatches), AST check of all changed/added Python files, new unit test module
plus targeted regression modules (same 13-module list as C055), remote temp dir removed.
No GPU/formal training in Worker stage.

## 6. Falsification conditions and experimental plan (Controller-owned)

- **Dispatch/activation invalid:** no `c056_ccfg_probe` / `c056_ccfg` records on LEBT-active
  tasks, or `cycle_feat_grad_norm` is 0/None everywhere (inert detach bug), or forward
  `cycle_loss` differs from parent formula.
- **Mechanism-level falsifier:** active closed gradient (`cycle_feat_grad_norm_mean > 0`,
  `round_trip_rel_err_mean` finite) yet the detached post-update round-trip residual
  `||A_g(D_g(z_new)) - z_new|| / ||z_new||` is not lower than parent C015 and LEBT-era
  acquisition / terminal coverage does not improve.
- **Formal gate falsifier:** 10ep seed0 fails any of the six signed deltas or coverage
  (P0 < 8/10, P3 < 16/20); 30ep seed0 fails any delta/coverage threshold; 200ep seeds [0,1]
  mean deltas not all > 0 or per-seed coverage < 80%.
- **Formal plan (Controller executes):** 10ep seed0 v3_strict P0+P3 → 30ep seed0 → 200ep seeds
  [0,1]. Audit `diag/apg_s0.jsonl` for `c056_ccfg` task summaries with `closed=1`, `calls>0`,
  `probes>0`, `cycle_feat_grad_norm_mean>0`, `round_trip_rel_err_mean>0`, and per-epoch
  `c056_ccfg_probe` records; compare per-task terminal/diagonal deltas and coverage with C015.
  Stop at first failed stage; no tuning of cycle weight.

## 7. Relation to prior mechanisms (novelty)

- C027 (two-sided adapter cycle) edited `bicyc.py` `distill_bidirectional` to give gradients to
  inner adapter maps but **explicitly detached `z_new`** ("keeps the backbone boundary
  unchanged"); it did not close backbone feature gradients and failed 10ep (P0 8/10, P3 12/20).
- C034 (TCP-APG) projected CE gradients against transport gradients; no cycle loss change.
- C045/C047/C051 modified `L_new2old` target/geometry/reweighting; C029 modified `L_old2new` /
  boundary `loss_cur`; C042 removed adapter `loss_ac`; none modified the autograd connectivity
  of `L_cycle_new` or targeted the fixed-point manifold of `A_g ∘ D_g`.
- Fingerprint scan shows no prior candidate mentions fixed-point / equilibrium / cycle-closed
  feature gradient; `jacobian` hits are covariance/closure/bypass-detach mechanisms only.
