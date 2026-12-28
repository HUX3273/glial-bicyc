# C097 — SGNA pseudocode (statement level)

```
# ---------------------------------------------------------------- module h6_c097_sgna.py
ENV_FLAG  = "GLIA_H6_SGNA"
MIN_FACTOR = 0.05
EPS_S2     = 1e-12

function flag_enabled(cfg):
    if env[ENV_FLAG] == "0": return False
    return bool(getattr(cfg, "use_scale_gauge_normalized_anchor", False))

function feature_power(z_old):
    if z_old is None: return 0.0
    zf = z_old.detach().float()
    if zf.numel() == 0: return 0.0
    s2 = float(zf.pow(2).mean())
    if not isfinite(s2) or s2 <= 0.0: return 0.0
    return s2

class AnchorScaleGauge:
    ref2 = None; batches = 0; s2_last = 0.0; s2_max = 0.0
    factor_last = 1.0; factor_min = 1.0; factor_sum = 0.0; weaken_max = 0.0

    function observe(z_old):
        s2 = feature_power(z_old)
        if s2 <= 0.0: return 1.0                      # fail open, state unchanged
        if ref2 is None: ref2 = s2                    # run-fixed onset reference
        batches += 1
        s2_last = s2; s2_max = max(s2_max, s2)
        factor = min(1.0, ref2 / max(s2, EPS_S2))     # <= 1, never strengthens
        factor = max(MIN_FACTOR, factor)              # numerical floor only
        factor_last = factor; factor_min = min(factor_min, factor)
        factor_sum += factor; weaken_max = max(weaken_max, 1.0 - factor)
        return factor

    property growth_max: return s2_max / ref2  (0.0 if ref2 is None)

    function stats(): return {batches, ref2, s2_last, growth_max,
                              factor_last, factor_min, factor_mean, weaken_max}

# ---------------------------------------------------------------- glia61/config.py
H6InvariantConfig: add field use_scale_gauge_normalized_anchor: bool = False   # appended last
candidate_h6_config("H6-AR")["use_scale_gauge_normalized_anchor"] = True        # H6-AR only

# ---------------------------------------------------------------- bicyc_lebt_apg.Appr.__init__
after self._h6_hooks = H6InvariantHooks(self._h6_cfg):
    self._sgna = None
    if h6_c097_sgna.flag_enabled(self._h6_cfg):
        self._sgna = h6_c097_sgna.AnchorScaleGauge()

# ---------------------------------------------------------------- bicyc_lebt.Appr._distill_routed
# (inside the LEBT-routed branch, after L_new2old has been produced by whichever
#  D-direction objective is active; z_old = old_model(images) is detached)
    L_new2old = <parent computation unchanged>
    _sgna = getattr(self, "_sgna", None)
    if _sgna is not None:
        L_new2old = L_new2old * _sgna.observe(z_old)
    L_old2new = F.mse_loss(z_new_hat, z_new.detach())          # unchanged
    ...
    kd = lam_bi * (L_new2old + L_old2new)
       + lambda_cycle * (L_cycle_new + L_cycle_old)
       + lambda_pair * L_pair                                   # unchanged
    return base_loss + kd, kd

# ---------------------------------------------------------------- bicyc_lebt_apg.post_train_process
    _sgna = getattr(self, "_sgna", None)
    if _sgna is not None:
        s = _sgna.stats()
        self._apg_emit({"event": "h6_c097_sgna", "phase": "task_end", "task": int(t),
                        "c097_sgna_active": 1,
                        "c097_sgna_batches": int(s["batches"]),
                        "c097_sgna_ref2": float(s["ref2"]),
                        "c097_sgna_s2_last": float(s["s2_last"]),
                        "c097_sgna_growth_max": float(s["growth_max"]),
                        "c097_sgna_factor_last": float(s["factor_last"]),
                        "c097_sgna_factor_min": float(s["factor_min"]),
                        "c097_sgna_factor_mean": float(s["factor_mean"]),
                        "c097_sgna_weaken_max": float(s["weaken_max"])})
```

Notes.
- `z_old` is the frozen previous-model feature tensor of the current batch (`torch.no_grad()`), so the
  factor carries no gradient and the student cannot lower the anchor by shrinking its own features.
- `_distill_routed` is only reached when `lebt_active` is true and `t > 0` (`bicyc_lebt.py`); pre-onset
  tasks (t < 5) run the official `distill_bidirectional` path and are bit-identical to the parent.
- The factor multiplies only `L_new2old`; the adapter (`L_old2new`), cycle and `L_pair` terms keep the
  parent weights so the boundary transport fit is unchanged.
