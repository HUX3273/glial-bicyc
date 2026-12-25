# C043 — Statement-Level Pseudocode

## 1. Pure pooled-correlation operator

```text
function POOL_CORRELATION_SHAPES(covs, rho=0.5, eps=1e-8):
    # covs: Tensor[C, D, D], C >= 2, D >= 1
    if covs is not rank-3 Tensor or C < 2 or D < 1: raise ValueError
    if rho not finite or rho < 0 or rho > 1: raise ValueError
    if not every element of covs is finite: raise ValueError

    x = float32(covs)
    sym = 0.5 * (x + transpose_last_two_dims(x))
    diag = diagonal(sym, dim1=-2, dim2=-1)          # [C, D]
    if any(diag <= 0): raise ValueError
    std = sqrt(max(diag, eps))                      # [C, D]
    corr = sym / (std[:, :, None] * std[:, None, :])  # [C, D, D]
    corr = clamp(corr, -1, +1)
    set diagonal(corr[c]) = 1 for every c
    pooled = mean over class axis of corr           # [1, D, D], equal class weight
    blended = (1 - rho) * corr + rho * pooled       # [C, D, D]
    blended = 0.5 * (blended + transpose_last_two_dims(blended))
    out = blended * (std[:, :, None] * std[:, None, :])
    out = 0.5 * (out + transpose_last_two_dims(out))
    copy original diag into diagonal(out[c]) for every c   # exact diagonal/trace
    compute telemetry:
        mean_abs_corr_shift = mean(|blended - corr|)
        mean_offdiag_before/after = mean off-diagonal entry
        mean_rel_fro_change = mean_c ||out_c - sym_c||_F / max(||sym_c||_F, eps)
        max_rel_fro_change  = max_c same ratio
        trace_preserved_max_abs = max_c |tr(out_c) - tr(sym_c)|
    return out.to(covs.dtype), telemetry
```

## 2. Configuration resolution

```text
function C043_CFG(self):
    cfg = getattr(self, "_h6_cfg", None)
    if cfg is None:
        hooks = getattr(self, "_h6_hooks", None)
        cfg = getattr(hooks, "cfg", None) if hooks is not None else None
    return cfg

function C043_COV_POOL_ENABLED(self):
    cfg = C043_CFG(self)
    return bool(getattr(cfg, "use_transported_cov_pooling", False)) if cfg is not None else False
```

`candidate_h6_config("H6-AR")` sets `use_transported_cov_pooling=True`,
`transported_cov_pool_rho=0.5`; every other config keeps the dataclass default `False`.

## 3. Boundary application (called in both adaptation routes)

```text
procedure C043_APPLY_TRANSPORTED_COV_POOLING(self, t, phase, n_old):
    if not C043_COV_POOL_ENABLED(self): return
    n = int(n_old)
    if n < 2: return
    cfg = C043_CFG(self)
    rho = float(getattr(cfg, "transported_cov_pool_rho", 0.5))
    emit = getattr(self, "_apg_emit", None)
    try:
        old = self.covs[:n]
        if old is not rank-3 or old.shape[0] != n: raise RuntimeError
        pooled, stats = POOL_CORRELATION_SHAPES(old, rho=rho)
        if pooled.shape != old.shape or not all finite(pooled): raise RuntimeError
        self.covs[:n].copy_(pooled)                # ONLY stored covariance memory
        # means, covs_raw, bases, support weights are untouched
        self._c043_pooling_boundaries_active += 1
        self._c043_pooling_total_classes_pooled += n
        rec = {event: "c043_transported_cov_pooling", phase: phase,
               task: int(t), active: 1, n_old: n,
               c043_boundaries_active: ...,
               c043_total_classes_pooled: ...}
        rec.update(stats)
        self._c043_last_pool_stats = rec
    except Exception as exc:
        self._c043_pooling_errors += 1
        rec = {event: "c043_transported_cov_pooling", phase: phase,
               task: int(t), active: 0, n_old: n, rho: rho,
               c043_boundaries_active: current counter,
               c043_pooling_errors: counter, error: repr(exc)[:200]}
    if emit is callable: emit(dict(rec))
```

## 4. Integration in the two QMC-GC adaptation paths

```text
# src/approach/bicyc_lebt.py :: _adapt_unrouted_quadrature
old_means = clone(self.means); old_covs = clone(self.covs)
... train adapter on current-task pairs ...
adapter.eval()
with no_grad:
    if adaptation_strategy in ("full", "diag"):
        for c in range(self.means.size(0)):
            samples_new = pgq.map_class(c, old_means[c], old_covs[c], adapter, device)
            mu_new = mean(samples_new)
            cov_new = shrink_cov(cov(samples_new), self.shrink)
            self.means[c] = mu_new
            self.covs[c] = cov_new
    C043_APPLY_TRANSPORTED_COV_POOLING(self, t, "unrouted", old_covs.shape[0])
    pgq.record_task(t, "adapt", {...})             # unchanged caller telemetry

# src/approach/bicyc_lebt.py :: _adapt_routed
old_means = clone(self.means); old_covs = clone(self.covs)
... train routed adapter A_g on current-task pairs ...
adapter.eval()
with no_grad:
    if adaptation_strategy in ("full", "diag"):
        for c in range(self.means.size(0)):
            samples_new = pgq.map_class(c, old_means[c], old_covs[c], A_g, device)
            mu_new = mean(samples_new)
            cov_raw_new = cov(samples_new)
            cov_new = shrink_cov(cov_raw_new, self.shrink)
            self.means[c] = mu_new
            self.covs[c] = cov_new
            self.covs_raw[c] = cov_raw_new
    C043_APPLY_TRANSPORTED_COV_POOLING(self, t, "routed", old_covs.shape[0])
    pgq.record_task(t, "adapt", {...})             # unchanged caller telemetry
```

`create_distributions` then appends newborn class Gaussians exactly as in the parent;
newborn classes are not pooled on their birth boundary.

```text
# src/approach/glia61/config.py :: H6-AR entry (only active candidate config)
use_transported_cov_pooling = True
transported_cov_pool_rho = 0.5
# all other configs: use_transported_cov_pooling = False (dataclass default)
```
