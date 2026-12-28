# C089 — RGC-APG (Version-Bound): Reliability-Gated Complementary Metric on the APG Plastic Channel

- **candidate_id**: `C089` (variant_key **A**, `variant_worktrees[0]`)
- **base commit**: `a0337b1ed6ceb72d6ee62127c1325c2e5c2af1e9` (parent lineage C074 `3e2b5361`; `src/approach` identical to C074, harness files synced)
- **kind**: evolve (failed reference C087; sibling failure C088; parent C074)
- **manual research**: `MR-20261228T064421Z-c19005` (`binding: true`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

---

## 1. Scientific question and hypothesis

H6-AR's CE + anti-collapse feature-gradient channel is routed by the APG
operator. On the active H6-AR path (`bicyc_lebt_apg.Appr._current_operator`)
the effective parent operator is

```
P_t = 0.975 I + 0.025 P_apg(K_t) - 0.375 * g_sep * Q_old diag(pold_w) Q_old^T
```

with `P_apg = (I + beta K_t)^(-1/2) + free_gain * F_support`. It protects old
class directions but is also applied to the current task's CE + AC gradient:
the operator cannot distinguish directions that old classes need to keep from
directions that are noisy or weakly supported in the current task. C076's
200ep feature-gradient diagnostics measured CE retention ~85% vs KD 100%
after APG, with the CE/KD feature-gradient ratio falling to ~0.86 on late P3
tasks. C087 tried to hard-reserve the current task's online generalized-Fisher
subspace (`P_acq = U_t U_t^T + Q_t P Q_t`) and failed 10ep coverage (P0 7/10,
P3 13/20) despite positive six deltas; C088 whitened the CE gradient globally
by the current-task within-class covariance and failed P3 coverage (15/20).

**Candidate A hypothesis (RGC-APG).** The useful object is not a hard
reservation or a global whitening of the CE channel, but a **reliability-gated
complementary metric** on the APG plastic channel:

1. Estimate the current task's discriminative subspace from two independent
   split halves of the current-task feature stream (global CIFAR-100 labels,
   window of 10 optimizer steps, reset at every task boundary).
2. Compute the principal-angle consensus between the two split-half Fisher
   bases. Directions whose two halves agree are *reliable discriminative
   directions*; their reliability matrix `D = V diag(sigma^2) V^T` lies in
   `0 <= D <= I`, and the complement `R = I - D` collects directions that are
   either non-discriminative or split-half unreliable.
3. Build a guarded complementary whitening metric from the pooled within-class
   covariance on `R` only:
   `M = S * A^{-1/2} / tr(A^{-1/2})`, `A = S_w + 0.1 * tr(S_w)/S * I`,
   `H = I + gamma * R (M - I) R`, with `gamma = tr(D) / min(C_a - 1, C_b - 1, S)`
   clipped to `[0, 1]`.
4. Compose the batch operator by congruence with the **live** parent operator:
   `C_t = H^{1/2} P_t H^{1/2}`. On `span(D)` the reliability gate keeps the
   parent operator untouched (eigenvalue 1 in `H`); on `R` the metric `H`
   conditions plastic updates by the current task's within-class geometry,
   scaled by the reliability mass `gamma`. When `gamma = 0` or `M = I`,
   `H = I` and `C_t = P_t` exactly.

The second, equally binding half of the hypothesis is **causal version
binding**: the window statistics `(H, D, M, gamma)` are immutable and carry a
`tracker_version`; the APG parent operator `P_t` changes every batch. A batch
must never combine a cached window parent with live statistics. Every batch
therefore binds the current window snapshot to the live `P_t` into a new
immutable batch snapshot with its own `batch_id`, verifies that the tensor
actually handed to the backward route equals that snapshot matrix, and uses
only the saved snapshot tensors in the custom autograd backward and probes.
Current-batch statistics are written to the window only after
`optimizer.step()` and the APG state update, so they can affect the next batch
but never the batch that generated them.

**Difference from the closest studied mechanisms.**

- C087 AR-APG (failed 10ep): hard orthogonal projection that sets `P` to
  identity on an online generalized-Fisher subspace `U_t` and re-projects `P`
  on its complement; no split-half reliability, no principal-angle consensus,
  no within-class metric on the residual, and its implementation had the
  operator/telemetry version mismatch that RGC-APG makes structurally
  impossible.
- C088 AQW (failed 10ep P3 coverage): global inverse-square-root within-class
  whitening `M~ P` on the CE gradient, with no reliability gate and no
  separation between reliable discriminative directions and the residual.
- C083 DSR (failed 10ep): releases the *LEBT D-anchor bypass* on the online
  between-class subspace, a different operator (KD anchor) and channel.

**Cross-protocol argument.** The window is defined in optimizer steps and
current-task features, not in task index, class count, protocol literal, or
epoch budget. The reliability gate and the metric are dimensionless and
scale-free: `D` depends only on normalized split-half Fisher agreement;
`M` is trace-normalized (`tr(M) = S`); `gamma` is normalized by the achievable
Fisher rank `min(C_a - 1, C_b - 1, S)`. The same rule therefore applies at
10/30/200ep and on P0 (10 tasks x 10 classes) and P3 (20 tasks x 5 classes);
P3's longer boundary chain and smaller per-task class count change the window
content but not the mechanism.

---

## 2. Historical evidence basis

- Parent C074 (`3e2b5361`, base `a0337b1e` source-identical): 10ep seed0
  STAGE_PASSED P0 `+1.99/+0.767/+1.74` coverage 8/10; P3 `+1.78/+0.924/+0.68`
  coverage 16/20; 30ep failed (P0 coverage 7/10, d_F_last -0.23; P3 14/20);
  200ep failed two seeds (P0 A_last -0.16, coverage 6/10 & 6/10; P3 A_last
  +0.20, F_last +5.19, coverage 9/20 & 10/20).
- C087 (AR-APG) 10ep seed0: P0 terminal deltas `[4.0, 0.8, 3.5, 1.4, 3.8,
  -0.8, 6.3, -0.1, 0.8, -1.8]` (coverage 7/10, missed t5/t7/t9); P3 terminal
  deltas `[2.0, 2.8, 1.0, 2.0, 4.4, -0.8, 7.4, 1.2, -2.4, 4.6, -0.2, -0.2,
  8.8, -2.2, -2.0, 1.6, 2.6, 1.8, 4.6, -2.8]` (coverage 13/20); all six
  aggregate deltas positive (P0 `+0.734/+1.790/+1.650`; P3
  `+0.949/+1.710/+0.530`). Verdict `ALGORITHM_GATE_FAILED` on coverage.
- C088 (AQW) sibling 10ep seed0: `ALGORITHM_GATE_FAILED` with P3 coverage
  15/20 < 16/20; all six signed deltas positive.
- C076 200ep diagnostic (not official gate evidence): CE retention after APG
  ~84.8-85.1% vs KD 100%; CE/KD feature-gradient ratio before APG 1.776/1.725
  (T7-T10) -> 1.028/1.006 (T11-T20), after APG 1.507/1.463 -> 0.873/0.856;
  APG operator spectrum stable (trace ~59/64, min eig ~0.60, max eig ~0.988);
  LEBT old between/within SNR 0.63 -> 0.19.
- Manual research request `MR-20261228T064421Z-c19005` (2026-12-28T06:44:21Z):
  user-provided RGC-APG implementation on GitHub branch
  `candidate/RGC-APG-version-bound`, HEAD `7ba9d087eb69404c4f41c34c71529f1f07980935`,
  implementation commit `2d73eb69a60adb005b8932769eff60fc3790065a`, parent
  `3e2b5361`. The branch was fetched read-only into a temporary bare repository
  and ported onto this worktree's base; no branch push was performed.
- Source facts verified in this worktree:
  - `bicyc_apg._route_features` (lines 385-435) routes CE/AC through
    `route_gradient(features, P, probe_cls)` and leaves KD as
    `features.view_as(features)`; `train_backbone` reads
    `P_np = self._current_operator()` before forward (line 914) and calls
    `self._apg.form(h_np, q)` after `optimizer.step()` (lines 1029-1032).
  - `bicyc_lebt_apg._current_operator` composes the parent `P_eff` described
    in section 1; `_h6_affine_support_teacher` is restricted to `H6-AR`
    (extended to `RGC-APG` alias for direct launch parity).
  - `glia61/config.py` `H6-AR` entry is the stable official `candidate_variant`
    used by Controller (`stage_config.json`); the manual's intended
    `GLIA_H6_VARIANT=RGC-APG` would not activate under official runs. We
    resolved this conflict by enabling `use_rgc_apg_version_bound=True` on the
    `H6-AR` entry and keeping `RGC-APG` as an alias with identical fields.
  - `pgq_state.VARIANT_TO_MODE` needs `RGC-APG` registered or the strict
    QMC-GC validator rejects the alias at initialization; added.

---

## 3. Mathematical derivation

### 3.1 Split-half current-task sufficient statistics

For a 10-step window of batches with global labels `y in {0..99}`, split each
batch by alternating sample index (`x[::2]` vs `x[1::2]`). For half
`h in {a, b}` maintain per-class count `n_{h,c}`, sum `s_{h,c}` and second
moment `Q_{h,c}`. With `P_h = {c : n_{h,c} >= 2}` and `C_h = |P_h|`, compute

```
S_{w,h} = sum_{c in P_h} (Q_{h,c} - s_{h,c} s_{h,c}^T / n_{h,c})
mu_{h,c} = s_{h,c} / n_{h,c},   mu_h = average_c(mu_{h,c}; weights n_{h,c})
S_{b,h} = sum_{c in P_h} n_{h,c} (mu_{h,c} - mu_h)(mu_{h,c} - mu_h)^T
```

The split-half Fisher basis whitens by the regularized within scatter
`A_h = S_{w,h} + 0.1 * tr(S_{w,h})/S * I`:
`M_h = A_h^{-1/2} S_{b,h} A_h^{-1/2}`, take positive eigenvectors `V_h` and
form `raw_h = A_h^{-1/2} V_h`, QR-orthonormalize to `U_h` (rank `r_h`).
The 0.1 relative ridge is fixed and dimensionless; no task/protocol scalar
enters.

### 3.2 Principal-angle reliability

Let `U_a^T U_b = L diag(sigma) R^T` be the SVD with singular values
`sigma_i in [0,1]` (principal-angle cosines). For each pair define the
consensus direction

```
v_i = (U_a L_{:,i} + U_b R_{:,i}) / sqrt(2 (1 + sigma_i))
```

The `v_i` are orthonormal (verified numerically with tolerance `1e-6`).
Set `D = sum_i sigma_i^2 v_i v_i^T`, `R = I - D`. Since `0 <= sigma_i^2 <= 1`,
`0 <= D <= I` and `R` is a PSD complement. The reliability mass is

```
gamma = clip( tr(D) / max(1, min(C_a - 1, C_b - 1, S)), 0, 1 )
```

so `gamma` is 0 when split halves disagree completely and 1 when the
achievable rank is fully reliable.

### 3.3 Complementary within-class metric and congruence

Pool all window samples (both halves) to compute `S_w,pool` and
`A = S_w,pool + 0.1 * tr(S_w,pool)/S * I`; let `M = S * A^{-1/2} / tr(A^{-1/2})`
so `tr(M) = S` and `M` is SPD with mean eigenvalue 1. Define

```
H = I + gamma * R (M - I) R
```

On `span(D)`, `R` annihilates the direction so `H` acts as identity; on
`span(R)`, eigenvalues are `1 + gamma (m_i - 1) = (1 - gamma) + gamma m_i > 0`.
`H` is SPD. For the live parent operator `P_t` (SPD, symmetric) define

```
C_t = H^{1/2} P_t H^{1/2}
```

`C_t` is symmetric SPD (congruence preserves inertia), and `C_t = P_t` when
`gamma = 0` or `M = I` or `D = 0`. The backward route is
`g_out = C_t g_in` (row convention `g_out = g_in C_t^T = g_in C_t`).

### 3.4 Properties and boundary conditions

- **No hard release / no projection**: `C_t` is a congruence of the parent,
  not a projection; on reliable directions `H = I` so parent protection is
  exactly preserved.
- **Fail-closed**: invalid parent (non-symmetric, non-SPD), missing split-half
  classes (`C_h < 2`), non-finite features, invalid Fisher/Cholesky/SPD
  checks, or non-orthonormal consensus vectors cause the window to be
  rejected (live parent retained) or the batch bind to fail closed to the
  live parent; no silent stale snapshot is used.
- **Version invariance**: a snapshot's `version` is the tracker version at
  window install; `bind_parent` preserves `version` and creates a new
  `batch_id`; `_route_gradient` raises if the snapshot version differs from
  the live tracker version or if the actual routed tensor differs from
  `snapshot.composed`.
- **Causal order**: window stats are updated only in
  `_rgc_after_optimizer_step`, invoked after `optimizer.step()` and
  `self._apg.form(...)`; the installed window is therefore visible only to
  subsequent batches.

---

## 4. Mechanism path and code mapping

| File | Change |
|---|---|
| `src/approach/h6_rgc_apg.py` (new) | Split-half sufficient statistics, Fisher bases, principal-angle consensus, `D/R/gamma/M/H`, immutable `RGCSnapshot`, `bind_parent`, `RGCTracker` (10-step window, monotonic version, task reset), `_RGCGradient` custom autograd, `route_gradient_snapshot`. |
| `src/approach/bicyc_apg.py` | Adds `_route_gradient` extension point; `_route_features` calls it for CE/AC; batch record copies `rgc_*` probe fields; `train_backbone` invokes optional `_rgc_after_optimizer_step` only after `self._apg.form(...)`; per-batch APG record emitted on every batch while RGC tracker is active. |
| `src/approach/bicyc_lebt_apg.py` | Creates `RGCTracker(dim=S, window=10)` when `use_rgc_apg_version_bound` or alias `RGC-APG`; `_current_parent_operator` preserves the complete H6 parent; `_current_operator` binds the live parent each batch; `_route_gradient` verifies version/tensor and routes through one immutable snapshot; `_rgc_after_optimizer_step` observes after optimizer/APG update; `h6_rgc_*` telemetry events. |
| `src/approach/glia61/config.py` | Appends `use_rgc_apg_version_bound=True` to the stable `H6-AR` entry; keeps `RGC-APG` as an identical alias; registers `RGC-APG` in `candidate_h6_config_ids()`. |
| `src/approach/h6_invariant_ops.py` | Appends `use_rgc_apg_version_bound: bool = False` to `H6InvariantConfig`. |
| `src/approach/pgq_state.py` | Adds `RGC-APG` to `VARIANT_TO_MODE` (`qmc_gaussian_closure`). |
| `src/approach/bicyc_lebt.py`, `src/approach/lebt_controller.py`, `fsccl74/run_h6_reset.py` | Extends H6-AR-only guards to the `RGC-APG` alias for direct manual launch parity; `H6-AR` official path unchanged. |
| `tests/test_h6_rgc_apg.py` (new) | Algebra, window cadence, version monotonicity, task reset, per-batch rebind, autograd exactness, production override, fail-closed mismatch tests, H6-AR flag/PGQ registration tests. |

Telemetry: `h6_rgc_window_install` (version, split-half ranks, class counts,
principal cosines, `rgc_tr_D`, `rgc_gamma`, `M/H` spectra, symmetry/SPD
checks), `h6_rgc_task_reset`, `h6_rgc_task_binding_summary` (`rgc_bound_batches`,
`rgc_parent_only_batches`, `rgc_version_mismatches`, `rgc_observation_steps`),
`h6_rgc_window_rejected`, `h6_rgc_fail_closed`; per-batch `rgc_*` fields in
the APG batch record. All `h6_*` records are emitted to `apg_s<seed>.jsonl`
so `remote_runner.diag_counts` aggregates `rgc_bound_batches` and
`rgc_version`.

---

## 5. Verification Contract

1. **V1 Algebra**: split-half window install yields SPD `M`, `H`, `C`; `0 <=
   D <= I`; `tr(M) = S`; `H` and `C` strictly positive definite.
2. **V2 Version separation**: `bind_parent` changes `batch_id`/`composed`
   when the live parent changes while preserving window `version`; arrays
   read-only; telemetry mapping immutable.
3. **V3 Cadence**: version increments only after a complete 10-step window;
   partial windows do not install; task reset clears stats/snapshot but keeps
   version monotonic.
4. **V4 Exact autograd**: backward equals `g_out = g_in @ C_t.T` using the
   exact saved snapshot tensor; later tracker mutation cannot alter a captured
   backward.
5. **V5 Production override**: direct call through
   `bicyc_lebt_apg.Appr._route_gradient` binds the exact snapshot version,
   tensor, and probe fields; version mismatch and operator mismatch raise
   before backward.
6. **V6 Config registration**: `H6-AR` and `RGC-APG` both enable the flag and
   agree on QMC-GC mode; `RGC-APG` accepted by strict PGQ/QMC-GC validator.
7. **V7 Fail-closed**: degenerate split-half window (one class) does not bump
   version or install a snapshot; non-SPD parent raises in `bind_parent`.
8. **V8 Integration smoke**: AST parse of all modified/added files; server
   CPU unittest of `test_h6_rgc_apg` plus related regression modules; no GPU
   training started by Worker.

---

## 6. Falsification conditions and experiment plan

**Falsifier (mechanism-level).** If `rgc_bound_batches > 0` and window
installs occur (active mechanism), but the 10ep seed0 P0/P3 screen shows any
of the six signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3),
or `rgc_version_mismatches > 0` / routed-tensor mismatch occurs, the
hypothesis is not supported under the registered gate. If `rgc_version == 0`
or `rgc_bound_batches == 0` on a cell, the mechanism is inert and the
hypothesis is untested. A per-task terminal delta regression on the thin
cells (P0 t5/t9; P3 t8/t13/t14/t19) with active telemetry is a wrong-direction
result.

