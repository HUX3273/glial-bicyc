# C042 Statement-Level Pseudocode (Pure-Transport Adapter Fitting)

## Method `_pure_transport_adapter_fit_enabled(self) -> bool` on `bicyc_lebt.Appr`

1. `_cfg = getattr(self, "_h6_cfg", None)`
2. If `_cfg is None`:
   - `_hooks = getattr(self, "_h6_hooks", None)`
   - `_cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None`
3. If `_cfg is None`: return `False`
4. Return `bool(getattr(_cfg, "use_pure_transport_adapter_fit", False))`

## Pure diagnostic helper `_c042_mapped_cov_stats(samples_new, old_means, old_covs, means_all, n_old)` (module-level in `bicyc_lebt.py`)

Under `torch.no_grad()`:
1. `old_trace = float(torch.diagonal(old_covs[:n_old].detach().float(), dim1=-2, dim2=-1).sum(dim=-1).mean())` when `n_old >= 1` else `0.0`.
2. `after_covs = means_all` not used; caller passes `self.covs[:n_old]` explicitly as `new_covs` and `self.means[:n_old]` as `new_means`:
   - `new_trace = float(torch.diagonal(new_covs.detach().float(), dim1=-2, dim2=-1).sum(dim=-1).mean())`
   - `mc = new_means.detach().float() - new_means.detach().float().mean(0, keepdim=True)`
   - `between = float((mc * mc).sum() / max(1, int(new_means.shape[0])))`
   - `trace_ratio = new_trace / max(old_trace, 1e-12)`
   - `snr_after = between / max(new_trace, 1e-12)`
3. Return dict `{"cov_trace_before": old_trace, "cov_trace_after": new_trace, "cov_trace_ratio": trace_ratio, "between_trace_after": between, "snr_after": snr_after}`.

## Modification inside `_adapt_unrouted_quadrature(self, t, trn_loader, val_loader)`

1. Immediately after `old_covs = self.covs.clone()` (and affine teacher setup), compute:
   - `_c042_pure = self._pure_transport_adapter_fit_enabled()`
   - `_c042_skipped_ac = 0`
   - `_c042_chol_means = []`
2. In the outer loop `for epoch in range(self.nepochs // 2):`:
   - Keep `adapter.train()`, batch loop, data tensors, `z_new = self.model(images)`, `z_old = self.old_model(images)` under `no_grad`, `z_old_to_new = adapter(z_old)`, `loss_cur`, `_asp` block, `_affine_support` block EXACTLY unchanged.
   - Replace the anti-collapse block:
     ```
     if self.alpha > 0 and not _c042_pure:
         ac, _ = loss_ac(z_old_to_new, self.beta)
         loss = loss + self.alpha * ac
     elif self.alpha > 0 and _c042_pure:
         _c042_skipped_ac += 1
     ```
   - Keep `loss.backward()`, `clip_grad_norm_(adapter.parameters(), 1.0)`, `optimizer.step()` unchanged.
   - At end of each outer epoch, if `_c042_pure` and `z_old_to_new` batch size >= 2:
     under `torch.no_grad()` compute detached last-batch Cholesky diag mean
     `c_z = torch.cov(z_old_to_new.detach().float().t())`
     `L_z = torch.linalg.cholesky(c_z + 1e-6 * eye)` (wrap in try/except RuntimeError to fallback to sqrt of mean diagonal on degenerate toy cov)
     `_c042_chol_means.append(float(torch.diagonal(L_z).mean()))`
   - Keep `lr_scheduler.step()` unchanged.
3. Moment write (`if self.adaptation_strategy == "mean": ...` and `full/diag` QMC loop) unchanged.
4. After moment write, if `_c042_pure`:
   - `self._c042_boundaries_active = int(getattr(self, "_c042_boundaries_active", 0)) + 1`
   - Build `rec` dict with `event="c042_pure_transport_adapter_fit"`, `phase="unrouted"`, `"task": int(t)` (key `task`, never `task_id`), `active=1`, `n_old=int(self.means.shape[0])`, `skipped_ac_steps=int(_c042_skipped_ac)`, `outer_epochs=int(self.nepochs // 2)`, `effective_alpha_ac=0.0`, `mapped_chol_std_mean=(sum(_c042_chol_means)/len(_c042_chol_means) if _c042_chol_means else 0.0)`, merged with `_c042_mapped_cov_stats(self.covs, old_means, old_covs, self.means, self.covs, int(self.means.shape[0]))` (helper signature: `(old_covs, new_covs, new_means)` clean 3-tensor helper).
   - Set `self._c042_last_transport_stats = rec`.
   - `emit = getattr(self, "_apg_emit", None)`; if `callable(emit)`: `emit(dict(rec))`.

## Modification inside `_adapt_routed(self, t, trn_loader, val_loader)`

Identical logic, with these adaptations matching `_adapt_routed`'s variables:
1. `_c042_pure`, `_c042_skipped_ac`, `_c042_chol_means` initialized right after `old_covs = self.covs.clone()`.
2. Inside batch loop `z_old_to_new = A_g(z_old)` is computed (possibly routed via `_p_adapter` in naive mode — unchanged). Replace only the `if self.alpha > 0:` `loss_ac` block with the guarded version above.
3. Epoch-end `_c042_chol_means` update on `z_old_to_new` unchanged in spirit.
4. Moment write block (QMC `map_class` with `A_g`, `_shrunk_cov`, `self.covs[c] = cov_new`, `self.covs_raw[c] = cov_raw_new`) untouched.
5. After the `with torch.no_grad():` moment write block (before `return None`), emit the same `c042_pure_transport_adapter_fit` record with `phase="routed"` when `_c042_pure`, updating `_c042_boundaries_active` and `_c042_last_transport_stats`.

## Interaction with `bicyc_lebt_apg.Appr.adapt_distributions`

`bicyc_lebt_apg.Appr.adapt_distributions` calls `super().adapt_distributions(...)` (which dispatches to `_adapt_unrouted_quadrature` or `_adapt_routed` inside `bicyc_lebt.Appr.adapt_distributions`). No change to the `bicyc_lebt_apg` wrapper is needed for B; `self._apg_emit` resolves through MRO to `bicyc_lebt_apg.Appr._apg_emit` and writes to `diag/apg_s<seed>.jsonl` (`GLIA_APG_DIAG_PATH`).
