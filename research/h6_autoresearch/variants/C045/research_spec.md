# C045 — Research Spec: Bypass-Decoupled New-to-Old Spectral Distillation (BDS)

## 0. Problem, bottleneck and candidate placement

H6-AR (parent C015, sha `7dfec3241f23…`, base `worktree_base_sha = 90a07eeb820b…`)
passes 10ep seed0 with razor-thin margins: P0 `d_A_last=+1.44 / d_A_inc=+0.469 /
d_F_last=+1.73`, coverage exactly **8/10**; P3 `+1.94 / +0.909 / +0.74`, coverage
exactly **16/20** — and then collapses at 30ep (P0 5/10, `d_F_last=-0.43`; P3 13/20).
Five children (C041 XPAS acquisition potential, C042 loss_ac deletion, C043
pooled correlation shapes, C044 adapter EMA) all failed the 10ep gate by one
covered task on each protocol (P0 7/10, P3 12–15/20) despite six positive
aggregate deltas. The recurring evidence pattern, recomputed from the immutable
`acc_tag_matrix.json` files of C015/C041–C044 against matched B0, is:

1. **Newest-task acquisition deficit with zero forgetting.** On both protocols
   the last task (P0 t9, P3 t19) has `forgetting = 0` yet its terminal and peak
   deltas are negative (C015 P0 t9 `-2.0`, P3 t19 `-2.6`; every child is
   `-1.7…-3.2`). It is a peak/acquisition deficit, not retention loss.
2. **LEBT activation coincides with acquisition degradation.** `GLIA_LEBT_START_TASK=5`
   applies to *both* protocols, so on P3 LEBT activates with only 25 old classes
   and APG with 30 (P0: 50/60). P0 `diag` delta vs B0 is `≈-0.4…-0.8` for t0–t4
   and drops to `-1.2` at t5 (first routed boundary); P3 t10 `diag=-2.8`,
   t14 `diag=-4.2` are negative at introduction.
3. **No candidate has ever modified the autograd of the new→old distillation
   map.** The intervened objects across C016–C044 were: APG state (K, activity,
   support weights, projectors, blends), LEBT basis statistics, QMC cloud
   moments/closure, adapter fitting objective/weights/optimizer, and readout
   buffers — none touched the Jacobian of `D_g` w.r.t. backbone features.

This candidate intervenes exactly at that untouched point: the *feature-gradient
path* of the new-to-old spectral distillation target, without changing any loss
value, any adapter/distiller-parameter gradient, any state, or the readout.

## 1. Source-level reading (exact code, no black box)

`src/approach/bicyc_lebt.py::Appr._distill_routed(t, base_loss, features, distiller, adapter, images)`:

```
ctl = self._lebt
D_g = ctl.wrap(distiller, "D")      # LEBTSpectralTransport(distiller, ctl.P_D)
A_g = ctl.wrap(adapter,  "A")
z_old_hat = D_g(z_new)              # <= only occurrence feeding KD grad into z_new
z_new_hat = A_g(z_old)
...
L_old2new = MSE(A_g(z_old), z_new.detach())      # adapter only, z_new detached
L_cycle_new = ((A_g(z_old_hat.detach()) - z_new.detach()) @ U_new)^2 W_cyc_new
L_cycle_old = ((D_g(z_new_hat.detach()) - z_old.detach()) @ U_old)^2 W_cyc
L_pair      = pair(z_new.detach(), z_new_hat) + pair(z_old.detach(), z_old_hat)
L_new2old   = MSE(z_old_hat, z_old)               # THE only non-detached z_new path
kd = lam_bi (L_new2old + L_old2new) + lambda_cycle (...) + lambda_pair L_pair
```

Every other term detaching `z_new`. Therefore, for `t >= GLIA_LEBT_START_TASK`,
the **only** way LEBT's distillation route injects gradient into backbone
features is through `L_new2old = MSE(D_g(z_new), z_old)`, where
`z_old = self.old_model(images)` is the *frozen pre-task backbone's features on
the current task's images* — a cross-frame quantity.

`LEBTSpectralTransport` (src/approach/lebt_controller.py) is a residual wrapper:

```
forward(x) = x + (net(x) - x) @ P
```

so `D_g(z_new) = z_new + (D(z_new) - z_new) P_D`, and its Jacobian is

