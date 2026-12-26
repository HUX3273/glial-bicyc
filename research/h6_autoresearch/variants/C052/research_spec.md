# C052 — Live-frame rotation of the APG old-class protection basis

Candidate card marker: `C052` (variant B, worktree `evolve_C051_01_49d87307_v2_g1`).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "During a routed task the dominant component of the APG plastic-channel operator is the old-class projector built from the stored old-class prototypes in the previous (old_model) feature frame, while the CE feature gradient it preconditions lives in the moving live frame; rotating the stored protection basis into the live frame by the orthogonal Procrustes rotation of paired (old_model, live) features keeps the protection aligned with old-class directions as the backbone drifts, improving acquisition and retention of LEBT-era tasks.", "falsifier": "With detected c052_live_frame_basis records on every routed task (rotation_events > 0, basis_subspace_shift > 0 at the end of the task) the 10ep seed0 v3_strict gate still fails (any signed delta <= 0, P0 coverage < 8/10 or P3 coverage < 16/20), or the rotation is near-identity on every batch so the mechanism is an empty op (rotation_events > 0 but frob_dev_max < 1e-3 and basis_subspace_shift < 1e-3 on every task).", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## 1. Scientific problem and hypothesis

### 1.1 Problem

At a routed task `t >= 6` the composite plastic-channel preconditioner applied to
the CE + anti-collapse feature gradient in `bicyc_lebt_apg.Appr._current_operator`
is

```
P = 0.25 * ( (1 - b) I + b P_APG ) + 0.75 * P_old ,   b = 0.10
P_old = I - proj * Q_eff Q_eff^T ,  proj = 0.5 * exposure_gain
```

so the dominant, task-long part is the rank-16 old-class projector
`I - 0.375 * exposure_gain * Q diag(w) Q^T`.  `Q` is built once per task in
`pre_train_process` by `_build_old_class_basis` from `self.means[:n_old]`.
Those means were written by the `t-1` boundary transport into the frame of the
`t-1` backbone (`old_model`), i.e. into the **previous** feature frame.  During
task `t` training the backbone moves out of that frame (`A_g` exists precisely
to map old→new), yet the projector keeps removing gradient components along the
old-frame directions `Q`.  As the drift grows the projection lands in
directions that no longer correspond to old-class discriminants in the live
frame: it both under-protects (old directions are missed) and mis-spends
plasticity (unrelated live directions are suppressed).

### 1.2 Hypothesis (falsifiable)

The protection subspace should be expressed in the frame where the gradient
lives.  The live frame is observable without labels: every routed batch
computes the paired features `(z_old = old_model(x), z_new = features(x))`.
The best orthogonal map `R` from the old frame to the live frame on that pair
is the orthogonal Procrustes solution

```
R* = argmin_{R^T R = I} || Z_old_c R - Z_new_c ||_F^2 = U V^T,   C = Z_old_c^T Z_new_c = U S V^T
```

and the protection basis in the live frame is `Q_live = R^T Q` (a direction `q`
in old coordinates acts on live features `b = a R` as `R^T q`).  Rotating `Q`
by `R^T` keeps the rank, the confidence weights (rank-adiabatic) and the
projection strength identical and only re-aims the projector with the frame.

## 2. Historical grounding and novelty

- C015's 10ep/30ep evidence shows the binding losses are LEBT-era tasks
  (newest-task terminal −2.0 / −2.6; 30ep birth deltas negative at P3 t4, t10,
  t12).  C040 established that the deployed dynamic APG channel carries only
  weight 0.025 in `P`, while the static old-class projector carries 0.75 × 0.5 —
  so the projector is the real object to inspect.
- C024 freed the overlap of the protection with the new task's class span
  (static, in the same old frame) and failed; C049/C050 changed the profile /
  polarity of the masks; C018/C023 removed/transported the APG activity state
  `K` (whose channel is 2.5 %).  None of them observed that `Q` itself lives
  in the stale frame during the task.
- Mechanism-level novelty: no candidate in C001–C051 uses a paired-feature
  orthogonal Procrustes rotation to track the frame of the protection subspace
  (or any within-task frame tracking of `Q`).  The mechanism only reads model
  outputs of the current batch; no task index, protocol label or future
  information is used.

## 3. Mathematical definition and properties

For a routed batch of `B >= 2` paired features (`S = 64`):
center `A_c = Z_old − mean`, `B_c = Z_new − mean`; `C = A_c^T B_c`;
SVD `C = U diag(S) V^T`; `R = U V^T`.  Then:

