# C102 WCA — statement-level pseudocode

Training-path change limited to the default new->old anchor branch of
`bicyc_lebt.Appr._distill_routed` on LEBT-active tasks.  `B` = batch size
(256), `S` = 64.  All teacher statistics are computed from the detached
`z_old`.

## 1. Module `h6_c102_wca.py`

```
ENV_FLAG      = "GLIA_H6_WCA"
READOUT_SHRINK = 3.0      # canonical readout shrink_cov(cov, 3) constant
READOUT_EPS    = 1e-8

function flag_enabled(cfg):
    if os.environ.get(ENV_FLAG, "").strip() == "0": return False
    if cfg is None: return False
    return bool(getattr(cfg, "use_whitened_batch_anchor", False))


function whitened_anchor(z_hat [B,S], z_old [B,S], shrink=3.0, eps=1e-8):
    assert z_hat.ndim == 2 and z_old.ndim == 2 else raise ValueError
    assert z_hat.shape == z_old.shape else raise ValueError
    B, S = z_hat.shape
    assert B >= 2 and S >= 1 else raise ValueError
    assert z_hat.device == z_old.device else raise ValueError

    work = float32 if z_hat.dtype in (float16, bfloat16) else z_hat.dtype
    new = z_hat.to(work)                 # differentiable
    old = z_old.detach().to(work)        # constant
    assert isfinite(new).all() and isfinite(old).all() else raise FloatingPointError

    eye   = I_S
    mu_o  = old.mean(dim=0)                                   # [S]
    xo    = old - mu_o
    cov_o = sym( (xo^T @ xo) / B )                            # [S,S]
    tr_o  = trace(cov_o); assert isfinite(tr_o)
    diag_mean = tr_o / S
    M = sym( cov_o + shrink * max(diag_mean, 0) * eye ) + eps * eye
    d = diag(M); assert (d > 0).all() else raise RuntimeError
    inv_sqrt = d.clamp_min(1e-30).rsqrt()
    C = sym( M * inv_sqrt[:,None] * inv_sqrt[None,:] )        # correlation form
    try: P_raw = linalg.inv(C) except -> raise RuntimeError
    P_raw = sym(P_raw)
    tr_p  = trace(P_raw); assert isfinite(tr_p) and tr_p > 0 else raise RuntimeError
    P = sym( P_raw * (S / tr_p) )                             # tr(P) = S

    r    = new - old
    quad = ((r @ P) * r).sum(dim=1)                           # [B]
    loss = quad.mean() / S
    assert isfinite(loss) else raise FloatingPointError

    with no_grad:
        parent_mse = F.mse_loss(new.detach(), old)
        ev_c   = eigvalsh(C.detach()).clamp_min(1e-30)
        p_min  = (S / tr_p) / ev_c.max()
        p_max  = (S / tr_p) / ev_c.min()
        frob_dev = ||P.detach() - I_S||_F / sqrt(S)
        stats = { c102_wca_loss, c102_wca_parent_mse,
                  c102_wca_ratio = loss/parent_mse if parent_mse > 0 else 0,
                  c102_wca_feature_power = diag_mean,
                  c102_wca_p_min, c102_wca_p_max,
                  c102_wca_cond = p_max / max(p_min, 1e-30),
                  c102_wca_frob_dev }
    return loss, stats


class WCAStats:
    reset(): batches=0; sums for MEAN_KEYS; mins/maxs for EXTREME_KEYS
    update(stats): batches+=1; accumulate finite values; update min/max
    task_record(task):
        n = max(batches, 1)
        return { event="h6_c102_wca", phase="task_end", task=task,
                 c102_wca_active = 1 if batches>0 else 0,
                 c102_wca_batches = batches,
                 <key>_mean for every MEAN key,
                 <key>_min / <key>_max for EXTREME keys }
```

## 2. `bicyc_lebt.Appr._distill_routed` — default anchor branch

```
...
elif _w is None:
    _wca_cfg = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
    if h6_c102_wca.flag_enabled(_wca_cfg):
        L_new2old, _wca_stats = h6_c102_wca.whitened_anchor(z_old_hat, z_old)
        _wca_acc = getattr(self, "_c102_acc", None)
        if _wca_acc is not None:
            _wca_acc.update(_wca_stats)
    else:
        L_new2old = F.mse_loss(z_old_hat, z_old)
else:
    L_new2old = (((z_old_hat - z_old) ** 2).mean(1) * _w).mean()
```

Everything else (L_old2new, cycles, L_pair, L_tctc_geom, L_engram,
`lam_bi = 2.95 * ...`, kd composition, optimizer, clip, readout, state)
unchanged.

## 3. `bicyc_lebt_apg.Appr.__init__` / `post_train_process`

```
# __init__ after self._h6_hooks = H6InvariantHooks(self._h6_cfg)
self._c102_acc = None
if self._h6_cfg is not None and h6_c102_wca.flag_enabled(self._h6_cfg):
    self._c102_acc = h6_c102_wca.WCAStats()

# post_train_process (after the C074 TTFC telemetry block)
_c102_acc = getattr(self, "_c102_acc", None)
if _c102_acc is not None and _c102_acc.batches > 0:
    try:
        self._apg_emit(_c102_acc.task_record(int(t)))
        _c102_acc.reset()
    except Exception: print("[c102-wca] telemetry skipped")
```

## 4. Config

```
H6InvariantConfig:  use_whitened_batch_anchor: bool = False   # appended last
glia61/config.py  :  H6-AR dict(..., use_whitened_batch_anchor=True)
FROZEN_H6_EFF unchanged (hash 2d93f81d...b287)
```