```
J(z_new) = (I - P_D) + J_D(z_new) P_D
```

`P_D` is built in `LEBTController.build`: with `ecaf_fisher_mode=1` it is
`fisher_d_operator(U_F, S, floor_D) = 0.15 I + 0.85 U_F U_F^T`; otherwise
`P_D = (U_old * M_D) U_old^T` with `M_D = 0.15 + 0.85·core + 0.55·bridge`.
Either way its eigenvalues lie in **[0.15, 1.0]**, so `(I - P_D)` has eigenvalues
in [0, 0.85] on 52–62 of the 64 feature directions.

## 2. Core scientific hypothesis (falsifiable)

**H-A1 (bypass-pull hypothesis).** In the routed new→old distillation target
`L_new2old = MSE(D_g(z_new), z_old)`, the non-parametric identity-bypass term
`(I - P_D)` of the `LEBTSpectralTransport` Jacobian injects a direct Euclidean
pull of current-task backbone features `z_new` toward the frozen old backbone's
features `z_old = old_model(images)` on the same current-task inputs, in
directions outside the high-mask old spectral subspace and independently of how
well the learned `distiller` map actually reconstructs `z_old`. This cross-frame
hardwired regression suppresses the backbone's ability to separate new-class
features from old-class structure, producing (a) new-task acquisition deficits
(zero forgetting, negative last-task/`diag` deltas on both protocols) and (b) a
weak-tail pattern that mixes peak deficits with later forgetting on P3 mid-chain
tasks. Removing only the bypass Jacobian term — while keeping forward loss
values, the distiller-parameter gradient and every other loss term bit-identical —
leaves features free to deform where the learned map `D` does not constrain them,
lifting thin-task coverage on both protocols and shortening the acquisition
penalty that accumulates along the chain.

**Why this is a genuinely different causal explanation (vs all 46 history).**
- vs C041 (XPAS angular repulsion): A adds no loss to the backbone and changes no
  loss target; it only removes a non-parametric gradient component of an
  existing loss. No new feature penalty is introduced.
- vs C042 (removing `loss_ac` from adapter fitting): A does not touch adapter
  fitting, adapter gradients, or the anti-collapse term; adapter and distiller
  parameter gradients are verified bit-identical.
- vs C043/C036/C016/C019/C021/C026/C028/C031/C032/C033/C038/C039 (covariance/QMC-
  cloud/Jacobian-closure mechanisms): A does not touch `self.covs`,
  `self.covs_raw`, QMC cloud generation, C_slow, or readout precision matrices;
  it modifies the autograd Jacobian of the `D_g` map w.r.t. `z_new`.
- vs C034 (per-sample TCP projection at the `features_cls` boundary): A acts
  inside `L_new2old` on the distillation transport map, not on the CE/AC feature
  gradients or on any per-sample conflict projection.
- vs C037/C020/C025 (optimizer/curvature/momentum continuity): A leaves the
  adapter/optimizer pipeline untouched and changes no parameter trajectory —
  it changes *which* feature-gradient component is routed to the backbone.

## 3. Mathematical derivation

Notation: `z ∈ R^B×S` features, `x = z_new`, `θ_D` distiller parameters,
`P = P_D ∈ R^{S×S}` symmetric PSD with eigenvalues in [floor, 1],
`L(x) = MSE(D_g(x), z_old)` with `D_g(x) = x + (D(x) − x)P`.

**3.1 Forward invariance.** Define the bypass-detached map
`D_g^{bd}(x) = sg(x) + (D(x) − sg(x))P`, where `sg` is stop-gradient. Since
`sg(x)` has exactly the same float32 values as `x`,
`D_g^{bd}(x) = D_g(x)` element-wise (bit-identical forward evaluation, and
`L^{bd}(x) = L(x)` exactly). The forward trajectory of `D_g` used for cycle/
relation losses is unchanged because every other consumer of `z_old_hat`
detaches it (`z_old_hat.detach()` in `L_cycle_new`), and the adapter target
`L_old2new` never involved `z_new`'s gradient.

**3.2 Parameter-gradient invariance.**
`∂D_g^{bd}/∂θ_D = (∂D/∂θ_D) P = ∂D_g/∂θ_D` exactly: both `x − xP` terms are
constant w.r.t. `θ_D`. Hence every distiller-parameter gradient contributed by
`L_new2old` (and, through the identical forward value, by the metric/KL
branches that would consume `z_old_hat` in other variants) is unchanged.