1. `R^T R = I` (orthogonal, exact up to fp32).
2. If `Z_new = Z_old` (batch at task start before any optimizer step), `C` is
   symmetric PSD and `R = I`: the mechanism starts exactly at the parent
   operator.
3. For an exact orthogonal drift `Z_new = Z_old R0`, `R = R0` exactly
   (tested to 1e-4), and `R^T q` preserves the functional: `(a R) · (R^T q) = a · q`.
4. `Q_live = R^T Q` has orthonormal columns (`Q^T Q = I`), so
   `P_old = I − proj (Q_live sqrt(w))(Q_live sqrt(w))^T` is symmetric with
   eigenvalues in `[1 − proj, 1]` and the composite `P` stays symmetric with
   spectrum in `[0.25·0.9 + 0.75·(1 − proj), 1]`, same bounds as the parent.
5. Degenerate batches (`B < 2`, zero centred variance, non-finite) return
   `R = None` and keep the previously stored rotation (or `None` → parent Q).
6. No task index, no protocol label, no labels, no future information; the
   rotation is reset to `None` at `pre_train_process` so every task starts from
   the un-rotated stored basis.

## 4. Mechanism path and code mapping

| file | change |
| --- | --- |
| `src/approach/h6_c052_frame_basis.py` | new: `procrustes_rotation`, `rotate_basis`, `basis_subspace_distance` |
| `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_live_frame_protection_basis = False` (appended field) |
| `src/approach/glia61/config.py` | H6-AR enables `use_live_frame_protection_basis=True` (candidate worktree only) |
| `src/approach/bicyc_lebt.py` | `_distill_routed` updates `self._c052_rot` from `(z_old, features)` right after `z_old` is computed; `_c052_update_frame_rotation` accumulates telemetry |
| `src/approach/bicyc_lebt_apg.py` | `__init__`/`pre_train_process` reset rotation state; `_current_operator` rotates `Q` by `R^T` when enabled; `post_train_process` emits one `c052_live_frame_basis` record per task |
| `tests/test_h6_c052_frame_basis.py` | 10 CPU contract tests |

Mechanism path: the plastic-channel gradient projector `P` only; the transport
channel (`D_g`), loss terms, masks `P_A/P_D`, QMC state and readout are
untouched.

## 5. Invariants / safety

- Flag off ⇒ `_c052_rot` is never read (the `_current_operator` block is
  guarded by the config flag), no extra SVD, identical arithmetic to parent.
- `pre_train_process` resets `_c052_rot=None` each task, so the first batch of
  each task always uses the parent `Q`.
- The update is wrapped in `try/except` in `_distill_routed`: a numerical
  failure can only freeze the rotation, never crash training.
- Rotation is stored on CPU-free GPU tensor float32 (`R`), converted to float64
  numpy in `rotate_basis` for the operator; shape and finiteness are checked
  before replacing `Q`.

## 6. Verification contract

1. AST parse of all changed files.
2. Unit tests `tests/test_h6_c052_frame_basis.py` (10): exact rotation
   recovery, identity frames, orthogonality/translation invariance, fail-closed
   degenerates, functional preservation `(aR)·(R^T q) = a·q`, projector
   invariance for in-plane rotations and sqrt(2) shift for e0→e2 rotation,
   `_current_operator` wiring (flag off ignores R; flag on without R equals
   parent; flag on with R uses `R^T Q` and stays symmetric with eig ≥ 0.2),
   `_c052_update_frame_rotation` telemetry, H6-AR-only config.
3. Server regression: the same 10 modules used by the previous dual round.
4. Evidence the mechanism runs: `c052_live_frame_basis` record per routed task
   with `rotation_events > 0`, finite `frob_dev_mean`, `basis_subspace_shift`.

## 7. Falsification conditions and experiment plan

- **Empty-op falsifier**: `rotation_events > 0` but `frob_dev_max < 1e-3` and
  `basis_subspace_shift < 1e-3` on every task (the frame never rotates in this
  regime) ⇒ the stale-frame hypothesis is not testable with this estimator.
- **Screening falsifier (10ep seed0 v3_strict)**: verified active rotation yet
  any of the six signed deltas ≤ 0, P0 coverage < 8/10 or P3 coverage < 16/20.
- **Confirmation falsifier (30ep seed0)**: coverage or any signed delta fails.
- **Predicted effects**: the re-aimed projector protects the old-class
  directions the live backbone actually uses, so P0/P3 terminal coverage rises
  and d_F_last improves relative to C015 without changing the pre-task
  behavior; long-horizon: `basis_subspace_shift` grows with task index and the
  acquisition cost of the projector on late tasks shrinks.
- Formal scheduling is Controller-owned.
