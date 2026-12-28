# C094 — MRAA: Memory-Referenced Angular Anchor (research spec)

- **Candidate**: C094 (variant B, `variant_worktrees[1]`)
- **Parent**: C074 H6-AR (`3e2b536147e670a70c746673df5307fc30363518`), worktree base
  `951d503c81e9c15eb8930eab2e484bed990d809b` (C074 + Executor harness sync b54ff770)
- **Task**: `evolve_C093_01_b547ceac` (failed reference C092, sibling C091)
- **Manual research**: `MR-20261228T092122Z-794da3` (`binding: true`)
- **Status**: IMPLEMENTATION_READY (engineering only; formal experiments are Controller-owned)

## 1. Problem and raw observation

The P3 coverage shortfall recurs on the same cells (t8, t13, t14, t19) across C074 and
C089-C092, with two distinct failure modes:

- **Immediate acquisition deficit** (P3 t19 diagonal = terminal, -3.0; t14 immediate
  -3.8..-4.4 with partial recovery).
- **Relative retention collapse** (P3 t13: immediate +2.4..+3.8 but terminal
  -2.0..-3.0; C074 drops 9.8 -> 7.4 while B0 rises 7.0 -> 10.0).

C093 (DABC) answers the acquisition/shared-update-budget side. C094 answers the
**retention question**: which acquired task advantages are lost during subsequent
training, and can a mechanism protect them without being another gradient-budget scheme?

Source facts on the parent (base `951d503c`, `src/approach` identical to C074):

- The canonical readout (`bicyc.Appr.eval`, TTFC branch) classifies a query by
  `d_c(u) = (u - m_c)^T P_c (u - m_c)` with `u = normalize(f(x))`,
  `m_c = normalize(mu_c)`, `P_c = covs_inverted[c]`; i.e. it consumes the *angular*
  relation between a feature and every stored class mean.
- `P_c` is built from `shrink_cov(cov, 3)` (ridge `3 * diag_mean * I`) then `norm_cov`
  (correlation) then inverse; the ridge dominates, so `P_c` is close to identity and
  `d_c(u) = 2(1 - cos(u, m_c)) + O(off-diagonal correlation)`. The readout is
  essentially a cosine-to-prototypes rule; the cosine profile to stored means is the
  leading discriminant.
- During LEBT-active training (`bicyc_lebt._distill_routed`), the only stability force
  on the shared feature tensor `z_new` is the coordinate MSE anchor
  `L_new2old = ||D_g(z_new) - z_old||^2` through a freshly re-initialised distiller
  `D_g`, weighted `lambda_bi = 2.95` (times task/budget scale). Nothing in the objective
  references the stored old-class memory `means[:n_old]` whose geometry the readout
  evaluates; and at the feature tensor the KD anchor gradient is ~8-12x the routed
  CE/AC gradient (C089 P3 APG probes), so it dominates the shared update without
  constraining the readout-relevant relation.

## 2. Core scientific hypothesis

Retention of an acquired task's advantage is governed by how the shared feature map's
*angular relation to the stored old-class memory* evolves on new-task data. The current
coordinate anchor protects raw coordinates through an un-trained distiller Jacobian and
never references the stored prototypes; it therefore both over-pins coordinates that the
readout ignores and under-specifies the cosine profile the readout consumes. A two-sided
**memory-referenced angular anchor** that matches the new model's cosine profile to all
stored old-class means against the pre-task (old-model) profile on the current batch
should preserve the readout-relevant memory geometry during later training, reducing
the relative retention collapse of acquired tasks (t13/t8, F_last) without blocking
new-task acquisition through coordinate pinning. It is not a gradient-budget or clipping
mechanism (that is C093) and not a transport/readout/operator edit.

## 3. Mathematical derivation

At a LEBT-active training batch (task t, old-class means `mu_c`, c = 1..n_old, stored in
the old frame; `z_old = old_model(images)` in the same frame, detached):

    u_new = normalize(z_new)            (z_new = features, gradient flows)
    u_old = normalize(z_old)            (detached target)
    m_c   = normalize(mu_c)             (detached stored old means)

    s_new[i, c] = u_new_i . m_c,   s_old[i, c] = u_old_i . m_c

    L_MRAA = (1 / (B * n_old)) * sum_{i,c} (s_new[i, c] - s_old[i, c])^2

Properties:

- **Readout link**: with the near-isotropic precision of the deployed readout,
  `d_c(u) = 2 - 2 s_c(u) + O(correlation)`, so
  `L_MRAA = (1/4) * mean_{i,c} (d_c(u_new_i) - d_c(u_old_i))^2` in that limit: the term
  penalises exactly the drift of the readout distances of current-task samples to every
  stored old prototype, relative to the old model.
- **Scale invariance**: replacing `z_new -> a z_new` (a > 0) and `mu_c -> b mu_c` (b > 0)
  leaves all cosines and `L_MRAA` unchanged (the readout also normalises). With
  `normalize=False` the raw inner products are matched (the code follows
  `self.is_normalization`, which is True for H6-AR).
- **Class-count averaging**: averaging over `(i, c)` makes the loss invariant to
  duplicating the old-class set and independent of `n_old`; no class-count or protocol
  literal enters.
- **Zero condition**: `L_MRAA = 0` iff `s_new == s_old` on the batch (in particular when
  `z_new == z_old`).
- **Gradient path**: targets `z_old` and `mu_c` are detached; the gradient flows only
  through `z_new` (shared backbone), with a fixed unit weight `ANCHOR_WEIGHT = 1.0`.
- **No-op**: flag off, or no stored old classes, or non-finite loss -> term absent;
  `_distill_routed` is the only call site (LEBT-active tasks), so pre-LEBT tasks are
  untouched.

## 4. Mechanism path and code mapping

| File | Change |
|---|---|
| `src/approach/h6_c094_mraa.py` (new) | `flag_enabled` (`GLIA_H6_C094=0` kill switch), `memory_referenced_anchor(z_new, z_old, old_means, normalize, weight)` returning `(loss, stats)` with input validation and finite telemetry |
| `src/approach/bicyc_lebt.py` | import `h6_c094_mraa`; new `Appr._c094_mraa_term(t, z_new, z_old)` (flag + old-class guard, per-task stats accumulation, exception-safe); called once in `_distill_routed` after `L_engram`; `kd = kd + _mraa_term` before `return base_loss + kd, kd` |
| `src/approach/bicyc_lebt_apg.py` | `post_train_process` flushes one `h6_c094_mraa` event per task (`c094_mraa_batches/samples/pairs/loss_sum/absdiff_sum/absdiff_max/active`, `c094_mraa_loss_mean`, `c094_mraa_absdiff_mean`) via `_apg_emit`; resets the accumulator |
| `src/approach/h6_invariant_ops.py` | appended-last `H6InvariantConfig.use_mraa_anchor: bool = False` |
| `src/approach/glia61/config.py` | `use_mraa_anchor=True` on the registered `H6-AR` entry (the Controller runs `--h6-variant H6-AR`); `H6-AR-MRAA` kept as an identical alias and in `candidate_h6_config_ids()` |
| `src/approach/pgq_state.py` | `VARIANT_TO_MODE["H6-AR-MRAA"] = "qmc_gaussian_closure"` |
| `tests/test_h6_c094_mraa.py` | 12 tests: flag gating, exact formula, zero condition, gradient path, scaling invariance, class-count averaging, shape validation, config identity, hook dispatch/stats/reset, inert without old classes, source wiring |

## 5. Invariants

- Flag off: `_c094_mraa_term` returns None before touching any tensor; loss is
  bit-identical to the parent.
- Targets (`z_old`, `old_means`) are detached; only `z_new` receives gradient.
- `ANCHOR_WEIGHT = 1.0` fixed a priori (not tuned); no task index, task-position branch,
  protocol literal, class count or future information.
- The auxiliary term can never kill training: exceptions are caught and printed; a
  non-finite loss is skipped.
- Telemetry is emitted only on LEBT-active tasks with at least one traced batch.

## 6. Verification contract (implemented in `tests/test_h6_c094_mraa.py`)

- V1 flag gating and `GLIA_H6_C094=0` kill switch.
- V2 exact cosine-profile formula and stats (`samples/classes/pairs/loss/absdiff`).
- V3 zero loss and zero absdiff when `z_new == z_old`.
- V4 gradient flows only through `z_new` (finite, non-zero); `z_old`/`old_means` grads None.
- V5 positive rescaling invariance under `normalize=True` (contrast with raw mode).
- V6 invariance to duplicating the old-class means (class-count averaging).
- V7 shape validation raises on mismatched sample/feature dims or empty old means.
- V8 config: `H6-AR` carries `use_mraa_anchor=True`; `H6-AR-MRAA` identical; pgq
  mapping; quadrature validator resolves both.