**Formal plan (Controller-owned).** Per manual request
`MR-20261228T064421Z-c19005`, the immediate formal step is **10ep seed0 P0 and
P3 only** after CPU verification. No 30ep or 200ep run is authorized by this
manual round; those stages remain Controller policy and require separate
authorization/evidence. Canonical metrics are recomputed by
`src/official_metrics.py` from raw `acc_tag` matrices and compared to the
protocol/budget/seed-matched official B0. Mechanism observables to read first:
`rgc_version`, `rgc_bound_batches`, `rgc_parent_only_batches`,
`rgc_version_mismatches`, `rgc_gamma`, `rgc_tr_D`, per-batch
`rgc_version_match`, `rgc_ce_energy_d_in/out`, `rgc_ce_energy_r_in/out`,
`rgc_ce_cosine`, `rgc_ce_norm_ratio`, plus the per-task terminal matrix.

**Predictions.** P0: with the APG gate active from t6 and a 10-step window,
`rgc_bound_batches > 0` on late tasks; thin acquisition cells t5/t9 and the
coverage count should not regress; all six deltas positive and coverage >=8/10
if the guarded residual metric helps acquisition without losing protection.
P3: 20 tasks x 5 classes give smaller split-half class counts (each half has
only 5 classes per task); `min(C_a-1,C_b-1,S)` and `gamma` adapt without
protocol literals; expected coverage >=16/20 with positive six deltas.
Long horizon: the rule has no epoch/budget dependence; at 30ep/200ep the
reliability gate should keep `gamma` bounded and avoid the C087 hard-release
coverage loss if the hypothesis transfers; this is a prediction, not an
authorized experiment in this round.

