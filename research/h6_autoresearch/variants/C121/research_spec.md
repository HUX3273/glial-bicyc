# C121 STVP — support-trust-region variable projection of the boundary refit

- **candidate_id**: `C121` (variant_key **A**, `variant_worktrees[0]`)
- **base commit**: `98630fa470593443708fd9c676bf51085263d65a` (= C120 VPL on top of C074 TTFC + harness sync)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: evolve (failed reference C120; sibling C119)

---

## 1. Scientific question and hypothesis

### 1.1 What C120 established and where it broke

C120 (VPL) replaced the last `Linear` layer of the 64 -> 2048 -> 64 boundary
adapter by the exact ridge least-squares solution on the current-task boundary
pairs.  Its 30ep canonical artifact (`evidence/C120/30ep/result.json`) is a
formal `ALGORITHM_GATE_FAILED`:

- P0: `d_A_inc +0.339`, `d_A_last -0.820`, `d_F_last -4.390`, coverage 3/10;
- P3: `d_A_inc +0.883`, `d_A_last +1.960`, `d_F_last -1.680`, coverage 15/20;
- per-task terminal deltas: P0 `[-0.8,-6.3,-2.0,-7.4,-0.9,-2.4,-1.1,+4.9,+4.9,+2.9]`,
  P3 early/mid tasks negative and late tasks strongly positive.

The mechanism was fully active: `vpl_active=1`, `vpl_applied=1`,
`vpl_fallback=0` on both protocols; `vpl_rel_improve` 0.963 (P0) / 0.986 (P3)
(pair MSE 0.658 -> 0.034 and 1.482 -> 0.033); and the last-layer weight norm
grew from 6.52 -> 19.52 (P0) and 6.55 -> 27.92 (P3), i.e. 3-4x.  At 10ep the
same closure passed only through the exploratory Channel B (P3 `d_F_last
-0.12`, coverage 13/20), already worse than the C074 parent on P3 retention.

So the hypothesis "a strictly better fit of the current-task pair MSE gives a
strictly better deployed transport map" is **falsified at 30ep**: the pair
objective is the wrong surrogate for the deployment support.

### 1.2 Root cause identified from the source and the telemetry

1. **Wrong objective under the routing mask.**  The deployed map is
   `A_W(x) = x + (W^T h~(x) - x) P_A` with `P_A = U_new diag(M_A) U_new^T`,
   `M_A in [0.15, 1]` (symmetric PD).  C120 solved the *un-routed* least
   squares `W^T h~ ~ y` and guarded the un-routed MSE, but the refit loss the
   parent minimises is `F.mse_loss(A_g(z_old), z_new)` with the routing mask.
   Because `P_A` has eigenvalues as small as 0.15, the un-routed solution can
   leave a large routed residual on the low-mask modes; it also ignored the
   quadratic support-anchor term `w_supp * MSE(A_g(old_means), affine_teacher)`
   that is part of the H6-AR refit objective.
2. **Unbounded displacement on the deployment support.**  The adapter is fit
   on the current-task pairs `q_t` (`N = 2250` at P3, `4500` at P0) but is
   applied to the stored old-class Gaussians `p_old = (1/C) sum_c N(mu_c,
   Sigma_c)` at the boundary.  The hidden width (2048) is comparable to N at
   P3 and the augmented linear block has `2049 x 64 = 131k` parameters; with
   the tiny scale-free ridge `lam = 1e-3 tr(HH)/d` the solve puts large
   weights on low-variance hidden directions and moves the map on `p_old` far
   away from the SGD endpoint, which is what collapses old-class retention
   (early/mid terminal deltas, `d_F_last -4.39` P0).

### 1.3 Hypothesis (STVP)

The refit is genuinely optimization-limited (C116: +1 refit epoch lifted all
six 10ep deltas), so an exact linear-block closure is valuable — but only if
(i) it optimises the *routed* refit objective (pair MSE + the quadratic routed
support-anchor term), and (ii) its change of the deployed map on the stored
old-class support is bounded by a function-space trust region.  Concretely,
restrict the closure to the proximal spectral family

```
W(nu) = (HH + lam0 I + nu I)^-1 (HY* + nu W0)
      = W0 + V diag((e + lam0)/(e + lam0 + nu)) V^T (W_LS - W0)
```

(`HH, HY*` the routed normal equations, `(V, e)` the eigendecomposition of
HH, `W0` the SGD endpoint) and choose the smallest `nu >= 0` such that the
measured displacement on deterministic quadrature probes of `p_old` satisfies

