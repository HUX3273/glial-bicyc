# C112 TLGC — statement-level pseudocode

All statements run on the stored-state device in float32. `cfg = getattr(getattr(self,
"_h6_hooks", None), "cfg", None)`; `flag = h6_c112_tlgc.flag_enabled(cfg)`.

## 1. Module `src/approach/h6_c112_tlgc.py`

```
ENV_FLAG = "GLIA_H6_C112"

function flag_enabled(cfg):
    if os.environ[ENV_FLAG].strip() == "0": return False
    return bool(getattr(cfg, "use_tangent_linear_closure", False))

function _sym(M):
    return 0.5 * (M + M.transpose(-1, -2))

@torch.no_grad()
function tangent_jacobian(map_fn, mu):
    mu_d = mu.detach().float().reshape(-1)            # [S]
    S = mu_d.numel(); if S < 1: raise ValueError
    with torch.enable_grad():
        x = mu_d.clone().requires_grad_(True)
        y = map_fn(x.unsqueeze(0)).reshape(-1)        # [S]
        if y.numel() != S: raise ValueError
        rows = []
        for i in 0..S-1:
            g = torch.autograd.grad(y[i], x, retain_graph=(i < S-1),
                                    create_graph=False, only_inputs=True)[0]
            rows.append(g.detach().reshape(S))
    J = stack(rows, dim=0)                            # J[i,j] = dy_i/dz_j
    if not finite(J).all(): raise RuntimeError
    return J

@torch.no_grad()
function tangent_linear_moments(map_fn, mu, cov):
    mu_new = map_fn(mu.detach().float().unsqueeze(0)).reshape(-1)
    if not finite(mu_new).all(): raise RuntimeError
    J = tangent_jacobian(map_fn, mu)
    cov_s = _sym(cov.detach().float())
    cov_new = _sym(J @ cov_s @ J.t())
    if not finite(cov_new).all(): raise RuntimeError
    return mu_new.detach(), cov_new.detach(), J.detach()

@torch.no_grad()
function closure_innovation(mu_tl, cov_tl, mu_cloud, cov_cloud):
    mu_innov    = ||mu_tl - mu_cloud|| / max(||mu_tl||, 1e-12)
    cov_rel     = ||_sym(cov_tl) - _sym(cov_cloud)||_F / max(||_sym(cov_tl)||_F, 1e-12)
    trace_ratio = tr(_sym(cov_cloud)) / max(tr(_sym(cov_tl)), 1e-12)
    return {mu_innov, cov_rel, trace_ratio}

class TLGStats:
    classes, sums/max/min of mu_innov, cov_rel, trace_ratio
    function update(innov): classes += 1; accumulate
    function record(task, epochs):
        return {"event": "h6_c112_tlgc", "phase": "boundary_transport",
                "task": task, "c112_refit_epochs": epochs, "c112_classes": classes,
                "c112_mu_innov_mean": ..., "c112_mu_innov_max": ...,
                "c112_cov_rel_mean": ..., "c112_cov_rel_max": ...,
                "c112_trace_ratio_mean": ..., "c112_trace_ratio_min": ...,
                "c112_trace_ratio_max": ...}
```

## 2. Integration in `bicyc_lebt.Appr._adapt_routed` (LEBT-active tasks)

```
# before the transport loop (after adapter.eval(), before with torch.no_grad())
cfg     = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
flag    = h6_c112_tlgc.flag_enabled(cfg)
tlgstat = TLGStats() if flag else None

with torch.no_grad():
    if adaptation_strategy == "mean": self.means = A_g(self.means)   # unchanged
    if adaptation_strategy in ("full", "diag"):
        for c in range(self.means.size(0)):
            # 1) parent QMC-GC cloud pushforward (unchanged; telemetry only when flag)
            samples_new, pmeta = _pgq.map_class(c, old_means[c], old_covs[c], A_g, device)
            ... pgq telemetry unchanged ...
            mu_new       = samples_new.mean(0)
            cov_raw_new  = torch.cov(samples_new.t())

            # 2) TLGC branch
            if flag:
                mu_tl, cov_tl, _ = tangent_linear_moments(A_g, old_means[c], old_covs[c])
                tlgstat.update(closure_innovation(mu_tl, cov_tl, mu_new, cov_raw_new))
                mu_new       = mu_tl
                cov_raw_new  = cov_tl

            # 3) unchanged downstream state write
            cov_new = self.shrink_cov(cov_raw_new, self.shrink)
            ... diag / C004 shrinkage unchanged ...
            self.means[c]    = mu_new
            self.covs[c]     = cov_new
            self.covs_raw[c] = cov_raw_new
            ... hop counters, shadow, etc. unchanged ...

        # 4) per-boundary telemetry (once)
        if flag and tlgstat is not None:
            rec = tlgstat.record(t, nepochs // 2)
            if hasattr(self, "_apg_emit"): self._apg_emit(rec)
            print("[c112-tlgc] task ... classes=... mu_innov=... cov_rel=... tr_ratio=...")
        ... _pgq.record_task(int(t), "adapt", ...) unchanged ...
```

Flag-off path: statements 2 and 4 skipped; executed arithmetic is bit-identical to base
(`mu_new`, `cov_raw_new` from the cloud; no Jacobian call; no extra forward).

## 3. Integration in `bicyc_lebt.Appr._adapt_unrouted_quadrature` (tasks 1–4)

```
adapter.eval()
cfg     = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
flag    = h6_c112_tlgc.flag_enabled(cfg)
tlgstat = TLGStats() if flag else None

with torch.no_grad():
    ...
    for c in range(self.means.size(0)):
        samples_new, pmeta = _pgq.map_class(c, old_means[c], old_covs[c], adapter, device)
        ...
        mu_new       = samples_new.mean(0)
        cov_new_raw  = torch.cov(samples_new.T)
        if flag:
            mu_tl, cov_tl, _ = tangent_linear_moments(adapter, old_means[c], old_covs[c])
            tlgstat.update(closure_innovation(mu_tl, cov_tl, mu_new, cov_new_raw))
            mu_new      = mu_tl
            cov_new_raw = cov_tl
        cov_new = self.shrink_cov(cov_new_raw, self.shrink)
        ... diag unchanged ...
        self.means[c] = mu_new
        self.covs[c]  = cov_new
        # covs_raw intentionally NOT refreshed here (base unwrapped semantics)
    ...
if flag and tlgstat is not None:
    rec = tlgstat.record(t, nepochs // 2)
    if hasattr(self, "_apg_emit"): self._apg_emit(rec)
    print("[c112-tlgc] ...")
```

## 4. Config / registry

```
H6-AR config: ... use_two_view_flip_consistent_readout=True,
              use_tangent_linear_closure=True   # C112 TLGC (single new flag)
H6InvariantConfig.use_tangent_linear_closure: bool = False   # appended last
```