---

## 7. Manual research requirements (MR-20261228T064421Z-c19005) — point-by-point response

1. **Do not conflate RGC window version with APG parent operator version;
   do not cache the window-install parent permanently.** Addressed in
   `RGCTracker` (window produces immutable `(H,D,M,gamma)` + `version`) and
   `bind_parent(snapshot, P_t, batch_id)` called from
   `bicyc_lebt_apg._current_operator` every batch with the live parent from
   `_current_parent_operator`. The snapshot stored at install is never used
   as the routed parent; only its `H,D,M` are reused and recomposed with the
   live `P_t`.
2. **Window update only produces immutable `(H,D,M,gamma)` and
   `tracker_version`.** `build_snapshot` freezes all arrays (`write=False`),
   wraps telemetry in `MappingProxyType`, and returns a frozen dataclass;
   `observe_after_step` installs it and increments `version` only after a
   complete window and successful SPD checks.
3. **Each training batch reads the current H6 parent `P_t` and constructs
   batch-specific `H^{1/2} P_t H^{1/2}`.** `_current_operator` calls
   `_current_parent_operator()` first, then `bind_parent`; it returns the
   batch `composed` matrix copy; no cached parent from window install is used.
4. **Forward routing, backward gradient probe and telemetry all bind the
   same batch snapshot.** `_route_gradient` checks snapshot version and exact
   tensor equality, writes `rgc_snapshot_version` / `rgc_snapshot_batch_id`
   / `rgc_version_match` / `rgc_route_used` into the same probe dict, and
   `route_gradient_snapshot` saves the exact operator and `D` in
   `ctx.saved_tensors`; `_RGCGradient.backward` reads only saved tensors and
   updates the same probe dict.