**3.3 Feature-gradient change (exact).** With
`e = D_g(z_new) − z_old` (row-vector batch) and `∇_x L = (2/(B·S)) e J^T`,
`J_parent = (I − P) + J_D P`, `J_bd = J_D P`, so

```
∇_x L_parent − ∇_x L_bd = (2/(B·S)) · e · (I − P)^T
```

The removed term is exactly the non-parametric identity-bypass component of the
feature gradient; the learned-map component `(2/(B·S)) e J_D^T P` is preserved.
By construction, when `P = I` the removed term is identically zero (the map is
`D(x)` itself) — a built-in falsifying boundary condition.

**3.4 Effect on the acquisition channel.** At a routed boundary, the backbone
gradient becomes `P_ce^T g_plastic + λ_bi ∇_x L^{bd}` with
`∇_x L^{bd} = (2λ_bi/(B·S)) e J_D^T P`. The CE plastic channel is untouched; the
KD channel now pulls `z_new` only along directions where the learned map `D`
has local non-trivial Jacobian projected through `P_D`, instead of pulling
`z_new` Euclideanly toward `z_old` everywhere `P_D` is closed. For current-task
images whose new-class features genuinely differ from `z_old`, this removes a
suppression on feature deformation while keeping the learned-map anchor that
trains `D` to reconstruct the old representation where it matters.

**3.5 Cross-protocol/long-horizon stability.** The rule is stateless and
protocol-generic: it changes a Jacobian identity that holds identically on P0
and P3, at every boundary where LEBT is active, for every budget (10/30/200ep)
and every seed. No coefficient, threshold, task index, protocol label, seed,
epoch window, or future information enters. The 30ep/200ep expectation is that
the reduced acquisition suppression scales with the number of routed boundaries
(9 on P0, 19 on P3), which is exactly the axis that made P3's covariance/transport
growth (6.1× vs 2.2× trace inflation at 30ep) larger than P0's.

## 4. Mechanism design (implementation)

- `src/approach/h6_invariant_ops.py`: pure operator
  `bypass_detached_residual_map(net_out, x, P)` returning
  `x.detach() + (net_out − x.detach()) @ P` with shape/finiteness validation.
  New inert-by-default config field
  `use_bypass_detached_d_transport: bool = False`.
- `src/approach/glia61/config.py`: enabled with value `True` **only** in the
  `H6-AR` entry of `candidate_h6_config` (other variants, C003/PGQ/QMC-GC and
  legacy remain bit-identical; `FROZEN_H6_EFF` hash `2d93f81d…` and
  `run_config_hash` are untouched).
- `src/approach/bicyc_lebt.py::Appr`:
  - `_c045_bds_enabled(ctl)`: flag from `self._h6_cfg` (fallback
    `self._h6_hooks.cfg`) plus `ctl.P_D is not None` and grad-enabled context.
  - `_c045_d_transport_map(ctl, D_g, distiller, z_new)`: returns
    `(z_old_hat, active)`; when disabled returns exact parent `D_g(z_new)`;
    when enabled computes `bypass_detached_residual_map(distiller(z_new),
    z_new, ctl.P_D)` (single `distiller` forward pass — no extra cost, forward
    value identical to `D_g(z_new)`).
  - `_c045_record_bds_batch(...)`: accumulates per-batch exact removed-gradient
    norm `||(2/(B·S)) e (I−P_D)^T||`, residual RMS and MSE.
  - `post_train_process` override: calls `super().post_train_process(t,
    trn_loader)` then flushes one `c045_bds_new2old_bypass_detach` telemetry
    record (via `self._apg_emit` → `diag/apg_s<seed>.jsonl`, one of the four
    official `diag_counts` channels) and resets the task accumulator.
- `_distill_routed` integration: `z_old_hat` is now produced by
  `_c045_d_transport_map`, so the single assignment change makes every consumer
  of `z_old_hat` (`L_new2old`, `L_pair`, the detached cycle term) receive the
  bypass-detached graph while keeping forward values identical.

**Change surface:** 3 files (`h6_invariant_ops.py`, `glia61/config.py`,
`bicyc_lebt.py`) + 1 test file. `bicyc.py`, `bicyc_apg.py`, `pgq_state.py`,
`lebt_controller.py`, `bicyc_lebt_apg.py`, `official_metrics.py`,
`dataset_config.py`, B0, evaluator, `stage_config.json`, `identity_pins.json`
untouched.

