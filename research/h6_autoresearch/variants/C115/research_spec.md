# C115 — SGAT: stored-class-state gated activation of LEBT and APG

- candidate_id: C115 (variant index 0, variant key A)
- base: `d65df5f6a7798a45a5325b06dafd2b8f0eecb1ab` (C074 `3e2b5361` + Executor harness `320acf09`)
- status: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- parent scientific reference: C074 (H6-AR + TTFC), 10ep pass (P0 8/10, P3 16/20), 30ep/200ep fail

## 1. Problem and core hypothesis

The H6-AR arm opens its two stability mechanisms with **hard-coded task indices**:

- `bicyc_lebt.Appr.pre_train_process`: `lebt_active = lebt_mode and t >= GLIA_LEBT_START_TASK` (5);
- `bicyc_apg.Appr._apg_gate_open`: `t >= GLIA_APG_START_TASK` (6) (default `fixed` onset).

These integers are protocol-dependent constants. At the same index the two
registered protocols hold completely different stored-memory states:

| protocol | classes/task | LEBT onset t=5 | APG onset t=6 | active fraction LEBT / APG |
|---|---|---|---|---|
| P0 (10 tasks) | 10 | n_old = 50 | n_old = 60 | 5/10 = 50% ; 4/10 = 40% |
| P3 (20 tasks) | 5 | n_old = 25 | n_old = 30 | 15/20 = 75% ; 14/20 = 70% |

The state-estimated pieces of H6-AR inherit the mismatch:

1. **LEBT old-space basis.** `DiscriminativeSpectralRouter.whitened_centers_fisher_basis`
   builds the within-class-whitened Fisher scatter `M = L^{-1} S_b L^{-T}` from
   the stored old-class centres and covariances. `rank(S_b) <= n_old - 1`, so at
   the P3 onset (n_old = 25) 40 of the 64 eigen-directions are exactly zero,
   while at the P0 onset (n_old = 50) 14 are; the cumulative-energy rank
   selector (`fisher_cover = 0.90`, `max_rank = 12`) then saturates its cap on
   a much smaller effective subspace.
2. **APG protection basis.** `_build_old_class_basis` takes the top-16 right
   singular directions of the centred stored class means; the protected
   subspace spans `16 / min(n_old - 1, S)` of the achievable between-class
   subspace: **16/24 = 67% at n_old = 25** versus **16/49 = 33% at n_old = 50**.
   The support confidence `c_j = b_j / (b_j + w_j)` is estimated from the same
   low-rank cloud.
3. **Dose fraction.** The stability machinery is active on 3x more of the P3
   chain than of the P0 chain at the same parameter values.

**Hypothesis (SGAT).** The recurring P3 terminal-coverage deficit of the
H6-AR lineage (thin cells P3 t8/t13/t14/t19; P0 t5/t9; identical across C074,
C076, C082/C085, C101, C109, C111/C113) is caused in part by activating the
stability mechanisms in an **under-determined old-class regime** on P3: the
same operator protects a far larger fraction of the (rank-deficient) old-class
geometry and acts for 75% of the chain. Replacing the task-index indicator by
a **stored-state indicator** on the observable number of stored old-class
Gaussians `n_old` — with thresholds equal to the verified P0 reference onset
state (50 and 60 classes) — makes the mechanism's operating point
protocol-invariant: P0 reproduces the frozen reference bit-for-bit, P3 opens
the same mechanisms at the same stored-class state (tasks 10 and 12).

This is a mechanism-generality (cross-protocol) hypothesis about **when** the
stability operators should act; it does not tune any dose, rank or metric and
does not touch the training objective, the state write or the readout.

## 2. Historical basis (checked after the hypothesis was formed)

- C074/C076/C082/C085/C101/C109/C111/C113 all share the same P3 terminal
  losing cells (t8, t13, t14, t19) and P0 losing cells (t5, t9) within noise
  (verified from `autoresearch-lifecycle/verify/<sha>/result.json` terminal
  delta vectors). C074/C101 pass 10ep at exactly 8/10 and 16/20 and fail
  30ep/200ep.
