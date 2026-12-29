# C116 — HIBR: horizon-invariant convergence-gated boundary adapter refit

- candidate_id: C116 (variant index 1, variant key B)
- base: `d65df5f6a7798a45a5325b06dafd2b8f0eecb1ab` (C074 `3e2b5361` + Executor harness `320acf09`)
- status: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## 1. Problem and core hypothesis

At every task boundary `t > 0` the H6-AR arm fits the boundary transport map
`A_g` — a fresh 64 -> 2048 -> 64 GELU MLP (~131k parameters) — on the current
task's paired features `(z_old(x), z_new(x))` (2500 rows on P3, 5000 on P0)
by minimising `MSE(A_g(z_old), z_new) + alpha * loss_ac + w_aff * affine anchor`.
The refit loop in `bicyc_lebt.Appr._adapt_unrouted_quadrature` and
`_adapt_routed` is

```
for epoch in range(self.nepochs // 2):
```

so the **boundary optimization size** is tied to the *global* training budget:
5 epochs at 10ep, 15 at 30ep, 100 at 200ep (45 / 135 / 900 optimizer steps on
P3; 95 / 285 / 1900 on P0). The adapter LR schedule milestones (30, 60, 90
epochs) never fire at 10/30ep and fire three times at 200ep. This is the
"per-boundary update size" axis of mechanism generalisation: the *same*
boundary operator is fitted to wildly different effective capacity across the
budget ladder. Because the fitted map is then applied to **out-of-support**
stored old-class Gaussians (via the QMC-GC cloud pushforward), an over-fitted
boundary map (200ep: 100 epochs on a fixed 2500-row paired set) degrades
exactly the extrapolation that the whole memory transport depends on, while
at 10ep the 5-epoch fit may still be short of its own optimum.

**Hypothesis (HIBR).** The boundary transport operator should be fit to the
same *convergence state* at every budget and protocol, not to a budget-
proportional epoch count. Capping the refit at a fixed horizon-invariant
budget (6 epochs) with a plateau stopping rule on the refit objective removes
the budget dependence of the boundary operator's optimization size: at 200ep
it prevents the 100-epoch boundary over-fit (less transport drift, better
long-horizon retention), at 30ep it removes the 15-epoch excess, and at 10ep
it allows the refit to reach its own plateau (5 -> up to 6 epochs, a one-epoch
perturbation of the verified C074 reference; 6 is the smallest integer above
the 10ep reference budget that leaves the plateau rule room to act).

## 2. Historical basis (checked after the hypothesis was formed)

- C074 10ep pass (P0 8/10, P3 16/20; deltas +0.767/+1.99/+1.74 and
  +0.924/+1.78/+0.68) followed by 30ep failure with **P0 d_F_last -0.23** and
  coverage 7/10, 14/20 (verify `3e2b536147e6*`), and 200ep failure with P3
  coverage 9-10/20 and late-task immediate collapse (C101 archive). The P0
  forgetting advantage disappears exactly as the per-task and per-boundary
  optimization budgets triple (10ep -> 30ep).
- C057 changed the boundary adapter LR schedule to fractional milestones
  (0.3/0.6/0.9 of nepochs//2) and failed 10ep catastrophically (P0 cov 5/10,
  P3 cov 8/20, P3 d_F_last -11.02; verify `123d95c8bcf1`). It changed the
  *annealing shape* at 10ep (milestones at 1.5/3/4.5 epochs) but kept the
  budget-proportional epoch count. HIBR changes the epoch budget itself and
  leaves the LR milestones untouched; its 10ep change is at most one extra
  epoch.
- C044 (Polyak-Ruppert tail EMA of the boundary adapter, P3 cov 12/20),
  C070 (angular cycle closure in the refit, P0 6/10 P3 14/20), C106 (two-view
  pooled refit pairs, P3 14/20), C073 (clean-view refit pairs, P3 13/20) all
  changed *what* the boundary refit optimises and failed 10ep. HIBR changes
  only *how long* it optimises, with a fixed cap.
- No entry of `mechanism_fingerprints.json` (C001..C114) implements a
  convergence/plateau-gated boundary refit budget; C086 changed the *APG
  operator* refresh cadence (different object, failed 10ep).

## 3. Mathematical formulation

Let `L_e` be the mean refit loss of epoch `e` (mean over the epoch's batches of
`loss = MSE(A_g(z_old), z_new) + alpha * loss_ac + w_aff * affine_anchor`,
detached scalar). Parent:

```
E_parent = nepochs // 2            (5 / 15 / 100 at 10 / 30 / 200 ep)
```

HIBR (flag `use_convergence_gated_refit=True` on H6-AR):

```
E_cap = refit_gate_max_epochs = 6  (fixed; independent of nepochs, protocol, task size)
stop at epoch e (1-indexed) iff
    e >= E_cap
    or [ e >= min_epochs (3)  and  rel_e < rel_tol (0.01) for patience (2) consecutive epochs ]
where rel_e = (L_{e-1} - L_e) / max(|L_{e-1}|, 1e-12)
```

- A non-finite epoch loss resets the low-improvement streak and never stops
  the loop early (fail-closed to `E_cap`).
- `stopped_early` is True only when the plateau rule (not the cap) ended the
  loop.
- With the flag off the parent bound `nepochs // 2` is used bit-for-bit; no
  new numeric operation touches the loss, gradient, optimizer or RNG.
