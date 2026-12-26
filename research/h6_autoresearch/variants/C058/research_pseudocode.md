# C058 — OSCC implementation pseudocode (statement level)

## 1. New module `h6_c058_support_cycle.py`

```
PROBE_SEED = 20261226
PROBE_PER_CLASS = 4
JITTER_REL = 1e-4

function support_cycle_enabled(cfg):
    return bool(cfg is not None and getattr(cfg, "use_boundary_support_cycle", False))

function support_cycle_weight(lambda_cycle, lambda_bi):
    lb = float(lambda_bi)
    if not finite(lb) or lb <= 0: return 0.0
    lc = float(lambda_cycle)
    if not finite(lc) or lc < 0: return 0.0
    return lc / lb

function make_probe_design(n_per_class, S, dtype=float32):
    g = torch.Generator(device="cpu").manual_seed(PROBE_SEED)
    half = (n_per_class + 1) // 2
    z = torch.randn(half, S, generator=g, dtype=dtype)
    z = cat([z, -z], dim=0)[:n_per_class]      # antithetic -> exact zero mean
    return z

function build_support_probes(old_means, old_covs, n_per_class=PROBE_PER_CLASS,
                              jitter_rel=JITTER_REL):
    means = detach(float(old_means))           # (C, S)
    covs  = detach(float(old_covs))            # (C, S, S)
    validate shapes; if C == 0 or S == 0: return None, None
    Z = make_probe_design(n_per_class, S).to(means.device)     # (M, S)
    base = 0.5 * (covs + covs.transpose(1, 2))
    dg = diag(base).mean(-1).clamp_min(1e-8)                    # per-class mean variance
    L = safe_lower_cholesky(base + (jitter_rel * dg + 1e-8) * I)  # eigh clamp fallback
    probes = means[:, None, :] + einsum("ms,cst->cmt", Z, L.transpose(1, 2))
    probes = probes.reshape(C * M, S).detach()
    meta = {"n_classes": C, "n_probes": C * M, "n_per_class": M,
            "mean_within_var": float(dg.mean())}
    return probes, meta

function support_cycle_penalty(A_map, D_map, probes):
    mapped = A_map(probes)                     # gradient flows to A_map params
    back = D_map(mapped)                       # D params frozen, input gradient flows
    residual = back - probes
    loss = (residual ** 2).mean()
    return loss, {"cycle_res": float(loss.detach())}

function support_cycle_residual(A_map, D_map, probes):
    with no_grad:
        return float(((D_map(A_map(probes)) - probes) ** 2).mean())
```

## 2. `bicyc_lebt.Appr._build_c058_context` helper

```
method _build_c058_context(self, old_means, old_covs, A_map):
    cfg = getattr(self, "_h6_cfg", None)
    if not support_cycle_enabled(cfg): return None
    Dmod = getattr(self, "distiller_module", None)
    if Dmod is None or old_means is None or old_means.shape[0] == 0: return None
    Df = deepcopy(Dmod).to(self.device).eval()
    for p in Df.parameters(): p.requires_grad_(False)
    ctl = getattr(self, "_lebt", None)
    Dg = ctl.wrap(Df, "D") if ctl is not None else Df       # P_D mask if built, else net
    probes, meta = build_support_probes(old_means, old_covs)
    if probes is None: return None
    w = support_cycle_weight(getattr(self, "lambda_cycle", 1.0),
                             getattr(self, "lambda_bi", 1.0))
    warm = support_cycle_residual(A_map, Dg, probes)
    return {"D": Dg, "probes": probes, "weight": float(w), "warm_res": float(warm),
            "meta": meta, "calls": 0, "steps": 0}
```

## 3. `_adapt_unrouted_quadrature` edits (pre-onset boundary path)

```
optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
...
_c058_ctx = self._build_c058_context(old_means, old_covs, adapter)   # after old_means/covs
for epoch in range(self.nepochs // 2):
    adapter.train()
    for images, targets in trn_loader:
        ... parent body: z_old, z_new, z_old_to_new = adapter(z_old), loss = MSE + ...
        if _c058_ctx is not None:
            L_supp, _ = support_cycle_penalty(adapter, _c058_ctx["D"], _c058_ctx["probes"])
            loss = loss + _c058_ctx["weight"] * L_supp
            _c058_ctx["calls"] += 1
        loss.backward()
        clip_grad_norm_(adapter.parameters(), 1.0)
        optimizer.step()
        _c058_ctx["steps"] += 1 if _c058_ctx is not None
    lr_scheduler.step()
...
adapter.eval()
if _c058_ctx is not None:
    self._c058_emit_boundary(t, _c058_ctx, adapter, old_means)
```

## 4. `_adapt_routed` edits (LEBT-active boundary path)

```
optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
...
A_g = ctl.wrap(adapter, "A")
_c058_ctx = self._build_c058_context(old_means, old_covs, A_g)   # after A_g is built
for epoch in range(self.nepochs // 2):
    adapter.train()
    for images, targets in trn_loader:
        ... parent body: z_old, z_new, z_old_to_new = A_g(z_old), loss = MSE(A_g(z_old), z_new) ...
        if _c058_ctx is not None:
            L_supp, _ = support_cycle_penalty(A_g, _c058_ctx["D"], _c058_ctx["probes"])
            loss = loss + _c058_ctx["weight"] * L_supp
            _c058_ctx["calls"] += 1
        loss.backward()
        clip_grad_norm_(adapter.parameters(), 1.0)
        optimizer.step()
        _c058_ctx["steps"] += 1 if _c058_ctx is not None
    lr_scheduler.step()
...
adapter.eval()
if _c058_ctx is not None:
    self._c058_emit_boundary(t, _c058_ctx, A_g, old_means)
```

## 5. Telemetry helper `_c058_emit_boundary`

```
method _c058_emit_boundary(self, t, ctx, A_map, old_means):
    try:
        final = support_cycle_residual(A_map, ctx["D"], ctx["probes"])
        rec = {"event": "c058_support_cycle", "task": int(t), "enabled": 1,
               "n_old": ctx["meta"]["n_classes"], "n_probes": ctx["meta"]["n_probes"],
               "weight": float(ctx["weight"]),
               "cycle_res_warm": float(ctx["warm_res"]),
               "cycle_res_final": float(final),
               "cycle_res_reduction": float(ctx["warm_res"] - final),
               "calls": int(ctx["calls"]), "steps": int(ctx["steps"]),
               "support_cycle_applied": 1}
        emit = getattr(self, "_apg_emit", None)
        if callable(emit): emit(rec)
    except Exception:
        pass   # diagnostics never break training
```
