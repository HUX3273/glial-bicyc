# C105 — BRAS: Boundary-Refreshed A-router Subspace (implementation card)

- **cid**: C105
- **variant_key**: A (`variant_worktrees[0]`, branch `ar/C105-10ep`)
- **base**: `e30d8bdc75926b524aefbd245f71f5954c25def4` (parent lineage C074 `3e2b536147e6`, C015 `7dfec324`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

`LEBTController.build()` (`src/approach/lebt_controller.py:779`) is called in
`pre_train_process`, i.e. **before** task `t`'s backbone training.  It derives
the LEBT A-router footprint from the *old* model's features on the new task,

```
A_g(x) = x + (Anet(x) - x) @ P_A,     P_A = U_new diag(M_A) U_new^T,
U_new  = HypergraphBasis(Z_pre = f_old(D_t), k_act = 8),
M_A    = floor_A + (1 - floor_A) * ca_new,   ca_new = consolidation(diag(U_new^T C_slow U_new)),
```

but the object it governs — the boundary transport of the stored old-class
Gaussians (boundary adapter refit then QMC-GC push-forward through `A_g`,
`bicyc_lebt._adapt_routed`) — runs **after** the backbone has trained on
task `t`.  The transport is therefore spectrally masked by a basis frozen in
the frame the task started from.  Rebuilding `U_new` (and with it `M_A, P_A,
W_cyc_new`) from the **post-training** model's current-task activity, with the
identical `build()` formulas and frozen constants, immediately before the
boundary refit and transport aligns the movable subspace with the frame the
model actually converged to.  Backbone training, losses, optimiser and the
next task's `build()` are untouched.

## Mathematical mechanism

```
build():   U_0, e_0 = HypergraphBasis(Z_0 = f_old(D_t), 8)
           v = diag(U^T C_slow U)/sum;  ca = consolidation(v, 0.9, 0.7)
           M_A = 0.15 + 0.85 ca;  P_A = U diag(M_A) U^T

refresh:   U_t, e_t = HypergraphBasis(Z_t = f_t(D_t), 8)        # same operator
           v_t = diag(U_t^T C_slow U_t)/sum;  ca_t = consolidation(v_t, 0.9, 0.7)
           M_A^t = 0.15 + 0.85 ca_t;  P_A^t = U_t diag(M_A^t) U_t^T
           ctl.U_new, ca_new, ov_new, M_A, P_A, W_cyc_new <- refreshed
           ctl.version += 1; ctl._wrap_cache = {}    # wrap(adapter,"A") rebuilds
```

Observables (all numeric fields of the `h6_c105_bras` event):

- `c105_basis_change = 1 - mean_j max_i (U_0^T U_t)_{ij}^2` (0 iff the bases
  coincide up to permutation/sign);
- `c105_pa_delta_rel = ||P_A^t - P_A^0||_F / ||P_A^0||_F`;
- `c105_proto_shift = mean_c ||(Anet(mu_c) - mu_c)(P_A^t - P_A^0)|| /
  (mean_c ||mu_c|| + 1e-8)` — exact displacement of the stored prototypes
  caused by the mask change, from `A_g^t(x) - A_g^0(x) = (Anet(x)-x)(P_A^t-P_A^0)`;
- `c105_refresh_events = 1` per boundary, `c105_trace_ratio = mean(M_A^t)/mean(M_A^0)`.

Properties: `P_A^t` symmetric with spectrum in `[floor_A, 1]`; identical to the
parent when the activity subspace is unchanged (same Z → change 0, delta 0,
shift 0); no label, task index, task count, protocol literal or new scalar;
fail-open on degenerate/non-finite inputs (state untouched).

## Wiring

- `src/approach/h6_c105_bras.py` — pure operators, refresh + commit + stats,
  `telemetry_record`, `flag_enabled`.
- `src/approach/h6_invariant_ops.py` — `H6InvariantConfig`
  `use_boundary_router_refresh: bool = False` (appended last).
- `src/approach/glia61/config.py` — `H6-AR` entry sets
  `use_boundary_router_refresh=True`; `FROZEN_H6_EFF` / hash unchanged.
- `src/approach/bicyc_lebt.py` — in `_adapt_routed`, after adapter warm-start
  and before `A_g = ctl.wrap(adapter, "A")`: if the flag is enabled and
  `ctl.P_A is not None`, collect `Z_t = ctl._collect(self, trn_loader)` (model
  already in `eval()`), call `refresh_new_space_basis`, emit `h6_c105_bras`
  via `_apg_emit`.  Env kill switch `GLIA_H6_C105=0`.
- `tests/test_h6_c105_bras.py` — 10 CPU contract tests.

## Invariants

I1 training path untouched (refresh runs after task `t`'s backbone loop);
I2 flag-off path is the parent bit-for-bit (no extra forward, no RNG draw);
I3 only `U_new, ca_new, ov_new, M_A, P_A, W_cyc_new, version, _wrap_cache`
change (`U_old, P_D, C_slow, ca, ov, M_D, W_cyc, P_D_base` untouched);
I4 the next task's `build()` overwrites the controller state from scratch;
I5 fail-open on any degenerate input.

## Falsifier / prediction

`c105_basis_change ~ 0` (inert), or flag-off parity broken, or no coverage gain
vs parent C074 10ep (P0 8/10, P3 16/20; any negative signed delta fails).
Predicted: `c105_basis_change > 0`, `c105_proto_shift > 0` at every
LEBT-active boundary; fragile late cells (P0 t5/t9, P3 t8/t13/t14/t19) and
P3 coverage improve, long-horizon acquisition tail less degraded.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The LEBT A-router footprint P_A = U_new diag(M_A) U_new^T governing the boundary transport of stored old-class Gaussians is built in pre_train_process from the old model's activity on the new task, while the boundary transport runs after the backbone trained on that task; rebuilding U_new, M_A and P_A from the post-training model's current-task activity before the boundary refit and QMC transport aligns the transport subspace with the frame the model converged to.", "falsifier": "c105_basis_change ~ 0 on real boundaries (inert), or flag-off path not bit-identical to the parent, or the 10ep seed0 gate shows no coverage gain over parent C074 (P0 8/10, P3 16/20) with any negative signed delta.", "activation_counts": ["lebt"], "effect_counters": {"c105_refresh_events": 1, "c105_basis_change": 0.000001}} -->