5. **Current-batch statistics enter the window only after `optimizer.step()`
   and APG state update.** `bicyc_apg.train_backbone` calls
   `_rgc_after_optimizer_step` after `optimizer.step()`, `self._apg.form(...)`,
   and `self._apg` state update; the callback calls
   `tracker.observe_after_step`, which can only install a snapshot for the
   following batch.
6. **GitHub branch `candidate/RGC-APG-version-bound` HEAD `7ba9d087...`,
   implementation `2d73eb69...`, parent `3e2b5361`, 7 files changed, no merge
   / no B0 change.** The branch was fetched read-only into a temporary bare
   repo; the 6 source/test files were ported onto worktree base `a0337b1e`
   (source-identical to `3e2b5361`; only `tools/` differs); the audit doc
   `research/analysis/...` was not copied because that path is outside the
   allowed mutable scope, and its content is recorded here. No push performed.
7. **Version binding enforced in code/runtime checks/tests; tracker version
   vs batch snapshot ID.** Implemented as above; tests V2/V4/V5/V7 cover
   per-batch rebinding, exact saved tensor use, version mismatch raise,
   operator mismatch raise, and immutable metadata. In addition, the
   official `candidate_variant` is `H6-AR`, so the flag is enabled on
   `H6-AR` (and `RGC-APG` kept as alias); otherwise the manual launch would
   not activate under Controller.