- V9 hook returns None when flag off; inert without stored old classes.
- V10 hook accumulates per-batch stats and resets on task change.
- V11 source dispatch: `_distill_routed` calls `_c094_mraa_term(t, z_new, z_old)` and
  adds `_mraa_term` to `kd`; `bicyc_lebt_apg` emits the `h6_c094_mraa` event.
- V12 legacy/parent path untouched when the flag is off.

## 7. Falsification / failure conditions

- **Inert**: `c094_mraa_batches == 0` or `c094_mraa_loss_sum == 0` on every cell/task.
- **Active but non-binding at 10ep seed0**: `c094_mraa_batches > 0` and
  `c094_mraa_loss_sum > 0` on all cells yet any of the six signed deltas <= 0 or
  terminal coverage < 8/10 (P0) / < 16/20 (P3).
- **Wrong side**: if the term helps only acquisition cells and not the relative
  retention cells (t13/t8, F_last), the retention hypothesis is not supported even if
  aggregates move.
- **Over-constraint**: if preservation of the old cosine profile blocks new-task
  separation and degrades immediate/diagonal cells, the anchor dose is harmful.
- **Long horizon**: 10ep pass does not establish 30ep/200ep (C074 passed 10ep and failed
  both); those verdicts are Controller-owned.

## 8. Experiment plan (Controller-owned; Worker runs no GPU training)

1. 10ep seed0 P0/P3 vs matched B0-H6WEIGHT, `v3_strict`: six signed deltas strictly > 0
   and terminal coverage >= 8/10 (P0), >= 16/20 (P3).
2. Read first: `h6_c094_mraa` telemetry (`c094_mraa_loss_mean`, `c094_mraa_absdiff_mean`
   per task; activation counters); per-task acc_tag matrices with diagonal vs terminal
   decomposition on t8/t13/t14/t19; F_last.
3. Only if 10ep passes: 30ep seed0 confirmation, then 200ep seeds [0,1] per
   `stage_config.json` / `task.gates`. No extra seeds, budgets or Worker GPU runs.

## 9. Manual research requirements — item-by-item response

- **R1 (two distinct failure modes: immediate acquisition vs post-training relative
  retention collapse)**: accepted as the motivating observation. C094 addresses the
  retention mode (t13-type relative collapse) with a mechanism that is not a
  gradient-enhancement scheme; the acquisition mode is addressed by C093 (DABC).
- **R2 (next algorithm must answer both questions; not just scale RGC/SPTR)**:
  C094 answers "which acquired task advantages must be preserved in later training":
  the current model's angular relation to every stored old-class prototype on
  current-task data is anchored to the pre-task profile. Neither RGC nor SPTR is
  touched.
- **R3 (shared/private clipping coupling; DABC rule)**: acknowledged as the C093
  hypothesis; C094 does not alter clipping, losses' weights, optimizer or lr and does
  not duplicate DABC; the two candidates are separate worktrees and separate mechanisms.
- **R4 (user branch `candidate/H6-AR-DABC` HEAD `a09a261b`)**: the branch belongs to
  C093; C094 is an independent hypothesis required by the dual-candidate contract and
  the manual requirement's second question, not a re-implementation of DABC. Baseline
  identity (`B0-H6WEIGHT` vs `Official-B0`) is Controller-owned and recorded, not
  altered.
- **R5 (execution order; no 30/200)**: base already includes b54ff770; server CPU
  verification ran the 12 MRAA tests (12/12) and 15-module regression (108 tests, 107
  pass + 1 pre-existing foundation-config failure reproduced on pristine base); formal
  10ep is Controller-scheduled; no 30ep/200ep is authorized here.

## 10. Candidate card body

C094 = MRAA: memory-referenced angular anchor. The canonical readout is cosine-to-
prototype; the parent's only stability anchor on the shared feature tensor is a
coordinate MSE through a fresh distiller that never references the stored old-class
memory. MRAA adds a two-sided MSE between the current model's cosine profile and the
old model's cosine profile against all stored old-class means on the current batch,
with detached targets, unit weight, flag-gated on LEBT-active tasks. It preserves the
readout-relevant relation of features to stored memory, is scale- and class-count-
invariant, and is independent from C093 (DABC), which reallocates the gradient-clip
budget instead of changing the anchor geometry.
