# R1-S3 Implementation Audit

Audited against `b9cfc1f` + the R1-S3 branch. The audit uses the actual call
graph, not module names.

## 1. End-to-end call path

```
src/main_incremental.py
  -> Appr(...)                                  # dynamic import, extra_parser
  -> Appr.train_loop(t, trn_loader, val_loader)
       -> pre_train_process(t, trn_loader)
       -> train_backbone(t, trn_loader, val_loader, num_classes_in_t)
       -> create_distributions(t, trn_loader, val_loader, num_classes_in_t)
       -> adapt_distributions(t, trn_loader, val_loader)
       -> eval(t, val_loader)
```

### 1.1 Official `train_backbone` (baseline)

- Builds a fresh `distiller = _build_mlp()` and `adapter = _build_mlp()` every
  task.
- `flat_params = model.parameters() + criterion.parameters() +
  distiller.parameters() + adapter.parameters()`.
- Because `pretrained=false`, `get_optimizer(flat_params, t, wd)` is called with
  the flat list, **not** the semantic `param_groups` list. The actual optimizer
  is a single SGD group with `lr=self.lr` (0.1 at task 0, 0.01 later), momentum
  0.9, weight decay `wd`. The semantic groups (backbone / classifier / distiller
  / adapter) exist in the source but are unused on this path.
- Order per batch: `optimizer.zero_grad()` → forward → `distill_bidirectional`
  → `total_loss.backward()` → `clip_grad_norm_(flat_params, 1.0)` →
  `optimizer.step()`.
- `adapt_distributions` is a **separate** phase with a fresh adapter and
  `get_adapter_optimizer(adapter.parameters())` (lr 0.01, momentum 0.9, wd
  5e-4). It does not use the backbone optimizer.

### 1.2 LEBT `bicyc_lebt`

- `Appr.__init__`: when `GLIA_VAR=lebt`, builds `LEBTController`.
- `pre_train_process`: official hook, then `_lebt.build(t, self, trn_loader)`.
  `build()` estimates old covariance `Sig` from `appr.covs_raw[:n_old]`, old
  basis `U_old`, new-task activity basis `U_new`, masks `M_A/M_D`, then
  `P_A = U_new diag(M_A) U_new^T`, `P_D` in `U_old`.
- `distill_bidirectional` → `_distill_routed`:
  - `D_g = ctl.wrap(distiller, "D")`, `A_g = ctl.wrap(adapter, "A")`;
  - `LEBTSpectralTransport.forward(x) = x + (net(x)-x) @ P`, a residual
    transport around the official MLP. The MLP parameters are untouched; `P`
    is a non-persistent buffer.
  - `ctl.glial_step(z_new)` (no-op when `GLIA_GLIAL=off`) updates `P_A/P_D`
    in place from the current batch's spectral activity.
  - Loss terms: `L_new2old = MSE(D_g(z_new), z_old)`,
    `L_old2new = MSE(A_g(z_old), z_new.detach())`,
    `L_cycle_new` and `L_cycle_old` on detached cycle residuals,
    `L_pair` on pairwise geometry, optional ECAF terms.
- **Backbone-gradient sources inside LEBT.** Only terms that depend on
  `z_new` with grad can reach the backbone:
  - `L_new2old`: yes, through `D_g(z_new)`;
  - the second half of `L_pair`: `_pairwise_geom_loss(z_old.detach(),
    D_g(z_new))`, yes;
  - `L_old2new`: no, target is `z_new.detach()` and `A_g(z_old)` has no
    backbone path;
  - `L_cycle_new`: no, both operands detached;
  - `L_cycle_old`: no, both operands detached;
  - adapter/distiller parameter gradients: yes, but those parameters are not
    backbone.
- `adapt_distributions` → `_adapt_routed`: trains a **fresh adapter** with
  `get_adapter_optimizer`; `z_new` and `z_old` are computed under
  `torch.no_grad()`. APG's backbone feature router is not in this loop.
- **Conclusion:** LEBT does not have an independent backbone parameter-update
  channel. Its "transport" is a loss/feature/adapter mechanism. Any claimed
  `Δθ_transport` must therefore be defined as the backbone gradient induced by
  the LEBT transport loss terms, not as a separate optimizer step.

### 1.3 APG `bicyc_apg`

- `pre_train_process`: at task 0 builds `EventCapture` and `APG` with
  `batches_per_task = (len(dataset)//batch_size)*nepochs` (570 at 30 ep), then
  calibrated `rho/alpha`. At later tasks only `EventCapture.reset_fast()` is
  called; `K`, `P` and the slow capture state persist.
