# C105 — BRAS: Boundary-Refreshed A-router Subspace (research spec)

- **cid**: C105 (variant A, `variant_worktrees[0]`, branch `ar/C105-10ep`)
- **base**: `e30d8bdc75926b524aefbd245f71f5954c25def4` (parent lineage C074 `3e2b536147e6`, C015 `7dfec324`)
- **task**: `evolve_C105_01_59f11882` (generation 1), postmortem target C104, sibling C103
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## 1. Problem and hypothesis

### 1.1 Source-level facts (verified in this worktree)

`LEBTController.build()` (`src/approach/lebt_controller.py:779`) runs inside
`bicyc_lebt.Appr.pre_train_process`, i.e. **before** the backbone trains on the
new task.  It collects `Z = _collect(appr, trn_loader)` (features of the *old*
model on the new task's training images, `n_collect = 512`), forms the
new-space hypergraph-Laplacian eigenbasis `U_new = _hypergraph_basis(Z, k_act)`
(k_act = 8) and the A-router footprint

```
A_g(x) = x + (Anet(x) - x) @ P_A,        P_A = U_new diag(M_A) U_new^T,
M_A    = floor_A + (1 - floor_A) * ca_new,
ca_new = _consolidation(v_new / sum(v_new)),  v_new = diag(U_new^T C_slow U_new).
```

`P_A` and `U_new` are consumed **twice**:
1. during backbone training of task `t` (`_distill_routed`: `A_g` in
   `L_old2new`, `L_cycle_new`), where using the pre-training activity is
   inherent (the trained frame does not exist yet);
2. at the **boundary transport** (`_adapt_routed`): the adapter is refit and
   `A_g = ctl.wrap(adapter, "A")` pushes every stored old-class Gaussian
   through `A_g` (`_pgq.map_class`, QMC-GC) to write the new `means/covs/
   covs_raw`.  This happens **after** the backbone has trained for `nepochs`
   epochs on the new task, but `ctl.P_A / U_new / M_A / W_cyc_new` are still
   the ones built from the *old* model's activity.

The stored prototypes being transported are the old-class means/covariances
of the *pre-task* frame; the transport target `z_new = model(images)` and the
newborn prototypes of task `t` live in the *post-task* frame.  The transport
map's residual is spectrally masked by `P_A`, so any component of the frame
change outside the pre-training activity subspace `span(U_new)` is only
weakly movable (gain ≥ floor_A = 0.15 along the retained modes, identity
outside the consolidated support).  The mask's basis therefore lives in the
wrong frame for the transport it governs.

### 1.2 Hypothesis (C105)

Rebuilding `U_new` (and with it `M_A, P_A, W_cyc_new`, and the telemetry
`ca_new/ov_new`) from the **post-training** model's current-task activity —
with the identical `build()` formulas and the identical frozen constants
(`k_act=8, floor_A=0.15, ca_width=0.7, ov_width=1.0, cover=0.9`) —
immediately before the boundary refit and QMC transport aligns the A-router's
movable subspace with the feature geometry the model actually converged to,
so the stored prototypes are transported along the directions where the frame
really moved.  Because the refresh runs after the backbone loop and before
`ctl.wrap(adapter, "A")`, the current task's training trajectory is
untouched; because the next task's `pre_train_process` rebuilds the whole
controller state from scratch, no state leaks to the next task except the
transported prototypes themselves.

### 1.3 Relation to the cross-protocol problem

P3 (20 tasks × 5 classes) performs 19 boundary transports vs P0's 9; per
boundary the P3 refit has ~0.5× the optimisation steps at matched epoch
budget (R358: 255 vs 120 A-steps at 30ep).  A transport mask frozen in the
pre-training frame is stale by construction at every boundary; with twice as
many boundaries and half as many refit steps per boundary, P3 accumulates the
transport-frame mismatch faster.  The mechanism is state-derived (only
current-model features on current-task training data enter), uses no task
index / task count / protocol literal and no new scalar parameter.

## 2. Mathematical construction

Let `f_0` be the frozen pre-task model (`old_model`), `f_t` the model after
`nepochs` epochs of task `t`, and `D_t` the current task's training
distribution (with the runner's augmented transform).  `build()` computes

```
Z_0 = { f_0(x) : x ~ D_t } (first >= n_collect = 512 samples, shuffled loader)
U_0, e_0 = HypergraphBasis(Z_0, k_act=8)
v_0      = diag(U_0^T C_slow U_0) / sum(...)
ca_0     = consolidation(v_0; cover=0.9, width=0.7),  M_A^0 = 0.15 + 0.85 ca_0
P_A^0    = U_0 diag(M_A^0) U_0^T.
```

The refresh computes the same quantities from `Z_t = f_t(D_t)`:

```
U_t, e_t = HypergraphBasis(Z_t, k_act)              (identical operator)
v_t      = diag(U_t^T C_slow U_t) / sum(...)        (C_slow unchanged: state from build)
ca_t, _  = consolidation(v_t; 0.9, 0.7)
ov_t     = overlap(e_cur_t, v_t; width=1.0), e_cur_t = var(Z_t U_t) normalised
M_A^t    = 0.15 + 0.85 ca_t
P_A^t    = U_t diag(M_A^t) U_t^T,  W_cyc_new^t = ca_t / mean(ca_t)
ctl.U_new, ca_new, ov_new, M_A, P_A, W_cyc_new <- the refreshed values
ctl.version += 1; ctl._wrap_cache = {}            (so wrap(adapter,"A") rebuilds)
```

Observables (all emitted per boundary as `h6_c105_bras`):

- `c105_basis_overlap = mean_j max_i (U_0^T U_t)_{ij}^2 ∈ [0,1]`,
  `c105_basis_change = 1 - overlap`;
- `c105_pa_delta_rel = ||P_A^t - P_A^0||_F / ||P_A^0||_F`;
- `c105_trace_ratio = mean(M_A^t) / mean(M_A^0)`;
- `c105_proto_shift = mean_c || (Anet(mu_c) - mu_c) (P_A^t - P_A^0) || /
   (mean_c ||mu_c|| + 1e-8)` — the exact RMS displacement of the stored
   prototype means caused by the mask change, using the identity
   `A_g^t(x) - A_g^0(x) = (Anet(x) - x)(P_A^t - P_A^0)`.

Properties:
1. `P_A^t` is symmetric with spectrum in `[floor_A, 1]` (it is `U diag(M) U^T`
   with `M ∈ [0.15, 1]`) and orthogonally similar to the build-time object.
2. If `f_t = f_0` (or the activity basis is unchanged up to permutation/sign),
   `c105_basis_change = 0`, `c105_pa_delta_rel = 0`, `c105_proto_shift = 0`, and
   the controller state equals the build state: the mechanism reduces to the
   parent.
3. The refresh consumes no labels, no task index, no protocol literal, adds no
   scalar parameter and uses the frozen constants only.
4. Fail-open: non-finite / too-small / wrong-dim `Z`, missing `P_A/U_new/
   C_slow` return `None` without mutating any controller field.

## 3. Mechanism path and code mapping

| element | file / symbol |
|---|---|
| pure operators (hypergraph basis, consolidation, overlap, router terms) | `src/approach/h6_c105_bras.py` |
| refresh + stats + state commit + version bump | `h6_c105_bras.refresh_new_space_basis(ctl, Z, adapter, old_means)` |
| telemetry record (`h6_c105_bras`) | `h6_c105_bras.telemetry_record(stats, task)` |
| config flag (appended last) | `H6InvariantConfig.use_boundary_router_refresh = False` |
| H6-AR entry enables flag | `src/approach/glia61/config.py` (`H6-AR` dict) |
| boundary hook | `bicyc_lebt.Appr._adapt_routed`, after adapter warm-start and before `A_g = ctl.wrap(adapter, "A")` |
| env kill switch | `GLIA_H6_C105=0` |

The hook collects `Z_t = ctl._collect(self, trn_loader)` with `self.model` in
`eval()` mode (already set at the top of `_adapt_routed`), calls the refresh,
and emits the telemetry through `_apg_emit` (the `diag/apg_s*.jsonl` channel
that `remote_runner.diag_counts` aggregates as numeric `h6_*` fields).

## 4. Invariants

- **I1 (training path untouched)**: `_distill_routed`, `_adapt_unrouted_quadrature`,
  `build()`, the APG state, losses, optimiser, clip and readout are unmodified;
  the refresh runs strictly after task `t`'s backbone training.
- **I2 (flag-off parity)**: with the flag off, no refresh call, no extra
  forward pass, no RNG consumption and no state change occur; arithmetic is
  the parent's bit-for-bit.
- **I3 (state scope)**: only `U_new, ca_new, ov_new, M_A, P_A, W_cyc_new,
  version, _wrap_cache` change; `U_old, P_D, C_slow, ca, ov, M_D, W_cyc,
  P_D_base` are untouched.
- **I4 (consumers)**: at boundary time the only consumer of these fields is
  `ctl.wrap(adapter, "A")` (refit gradient and QMC transport) and the
  `transport_drift` diagnostic; the next task's `build()` overwrites them.
- **I5 (fail-open)**: any degenerate input keeps the parent state.

## 5. Verification Contract

CPU contract tests `tests/test_h6_c105_bras.py` (10 tests): V1 flag exists
only on H6-AR and respects `GLIA_H6_C105=0`; V2 pure operators equal the
controller build formulas; V3 `new_space_router_terms` equals the build-time
`M_A/P_A/ov_new/W_cyc_new` and the `P_A` spectrum lies in `[0.15, 1]`; V4 a
refresh updates exactly the named fields, bumps `version`, clears the wrap
cache, commits the recomputed state on the new frame, and is idempotent on a
repeated identical frame; V5 overlap/shift statistics are exact on constructed
inputs (identity/permutation → change 0; analytic linear-adapter
displacement); V6 fail-closed on NaN / 1-row / wrong-dim / missing-controller
inputs with the state untouched; V7 telemetry record schema; V8 source wiring
(hook before `ctl.wrap(adapter, "A")` inside `_adapt_routed`).

Server CPU (independent exact-named directory, base `e30d8bdc` archive,
payload SHA256 verified): new tests + 16 related regression modules.

## 6. Falsification conditions and experiment plan

Predicted effects:
- **P0**: `c105_basis_change > 0` and `c105_proto_shift > 0` at every LEBT-active
  boundary; six signed deltas stay positive; P0 coverage ≥ 8/10 (parent 10ep
  baseline 8/10).  Expected gain concentrated on the fragile late cells
  (P0 t5/t9).
- **P3**: the twice-as-frequent boundary transport benefits most; thin cells
  t8/t13 (retention) and t14/t19 (acquisition) and P3 coverage ≥ 16/20.
- **long_horizon**: with more boundaries and longer refits the stale-mask error
  compounds; the refresh removes it at every boundary, so 30ep/200ep
  acquisition-tail degradation should be smaller than the parent's.

Falsifiers:
1. `c105_basis_change` ≈ 0 (pre- and post-training activity subspaces coincide
   on real runs), i.e. the mechanism is inert;
2. all six deltas positive but coverage below the parent's (P0 < 8/10 or
   P3 < 16/20) — the refresh helps on average but redistributes fragile cells;
3. any negative signed delta or coverage loss vs the parent 10ep baseline;
4. at 30ep/200ep the refreshed transport still degrades the tail acquisition
   cells identically to the parent (no long-horizon benefit).

Formal plan (Controller-scheduled only): 10ep seed0 P0/P3 `v3_strict` screen
(six signed deltas > 0, coverage P0 ≥ 8/10, P3 ≥ 16/20 vs matched B0); 30ep
seed0 and 200ep seeds [0,1] only after the prior stage passes.  Read
`c105_basis_change`, `c105_pa_delta_rel`, `c105_proto_shift` first, then the
per-task terminal delta vectors.  No scalar tuning after a gate failure.
