# C044 — Statement-Level Pseudocode

## 1. EMA state helpers

```text
function SNAPSHOT_EMA_STATE(module):
    return {name: tensor.detach().clone()
            for name, tensor in module.state_dict().items()
            if is_floating_point(tensor)}

procedure UPDATE_EMA_STATE(ema_state, module, decay):
    if decay not finite or decay < 0 or decay >= 1: raise ValueError
    beta = float(decay)
    state = module.state_dict()
    for name, avg in ema_state.items():
        cur = state.get(name)
        if cur is None or cur.shape != avg.shape or not is_floating_point(cur):
            raise RuntimeError
        avg <- avg * beta + cur.detach().to(avg.device, avg.dtype) * (1 - beta)

procedure INSTALL_EMA_STATE(module, ema_state):
    state = module.state_dict()
    for name, avg in ema_state.items():
        cur = state.get(name)
        if cur is None or cur.shape != avg.shape: raise RuntimeError
        cur.copy_(avg.to(cur.device, cur.dtype))

function EMA_RELATIVE_DISTANCE(module, ema_state, eps=1e-12):
    diff_sq = 0; ref_sq = 0; max_rel = 0
    for name, avg in ema_state.items():
        cur = module.state_dict().get(name)
        if cur is None or cur.shape != avg.shape: continue
        d = cur.float() - avg.float()
        diff_sq += sum(d^2); ref_sq += sum(cur.float()^2)
        max_rel = max(max_rel, ||d|| / max(||cur.float()||, eps))
    return {param_rel_distance: sqrt(diff_sq) / max(sqrt(ref_sq), eps),
            max_tensor_rel_distance: max_rel}
```

## 2. Config resolution and installation telemetry

```text
function C044_CFG(self):
    cfg = getattr(self, "_h6_cfg", None)
    if cfg is None:
        hooks = getattr(self, "_h6_hooks", None)
        cfg = getattr(hooks, "cfg", None) if hooks is not None else None
    return cfg

function C044_EMA_ENABLED(self):
    cfg = C044_CFG(self)
    return bool(getattr(cfg, "use_ema_transport_adapter", False)) if cfg is not None else False

function C044_EMA_DECAY(self):
    cfg = C044_CFG(self)
    return float(getattr(cfg, "transport_adapter_ema_decay", 0.95)) if cfg is not None else 0.95

procedure C044_INSTALL_EMA_ADAPTER(self, adapter, ema_state, ema_steps, t, phase, decay):
    rec = {event: "c044_ema_transport_adapter", phase: phase, task: int(t),
           ema_decay: float(decay), ema_steps: int(ema_steps)}
    if ema_steps <= 0 or ema_state is None:
        rec.active = 0; rec.error = "no_optimizer_steps"
    else:
        try:
            dist = EMA_RELATIVE_DISTANCE(adapter, ema_state)   # BEFORE installing
            INSTALL_EMA_STATE(adapter, ema_state)
            self._c044_ema_boundaries_active += 1
            self._c044_ema_total_steps += ema_steps
            rec.active = 1
            rec.c044_boundaries_active = self._c044_ema_boundaries_active
            rec.c044_total_ema_steps = self._c044_ema_total_steps
            rec.update(dist)
            self._c044_last_ema_stats = rec
        except Exception as exc:
            self._c044_ema_errors += 1
            rec.active = 0; rec.c044_ema_errors = self._c044_ema_errors
            rec.error = repr(exc)[:200]
    if callable(self._apg_emit): self._apg_emit(copy(rec))
```

## 3. Integration in `_adapt_unrouted_quadrature` and `_adapt_routed`

```text
procedure ADAPT_PATH(self, t, trn_loader, val_loader, phase):
    ... build fresh adapter, optionally warm-start from self.adapter_module ...
    optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
    old_means = clone(self.means); old_covs = clone(self.covs)
    affine_support = self._h6_affine_support_teacher(trn_loader, old_means)

    ema_on = self._c044_ema_enabled()
    decay = self._c044_ema_decay() if ema_on else 0.0
    ema_state = snapshot_ema_state(adapter) if ema_on else None
    ema_steps = 0

    for epoch in range(self.nepochs // 2):
        adapter.train()
        for images, targets in trn_loader:
            optimizer.zero_grad()
            compute z_new, z_old under no_grad; compute z_old_to_new = A_g(z_old)
            loss = parent_loss(z_old_to_new, z_new, affine_support, loss_ac, ...)
            loss.backward()
            clip_grad_norm_(adapter.parameters(), 1.0)
            optimizer.step()
            if ema_on:
                update_ema_state(ema_state, adapter, decay)   # AFTER optimizer step
                ema_steps += 1
        lr_scheduler.step()

    if ema_on:
        self._c044_install_ema_adapter(adapter, ema_state, ema_steps, t, phase, decay)
        # adapter now holds theta_bar; all later QMC transport uses theta_bar

    adapter.eval()
    with no_grad:
        for c in range(self.means.size(0)):
            samples_new = pgq.map_class(c, old_means[c], old_covs[c], A_g, device)
            mu_new = mean(samples_new)
            cov_new = shrink_cov(cov(samples_new), self.shrink)
            self.means[c] = mu_new
            self.covs[c] = cov_new
            # routed path also writes covs_raw[c] = cov(samples_new)
    ... unchanged shadow/diag/record_task tail ...
```

- Unrouted call: `_adapt_unrouted_quadrature(..., phase="unrouted")`.
- Routed call: `_adapt_routed(..., phase="routed")`.
- Only `_c044_ema_enabled()==True` (H6-AR config) allocates/updates/installs EMA.
  Other configs run the original parent statements with no extra tensor operations.

```text
# src/approach/glia61/config.py :: H6-AR entry (only active candidate config)
use_ema_transport_adapter = True
transport_adapter_ema_decay = 0.95
# all other configs: use_ema_transport_adapter = False (dataclass default)
```
