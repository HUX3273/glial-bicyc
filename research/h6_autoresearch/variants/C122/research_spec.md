# C122 AVP — alternating variable projection of the boundary transport refit

- **candidate_id**: `C122` (variant_key **B**, `variant_worktrees[1]`)
- **base commit**: `98630fa470593443708fd9c676bf51085263d65a` (= C120 VPL on top of C074 TTFC + harness sync)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: evolve (failed reference C120; sibling C119)

---

## 1. Scientific question and hypothesis

### 1.1 The observation to explain

C120 (VPL) closed the boundary adapter's last `Linear` layer with the exact
ridge least-squares solution on the current-task boundary pairs.  Its 30ep
canonical artifact (`evidence/C120/30ep/result.json`) is a formal
`ALGORITHM_GATE_FAILED`: P0 3/10 `d_A_inc +0.339 / d_A_last -0.820 /
d_F_last -4.390`; P3 15/20 `+0.883 / +1.960 / -1.680`; per-task terminal
deltas negative on early/mid tasks and positive on late tasks.  The mechanism
was active at every boundary (`vpl_applied=1`, `vpl_fallback=0`) and the
pair MSE dropped by 96-99% (P0 0.658 -> 0.034, P3 1.482 -> 0.033), but the
last-layer weight norm grew 3-4x (6.52 -> 19.52 P0, 6.55 -> 27.92 P3).  At
10ep the same closure passed only via Channel B (P3 13/20, `d_F_last -0.12`),
already below C074 on P3 retention.

### 1.2 Causal hypothesis (AVP)

The residual pair MSE left by the exact linear solve is **not zero**
(0.034/0.033) because the nonlinear trunk is still underfit at the fixed
refit budget (`nepochs // 2` epochs; 45/95 SGD steps at 10ep, 135/285 at
30ep).  C120 asked the **linear block** to absorb the whole residual: with a
2049 x 64 output layer and a scale-free ridge `1e-3 tr(HH)/d`, the exact
solution uses large weights on low-variance hidden directions to fit the
2250/4500 current-task pairs, and that high-norm map extrapolates badly to the
stored old-class Gaussian support it is applied to.  The failure is therefore
an **optimisation-allocation error across the two blocks**, not a defect of
linear solves per se: the fit should be moved into the smooth, SGD-regularised
hidden features, with the linear block re-solved exactly after each trunk
update.

### 1.3 Mechanism (AVP)

Alternating variable projection on the actual routed refit objective:

1. **Routed objective.**  With `A_W(x) = x + (W^T h~(x) - x) P_A` (`P_A`
   symmetric PD, eigenvalues in [0.15, 1]), the routed pair loss equals
   ordinary least squares in `W` with the routed target
   `U* = x + (y - x) P_A^{-1}` (`P^2` cancels from the normal equations); the
   quadratic routed support-anchor term is added with its routed target
   `U*_c = mu_c + (t_c - mu_c) P_A^{-1}`.  The exact linear-block minimiser is
   `W_LS = (HH + lam0 I)^{-1} HY*`, `lam0 = 1e-3 tr(HH)/d`.
2. **Alternating block optimisation.**  After the parent SGD refit:
   - solve `W_0` exactly given the SGD trunk and apply it;
   - for `r = 1..R` (`R = 2`): run `K = 1` epoch of clipped SGD on the
     **trunk parameters only** (first `Linear` + GELU), with the last layer
     frozen at `W_{r-1}`, on the same refit loss (routed pair MSE + support
     anchor + `alpha * loss_ac`); then re-solve `W_r` exactly given the new
     trunk and apply it.
   Each solve is the exact minimiser of the quadratic part for the current
   trunk and each trunk phase descends the same objective with the linear
   block fixed: a block-coordinate descent on the actual refit objective.
3. **Monotone guard.**  The final adapter is kept only if the routed refit
   objective does not exceed the SGD endpoint's; otherwise the adapter state is
   restored bit-for-bit (`fallback = 1`).

