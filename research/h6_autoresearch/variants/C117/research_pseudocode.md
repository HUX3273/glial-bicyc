# C117 — AMOC statement-level pseudocode

## Module `src/approach/h6_c117_amoc.py`

```
ENV_FLAG = "GLIA_H6_C117"

function flag_enabled(cfg):
    if os.environ.get(ENV_FLAG, "") == "0": return False
    return bool(getattr(cfg, "use_amap_momentum_continuity", False))

function capture_module_momentum(optimizer, module) -> dict | None:
    params = list(module.parameters())
    if params empty: return None
    buffers = []; norm_sq = 0.0
    for p in params:
        st = optimizer.state.get(p)
        if st is not a dict or "momentum_buffer" not in st: return None
        buf = st["momentum_buffer"]
        if not tensor(buf) or shape(buf) != shape(p): return None
        b = buf.detach()
        if not finite(b).all(): return None
        b_cpu = b.to(cpu, float32).clone()
        buffers.append(b_cpu); norm_sq += sum(b_cpu^2)
    return {buffers, shapes, param_count=len(params), momentum_norm=sqrt(norm_sq)}

function restore_module_momentum(optimizer, module, saved) -> info:
    info = {restored_buffers:0, param_count:len(params), momentum_norm:0,
            param_norm:||params||, predicted_offset_norm:0}
    if saved is not a dict: return info
    bufs = saved.get("buffers")
    if not list/tuple or len(bufs) != len(params) or params empty: return info
    validated = []
    for p, buf in zip(params, bufs):
        if not tensor(buf) or shape(buf) != shape(p): return info
        b = buf.detach().to(device=p.device, dtype=p.dtype)
        if not finite(b).all(): return info
        validated.append(b.clone())
    for p, b in zip(params, validated):
        state = optimizer.state.get(p); if not dict: state={}; optimizer.state[p]=state
        state["momentum_buffer"] = b
    lr = optimizer.param_groups[0].get("lr", 0.01)
    mu = optimizer.param_groups[0].get("momentum", 0.9)
    mom_norm = ||validated||_2
    info = {restored_buffers:len(validated), param_count:len(params),
            momentum_norm:mom_norm, param_norm:||params||,
            predicted_offset_norm: lr * mu * mom_norm / max(1-mu, 1e-9)}
    return info

function snapshot_module_params(module): return [p.detach().cpu().float().clone()]

function module_update_norm(module, before): return ||params - before||_2

function telemetry_record(info, task, epochs, steps, update_norm):
    return {event:"h6_c117_amoc", phase:"boundary_refit", task:task,
            c117_active:1, c117_restored_buffers:info.restored_buffers,
            c117_param_count:info.param_count, c117_momentum_norm:info.momentum_norm,
            c117_param_norm:info.param_norm,
            c117_predicted_offset_norm:info.predicted_offset_norm,
            c117_refit_epochs:epochs, c117_refit_steps:steps,
            c117_refit_update_norm:update_norm}
```

## `bicyc_apg.Appr.train_backbone` (task phase)

```
... build distiller, adapter, criterion, flat_params, optimizer, lr_scheduler ...
for epoch in range(self.nepochs):
    for batch in trn_loader:
        ... forward, loss, backward, clip_grad_norm_(flat_params, 1.0), optimizer.step() ...
    lr_scheduler.step()

# ---- C117 capture (after loop, optimizer and adapter still live) ----
cfg = self._h6_hooks.cfg if self._h6_hooks else None
if h6_c117_amoc.flag_enabled(cfg):
    try:
        self._h6_c117_adapter_momentum = h6_c117_amoc.capture_module_momentum(optimizer, adapter)
    except Exception:
        self._h6_c117_adapter_momentum = None

self.distiller_module = deepcopy(distiller).eval()
self.adapter_module = deepcopy(adapter).eval()
```

## `bicyc_lebt.Appr` boundary refit (both `_adapt_unrouted_quadrature` and `_adapt_routed`)

```
adapter = self._build_mlp()
if self.adapter_module is not None:
    adapter.load_state_dict(self.adapter_module.state_dict(), strict=True)   # exact warm start

optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
                                     # SGD(lr=0.01, wd=5e-4, momentum=0.9)

# ---- C117 restore (same parameter vector, same SGD law) ----
cfg = self._h6_hooks.cfg if self._h6_hooks else None
c117_on = h6_c117_amoc.flag_enabled(cfg)
c117_info = zero_info
c117_before = None
if c117_on:
    c117_info = h6_c117_amoc.restore_module_momentum(
        optimizer, adapter, getattr(self, "_h6_c117_adapter_momentum", None))
    c117_before = h6_c117_amoc.snapshot_module_params(adapter)

c117_steps = 0
for epoch in range(self.nepochs // 2):          # unchanged parent bound
    for images, targets in trn_loader:
        z_old, z_new = frozen features
        loss = boundary_loss(A_g, z_old, z_new)     # unchanged
        loss.backward()
        clip_grad_norm_(adapter.parameters(), 1.0)
        optimizer.step()                         # step 1 uses b = mu*b_T + g_1 when restored
        c117_steps += 1
    lr_scheduler.step()

# ---- C117 telemetry ----
if c117_on:
    update_norm = h6_c117_amoc.module_update_norm(adapter, c117_before)
    rec = h6_c117_amoc.telemetry_record(c117_info, int(t),
                                        self.nepochs // 2, c117_steps, update_norm)
    if hasattr(self, "_apg_emit"): self._apg_emit(rec)
    print("[c117-amoc] ...")

... unchanged QMC transport write and new prototype creation ...
```

## Configuration

```
H6InvariantConfig (append last):
    use_amap_momentum_continuity: bool = False
glia61.candidate_h6_config("H6-AR")["use_amap_momentum_continuity"] = True
```

## Invariant checksums of the mathematical law

- `μ = 0.9`, `η = 0.01`, `λ = 5e-4` are identical in task optimizer
  (`get_optimizer`) and boundary optimizer (`get_adapter_optimizer`) for `t > 0`;
  no code path changes them.
- `predicted_offset_norm = η · μ/(1-μ) · ||b_T|| = 0.09 ||b_T||` (total
  asymptotic displacement in the frozen-gradient linearization).
