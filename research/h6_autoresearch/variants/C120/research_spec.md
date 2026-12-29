# C120 — VPL: Variable-Projection last-layer closure of the boundary refit

- **candidate_id**: `C120` (variant_key **B**, `variant_worktrees[1]`)
- **base commit**: `419a499dfd09fdccf301caedefb2c968421d1193` (= C074 `3e2b5361` + harness `77ef5870b58a`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: evolve (nominal failed reference C117; sibling C118; both are
  Controller-side EXPERIMENT_INCOMPLETE identity/plumbing faults — see §2)

---

## 1. Scientific question and hypothesis

### 1.1 The unresolved fact: the boundary transport refit is optimization-limited

At every task boundary the deployed transport map `A_g` (a 64 -> 2048 -> 64
GELU MLP, ~131k parameters, wrapped as `x + (mlp(x) - x) P_A`) is refit on the
current-task pairs `(z_old(x), z_new(x))` for `nepochs // 2` epochs of clipped
SGD (lr 0.01, momentum 0.9, wd 5e-4, milestones (30,60,90)):

```
L_refit(theta) = mean_i || A_theta(z_old_i) - z_new_i ||^2
               + w_supp * support_anchor_loss(A_theta, old_means, W, b)
               + alpha * loss_ac(A_theta(z_old_i))
```

At 10ep the refit has only 45 (P3: 9 batches x 5 epochs) or 95 (P0: 19 x 5)
clipped-SGD steps; the LR milestones never fire at 10/30ep.  C116 (HIBR,
raw 10ep STAGE_PASSED, verify/a2bf6297db95) changed the epoch cap 5 -> 6 and
improved **all six** 10ep signed deltas (P0 `+0.767/+1.990/+1.740` ->
`+0.9995/+2.0400/+1.8600`; P3 `+0.924/+1.780/+0.680` ->
`+1.0157/+1.8700/+0.7700`) while its plateau rule never fired
(`c116_refit_stopped_early=0`).  This is direct evidence that the refit is
**optimization-limited** at the fixed step budget: more effective optimization
of the same objective improves the deployed transport map.

### 1.2 Hypothesis (VPL)

The adapter's output layer is **linear** in its hidden features
`h = trunk(z_old)`.  Given the hidden features produced by the SGD-trained
trunk, the pair-MSE part of the refit objective is a convex quadratic whose
exact minimizer is a ridge least-squares (variable-projection, Golub-Pereyra)
solution.  Replacing the SGD-endpoint output layer by this exact solution -
computed in float64 from one deterministic streamed pass of normal equations
over the boundary pairs, with a scale-free ridge and a monotone guard -
attains the exact least-squares optimum of the linear part of the refit in
zero extra optimizer steps, without changing the trunk, the pairs, the epochs,
the LR/momentum, the masks, the state write or the readout.

```
min_{W,b}  (1/N) sum_i || W h_i + b - y_i ||^2 + lam ||W||_F^2
[HH + lam I] W_aug = HY,     HH = sum_i [h_i;1][h_i;1]^T,  HY = sum_i [h_i;1] y_i^T
lam = ridge_rel * trace(HH) / (H + 1),   ridge_rel = 1e-3 (scale-free)
```

**Why this is not a variant of an already-falsified family.**  No candidate in
C001-C118 modified the *optimization structure* of the boundary refit:
C116 changed the epoch cap, C057 the LR schedule, C117 the momentum carry,
C044 a Polyak tail average, C042/C090/C118 the loss terms/weights, C069/C084/
C070/C038/C028/C031 the state write or added penalties, C073/C106 the pair
views.  VPL is a closed-form **variable-projection** step: it eliminates the
linear block analytically (exact least-squares optimum given the nonlinear
block) and is a distinct mathematical mechanism (normal equations / ridge
solve) from all of them, with its own observables (refit pair-MSE before vs
after the closure, `delta_w_norm`, ridge value, rejection/fallback rate).

**Cross-protocol argument.**  The closure uses only the boundary training
pairs, the adapter's own architecture and a scale-free relative ridge; no task
index, protocol literal, class count or tuned constant enters.  It adapts
automatically to the protocol's step budget: where SGD under-fits most (P3:
45 steps, 9 batches per epoch), the exact linear solve recovers the
remaining linear-layer error; where the SGD endpoint is already near optimal,
`mse_after <= mse_before` is checked and the step is skipped (monotone guard),
so it cannot hurt the refit objective on the pairs.

---

## 2. Historical evidence basis and §5B failure-class forensics

