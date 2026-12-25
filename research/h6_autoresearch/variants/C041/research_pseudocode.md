# C041 Statement-Level Pseudocode (XPAS)

## Pure function: `compute_xpas_potential(features, proto_means_cur, tau)`

Input:
- `features`: tensor `[B, S]` float32 on device D (may have `requires_grad=True`).
- `proto_means_cur`: tensor `[C_old, S]` float32 on device D, already detached.
- `tau`: float > 0 (fixed `0.1`).

Steps:
1. Assert `tau > 0`, `features.ndim == 2`, `proto_means_cur.ndim == 2`, `features.shape[1] == proto_means_cur.shape[1]`.
2. If `proto_means_cur.shape[0] == 0`:
   return `(features.new_zeros(()), {"active": 0, "mean_max_cos": 0.0, "mean_top5_cos": 0.0, "unit_grad_norm_mean": 0.0, "n_old": 0})`.
3. `u = torch.nn.functional.normalize(features.float(), p=2, dim=-1)`
   `m = torch.nn.functional.normalize(proto_means_cur.detach().float(), p=2, dim=-1)`
4. `sim = u @ m.t()`  # [B, C_old]
5. `lse = torch.logsumexp(sim / tau, dim=1) - math.log(float(m.shape[0]))`
   `loss = (float(tau) * lse).mean()`
6. Diagnostics under `torch.no_grad()`:
   - `p = torch.softmax(sim.detach() / float(tau), dim=1)`  # [B, C_old], rows sum to 1
   - `soft_mean_vec = p @ m.detach()`  # [B, S]
   - `mean_score = (p * sim.detach()).sum(dim=1, keepdim=True)`
   - `tangent_vec = soft_mean_vec - mean_score * u.detach()`
   - `unit_grad_norm = tangent_vec.norm(dim=1).mean()`  # norm of d(B*loss)/du per sample on unit sphere
   - `max_cos = sim.detach().max(dim=1).values.mean()`
   - `k_top = min(5, m.shape[0])`
   - `topk_cos = sim.detach().topk(k_top, dim=1).values.mean()`
7. Return `(loss, {"active": 1, "mean_max_cos": float(max_cos), "mean_top5_cos": float(topk_cos), "unit_grad_norm_mean": float(unit_grad_norm), "n_old": int(m.shape[0])})`.

## Method on `bicyc_lebt_apg.Appr`: `_xpas_enabled(self) -> bool`

1. `_cfg = getattr(self, "_h6_cfg", None)`
2. If `_cfg is None`: fallback `_hooks = getattr(self, "_h6_hooks", None)`; `_cfg = getattr(_hooks, "cfg", None)`.
3. Return `bool(getattr(_cfg, "use_xproto_angular_separation", False))` when `_cfg` is not None else `False`.

## Method on `bicyc_lebt_apg.Appr`: `distill_bidirectional(self, t, base_loss, features, distiller, adapter, images)`

1. `(total_parent, kd_parent) = super().distill_bidirectional(t=t, base_loss=base_loss, features=features, distiller=distiller, adapter=adapter, images=images)`.
   (Matches keyword call from `bicyc_apg.train_backbone`; `super()` resolves to `bicyc_lebt.Appr.distill_bidirectional`.)
2. If `not self._xpas_enabled()`: return `(total_parent, kd_parent)` unchanged (bit-identical parent path).
3. `means = getattr(self, "means", None)`; `n_old = int(means.shape[0])` if `means is not None` else `0`.
4. If `n_old < 1` or `not features.requires_grad`: return `(total_parent, kd_parent)` unchanged (zero old prototypes at initial task).
5. Build current-frame prototype targets:
   - `with torch.no_grad():`
     - `ctl = getattr(self, "_lebt", None)`
     - If `ctl is not None and getattr(ctl, "P_A", None) is not None`: `mapper = ctl.wrap(adapter, "A")` else `mapper = adapter`
     - `proto_raw = mapper(means[:n_old].detach().float())`
     - If `not torch.isfinite(proto_raw).all()`: return `(total_parent, kd_parent)` unchanged (numerical guard).
     - `proto_cur = proto_raw.detach()`
6. Call `(l_xpas, stats) = compute_xpas_potential(features, proto_cur, float(getattr(cfg, "xproto_sep_tau", 0.1)))`.
7. `lam = float(getattr(cfg, "xproto_sep_lambda", 0.5))` (use same `_cfg` resolution as step 2 helper).
8. `total_out = total_parent + lam * l_xpas`
9. Update in-memory telemetry on `self`:
   - `self._xpas_calls = getattr(self, "_xpas_calls", 0) + 1`
   - `self._xpas_active_calls = getattr(self, "_xpas_active_calls", 0) + int(stats["active"])`
   - Accumulate `self._xpas_sum_loss += float(l_xpas.detach())`, `self._xpas_sum_max_cos += stats["mean_max_cos"]`, `self._xpas_sum_grad_norm += stats["unit_grad_norm_mean"]`.
10. Return `(total_out, kd_parent)` (`kd_parent` untouched for logging).

## Telemetry hook in existing `post_train_process(self, t, trn_loader)`

After existing `post_train_process` logic, if `self._xpas_enabled()` and `self._xpas_active_calls > 0`:
- Emit through `self._apg_emit({...})` one record:
  `"event": "c041_xpas_summary"`, `"task": int(t)` (integer field key `task`, never `task_id`),
  `"xpas_calls": self._xpas_calls`, `"xpas_active_calls": self._xpas_active_calls`,
  `"mean_loss": sum_loss / calls`, `"mean_max_cos": sum_max_cos / calls`,
  `"unit_grad_norm_mean": sum_grad / calls`, `"lambda_x": lambda_x`, `"tau": tau`.
- Keep counters cumulative across tasks (or reset sums per task before training? Cumulative counters are monotone and simple; per-task delta derivable from differences).