## 5. Verification contract

Engineering tests (`tests/test_h6_c045_bypass_detached_distill.py`):
1. Config gating: `use_bypass_detached_d_transport` true iff H6-AR.
2. Forward values and MSE loss of `D_g^{bd}` are bit-identical to `D_g`.
3. Distiller-parameter gradients identical (≤1e-7) flag on vs off.
4. Backbone feature gradient satisfies
   `g_parent − g_bd = (2/(B·S)) e (I−P)^T` exactly (≤1e-6), both terms nonzero.
5. `P = I` boundary: removed term is exactly zero (feature gradient unchanged).
6. Identity `net(x)=x` case: analytic Jacobian is `P` only.
7. `_c045_d_transport_map` gating, per-batch record, one emitted per-task
   telemetry record with `active=1`, accumulator reset.
8. Real `_distill_routed` end-to-end on CPU dummy: loss values identical,
   distiller grads identical, backbone grads differ by >1e-5, telemetry
   nonzero for flag-on and absent for flag-off.

Controller formal experiments (not run by Worker):
- 10ep seed0 v3_strict matched official B0 (per real `task.gates`): all six
  signed deltas `> 0`, P0 coverage ≥ 8/10, P3 ≥ 16/20; then 30ep seed0 and
  200ep seeds [0,1] per current policy.
- Observed canonical targets: P0 t9 / P3 t19 terminal-delta improvement with
  unchanged (small) forgetting; reduced P3 t10/t14 introduction deficits;
  P0 t5 borderline-task stabilization; no aggregate delta should go negative.
- Mechanism telemetry: `c045_bds_new2old_bypass_detach` present on every
  routed boundary with `batches>0`, `removed_bypass_grad_norm_mean>0`, finite
  `mse_mean`.

## 6. Failure / falsification conditions

1. **Activation falsifier:** if H6-AR does not enable the flag, or no
   `c045_bds_new2old_bypass_detach` record appears on any routed boundary, or
   `removed_bypass_grad_norm_mean == 0` on all boundaries, the mechanism did not
   activate and no attribution is possible.
2. **Mechanism falsifier (primary):** with verified nonzero removed bypass
   gradient (forward/distiller gradients unchanged, feature gradients changed),
   the 10ep gate fails (any signed delta ≤ 0 or P0 coverage < 8/10 or
   P3 < 16/20), or the newest-task (t9/t19) terminal/`diag` deltas do not
   improve relative to C015 while forgetting remains small.
3. **Interaction falsifier:** if P3 t8/t11/t13 excess-forgetting tasks get
   worse while t9/t19 do not improve, the acquisition-vs-retention exchange is
   not primarily through the removed bypass term.
4. **Long-horizon falsifier (if promoted):** 30ep P0 `d_F_last ≤ 0` or coverage
   below threshold, or 200ep two-seed per-seed coverage failure.
5. **Implementation invariant failure:** any test in §5 failing (forward
   non-identity, distiller-gradient divergence) means the mechanism is not a
   pure Jacobian edit and must be fixed before any experiment.

## 7. Experiment plan (Controller-owned)

Protocol/budget/seed: exactly the registered 10ep seed0 screening gate from
real `task.gates` (P0/P3, matched official B0); if it passes, 30ep seed0
confirmation, then 200ep seeds [0,1] two-seed acceptance. Worker does not launch
any formal training. Observed diagnostics: canonical six signed deltas,
terminal coverage per protocol, per-task final/peak/forgetting delta vectors,
`c045_bds_new2old_bypass_detach` JSONL records. Stop conditions: any 10ep
mechanism-falsifier condition above, or repeating a do-not-repeat mechanism.

## 8. Invariants and protected-boundary statement

No protected file changed (`src/official_metrics.py`, `src/datasets/
dataset_config.py`, `fsccl74/run_b0_official.py`, `tools/autoresearch/*`,
identity pins) — Controller verifies identity pins from the committed tree.
`FROZEN_H6_EFF` hash unchanged (`2d93f81d…b287`); `GLIA_H6_VARIANT` identity
stays `"H6-AR"`; no protocol/seed/task-index branching; no Worker-side push or
queue mutation.
