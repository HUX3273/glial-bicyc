# C144 BTCD — statement-level pseudocode

Input per refit batch in `bicyc_lebt._adapt_unrouted_quadrature` (map = `adapter`)
and `bicyc_lebt._adapt_routed` (map = `A_g = ctl.wrap(adapter, "A")`):
  z_old, z_new: (B, S) detached model features; targets: (B,) labels; old_means: (n_old, S)

```
function flag_enabled(cfg):
    return env(GLIA_H6_C144_BTCD) != "0" and bool(getattr(cfg, "use_c144_transport_competition_damping", False))

function old_prototype_directions(old_means):
    if old_means is None or old_means.ndim != 2 or old_means.shape[0] <= 0: return None
    M <- detach(old_means).float() / max(||detach(old_means).float()||_2 row-wise, 1e-8)
    return M if all finite else None

function class_centroids(z, targets):
    zf <- detach(z).float(); out <- []
    for u in unique(detach(targets)):
        mask <- (targets == u)
        if sum(mask) < 2: continue                      # single-sample class has no centroid
        mu <- mean(zf[mask], dim=0)
        n <- ||mu||_2
        if n <= 1e-8 or not finite(n): continue
        out.append(mu / n)
    return stack(out) if out non-empty else None

function penalty(A_g, M_old, z_old, z_new, targets, old_means, weight=1.0):
    stats <- zeros(btcd_valid, btcd_batches, btcd_pairs, btcd_align_old, btcd_align_new, btcd_gain, btcd_hinge)
    zero <- scalar 0 on z_new.device
    if old_means is None or M_old is None or M_old.shape[0] <= 0 or targets is None:
        return (zero, stats)
    n_old <- M_old.shape[0]
    C_old <- class_centroids(z_old, targets); C_new <- class_centroids(z_new, targets)
    if C_old is None or C_new is None or C_old.shape[0] != C_new.shape[0]: return (zero, stats)
    K <- C_old.shape[0]
    M <- M_old.to(C_old.device, dtype=C_old.dtype)
    align_old <- mean(M @ C_old^T).detach()             # old model's own alignment (constant)
    if not finite(align_old): return (zero, stats)
    P <- A_g(old_means)                                  # differentiable through adapter / A_g
    if P.ndim != 2 or P.shape[0] != n_old: return (zero, stats)
    P <- P.float() / max(||P.float()||_2 row-wise, 1e-8)
    align_new <- mean(P @ C_new^T)                       # gradient only through P
    if not finite(align_new.detach()): return (zero, stats)
    gain <- align_new - align_old
    hinge <- max(gain, 0)                                # one-sided: zero when no alignment increase
    loss <- weight * hinge
    stats <- {valid=1, batches=1, pairs=n_old*K, align_old, align_new.detach(), gain.detach(), hinge.detach()}
    return (loss, stats)

function new_state():
    return {batches:0, pairs:0, align_old_sum:0, align_new_sum:0, gain_sum:0, hinge_sum:0, hinge_max:0}

function accumulate(state, stats):
    if stats is None or stats.btcd_batches <= 0: return state
    state.batches += 1; state.pairs += stats.btcd_pairs
    state.align_old_sum += stats.btcd_align_old; state.align_new_sum += stats.btcd_align_new
    state.gain_sum += stats.btcd_gain; state.hinge_sum += stats.btcd_hinge
    state.hinge_max = max(state.hinge_max, stats.btcd_hinge)
    return state

function telemetry_record(state, task, phase="adapt"):
    b <- state.batches; denom <- max(1, b)
    return {"event":"h6_c144_btcd", "phase":phase, "task":float(task),
            "btcd_active":1.0, "btcd_batches":float(b), "btcd_pairs":float(state.pairs),
            "btcd_align_old": state.align_old_sum / denom if b > 0 else 0.0,
            "btcd_align_new": state.align_new_sum / denom if b > 0 else 0.0,
            "btcd_gain":      state.gain_sum / denom if b > 0 else 0.0,
            "btcd_hinge":     state.hinge_sum / denom if b > 0 else 0.0,
            "btcd_hinge_max": float(state.hinge_max)}
```

Wiring in both refit loops (`_adapt_unrouted_quadrature` and `_adapt_routed`):

```
cfg <- getattr(getattr(self, "_h6_hooks", None), "cfg", None)
on <- h6_c144_btcd.flag_enabled(cfg)
state <- h6_c144_btcd.new_state() if on else None
M_old <- h6_c144_btcd.old_prototype_directions(old_means) if on else None
for epoch in range(self.nepochs // 2):
    adapter.train()
    for images, targets in trn_loader:
        ... compute z_old, z_new (no_grad), loss_cur (and support anchor, alpha loss_ac, margin)
        if state is not None:
            try:
                L_btcd, bstats <- h6_c144_btcd.penalty(map, M_old, z_old, z_new, targets, old_means)
                loss <- loss + L_btcd
                h6_c144_btcd.accumulate(state, bstats)
            except Exception: print("[c144-btcd] penalty skipped", ...)
        loss.backward(); clip_grad_norm_(adapter.parameters(), 1.0); optimizer.step()
    lr_scheduler.step()
if state is not None:
    emit <- getattr(self, "_apg_emit", None)
    if emit is not None: emit(h6_c144_btcd.telemetry_record(state, task=int(t)))
```