```
D(W(nu)) = mean_m || A_{W(nu)}(x_m) - A_{W0}(x_m) ||^2  <=  tau^2 * E_tr,
E_tr     = mean_m || A_{W0}(x_m) - x_m ||^2,             tau = 0.25.
```

`nu = 0` recovers the exact routed closure; `nu -> inf` recovers the SGD
endpoint; the spectral filter removes the update from the low-variance hidden
directions that carry the extrapolation error.  The closure is applied only if
the actual routed refit objective (pair + support anchor) does not increase.

### 1.4 Why this is not a repeat of an already-falsified design

- C120 is a single exact ridge LS on the un-routed pair term with no support
  constraint; its failure is precisely the unbounded off-support displacement.
  STVP changes the mathematical mechanism in two independent ways: the
  routed-objective normal equations (including the support-anchor term) and a
  **function-space trust region measured on the deployment support** that
  turns the single exact solve into a constrained spectral-filter family whose
  radius is set by the parent map's own transport amplitude (no tuned
  coefficient beyond the dimensionless fraction 0.25).
- Prior refit-side candidates modified the SGD loop (C057 LR schedule, C116
  epoch cap, C117 momentum carry, C044 iterate averaging), the loss terms
  (C042 loss_ac, C090 SNR penalty, C058/C070 cycle closure, C118 density
  reweighting, C106/C073 pair views).  None constrained a post-loop linear
  closure by its displacement on the stored old-class support; none measured
  the routed objective.
- No candidate in the fingerprint archive (`mechanism_fingerprints.json`,
  keyword scan basis/rank/rotation/fisher/subspace/support/ridge/closure)
  implements a support-measured trust region on a variable-projection solve.

### 1.5 Direction choice

`task.candidate.suggested_direction_clue` (direction D, LEBT routing-basis
dynamics) is `binding: false`.  The evidence of this round (C120 30ep failure
with active telemetry) localises the failure in the boundary transport closure,
not in the routing basis; the direction-D family (C007/C012/C017/C022/C049/
C050/C061/C062/C091/C105) has 10ep failures across the board.  We therefore
choose the closure mechanism and record the clue as not followed.

---

## 2. Mathematical derivation

### 2.1 Routed refit objective as least squares

Let `x = z_old`, `y = z_new`, `h~(x) = [h(x); 1] in R^d`, `d = H + 1 = 2049`,
`W in R^{d x S}` (last layer augmented; `W0` the SGD endpoint).  The deployed
map is `A_W(x) = x + (W^T h~(x) - x) P`.  With row vectors,

```
A_W(x) - y = (W^T h~(x) - x) P - (y - x)
```

Let `V = W^T h~ - x` and `R = y - x`.  Then
`||VP - R||^2 = tr(V P^2 V^T) - 2 tr(V P R^T) + tr(R R^T)`.  Completing the
square with `V* = R P^{-1}` (P symmetric PD):

```
||VP - R||^2 = tr((V - V*) P^2 (V - V*)^T),    V* = (y - x) P^{-1},
```

so the routed pair loss is an ordinary least-squares loss in `W` with the
routed target `U* = x + (y - x) P^{-1}`:

```
min_W  (1/N) sum_i tr((W^T h~_i - U*_i) P^2 (W^T h~_i - U*_i)^T)
grad_W = 2 [ (1/N) sum_i h~_i (W^T h~_i - U*_i) P^2 ]
       = 0   <=>   HH W P^2 = HY* P^2   <=>   HH W = HY*,
```

because `P^2` is invertible.  Adding the routed support-anchor term
`w_supp * (1/C) sum_c ||A_W(mu_c) - t_c||^2` (same algebra with
`U*_c = mu_c + (t_c - mu_c) P^{-1}`) and the ridge `lam0 ||W||^2` gives the
augmented normal equations

```
HH = (1/N) sum_i h~_i h~_i^T + (w_supp/C) sum_c h~_c h~_c^T
HY* = (1/N) sum_i h~_i U*_i^T + (w_supp/C) sum_c h~_c U*_c^T
(HH + lam0 I) W_LS = HY*,   lam0 = ridge_rel * tr(HH) / d,  ridge_rel = 1e-3.
```

### 2.2 Support trust region

Deployment support probes: for each stored old class `c = 1..C` and a fixed
zero-mean Gaussian design `U in R^{K x S}` (private CPU generator, fixed seed
1993; `K = 8`), `x_{c,k} = mu_c + U_k L_c^T` with
`L_c = chol(Sigma_c + (1e-4 mean diag + 1e-8) I)`; `M = C K` probes.  No
images, no labels, no task or protocol input.