- `train_backbone` mirrors the official loop. Per batch:
  - read `P_np = _current_operator()` **before** forward (previous batch's P);
  - `features = model(images)`;
  - `_route_features`:
    - `all`: `route_gradient(features,P)` for both CE/AC and KD;
    - `plastic`/`shuffled`/`isotropic`: CE/AC gets `P`; KD gets
      `features.view_as(features)` (identity forward and backward);
  - `route_gradient` is a custom autograd Function: forward `x.view_as(x)`,
    backward `grad_output @ P.T`. It only changes the gradient of the 64-D
    feature tensor. Classifier, adapter, distiller and criterion parameter
    gradients are untouched.
  - backward → clip → step → **then** `EventCapture.update` and `APG.form` on
    `features.detach()`. P therefore affects only the next batch.
- `apg_mode=off` dispatches directly to `super().train_backbone()`; it is not a
  reimplementation.
- `P` is a feature-space metric, not a parameter-space projection. Its effect
  on backbone weights is mediated by the backbone Jacobian.

### 1.4 Fusion class `bicyc_lebt_apg`

MRO: `bicyc_lebt_apg.Appr -> bicyc_lebt.Appr -> bicyc_apg.Appr ->
bicyc.Appr`.

- `__init__` maps the experiment label to an APG base mode:
  `lebt_apg_transport_aware -> plastic`, `lebt_apg_naive -> all`.
- `pre_train_process` is LEBT's; `super()` reaches APG's hook, which calls the
  official hook and initializes APG; LEBT then builds `P_A/P_D`.
- `train_backbone` is APG's; `self.distill_bidirectional` resolves to LEBT's
  routed implementation; `self.adapt_distributions` resolves to LEBT's routed
  implementation.
- `transport_aware` (C3): only `features_cls` is routed. At the feature tensor,
  backward accumulates `P^T g_plastic + g_transport`.
- `naive` (C5): both views are routed → `P^T(g_plastic + g_transport)`. In
  addition, C5 sets `ctl.apg_adapter_operator = P` before the adapter phase;
  `_adapt_routed` then applies the same `route_gradient` to `A_g(z_old)`. C3/C4
  leave the attribute unset, so their adapter update is the original LEBT
  update bit-for-bit. This is a diagnostic definition, not a candidate.

## 2. Parameter-group / update-budget audit

The actual backbone optimizer on this protocol is one SGD group. For audit we
record four semantic groups: backbone (all model params except the last), head
(last model param + criterion), distiller, adapter. The ledger is sampled every
100 batches and at the last batch; it records pre-clip grad norm, post-clip grad
norm, update norm and parameter count. Clipping is global over `flat_params` and
happens **after** APG routing; no gradient accumulation, no parameter freezing
in the backbone loop, no extra optimizer step.

The adapter phase is separate: its own optimizer, its own `zero_grad/step`, and
no APG in C3/C4. This is why `Δθ_transport` cannot be read off as "adapter
parameter update"; it is the backbone gradient of the transport loss terms.

## 3. Risk checklist

| risk | audit result |
|---|---|
| update-channel overlap | C3: APG only on `features_cls`; LEBT KD receives identity view. C5: overlap is intentional and labeled. |
| gradient overwrite | `route_gradient` returns gradient; no in-place write to `features.grad` beyond autograd accumulation. |
| zero_grad/backward/clip/step order | `zero_grad → forward → backward → clip → step`; APG state update after step. |
| missing params | `flat_params` includes model, criterion, distiller, adapter; ledger verifies nonzero grad norms. |
| state lifecycle | APG K/P persist across tasks; only `EventCapture.reset_fast` at task boundary. LEBT `build` rebuilds P_A/P_D per task; `glial_step` in-place only within task. |
| device/dtype | P is converted to `features.device/dtype`; APG state is float64 NumPy on CPU; route uses float32 feature tensor. |
| dimensions/broadcast | route asserts `[B,S]` and `P [S,S]`; LEBT transport uses `@ P` with matching 64-D. |
| clipping | global clip after routing; P is applied before clip exactly as R1-S. |
| checkpoint | unit test restores model/optimizer/K/P/P_A/P_D and reproduces the next step exactly; full-run `save_models` is off in the formal matrix, so this is a unit-level guarantee. |
| evaluator | LEBT eval path unchanged; C0 uses official eval; all arms use the same task order and official `acc_tag` logger. |

## 4. What each mechanism controls (answer)

- **LEBT controls:** old/new basis construction, `M_A/M_D`, the A/D residual
  transport of adapter MLPs, the distillation/cycle/pair losses, and the
  prototype transport in `adapt_distributions`. It changes the *content and
  routing of the transport loss*, not a separate parameter step.
- **APG controls:** the 64-D feature gradient of the CE/AC path (C3) or both
  CE/AC and KD (C5), through a PSD metric built from event-gated activity
  covariance. It does not control adapter/distiller/classifier parameter
  gradients directly, and it does not own optimizer state.
- **C3 is the only honest transport-aware implementation:** it leaves the
  LEBT-induced backbone gradient (`g_transport`) untouched and applies P only to
  the new-task plastic path. The formula is realized at the feature tensor, not
  by fabricating a `Δθ_transport` optimizer group.