### 2.1 C117 / C118 are Controller-side EXPERIMENT_INCOMPLETE failures, not Gate verdicts

- **C117 (AMOC, sha `de910c71261112facf23df2005eb93f4ed865781`)**:
  `reports/verify_10ep_C117.log` contains attempts 1 and 17 only, both
  `[h6_verify] ERROR: working tree is not clean; refusing to measure
  uncommitted source`.  No `verify/de910c712611/` artifact; no candidate
  Python traceback; zero training steps.  Classification (§5B):
  **infrastructure / identity-plumbing fault**; AMOC hypothesis untested.
- **C118 (CSWR, sha `1ce95caf2ad88bc9982a4bdde00fe79f5f979dca`)**:
  attempts 1-3 rejected by the same dirty guard; attempts 4-5 ran 10ep on
  head `6d4909b98b80ee63e42c446edb8394108d9aca75` (= C118 candidate commit
  `b035a0aa` + harness-sync commits `954b2af7`, `6d4909b9`; empty algorithm
  diff to `1ce95caf` in `src/approach`, `fsccl74`, `tests`, `research`);
  attempts 6-12 reused the cached artifact.  Raw canonical result: P0
  `+0.4544/+1.290/+1.490` cov 7/10; P3 `+0.0364/+0.280/-2.870` cov 12/20,
  `gate_verdict ALGORITHM_GATE_FAILED`.  Controller record is
  `EXPERIMENT_INCOMPLETE (gate=None)` because the artifact identity hash does
  not match the Controller-expected identity for `1ce95caf`.  Interpretation:
  formal verdict = identity-plumbing fault; the raw artifact for the same
  algorithm code indicates CSWR density-ratio reweighting of the refit pairs
  damaged P3 retention (F_last -2.87 vs parent +0.68; coverage 12/20 vs 16/20).

### 2.2 Facts used for the design

- C074 parent 10ep (verify/3e2b536147e6): P0 8/10 `+0.7666/+1.9900/+1.7400`;
  P3 16/20 `+0.9240/+1.7800/+0.6800`; 30ep P0 `+1.198/+1.360/-0.230` cov 7/10,
  P3 `+1.192/+2.410/+0.520` cov 14/20; 200ep P0 cov 6/10, P3 9-10/20.
- C116 raw 10ep STAGE_PASSED (`a2bf6297db95`): +1 refit epoch, all six deltas
  up, plateau rule never fired -> refit is optimization-limited.
- Source facts (base `419a499d`): `bicyc.py:_build_mlp` =
  `Sequential(Linear(S, 32*S), GELU, Linear(32*S, S))` (S = 64 -> hidden
  2048); `bicyc_lebt._adapt_unrouted_quadrature` and `_adapt_routed` both
  create `adapter = self._build_mlp()`, warm-start from `adapter_module`,
  build `optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())`
  (SGD lr 0.01, momentum 0.9, wd 5e-4, MultiStepLR milestones (30,60,90)),
  run `for epoch in range(self.nepochs // 2)` with
  `loss = F.mse_loss(A_g(z_old), z_new) + support_weight *
  support_anchor_loss(...) + alpha * loss_ac(...)`, clip grad norm 1.0, then
  `adapter.eval()` and the QMC state write.
- Batches per epoch at 10ep: P0 19 (5000 images), P3 9 (2500 images); refit
  steps 95 / 45 per boundary; 9 / 19 boundaries.
- Related failures (state.json): C057 fractional refit LR milestones
  catastrophic; C044 Polyak refit tail EMA failed (P3 d_F_last -2.92); C042
  loss_ac removal from refit 7/10, 15/20; C090 refit SNR penalty 14/20; C118
  refit density reweighting raw P3 F_last -2.87; C116 epoch cap is the only
  refit-side change that passed 10ep.

### 2.3 Novelty check (7-field mechanism fingerprint)

- C116 (epoch cap) / C057 (LR schedule) / C117 (momentum carry) / C044
  (iterate averaging): change *how many* SGD steps or *which SGD state* is
  used.  VPL changes *what optimizer* closes the linear output block: an
  exact normal-equation solve, zero extra steps.
- C042 / C090 / C118 / C069 / C070 / C038 / C028 / C031 / C084: change the
  refit loss terms, sample weights, penalties or the state write.  VPL leaves
  the SGD refit loop and all loss terms untouched and adds one post-loop
  closed-form solve on the output layer.
- C068 (identity-structured init): changes initialization, not the solution.
- No candidate in C001-C118 solves the last-layer least-squares / variable
  projection problem of the refit adapter.