```
E_tr = (1/M) sum_m || A_{W0}(x_m) - x_m ||^2          (parent transport energy)
D(W) = (1/M) sum_m || A_W(x_m) - A_{W0}(x_m) ||^2     (closure displacement)
bound = tau^2 E_tr,  tau = 0.25
```

Proximal family: `min_W pair+anchor(W) + nu ||W - W0||_F^2` has the closed-form
solution

```
W(nu) = (HH + lam0 I + nu I)^{-1} (HY* + nu W0)
      = W0 + V diag(f_i(nu)) V^T (W_LS - W0),   f_i(nu) = (e_i + lam0)/(e_i + lam0 + nu),
```

with `HH = V diag(e) V^T`.  Since `0 < f_i(nu) <= 1` decreases monotonically in
`nu` to 0, `D(W(nu))` is continuous and non-increasing in `nu`, with
`D(W(0)) = D(W_LS)` and `lim_{nu->inf} D = 0`; the smallest `nu* >= 0` with
`D(W(nu*)) <= bound` exists and is found by bisection (no eigh at all when
`D(W_LS) <= bound`, where `nu* = 0` and STVP reduces to the exact routed
closure).  The filter is a spectral trust region: well-determined directions
(`e_i >> nu`) take the LS update, low-variance directions (`e_i << nu`) keep
the SGD value.

### 2.3 Guards and invariants

- Monotone guard on the *actual routed* objective
  `obj = pair_mse + w_supp * anchor_mse` measured directly on the pairs and
  centres: apply `W(nu*)` only if `obj_after <= obj_before + 1e-12 max(1,
  obj_before)`; otherwise keep the SGD endpoint (`non_monotone_rejected`).
- Only the last `Linear` layer can change; trunk, SGD trajectory, epochs,
  LR/momentum, clipping, masks, QMC state write and readout untouched.
- Float64 accumulation/eigendecomposition/solve; deterministic probes and
  passes (`shuffle=False, drop_last=False, num_workers=0`); fail-closed on
  unsupported architecture, empty data, non-finite statistics/solution/MSE.

### 2.4 Expected magnitude and sign

- If `D(W_LS) <= 0.25^2 E_tr`, STVP equals the routed exact closure (nu = 0).
- Otherwise nu > 0, `support_disp_rel = sqrt(D/E_tr) <= tau`, and
  `w_norm_after` stays closer to `w_norm_before` than C120's 3-4x inflation.
- The pair-MSE improvement is smaller than C120's 96-99% but the deployed
  map's change on old support is bounded by 25% of its own transport
  amplitude, which is the quantity that C120's 30ep failure showed to be
  unbounded.  Retention (`d_F_last`, terminal coverage on early/mid tasks) is
  expected to stay at or above the C074 level while keeping a positive part of
  the refit optimisation gain (C116 evidence).

---

## 3. Mechanism path and code mapping

| Step | File | Symbol / insertion point | Change |
|---|---|---|---|
| 1 | `src/approach/h6_c121_stvp.py` (new) | `flag_enabled`, `trust_rel`, `last_linear`, `accumulate_objective_equations`, `combine_equations`, `solve_ridge`, `routed_objective`, `build_support_probes`, `support_geometry`, `trust_region_solve`, `apply_last_layer`, `support_trust_close_last_layer`, `telemetry_record` | routed normal equations + support trust-region spectral closure + fail-closed guards |
| 2 | `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_support_trust_varpro` (default False), `varpro_trust_rel` (default 0.25), appended last | config flags |
| 3 | `src/approach/glia61/config.py` | `candidate_h6_config("H6-AR")` | `use_support_trust_varpro=True`, `varpro_trust_rel=0.25` |
| 4 | `src/approach/bicyc_lebt.py` | after the refit loop, before `adapter.eval()`, in both `_adapt_unrouted_quadrature` (P = None, unwrapped adapter) and `_adapt_routed` (P = `ctl.P_A`, wrapped `A_g`); STVP branch precedes the C120 branch (`if stvp: ... elif vpl: ...`) | calls `support_trust_close_last_layer(...)`, stores stats, emits `h6_c121_stvp` via `_apg_emit` |
| 5 | `tests/test_h6_c121_stvp.py` (new) | T1-T8 | CPU contract tests |

Not touched: refit loop, loss terms, epochs, optimizer/LR/momentum, warm
start, `P_A` construction, QMC state write, LEBT/APG masks, readout, protected
files.

## 4. Invariants

- Flag off (legacy / non-H6-AR / `GLIA_H6_STVP=0`): no extra pass, no
  parameter touched, parent arithmetic bit-for-bit.