8. **Modified files listed in manual** (`h6_rgc_apg.py`, `bicyc_lebt_apg.py`,
   `bicyc_apg.py`, `glia61/config.py`, `pgq_state.py`). All present; plus
   `h6_invariant_ops.py` flag, H6-AR-only guard extensions in
   `bicyc_lebt.py`/`lebt_controller.py`/`run_h6_reset.py` for alias parity,
   and tests. No official B0/evaluator/dataset/protected file changed.
9. **Telemetry fields** `rgc_window_install`, per-batch `rgc_*`,
   `rgc_task_binding_summary`, `rgc_window_rejected`, `rgc_fail_closed`;
   require `rgc_version_mismatches=0` and `rgc_version_match=1` on routed
   batches. Implemented with `h6_rgc_*` event prefixes so the harness
   `diag_counts` aggregates numeric mechanism counters; per-batch fields are
   included in the APG batch record.
10. **Tests authored but not executed on GitHub; Executor should run CPU
    tests first, verify RGC-APG / `GLIA_H6_RUN_SEED` / QMC-GC /
    `lebt_apg_transport_aware` init paths, check per-batch version/matrix
    consistency, and only then run 10ep seed0 P0/P3; no 30ep/200ep
    authorized.** Tests are actually executed on the server CPU in this
    round; results are recorded in `research_evidence.md` and the final
    report. Formal GPU experiments remain Controller-owned; no 30ep/200ep
    run is requested.
11. **Candidate is at engineering-validation stage, not GPU-ready.** This
    delivery is `IMPLEMENTATION_READY`; no GPU experiment or gate claim is
    made here.

---

## 8. Candidate card body marker

`<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's APG plastic-channel parent operator P_t is built from persistent old-class geometry and cannot separate reliable current-task discriminative directions from noisy or weakly supported ones; a split-half Fisher principal-angle reliability gate D with complementary within-class metric H on R=I-D, composed per batch as C_t=H^{1/2}P_tH^{1/2}, restores conditioned plastic updates on the residual while leaving the parent untouched on reliable directions.", "falsifier": "Inert if rgc_version=0 or rgc_bound_batches=0 on a cell; otherwise any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3), or any rgc_version_mismatches > 0 / routed tensor mismatch, or systematic thin-cell regression vs parent.", "activation_counts": ["apg"], "effect_counters": {"rgc_bound_batches": 1, "rgc_version": 1}} -->`