- C062 (angular S_b on the C015 base) and C061 (U_new := U_old) changed the
  LEBT basis geometry and lost P3 coverage (12/20, 13/20): the *geometry* of
  the routing basis is fragile. SGAT does not change any geometry; it only
  changes the activation indicator.
- C001 (`use_continuous_gate` + drift refresh) and the dormant runner options
  `--lebt-onset count/energy`, `--apg-onset count` (C18/C21/C25/C28 probe era)
  addressed index-dependence on the older C015/foundation lineage, never on
  the H6-AR base and never as a candidate fingerprint: no entry of
  `mechanism_fingerprints.json` (C001..C114) implements a stored-class-state
  activation gate, and the Controller never passes the runner onset flags
  (`remote_runner.run_job` fixes `--h6-variant H6-AR` and leaves all other
  arguments at defaults). SGAT is implemented natively behind the H6-AR config
  so the registered variant entry stays `H6-AR`.
- Constitution hard constraint: "Never introduce task_id dependence,
  task-position dependence, ...". The frozen H6-AR arm inherits the
  index-based onset; SGAT removes that task-position dependence from the two
  activation gates in favour of a stored-state count.

## 3. Mathematical formulation

Let `n_old(t)` be the number of stored class Gaussians before training task t:
`n_old(t) = t * nc_first` (P0: 10t, P3: 5t).

Parent gates:

```
lebt_active(t) = lebt_mode * 1[ t >= 5 ]
apg_gate(t)    = 1[ 6 <= t <= end_task ]
```

SGAT gates (flag `use_state_gated_activation=True` on H6-AR):

```
lebt_active(t) = lebt_mode * 1[ n_old(t) >= N_L ],    N_L = 50
apg_gate(t)    = 1[ n_old(t) >= N_A ] * 1[ t <= end_task ],  N_A = 60
```

Properties:

- **P0 identity.** `n_old(t) = 10 t`, so `1[n_old(t) >= 50] == 1[t >= 5]` and
  `1[n_old(t) >= 60] == 1[t >= 6]` for every `t in 0..9`: every P0 task takes
  the same branch as the parent (bit-identical trajectory; no new numeric
  operation on the active path).
- **P3 alignment.** `n_old(t) = 5 t`: LEBT opens at t=10 (n_old=50) and APG at
  t=12 (n_old=60); the deferred tasks are exactly t=5..9 (LEBT) and t=6..11
  (APG). From the opening task onward the stored-class state equals the P0
  reference onset state, so the rank of the old-class subspace is
  `min(N_ref - 1, S)` in both protocols.
- **Protocol-generic.** `n_old` is the size of the model's own stored memory,
  defined for any task granularity and chain length; no task index, task
  count, protocol literal, future information, label or held-out data enters.
- **State-only, no new parameters.** The gates read `self.means.shape[0]` and
  the already-stored config thresholds; no parameter, buffer, loss or state
  update is added.

## 4. Mechanism path and code mapping

| file | change |
|---|---|
| `src/approach/h6_c115_state_gate.py` (new) | `flag_enabled(cfg)` (env kill switch `GLIA_H6_C115=0`), `thresholds(cfg)` (50/60), `lebt_active_by_state(n_old, lebt_mode, thr)`, `apg_gate_by_state(n_old, thr, t, end_task)`, `gate_record(...)` telemetry |
| `src/approach/h6_invariant_ops.py` | appended-last config fields `use_state_gated_activation: bool = False`, `state_gate_lebt_classes: int = 50`, `state_gate_apg_classes: int = 60` |
| `src/approach/glia61/config.py` | `H6-AR` entry sets `use_state_gated_activation=True` (only H6-AR) |
| `src/approach/bicyc_lebt.py` | `pre_train_process`: when flag on and onset mode `fixed`, `lebt_active` uses `lebt_active_by_state(n_old_e, lebt_mode, thr)`; otherwise the parent index rule unchanged |
| `src/approach/bicyc_lebt_apg.py` | new `_apg_gate_open(t)` override: when flag on and `apg_onset == "fixed"`, uses `apg_gate_by_state`; else `super()._apg_gate_open(t)`; `pre_train_process` emits one `h6_c115_state_gate` record per task via `_apg_emit` (goes to `apg_s<seed>.jsonl`, aggregated by `diag_counts`) |
| `tests/test_h6_c115_state_gate.py` (new) | Verification Contract V1–V7 |

