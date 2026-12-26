# C057 — HRS implementation pseudocode (statement level)

## 1. New module `h6_c057_boundary_schedule.py`

```
PARENT_MILESTONES = (30, 60, 90)
PARENT_GAMMA = 0.1
FRACTIONS = (0.3, 0.6, 0.9)

function boundary_epochs(nepochs):
    return max(1, int(nepochs) // 2)

function boundary_milestones(nepochs):
    H = boundary_epochs(nepochs)
    out = []
    for f in FRACTIONS:
        m = int(f * H)                # same int() convention as bicyc.Appr.get_optimizer
        m = max(1, min(H, m))         # keep in [1, H]
        if out is empty or m > out[-1]:
            out.append(m)             # ascending, de-duplicated
    return tuple(out)

function integrated_lr(milestones, epochs, lr0, gamma=PARENT_GAMMA):
    total = 0.0
    for e in range(int(epochs)):      # epoch index 0..epochs-1, lr used during epoch e
        k = count(m in milestones with m <= e)   # MultiStepLR: decays at m before epoch m
        total += float(lr0) * (float(gamma) ** k)
    return total

function schedule_summary(nepochs, lr_adapter):
    H = boundary_epochs(nepochs)
    ms = boundary_milestones(nepochs)
    integ = integrated_lr(ms, H, lr_adapter)
    parent = integrated_lr(PARENT_MILESTONES, H, lr_adapter)
    return {
      "boundary_epochs": H, "milestones": list(ms),
      "integrated_lr": integ,
      "parent_milestones": list(PARENT_MILESTONES),
      "parent_integrated_lr": parent,
      "dose_ratio_vs_parent": integ / parent if parent > 0 else 1.0,
    }

function param_vector(module):
    return torch.cat([p.detach().reshape(-1).float() for p in module.parameters()])

function param_update_norm(module, theta0):
    if theta0 is None: return 0.0
    v = param_vector(module)
    if v.numel() != theta0.numel(): return 0.0
    return float((v - theta0).norm())
```

## 2. `bicyc_lebt.Appr.get_adapter_optimizer` override

```
method get_adapter_optimizer(self, parameters, milestones=(30, 60, 90)):
    cfg = getattr(self, "_h6_cfg", None)
    if cfg is not None and bool(getattr(cfg, "use_horizon_relative_boundary_schedule", False)):
        ms = boundary_milestones(self.nepochs)
        optimizer = torch.optim.SGD(parameters, lr=self.lr_adapter,
                                    weight_decay=5e-4, momentum=0.9)
        scheduler = torch.optim.lr_scheduler.MultiStepLR(
            optimizer=optimizer, milestones=ms, gamma=0.1)
        return optimizer, scheduler
    return super().get_adapter_optimizer(parameters, milestones=milestones)
```

## 3. Telemetry helper `bicyc_lebt.Appr._c057_emit_boundary`

```
method _c057_emit_boundary(self, t, steps, theta0, A_map, old_means):
    cfg = getattr(self, "_h6_cfg", None)
    if cfg is None or not bool(getattr(cfg, "use_horizon_relative_boundary_schedule", False)):
        return
    try:
        summ = schedule_summary(self.nepochs, self.lr_adapter)
        upd = param_update_norm(A_map, theta0)
        disp = 0.0
        if old_means is not None and old_means.numel() > 0:
            with torch.no_grad():
                disp = float((A_map(old_means.detach()) - old_means.detach()).norm(dim=1).mean())
        rec = {"event": "c057_boundary_schedule", "task": int(t),
               "nepochs": int(self.nepochs), "boundary_steps": int(steps),
               "lr_adapter": float(self.lr_adapter),
               "adapter_update_norm": upd, "proto_disp_mean": disp,
               "schedule_active": 1, **summ}
        emit = getattr(self, "_apg_emit", None)
        if callable(emit):
            emit(rec)
    except Exception:
        pass   # diagnostics never break training
```

Note: `param_update_norm(A_map, theta0)` flattens `A_map.parameters()`; for the routed
wrapper `LEBTSpectralTransport` its `.parameters()` are exactly the adapter MLP's
parameters (same order/shape as the snapshot taken on the bare `adapter`), so the
snapshot can be taken on `adapter` before the loop and compared through `A_map` after.

## 4. `_adapt_unrouted_quadrature` (pre-onset path) edits

```
optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
c057_theta0 = param_vector(adapter)  if c057_active(self) else None
c057_steps = 0
for epoch in range(self.nepochs // 2):
    adapter.train()
    for images, targets in trn_loader:
        ... (unchanged parent body; loss, backward, clip, optimizer.step()) ...
        optimizer.step()
        c057_steps += 1
    lr_scheduler.step()
...
adapter.eval()
self._c057_emit_boundary(t, c057_steps, c057_theta0, adapter, old_means)
```

## 5. `_adapt_routed` (LEBT-active path) edits

```
optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
c057_theta0 = param_vector(adapter)  if c057_active(self) else None
c057_steps = 0
A_g = ctl.wrap(adapter, "A")
for epoch in range(self.nepochs // 2):
    adapter.train()
    for images, targets in trn_loader:
        ... (unchanged parent body; loss, backward, clip, optimizer.step()) ...
        optimizer.step()
        c057_steps += 1
    lr_scheduler.step()
...
adapter.eval()
self._c057_emit_boundary(t, c057_steps, c057_theta0, A_g, old_means)
```

All loss terms, gradients, state writes (QMC pushforward, `means/covs/covs_raw`), and the
backbone loop are untouched.
