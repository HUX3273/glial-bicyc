# C100 — MSKD moment-sufficient anchor (statement-level pseudocode)

## 1. Pure anchor (`src/approach/h6_c100_mskd.py`)

```python
ENV_FLAG = "GLIA_H6_MSKD"

def flag_enabled(cfg):
    if env[ENV_FLAG] == "0": return False
    return bool(getattr(cfg, "use_moment_sufficient_anchor", False))

def bures_wasserstein_anchor(z_hat, z_old, *, eps=1e-6):
    # z_hat [B,S] differentiable (D_g(z_new)); z_old [B,S] frozen teacher
    if z_hat.ndim != 2 or z_old.ndim != 2: raise ValueError
    if z_hat.shape != z_old.shape: raise ValueError
    if B < 2: raise ValueError("needs batch >= 2 for covariance")
    if z_hat.device != z_old.device: raise ValueError

    work_dtype = float32 if dtype in (fp16, bf16) else dtype
    new = z_hat.to(work_dtype)
    old = z_old.detach().to(work_dtype)
    if not (isfinite(new).all() and isfinite(old).all()):
        raise FloatingPointError

    mu_new = new.mean(dim=0)
    mu_old = old.mean(dim=0)
    mean_term = ||mu_new - mu_old||^2 / S

    xn = new - mu_new;  xo = old - mu_old
    cov_n = sym((xn^T xn) / B)
    cov_o = sym((xo^T xo) / B)

    # shared scale-adaptive jitter so both square roots are differentiable;
    # identical jitter keeps the identity case exactly zero
    var_scale = 0.5 * (trace(cov_n.detach()) + trace(cov_o)) / S
    jitter = eps * clamp(var_scale, min=1e-8)
    cov_n = cov_n + jitter * I
    cov_o = cov_o + jitter * I

    with no_grad():
        evals_o, evecs_o = eigh(cov_o)
        sqrt_o = sym((evecs_o * sqrt(clamp(evals_o, min=0))) @ evecs_o^T)

    mid = sym(sqrt_o @ cov_n @ sqrt_o)
    evals_m, _ = eigh(mid)
    trace_sqrt = sqrt(clamp(evals_m, min=1e-12)).sum()

    cov_cost = (trace(cov_n) + trace(cov_o).detach() - 2 * trace_sqrt) / S
    loss = mean_term + cov_cost

    with no_grad():
        parent_mse = mse_loss(new.detach(), old)      # counterfactual comparison
        stats = {c100_w2_total, c100_w2_mean_term, c100_w2_cov_term,
                 c100_parent_mse, c100_pairing_excess, c100_feature_power}
    return loss, stats

class MomentAnchorStats:
    update(stats): batches += 1; sum six keys
    task_record(t): {event: h6_c100_mskd, phase: task_end, task: t,
                     c100_mskd_active: 1 if batches>0 else 0,
                     c100_mskd_batches, c100_w2_total_mean, c100_w2_mean_term_mean,
                     c100_w2_cov_term_mean, c100_parent_mse_mean,
                     c100_pairing_excess_mean, c100_feature_power_mean,
                     c100_w2_ratio_mean}
    reset()
```

Derivation of the covariance term: for `N(0,Σ₁), N(0,Σ₂)` the squared
2-Wasserstein distance is `tr(Σ₁+Σ₂−2(Σ₁^{1/2}Σ₂Σ₁^{1/2})^{1/2})`; divide
by `S` so both terms have the parent MSE per-entry units and degree-2 scale
homogeneity (`z -> alpha z => loss -> alpha² loss`).

## 2. Training-path wiring (`bicyc_lebt.Appr._distill_routed`)

```python
# ... in the D-direction anchor branch, default (_w is None, _dmode == "mse"):
elif _w is None:
    _mskd_cfg = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
    if h6_c100_mskd.flag_enabled(_mskd_cfg):
        L_new2old, _mskd_stats = h6_c100_mskd.bures_wasserstein_anchor(
            z_old_hat, z_old)
        _mskd_acc = getattr(self, "_c100_acc", None)
        if _mskd_acc is not None:
            _mskd_acc.update(_mskd_stats)
    else:
        L_new2old = F.mse_loss(z_old_hat, z_old)

# unchanged after the anchor:
L_old2new = F.mse_loss(z_new_hat, z_new.detach())
# ... cycles, pair, TCTC, engram, kd = lam_bi*(L_new2old + L_old2new) + ...
# return base_loss + kd, kd
```

Only `L_new2old` changes; `lambda_bi`, masks, transport, prototypes, readout,
optimizer and clip are untouched. Backbone receives the anchor gradient
through `D_g(z_new)`; `D_g` is also trained by the same moment loss.

## 3. Telemetry wiring (`bicyc_lebt_apg.Appr`)

```python
# __init__ after self._h6_cfg is built:
self._c100_acc = None
if self._h6_cfg is not None and h6_c100_mskd.flag_enabled(self._h6_cfg):
    self._c100_acc = h6_c100_mskd.MomentAnchorStats()

# post_train_process(t), after super() and TTFC telemetry:
acc = getattr(self, "_c100_acc", None)
if acc is not None and acc.batches > 0:
    self._apg_emit(acc.task_record(int(t)))
    acc.reset()
```

## 4. Config

```python
# h6_invariant_ops.H6InvariantConfig (appended last, default False)
use_moment_sufficient_anchor: bool = False

# glia61.config.H6-AR (stable Controller variant): add
use_moment_sufficient_anchor=True
# FROZEN_H6_EFF and config_hash unchanged (2d93f81d...b287)
```

## 5. Verification pseudocode (CPU tests)

```
V1 identity:      loss(z,z) == 0 within 1e-9, cov_term == 0
V2 translation:   z + delta -> mean_term == ||delta||^2/S, cov_term == 0
V3 covariance:    z_hat = alpha*z_old (centered) -> cov_term == (alpha-1)^2 tr(cov)/S
V4 gauge:         loss(3 z_hat, 3 z_old) == 9 loss(z_hat, z_old)
V5 permutation:   loss(perm(z_hat), z_old) == loss(z_hat, z_old);
                  grad field equal; parent mse changes
V6 gradcheck:     float64 finite-difference check on sampled entries
V7 validation:    shape mismatch / B<2 / NaN raise
V8 autograd:      z_hat = tanh(z_feat @ w); backward finite nonzero grads
V9 config:        H6-AR flag True; default/ref False; env kill switch;
                  frozen hash; MomentAnchorStats means/ratio/reset
V10 wiring:       source contains bures_wasserstein_anchor, flag_enabled,
                  MomentAnchorStats, _apg_emit(acc.task_record...), config flag
```