- Flag on: only the last `Linear` layer weights/bias can change; routed refit
  objective non-increasing; realised support displacement `<= tau * sqrt(E_tr)`
  when `E_tr > 0`; deterministic; fail-closed.
- No task index, protocol literal, class-count literal or tuned protocol
  parameter enters: the trust radius is a dimensionless fraction and the
  probes depend only on stored Gaussians and a fixed private seed.

## 5. Verification contract (CPU, independent server copy)

- **T1** flag exists only on H6-AR; `GLIA_H6_STVP=0` disables; default / None
  / other variants False; `varpro_trust_rel == 0.25`.
- **T2** `accumulate_objective_equations` + `combine_equations` equal the
  explicit float64 normal equations of the routed objective (pair + routed
  support anchor) built from `U* = x + (y - x) P^{-1}`.
- **T3** the routed ridge solution minimises the actual routed objective and
  is strictly better than the un-routed (C120) solution when `P != I`.
- **T4** trust region binds: `nu > 0`, `support_disp_rel <= tau` (+1e-4),
  unconstrained displacement > tau, routed objective non-increasing, weights
  changed.
- **T5** unconstrained limit: huge `tau` -> `nu = 0`, `filter_rank = d`, and
  the last layer equals the explicit routed ridge least-squares solution.
- **T6** determinism of the closure and of the probe design (zero-mean probes
  per class).
- **T7** fail-closed paths (unsupported arch, non-finite features, empty data)
  leave the adapter untouched with `fallback=1`; missing stored statistics
  skip the trust region (probes = 0) without failing.
- **T8** telemetry record fields and source wiring (two call sites, STVP
  dispatched before C120, config flag on H6-AR only, declaration, event name).

## 6. Falsification conditions

1. **Inert / miswired**: `stvp_active == 0` or `stvp_applied == 0` on every
   cell; or `stvp_probes == 0` on every boundary; or the flag-off path differs
   from parent.
2. **No effect**: active with `stvp_nu == 0` on every boundary (constraint
   never binds, i.e. the exact closure already moves the support by less than
   `tau`) and 10ep canonical vector identical to C074/C120 within rounding.
3. **Harmful**: any of the six 10ep signed deltas <= 0, or coverage P0 < 8/10
   or P3 < 16/20 with active telemetry.
4. **Support damage**: `stvp_support_disp_rel` respects the bound but old-class
   retention still degrades (`d_F_last` below C074) — the trust radius is not
   the binding channel; or 30ep `d_A_last`/`d_A_inc` turns negative while 10ep
   passed.
5. **Routed-target claim falsified**: `stvp_pair_mse_after` is not below the
   un-routed C120 pair MSE under the same mask (the routed-target algebra
   would be wrong).

## 7. Experimental plan (Controller-owned)

- Stage 1 screening: 10ep, seed 0, P0 and P3, matched frozen B0-H6WEIGHT,
  live `task.gates` (v4 dual-channel: six signed deltas > 0 and terminal
  coverage >= 8/10 P0, >= 16/20 P3).
- Stage 2 confirmation: 30ep seed 0 per `task.gates`; Stage 3: 200ep seeds
  [0, 1] per `task.gates` (real-time `stage_config.json` authoritative).
- Mechanism observables to read first: per-boundary `h6_c121_stvp` records
  (`stvp_applied`, `stvp_nu`, `stvp_filter_rank`, `stvp_filter_dof`,
  `stvp_support_disp_rel`, `stvp_support_disp_rel_unconstrained`, `stvp_etr`,
  `stvp_pair_mse_before/after`, `stvp_anchor_mse_before/after`,
  `stvp_w_norm_before/after`), then per-task terminal deltas and the six
  canonical deltas / coverage.
- Promotion only by Controller gate; stop at the first failed stage; no tuning.

## 8. Manual research requirements

`task.manual_research` is absent in this task (no binding user requirements
this round).

## Candidate card body (marker for Controller)

`C121` (STVP) repairs the C120 variable-projection closure at its root cause:
the closure is solved on the *routed* refit objective (pair MSE plus the
quadratic routed support-anchor term, routed targets `U* = x + (y - x) P_A^{-1}`)
and constrained to a function-space trust region measured on deterministic
quadrature probes of the stored old-class Gaussians: the smallest proximal
weight `nu >= 0` keeps the closure's displacement of the deployed map on that
support below `tau = 0.25` times the parent map's own transport amplitude,
turning the exact solve into a spectral-filter family that leaves
low-variance hidden directions at the SGD endpoint.  The routed refit
objective is never increased (monotone guard); trunk, pairs, epochs,
optimizer, masks, state write and readout are unchanged.