### 1.4 Why this is independent of C121 and not a repeat of history

- C121 (variant A) keeps the trunk frozen and *constrains* the linear solve
  with a deployment-support function-space trust region (a constraint on
  extrapolation).  C122 *adds optimisation to the nonlinear block* and has no
  support constraint at all (a different optimisation algorithm on a different
  parameter block).  Causal explanations differ (unbounded off-support
  extrapolation vs linear-block compensation for an underfit trunk); the
  distinguishing observables differ (C121: `stvp_nu > 0`,
  `stvp_support_disp_rel <= tau`; C122: `avp_trunk_steps > 0`,
  `avp_pair_mse_final < C120 pair MSE`, `avp_w_norm_final` near the SGD scale).
- History: C116 changed the refit epoch cap (more SGD on both blocks jointly),
  C057 the LR milestones, C117 the momentum carry, C044 iterate averaging;
  none alternates an exact linear solve with trunk-only updates on the routed
  objective.  C117's postmortem explicitly recommends "combine exact
  linear-block closure with a small number of nonlinear trunk steps
  (alternating variable projection) rather than simply increasing epochs".
- No fingerprint entry implements alternating variable projection of the
  boundary refit (keyword scan: closure/ridge/alternating/variable
  projection/trunk).

### 1.5 Direction choice

`task.candidate.suggested_direction_clue` (direction D, LEBT routing-basis
dynamics) is `binding: false`.  The evidence of this round (C120 30ep failure
with active telemetry, C116 refit-optimisation evidence, C117 recommendation)
localises the actionable bottleneck in the boundary refit optimisation
allocation, not in the routing basis; the direction-D family
(C007/C012/C017/C022/C049/C050/C061/C062/C091/C105) has 10ep failures across
the board.  We therefore choose the closure-optimisation mechanism and record
the clue as not followed.

---

## 2. Mathematical derivation

Let `x = z_old`, `y = z_new`, `h~(x) = [h(x); 1] in R^d` (`d = H + 1 = 2049`),
`W in R^{d x S}` the augmented last layer (`W0` the SGD endpoint), and
`A_W(x) = x + (W^T h~(x) - x) P`.

### 2.1 Routed least squares

With `V = W^T h~ - x` and `R = y - x`:

```
||V P - R||^2 = tr(V P^2 V^T) - 2 tr(V P R^T) + tr(R R^T)
              = tr((V - R P^{-1}) P^2 (V - R P^{-1})^T)
```

so the routed pair loss is least squares in `W` with target
`U* = x + (y - x) P^{-1}`:

```
(1/N) sum_i tr((W^T h~_i - U*_i) P^2 (W^T h~_i - U*_i)^T)
grad_W = 2 [(1/N) sum_i h~_i (W^T h~_i - U*_i) P^2] = 0
  <=>  HH W P^2 = HY* P^2  <=>  HH W = HY*.
```

The same identity holds for the routed support-anchor term
`w_supp (1/C) sum_c ||A_W(mu_c) - t_c||^2` with `U*_c = mu_c + (t_c - mu_c) P^{-1}`.
Hence

```
HH  = (1/N) sum_i h~_i h~_i^T + (w_supp/C) sum_c h~_c h~_c^T
HY* = (1/N) sum_i h~_i U*_i^T  + (w_supp/C) sum_c h~_c U*_c^T
W_LS = (HH + lam0 I)^{-1} HY*,    lam0 = ridge_rel * tr(HH)/d,  ridge_rel = 1e-3.
```

### 2.2 Alternating block optimisation

```
theta_T^(0) = SGD refit trunk (from the parent loop)
for r = 0..R:                      (R = 2)
    W^(r) = W_LS(theta_T^(r))       (exact linear-block minimiser)
    apply W^(r) to the adapter's last Linear layer
    if r < R:
        theta_T^(r+1) <- K epochs of clipped SGD on theta_T only
                         (lr 0.01, momentum 0.9, wd 5e-4, clip 1.0)
                         on L_routed(pair) + w_supp * L_routed(anchor)
                         + alpha * loss_ac, last layer frozen at W^(r)
```

