# C120 VPL — statement-level pseudocode

Constants: `RIDGE_REL = 1e-3`, `EPS = 1e-12`, env kill switch `GLIA_H6_VPL`.

```
function flag_enabled(cfg):
    if env("GLIA_H6_VPL") == "0": return False
    return bool(getattr(cfg, "use_refit_last_layer_varpro", False))

function last_linear(adapter):
    if not isinstance(adapter, Sequential) or len(adapter) < 2: return None, None
    last = adapter[-1]
    if not isinstance(last, Linear): return None, None
    return adapter[:-1], last          # trunk shares parameters with adapter

@no_grad
function accumulate_normal_equations(trunk, last, pair_iter, device):
    HH = None; HY = None; yy = yp = pp = 0; n = 0
    for (z_old, z_new) in pair_iter:
        z_old, z_new = detach float32 on device
        h = trunk(z_old).float()                       # (B, H)
        ha = concat([h, ones(B,1)], dim=1).double()    # (B, H+1)
        y  = z_new.double()                            # (B, S)
        if HH is None:
            HH = zeros(H+1, H+1, float64); HY = zeros(H+1, S, float64)
        HH += ha^T @ ha;  HY += ha^T @ y
        pred = last(h).double()
        yy += sum(y*y); yp += sum(pred*y); pp += sum(pred*pred)
        n  += B
    return {HH, HY, yy, yp, pp, n, hidden, out, dim}

function solve_ridge_last_layer(HH, HY, ridge_rel):
    d = rows(HH); tr = trace(HH)
    lam = ridge_rel * max(tr / d, EPS)
    A = HH + lam * I
    W = solve(A, HY)   (fallback: lstsq(A, HY))
    return W, lam

function mse_from_normal_equations(HH, HY, yy, W, n):
    return max(0, (sum(W * (HH @ W)) - 2*sum(W * HY) + yy) / (n * cols(W)))

function mse_before(acc):
    return max(0, (acc.pp - 2*acc.yp + acc.yy) / (acc.n * acc.out))

function apply_last_layer(last, W):                    # W: (H+1, S)
    last.weight.data = W[:-1].T ;  last.bias.data = W[-1]

@no_grad
function varpro_close_last_layer(adapter, old_model, model, trn_loader, device):
    st = defaults(applied=0, fallback=1, reason="")
    try:
        trunk, last = last_linear(adapter)
        if trunk is None: st.reason="unsupported_arch"; return st
        loader = DataLoader(trn_loader.dataset, batch_size=trn_loader.batch_size,
                            num_workers=0, shuffle=False, drop_last=False)
        pair_iter = ((old_model(images).float(), model(images).float())
                     for images, _ in loader)
        acc = accumulate_normal_equations(trunk, last, pair_iter, device)
        if acc.n < 2 or acc.HH is None: st.reason="empty_or_missing"; return st
        if not finite(acc.HH, acc.HY, acc.yy): st.reason="non_finite_stats"; return st
        W_new, lam = solve_ridge_last_layer(acc.HH, acc.HY, ridge_rel)
        if not finite(W_new): st.reason="non_finite_solution"; return st
        before = mse_before(acc)
        after  = mse_from_normal_equations(acc.HH, acc.HY, acc.yy, W_new, acc.n)
        if not finite(before, after): st.reason="non_finite_mse"; return st
        W_old = concat([last.weight.double().T, last.bias.double()[None]], dim=0)
        st.fill(ridge=lam, mse_before=before, mse_after=after,
                rel_improve=(before-after)/max(before,EPS),
                delta_w_norm=norm(W_new-W_old), w_norm_before, w_norm_after)
        if after > before + 1e-12*max(1, before):
            st.reason = "non_monotone_rejected"; return st
        apply_last_layer(last, W_new)
        st.applied = 1; st.fallback = 0; st.reason = "ok"
        return st
    except Exception as exc:
        st.reason = "exception:" + type(exc).__name__
        return st

function telemetry_record(st, task):
    return {event:"h6_c120_vpl", phase:"boundary", task:task,
            vpl_active:1, vpl_applied, vpl_fallback, vpl_reason,
            vpl_samples, vpl_dim, vpl_hidden, vpl_ridge,
            vpl_mse_before, vpl_mse_after, vpl_rel_improve,
            vpl_delta_w_norm, vpl_w_norm_before, vpl_w_norm_after}

# ------------------------- bicyc_lebt: both refit paths (_adapt_unrouted_quadrature
#                            and _adapt_routed), immediately before adapter.eval()
if flag_enabled(cfg_of(self._h6_hooks)):
    st = varpro_close_last_layer(adapter, self.old_model, self.model,
                                 trn_loader, self.device)
    self._h6_c120_vpl_stats = st
    if hasattr(self, "_apg_emit"):
        try: self._apg_emit(telemetry_record(st, task=t))
        except Exception: print skipped
adapter.eval()
# state write (QMC closure on A_g) and everything else unchanged
```