Path: `pre_train_process` → LEBT `build()` / routed vs unrouted `adapt_distributions`
/ routed vs official `distill_bidirectional`; `_route_features` → `_apg_gate_open`
→ APG plastic-channel routing. The APG state `K` still accumulates on every
batch and the support prior is still installed every task; only the routing
gate changes.

## 5. Invariants

- Flag off (`GLIA_H6_C115=0` or any non-H6-AR config) → parent arithmetic
  bit-for-bit (index gates, no telemetry record emitted).
- Flag on, P0 → identical gate sequence to parent on every task.
- `n_old` is read before task training (`self.means` holds only old classes).
- Telemetry is write-only and wrapped in try/except; never alters training.
- No change to protected files (`autoresearch-lifecycle/`, `tools/`, official
  metrics, dataset config, `identity_pins.json` files, main worktree).

## 6. Verification Contract

- V1 flag only on H6-AR; thresholds 50/60; `GLIA_H6_C115=0` disables.
- V2 P0 identity: state gate == index gate on all P0 tasks (LEBT t>=5, APG t>=6);
  P3 first activation t=10 (LEBT), t=12 (APG).
- V3 boundaries 49/50, 59/60; `lebt_mode=False` never active; APG `end_task`.
- V4 deferred counts: P0 0/0, P3 5 (LEBT) and 6 (APG).
- V5 telemetry record fields (event `h6_c115_state_gate`, integer counters).
- V6 integration through `bicyc_lebt.Appr.pre_train_process` and
  `bicyc_lebt_apg.Appr._apg_gate_open` on real class instances created
  without `__init__`: flag ON follows stored state, flag OFF follows parent.
- V7 source wiring of all three edited modules.

## 7. Falsification / failure conditions

- **Inert / miswired:** `c115_gate_active == 0` on any cell, or `c115_lebt_on`
  / `c115_apg_on` never 1; or P0 trajectory differs from the parent (would
  violate the P0 identity property).
- **Non-binding:** active telemetry, P0 passes as the parent, but P3 terminal
  coverage <= 16/20 and the thin cells t8/t13/t14/t19 do not improve →
  fixed-index activation regime is not a binding cause of the P3 deficit.
- **Harmful:** P3 mean signed deltas drop below zero or P3 coverage < 16/20
  with degraded early tasks (t5..t11) → activating LEBT/APG early on P3 is
  beneficial and the state threshold is too conservative for this mechanism.

## 8. Experiment plan (Controller-owned; Worker runs no training)

- Stages: registered 10ep (seed 0) → 30ep (seed 0) → 200ep (seeds 0,1),
  protocols P0 and P3, matched official B0, v3_strict gates as in `task.gates`.
- Canonical metrics: P0/P3 `d_A_last`, `d_A_inc`, `d_F_last` (all > 0),
  per-seed terminal coverage P0 >= 8/10, P3 >= 16/20; per-task terminal delta
  vector for the thin cells (P0 t5/t9, P3 t8/t13/t14/t19).
- Mechanism diagnostics (`diag_counts`): `c115_gate_active`,
  `c115_n_old`, `c115_lebt_on`, `c115_apg_on`, `c115_lebt_deferred`,
  `c115_apg_deferred`; expect P0 deferred = 0/0, P3 deferred max = 1/1.
- Stop conditions: any stage gate failure stops promotion per Controller
  policy; no Worker-side tuning after a failed stage.

## Candidate card body

SGAT removes the hard-coded task-index activation of the LEBT router and the
APG plastic-channel protection from the H6-AR entry and replaces it with a
stored-class-state threshold equal to the verified P0 onset state (50/60
stored classes). It is identity on P0 and opens both mechanisms at the same
stored-class state on P3 (tasks 10/12), testing whether the protocol-dependent
activation regime is a cause of the recurring P3 terminal coverage deficit.