Each `W` update is an exact block minimisation; each trunk epoch descends the
same objective with `W` fixed.  Because the pair/anchor terms are quadratic in
`W` and smooth in the trunk, the composition monotonically decreases (or keeps)
the routed refit objective; the accept guard compares the final objective with
the SGD endpoint and restores the snapshot if it increased.

### 2.3 Invariants and cost

- Only the adapter's own parameters change (trunk by SGD, last layer by exact
  solve); no other module, state, mask, loss, epoch or hyper-parameter of the
  parent refit is touched.  The trunk steps reuse the parent's
  `lr_adapter`, momentum, weight decay and clip values.
- `R = 2` trunk epochs are added per boundary (38/18 extra adapter-only steps
  at P0/P3 per boundary; the parent refit runs 95/45 at 10ep and 285/135 at
  30ep, so the addition is ~+40% at 10ep, ~+13% at 30ep, ~+2% at 200ep of the
  adapter refit only, a small fraction of the backbone budget).
- Float64 accumulation/solve; deterministic trunk loader (private generator,
  fixed seed 1993; the global RNG is untouched); no task index, protocol
  literal or class-count dependence; fail-closed.

### 2.4 Expected magnitude and sign

- `avp_pair_mse_final` below both the SGD endpoint and (expected) below the
  single-shot C120 closure, with `avp_w_norm_final` closer to `w_norm_before`
  than C120's 3-4x inflation, because the hidden features absorb the residual.
- If instead the trunk steps do not reduce the residual and `w_norm` stays
  inflated, the block-misallocation hypothesis is falsified by telemetry
  (`avp_w_norm_max >= 2 w_norm_before` with no retention recovery).
- Retention on old classes (early/mid terminal deltas, `d_F_last`) is expected
  to recover relative to C120 at 30ep while keeping the refit fit gain.

---

## 3. Mechanism path and code mapping

| Step | File | Symbol / insertion point | Change |
|---|---|---|---|
| 1 | `src/approach/h6_c122_avp.py` (new) | `flag_enabled`, `rounds_of`, `last_linear`, `accumulate_objective_equations`, `combine_equations`, `solve_ridge`, `routed_objective`, `apply_last_layer`, `_trunk_epoch`, `alternating_varpro_close`, `telemetry_record` | routed normal equations + alternating trunk/solve closure + fail-closed guards |
| 2 | `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_alternating_varpro` (default False), `varpro_alt_rounds` (default 2), appended last | config flags |
| 3 | `src/approach/glia61/config.py` | `candidate_h6_config("H6-AR")` | `use_alternating_varpro=True`, `varpro_alt_rounds=2` |
| 4 | `src/approach/bicyc_lebt.py` | after the refit loop, before `adapter.eval()`, in both `_adapt_unrouted_quadrature` (P = None) and `_adapt_routed` (P = `ctl.P_A`); AVP branch precedes the C120 branch | calls `alternating_varpro_close(...)`, stores stats, emits `h6_c122_avp` via `_apg_emit` |
| 5 | `tests/test_h6_c122_avp.py` (new) | T1-T7 | CPU contract tests |

Not touched: parent refit loop and its epochs, loss terms, parent optimizer,
warm start, `P_A` construction, QMC state write, LEBT/APG masks, readout,
protected files.

## 4. Invariants

- Flag off (legacy / non-H6-AR / `GLIA_H6_AVP=0`): no extra pass, no
  parameter touched, parent arithmetic bit-for-bit.
- Flag on: only the adapter's parameters change; final routed refit objective
  `<=` SGD endpoint's (else snapshot restored, `fallback=1`); deterministic;
  fail-closed on unsupported architecture / empty data / non-finite values.
- No task index, protocol literal or class-count literal enters; `R` and the
  trunk epoch count are fixed constants.

## 5. Verification contract (CPU, independent server copy)