---

## 3. Mathematical derivation

### 3.1 Adapter decomposition

`A(z) = W_2 G(W_1 z + b_1) + b_2`, with `h(z) = G(W_1 z + b_1) in R^H`
(`H = 2048`), `W_2 in R^{S x H}`, `b_2 in R^S`.  For fixed trunk `(W_1, b_1)`
the pair-MSE

```
R(W_2, b_2) = (1/N) sum_{i=1}^N || W_2 h_i + b_2 - y_i ||^2
```

is a convex quadratic in `theta_lin = (W_2, b_2)`.

### 3.2 Augmented normal equations

Let `ha_i = [h_i; 1] in R^{H+1}`, `W_aug = [W_2^T; b_2^T] in R^{(H+1) x S}`
(so `W_2 h_i + b_2 = W_aug^T ha_i`).  Then

```
HH = sum_i ha_i ha_i^T in R^{(H+1)x(H+1)},   HY = sum_i ha_i y_i^T in R^{(H+1)xS}
sum_i || W_aug^T ha_i - y_i ||^2 = tr(W_aug^T HH W_aug) - 2 tr(W_aug^T HY) + sum_i ||y_i||^2
```

With the scale-free ridge `lam = ridge_rel * trace(HH) / (H+1)`
(`ridge_rel = 1e-3`), the unique minimizer solves

```
(HH + lam I) W_aug = HY
```

The pair-MSE is evaluated exactly from the same sufficient statistics:
`MSE(W) = [tr(W^T HH W) - 2 tr(W^T HY) + sum_i ||y_i||^2] / (N S)`; the
pre-closure MSE uses `pp = sum ||pred_old||^2`, `yp = sum <pred_old, y>`.

### 3.3 Monotone guard and invariants

- The solution is applied in place to the adapter's last `Linear` layer only
  if `MSE_after <= MSE_before` (tolerance `1e-12 * max(1, MSE_before)`);
  otherwise the SGD endpoint is kept (`reason = non_monotone_rejected`,
  `fallback = 1`).  Hence VPL can never increase the refit pair-MSE on the
  boundary pairs it is solved on.
- Only the *linear* block is eliminated: the trunk features, the SGD
  trajectory of the trunk, the loss terms used during SGD, the epochs, the
  LR/momentum, the gradient clipping, the routing mask `P_A` (applied by the
  wrapper, not by the adapter), the state write (QMC closure on `A_g`), the
  readout and every hyper-parameter are unchanged.
- Float64 accumulation and solve; one deterministic pass (`shuffle=False,
  drop_last=False, num_workers=0`); no RNG; no new parameter; no task index,
  protocol literal or class-count dependence.
- Degenerate inputs fail closed: unsupported architecture (not
  `Sequential(... Linear)`), empty data, non-finite statistics or solution,
  non-finite MSE, or a non-monotone step leave the adapter untouched with
  `fallback = 1` and a `reason`.

### 3.4 Expected magnitude and sign

The closure removes exactly the linear-layer residual that 45/95 clipped-SGD
steps leave on the 2500/5000 boundary pairs.  If the SGD endpoint is already
near the ridge optimum, `vpl_rel_improve` is small and the metrics stay at the
C074 reference (inert-but-harmless); if the refit is optimization-limited (the
C116 evidence), `vpl_rel_improve > 0` on every boundary and the deployed
`A_g` is a strictly better fit to the same objective, which is expected to
improve the transported old-class prototypes uniformly on both protocols.

---

## 4. Mechanism path and code mapping

| Step | File | Symbol / insertion point | Change |
|---|---|---|---|
| 1 | `src/approach/h6_c120_vpl.py` (new) | `flag_enabled`, `last_linear`, `accumulate_normal_equations`, `solve_ridge_last_layer`, `mse_from_normal_equations`, `mse_before`, `apply_last_layer`, `varpro_close_last_layer`, `telemetry_record` | pure float64 variable-projection closure + fail-closed guards |
| 2 | `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_refit_last_layer_varpro` (appended last, default False) | config flag |
| 3 | `src/approach/glia61/config.py` | `candidate_h6_config("H6-AR")` | flag = True on H6-AR only |
| 4 | `src/approach/bicyc_lebt.py` | after the refit loop and before `adapter.eval()` in both `_adapt_unrouted_quadrature` (t < 5) and `_adapt_routed` (t >= 5) | when flag on: `varpro_close_last_layer(adapter, self.old_model, self.model, trn_loader, self.device)`, store stats, emit `h6_c120_vpl` via `_apg_emit` when present; flag off -> parent untouched |
| 5 | `tests/test_h6_c120_vpl.py` (new) | V1-V8 | CPU contract tests |