- With the flag on the boundary fit is capped at the same 6 epochs on every
  budget: 10ep 5 -> up to 6 (one extra epoch at most), 30ep 15 -> up to 6,
  200ep 100 -> up to 6 (up to 16x reduction of boundary over-fit). The
  adapter LR schedule milestones (30, 60, 90 epochs) then never fire inside
  the refit at any budget, which is itself horizon-consistent.
- Only `L_e` (already computed in the loop) enters the rule: no labels, task
  index, protocol literal, held-out data, future information or new loss term.

## 4. Mechanism path and code mapping

| file | change |
|---|---|
| `src/approach/h6_c116_refit_gate.py` (new) | `flag_enabled(cfg)` (env kill switch `GLIA_H6_C116=0`), `gate_params(cfg)`, `refit_epoch_budget(nepochs, enabled, max_epochs)`, `RefitStoppingGate` (observe/summary), `build_gate(cfg)`, `telemetry_record(gate, budget, task)` |
| `src/approach/h6_invariant_ops.py` | appended-last config fields `use_convergence_gated_refit: bool = False`, `refit_gate_min_epochs: int = 3`, `refit_gate_max_epochs: int = 6`, `refit_gate_rel_tol: float = 0.01`, `refit_gate_patience: int = 2` |
| `src/approach/glia61/config.py` | `H6-AR` entry sets `use_convergence_gated_refit=True` (only H6-AR) |
| `src/approach/bicyc_lebt.py` | both boundary refit loops (`_adapt_unrouted_quadrature` and `_adapt_routed`): epoch bound `_c116_epochs` (= `nepochs // 2` when the gate is None, else `max_epochs`), per-epoch mean loss accumulation, `gate.observe(...)` break, one `h6_c116_refit_gate` record per boundary via `_apg_emit` (guarded by `getattr`) |
| `tests/test_h6_c116_refit_gate.py` (new) | Verification Contract V1–V6 (11 tests) |

Path: `bicyc.Appr.train_loop` -> `bicyc_lebt.Appr.adapt_distributions` ->
`_adapt_unrouted_quadrature` (tasks before LEBT onset) or `_adapt_routed`
(LEBT-active tasks) -> refit loop -> QMC-GC transport write. The stopping rule
only shortens or slightly extends the same loop; the loss, optimizer,
scheduler, warm start, affine support anchor, transport write and readout are
untouched.

## 5. Invariants

- Flag off (`GLIA_H6_C116=0` or any non-H6-AR config) -> parent loop bound and
  arithmetic bit-for-bit; no telemetry record emitted.
- Flag on: `epochs_run <= 6`; `epochs_run >= 3` unless the loader yields no
  batches; `stopped_early` only from the plateau rule; non-finite losses fail
  closed to the cap.
- Telemetry is write-only and wrapped in try/except; never alters training.
- No change to protected files.

## 6. Verification Contract

- V1 flag only on H6-AR; params 3/6/0.01/2; `GLIA_H6_C116=0` disables.
- V2 `refit_epoch_budget`: disabled -> nepochs//2 (5/15/100); enabled -> 6 for
  every budget (horizon-invariant).
- V3 `RefitStoppingGate`: plateau stop after `patience` low-improvement epochs;
  `min_epochs` respected; cap never flagged as early stop; non-finite losses
  reset the streak and fail closed; invalid params raise.
- V4 telemetry record fields (event `h6_c116_refit_gate`, numeric counters).
- V5 simulated refit loop: plateau stops early at the plateau epoch; a still
  improving loss runs to the fixed cap.
- V6 source wiring: both refit loops use the gated budget, observe the
  epoch-mean loss and emit the record; config flag on H6-AR only.

## 7. Falsification / failure conditions

- **Inert / miswired:** `c116_gate_active == 0` on any cell, or
  `c116_refit_epochs_run == 0`; or the refit epoch count equals `nepochs // 2`
  at 30ep/200ep (gate never binds).
- **No effect on the predicted direction:** at 30ep/200ep the boundary refit
  still runs to the budget-proportional bound or `c116_refit_stopped_early`
  is 0 on every boundary while transport displacement / F_last do not change.
- **Harmful:** 10ep P0/P3 coverage drops below the parent (8/10, 16/20) or any
  signed delta turns <= 0 with active telemetry — the one-epoch 10ep extension
  / earlier plateau stop degrades the transport map.

## 8. Experiment plan (Controller-owned; Worker runs no training)

- Stages: registered 10ep (seed 0) -> 30ep (seed 0) -> 200ep (seeds 0,1),
  protocols P0 and P3, matched official B0, v3_strict gates as in `task.gates`.
- Canonical metrics: six signed deltas > 0; per-seed terminal coverage P0 >=
  8/10, P3 >= 16/20; per-task terminal delta vector.
- Mechanism diagnostics (`diag_counts`): `c116_gate_active`,
  `c116_refit_epochs_run` (max 6 at every stage), `c116_refit_epochs_cap` (=6),
  `c116_refit_stopped_early`, `c116_refit_first_loss`, `c116_refit_last_loss`,
  `c116_refit_rel_gain`. Expected: at 10ep epochs_run <= 6 (cap or plateau);
  at 200ep epochs_run << 100 (horizon-invariant boundary operator).
- Stop conditions: any stage gate failure stops promotion per Controller
  policy; no Worker-side tuning after a failed stage.

## Candidate card body

HIBR decouples the boundary adapter refit's optimization size from the global
training budget: the loop bound `nepochs // 2` (5/15/100 at 10/30/200ep) is
replaced by a fixed 6-epoch cap plus a plateau stopping rule on the refit loss,
so the same boundary transport operator is fitted to the same convergence
state at every budget and protocol.