- **T1** flag exists only on H6-AR; `GLIA_H6_AVP=0` disables; default / None
  / other variants False; `varpro_alt_rounds == 2`.
- **T2** `accumulate_objective_equations` + `combine_equations` equal the
  explicit float64 normal equations of the routed objective (pair + routed
  support anchor with `U* = x + (y - x) P^{-1}`).
- **T3** the routed ridge solution minimises the actual routed objective and
  is strictly better than the un-routed (C120) solution when `P != I`.
- **T4** alternating closure: `applied=1`, `trunk_steps = R * batches`,
  trunk parameters move, every trace phase (solve / trunk / solve / trunk /
  solve) does not increase the pair objective, `pair_mse_final <=
  pair_mse_before`, and the final last layer equals the explicit routed ridge
  solution for the final trunk.
- **T5** determinism: identical adapters and data give identical final trunk
  and last-layer parameters.
- **T6** fail-closed paths (unsupported arch, non-finite features, empty data)
  leave the adapter untouched with `fallback=1`.
- **T7** telemetry record fields and source wiring (two call sites, AVP
  dispatched before C120, config flag on H6-AR only, declaration, event name).

## 6. Falsification conditions

1. **Inert / miswired**: `avp_active == 0` or `avp_applied == 0` on every
   cell; or `avp_trunk_steps == 0` on every boundary; or the flag-off path
   differs from parent.
2. **Premise falsified**: the trunk steps do not reduce the residual
   (`avp_pair_mse_final` not below the single-shot C120 closure level under
   the same mask) and/or `avp_w_norm_final >= 2 * avp_w_norm_before` (the
   linear layer is still forced to compensate).
3. **Harmful**: any of the six 10ep signed deltas <= 0, or coverage P0 < 8/10
   or P3 < 16/20 with active telemetry.
4. **Retention damage**: pair MSE drops further than C120 but old-class
   retention (`d_F_last` / early terminal cells) still deteriorates relative
   to C074.
5. **Long-horizon reversal**: 30ep/200ep `d_A_last` or `d_A_inc` negative on
   P0 or P3 while 10ep passed.

## 7. Experimental plan (Controller-owned)

- Stage 1 screening: 10ep, seed 0, P0 and P3, matched frozen B0-H6WEIGHT,
  live `task.gates` (v4 dual-channel: six signed deltas > 0 and terminal
  coverage >= 8/10 P0, >= 16/20 P3).
- Stage 2 confirmation: 30ep seed 0 per `task.gates`; Stage 3: 200ep seeds
  [0, 1] per `task.gates` (real-time `stage_config.json` authoritative).
- Mechanism observables to read first: per-boundary `h6_c122_avp` records
  (`avp_applied`, `avp_trunk_steps`, `avp_pair_mse_before`, `avp_mse_s0`,
  `avp_mse_t0`, `avp_mse_s1`, `avp_mse_t1`, `avp_mse_s2`,
  `avp_w_norm_before`, `avp_w_norm_s0..s2`, `avp_w_norm_final`,
  `avp_anchor_mse_before/after`), then per-task terminal deltas and the six
  canonical deltas / coverage.
- Promotion only by Controller gate; stop at the first failed stage; no tuning.

## 8. Manual research requirements

`task.manual_research` is absent in this task (no binding user requirements
this round).

## Candidate card body (marker for Controller)

`C122` (AVP) fixes the C120 closure's optimisation allocation: after the
parent SGD refit it alternates exact routed ridge least-squares solves of the
last `Linear` layer (routed targets `U* = x + (y - x) P_A^{-1}` plus the
quadratic routed support-anchor term) with `R = 2` epochs of clipped SGD on
the nonlinear trunk only, with the last layer frozen at the current solve.
The fit is thereby absorbed by the smooth hidden features instead of a
high-norm linear layer, so the deployed transport map improves on the routed
refit objective without C120's 3-4x weight inflation and old-support
extrapolation damage.  The final adapter is kept only if the routed refit
objective does not exceed the SGD endpoint's (snapshot restore otherwise).
