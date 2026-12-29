# C119 RHA — statement-level pseudocode

Constants: `KAPPA = 4.0`, `EPS = 1e-12`, env kill switch `GLIA_H6_RHA`.

```
# ---------------------------------------------------------------- new module
function flag_enabled(cfg):
    if env("GLIA_H6_RHA") == "0": return False
    return bool(getattr(cfg, "use_robust_huber_anchor", False))

function huber_anchor_loss(res_sq, kappa=KAPPA):
    stats = {samples:0, res_mean:0, scale:0, weight_mean:0, tail_frac:0,
             grad_tail_frac:0, res_max:0, fallback:0}
    if res_sq is None or numel(res_sq) == 0:
        stats.fallback = 1
        return (mean(res_sq) if numel>0 else 0), stats
    r_det = detach(res_sq).float().reshape(-1)
    if not isfinite(r_det).all() or not isfinite(res_sq).all():
        stats.fallback = 1
        return res_sq.float().mean(), stats          # fail-closed to parent MSE
    if not isfinite(kappa) or kappa <= 0:
        stats.fallback = 1
        return res_sq.float().mean(), stats
    n = r_det.numel(); r_pos = clamp_min(r_det, 0)
    s2 = detach(mean(r_pos))
    if s2 <= EPS:
        stats = {samples:n, zeros...}
        return sum(res_sq * 0.0), stats              # zero loss, zero gradient
    ks2 = kappa * s2                                 # detached scalar
    r_grad = clamp_min(res_sq.float().reshape(-1), 0)
    rho = 2 * ks2 * (sqrt(1 + r_grad / ks2) - 1)     # per-sample surrogate
    loss = mean(rho)
    # write-only telemetry (detached)
    w = rsqrt(1 + r_pos / ks2)                       # d rho / d r in (0, 1]
    tail = r_pos > ks2
    stats.samples = n; stats.res_mean = s2; stats.scale = s2
    stats.weight_mean = mean(w)
    stats.tail_frac = sum(r_pos[tail]) / sum(r_pos)  (0 if no tail)
    stats.grad_tail_frac = sum((r_pos*w)[tail]) / sum(r_pos*w) (0 if no tail)
    stats.res_max = max(r_pos)
    return loss, stats

class Stats:
    reset(keep_total): calls=0; samples=0; sums=0; res_max=0; fallbacks=0
    add(st): calls+=1; calls_total+=1; accumulate samples and means
    record(task):
        rec = {event:"h6_c119_rha", phase:"task_end", task:task,
               rha_active:1, rha_calls, rha_calls_total, rha_samples,
               rha_res_mean, rha_scale_mean, rha_weight_mean,
               rha_tail_frac_mean, rha_grad_tail_frac_mean, rha_res_max,
               rha_fallback_calls, rha_kappa:4.0}
        reset(keep_total=True)
        return rec

# ------------------------------------------------- bicyc_lebt._distill_routed
# inside the `_dmode == "mse"` chain, default branch (was: L_new2old = F.mse_loss(...))
elif _w is None:
    cfg = cfg_of(self._h6_hooks)
    if flag_enabled(cfg):
        r = mean_over_S( (z_old_hat - z_old)^2 )          # per-sample (B,)
        L_new2old, st = huber_anchor_loss(r)
        acc = self._h6_c119_rha_acc or Stats()
        acc.add(st)
    else:
        L_new2old = F.mse_loss(z_old_hat, z_old)          # parent, bit-identical

# unchanged downstream:
L_old2new = F.mse_loss(z_new_hat, z_new.detach())
... cycles, pair, lam_bi = 2.95 * task_scale * bh.scale * frac_gain ...
kd = lam_bi * (L_new2old + L_old2new) + lambda_cycle * (...) + lambda_pair * L_pair
return base_loss + kd, kd

# ------------------------------------------- bicyc_lebt_apg.post_train_process
super().post_train_process(t, trn_loader)
acc = getattr(self, "_h6_c119_rha_acc", None)
if acc is not None and flag_enabled(cfg_of(self._h6_hooks)):
    try:
        self._apg_emit(acc.record(task=t))                # write-only
    except Exception: print skipped (never breaks a run)
```