Not touched: refit loop, loss terms, epochs, optimizer/LR/momentum, warm
start, `P_A` wrapper, QMC state write, LEBT/APG masks, readout, protected files.

## 5. Invariants

- Flag off (default, legacy / any non-H6-AR variant, `GLIA_H6_VPL=0`): no
  extra pass, no parameter touched, parent arithmetic bit-for-bit.
- Flag on: only the last `Linear` layer weights/bias can change; the trunk
  parameters, the adapter's other buffers and all other modules are untouched;
  `MSE_after <= MSE_before` on the same pairs; deterministic (no RNG).
- Fail-closed on unsupported architecture / empty data / non-finite values /
  non-monotone step.

## 6. Verification contract (CPU, independent server copy)

- **V1** flag exists only on H6-AR; `GLIA_H6_VPL=0` disables; default / None /
  other variants report False.
- **V2** `accumulate_normal_equations` equals the explicit float64 normal
  equations from concatenated hidden features; `mse_before` equals the direct
  pair-MSE of the current last layer.
- **V3** `solve_ridge_last_layer` matches the explicit ridge closed form and
  the scale-free ridge formula.
- **V4** `mse_from_normal_equations` equals the direct pair-MSE of the
  solution.
- **V5** `varpro_close_last_layer` on synthetic pairs: `applied=1`,
  `mse_after <= mse_before`, positive `rel_improve`, weights changed,
  deterministic across two identical runs, telemetry fields.
- **V6** fail-closed paths (unsupported arch, non-finite features, empty
  dataset) leave the adapter untouched with `fallback=1`.
- **V7** telemetry record fields.
- **V8** source wiring: two call sites in `bicyc_lebt.py` under
  `flag_enabled`, flag enabled on H6-AR only, field declared in
  `h6_invariant_ops.py`.

## 7. Falsification conditions

1. **Inert / miswired**: `vpl_active == 0` or `vpl_applied == 0` on every
   cell/boundary (e.g. rejected by the monotone guard or fallback); or the
   flag-off path differs from parent.
2. **No measurable effect**: telemetry active with `vpl_rel_improve ~ 0`
   (SGD endpoint already at the ridge optimum) and 10ep canonical vector
   identical to C074 within rounding.
3. **Harmful**: any of the six 10ep signed deltas <= 0, or coverage P0 < 8/10,
   or P3 < 16/20, or the LEBT-active thin cells deteriorate relative to C074
   with active telemetry.
4. **Extrapolation damage**: the refit pair-MSE drops but old-class retention
   (`d_F_last` / P3 t8, t13) deteriorates relative to C074, i.e. lower
   in-distribution refit error overfits the current-task pairs.

## 8. Experimental plan (Controller-owned)

- Stage 1 screening: 10ep, seed 0, P0 and P3, matched frozen B0-H6WEIGHT,
  live `task.gates` (v4 dual-channel: six signed deltas > 0 and terminal
  coverage >= 8/10 P0, >= 16/20 P3).
- Stage 2 confirmation: 30ep seed 0 per `task.gates`; Stage 3: 200ep seeds
  [0, 1] per `task.gates` (real-time `stage_config.json` authoritative).
- Mechanism observables to read first: per-boundary `h6_c120_vpl` records
  (`vpl_applied`, `vpl_fallback`, `vpl_reason`, `vpl_mse_before`,
  `vpl_mse_after`, `vpl_rel_improve`, `vpl_delta_w_norm`, `vpl_ridge`), then
  per-task terminal deltas and the six canonical deltas / coverage.
- Promotion only by Controller gate; stop at the first failed stage; no tuning.

## 9. Manual research requirements

`task.manual_research` is absent in this task (no binding user requirements
this round); the Worker's own `task.user_requirements` is also absent.

## Candidate card body (marker for Controller)

`C120` (VPL) exploits the fact that the boundary refit adapter's output layer
is linear in its hidden features: after the fixed-budget clipped-SGD refit,
the last `Linear` layer is replaced by the exact ridge least-squares
(variable-projection) solution in float64 from one deterministic streamed pass
of normal equations over the boundary pairs, applied only if the pair-MSE on
the same pairs does not increase.  It targets the optimization limit of the
refit evidenced by C116 (+1 epoch improved all six deltas) with an exact
linear-block solve instead of more steps; trunk, losses, epochs, optimizer,
masks, state write and readout are unchanged.
