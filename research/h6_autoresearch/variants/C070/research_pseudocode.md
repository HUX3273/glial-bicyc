# C070 GACC — statement-level pseudocode

## Module `src/approach/h6_c070_gacc.py`

```
CONST EVENT = "h6_c070_gacc"

FUNCTION flag_enabled(cfg):
    IF cfg IS None: RETURN False
    IF env("GLIA_H6_GACC") == "0": RETURN False
    RETURN bool(getattr(cfg, "use_gacc_angular_cycle_closure", False))

FUNCTION route_cycle(v, distiller_net, P):
    RETURN v + (distiller_net(v) - v) @ P            # LEBTSpectralTransport formula

FUNCTION angular_cycle_loss(a_out, distiller_net, P, targets):
    tgt = detach(targets)                            # stored old-class means (C, S)
    cyc = route_cycle(a_out, distiller_net, P)       # D_g(A_g(mu_c)), grad -> a_out
    cos = clamp(cosine_similarity(cyc.float(), tgt.float(), dim=1, eps=1e-8), -1, 1)
    RETURN mean(1.0 - cos), detach(cos)

WITH no_grad FUNCTION angular_cycle_metrics(a_out, distiller_net, P, targets):
    tgt = detach(float(targets)); cyc = float(route_cycle(detach(a_out), net, P))
    cos = clamp(cosine_similarity(cyc, tgt, dim=1, eps=1e-8), -1, 1)
    num = ||cyc_c||_2 ; den = max(||tgt_c||_2, 1e-12)
    RETURN {"ang_mean": mean(1 - cos), "cos_mean": mean(cos), "cos_min": min(cos),
            "norm_ratio_mean": mean(num / den), "n_classes": C}

FUNCTION freeze_parameters(net):
    flags = [(p, p.requires_grad) for p in net.parameters()]
    FOR p IN net.parameters(): p.requires_grad_(False)
    net.eval()
    RETURN restore() { FOR (p, f) IN flags: p.requires_grad_(f) }

CLASS GACCTracker:
    boundaries = calls_total = classes_total = 0
    FUNCTION on_boundary(task, before, after, calls, weight, n_classes, trace_ratio):
        accumulate boundaries/calls_total/classes_total and ang sums
        rec = {"event": EVENT, "task": task,
               "gacc_calls": calls, "gacc_classes": n_classes,
               "gacc_weight": weight,
               "gacc_ang_before": before.ang_mean, "gacc_ang_after": after.ang_mean,
               "gacc_cos_before": before.cos_mean, "gacc_cos_after": after.cos_mean,
               "gacc_cos_min_before": before.cos_min, "gacc_cos_min_after": after.cos_min,
               "gacc_ang_improved_frac": max(0, before.ang_mean - after.ang_mean)
                                          / max(before.ang_mean, 1e-12),
               "gacc_probe_norm_ratio_before": before.norm_ratio_mean,
               "gacc_probe_norm_ratio_after": after.norm_ratio_mean,
               "gacc_old_trace_ratio_mean": trace_ratio,
               "gacc_boundaries": boundaries}
        last = copy(rec); RETURN rec
```

## Wiring in `src/approach/bicyc_lebt.py::Appr._adapt_routed`

```
... existing setup: adapter warm-start, optimizer, old_means/old_covs clones,
    _affine_support, A_g = ctl.wrap(adapter, "A") ...

# --- C070 GACC context (H6-AR only) ---
_gacc_net = _gacc_restore = _gacc_before = _gacc_after = None
_gacc_w = 0.0 ; _gacc_calls = 0
_gacc_on = h6_c070_gacc.flag_enabled(self._h6_hooks.cfg)       # False when flag off
IF _gacc_on AND old_means.shape[0] > 0:
    dnet = self.distiller_module            # frozen task-trained routed distiller
    Pd = ctl.P_D
    IF dnet is not None AND Pd is not None:
        _gacc_w = float(self.lambda_cycle) / max(float(self.lambda_bi), 1e-8)  # 2.0/2.95
        _gacc_restore = h6_c070_gacc.freeze_parameters(dnet)   # params frozen, Jac kept
        _gacc_net = dnet
        WITH no_grad:
            _gacc_before = h6_c070_gacc.angular_cycle_metrics(A_g(old_means), dnet, Pd, old_means)

... refit loop (existing parent code) ...
FOR epoch IN range(nepochs // 2):
    adapter.train()
    FOR images, targets IN trn_loader:
        ... z_old_to_new = A_g(z_old); loss = mse + ... ...
        IF _affine_support is not None:
            loss += support_weight * support_anchor_loss(A_g, old_means, w_aff, b_aff)
        IF _gacc_net is not None:                                           # NEW
            _gacc_loss, _ = h6_c070_gacc.angular_cycle_loss(
                A_g(old_means), _gacc_net, ctl.P_D, old_means)
            loss = loss + _gacc_w * _gacc_loss
            _gacc_calls += 1
        ... loss.backward(); clip_grad_norm_(adapter.parameters, 1.0); step ...

adapter.eval()
IF _gacc_restore is not None:                                 # NEW: after-refit metrics + unfreeze
    TRY:
        WITH no_grad:
            _gacc_after = h6_c070_gacc.angular_cycle_metrics(A_g(old_means),
                                                             _gacc_net, ctl.P_D, old_means)
    FINALLY:
        _gacc_restore(); _gacc_restore = None

... existing with torch.no_grad(): state write (cloud pushforward, UNCHANGED) ...

IF _gacc_before is not None AND _gacc_after is not None:      # NEW: telemetry after write
    WITH no_grad:
        old_tr = sum_diag(old_covs[0:n_old]) ; new_tr = sum_diag(self.covs[0:n_old])
        trace_ratio = mean(new_tr / max(old_tr, 1e-12))        # C058 crash monitor
    tracker = get_or_create(self._c070_gacc_tracker, h6_c070_gacc.GACCTracker)
    rec = tracker.on_boundary(t, before=_gacc_before, after=_gacc_after,
                              calls=_gacc_calls, weight=_gacc_w,
                              n_classes=n_old, trace_ratio=trace_ratio)
    self._apg_emit(rec)                                        # h6_c070_gacc record
```

## Config activation

```
# src/approach/h6_invariant_ops.py (dataclass H6InvariantConfig, appended last)
use_gacc_angular_cycle_closure: bool = False

# src/approach/glia61/config.py (H6-AR entry only)
"H6-AR": dict(..., use_apg_support_refresh=True, use_gacc_angular_cycle_closure=True)
```
