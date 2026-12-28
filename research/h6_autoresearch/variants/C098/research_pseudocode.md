# C098 — GSG pseudocode (statement level)

```
# ---------------------------------------------------------------- module h6_c098_gsg.py
ENV_FLAG = "GLIA_H6_GSG"

function flag_enabled(cfg):
    if env[ENV_FLAG] == "0": return False
    return bool(getattr(cfg, "use_gauge_consistent_separability", False))

function separability_terms(old_means, new_means, old_covs, new_covs):
    om = detach_float(old_means); nm = detach_float(new_means)
    oc = detach_float(old_covs);  nc = detach_float(new_covs)
    if any is None or om.ndim != 2 or nm.shape != om.shape or om.numel() == 0: return None
    if oc.shape[0] != om.shape[0] or nc.shape[0] != om.shape[0]: return None
    if oc.shape[1:] != (S, S) or nc.shape[1:] != (S, S): return None
    n_c = om.shape[0]
    sb  = sum_c || mu_c  - mean(mu)  ||^2 / n_c
    sbn = sum_c || mu'_c - mean(mu') ||^2 / n_c
    sw  = sum_c tr(Sigma_c)   / n_c
    swn = sum_c tr(Sigma'_c)  / n_c
    if any non-finite or negative: return None
    return (sb, sbn, sw, swn)

function amap_separability_loss_gauge(old_means, new_means, old_covs, new_covs):
    terms = separability_terms(...)
    if terms is None: return 0.0                      # fail open
    sb, sbn, sw, swn = terms
    eps = 1e-8 * max(1.0, sb + sw, sbn + swn)
    r_before = sb  / (sb  + sw  + eps)
    r_after  = sbn / (sbn + swn + eps)                # transported within-class scatter
    if r_before <= 0: return 0.0
    return clip(1 - r_after / r_before, 0.0, 1.0)

function amap_separability_loss_legacy(old_means, new_means, old_covs):
    # diagnostic reference only: identical to h6_invariant_ops.amap_separability_loss
    sb, sbn, sw, _ = separability_terms(old_means, new_means, old_covs, old_covs)
    r_before = sb  / (sb  + sw + eps)
    r_after  = sbn / (sbn + sw + eps)                 # pre-transport sw (mixed gauge)
    return clip(1 - r_after / r_before, 0.0, 1.0)

function exposure_gain_from_sep(sep_loss, scale=1.0):
    return 1.0 / (1.0 + scale * clip(sep_loss, 0.0, 1.0))

# ---------------------------------------------------------------- glia61/config.py
H6InvariantConfig: add field use_gauge_consistent_separability: bool = False   # appended last
candidate_h6_config("H6-AR")["use_gauge_consistent_separability"] = True        # H6-AR only

# ---------------------------------------------------------------- bicyc_lebt_apg.adapt_distributions
    out = super().adapt_distributions(t, trn_loader, val_loader)   # transport write already done
    ...
    if hooks is not None and old_mu is not None and hooks.cfg.use_amap_separability_apg:
        after_mu  = self.means[:old_n].detach()
        after_cov = self.covs[:old_n].detach()
        sep_legacy = amap_separability_loss(old_mu, after_mu, old_cov)
        gsg_on = h6_c098_gsg.flag_enabled(hooks.cfg)
        if gsg_on:
            sep_loss = h6_c098_gsg.amap_separability_loss_gauge(
                           old_mu, after_mu, old_cov, after_cov)
        else:
            sep_loss = sep_legacy
        gain = hooks.amap_apg_separability_gain(sep_loss)       # 1/(1 + scale*sep_loss)
        self._h6_apg_sep_loss = sep_loss
        self._h6_apg_exposure_gain = gain
        self._h6_apg_exposure_events += 1
        emit {"event": "h6_apg_separability", ..., "sep_loss": sep_loss,
              "sep_loss_legacy": sep_legacy, "exposure_gain": gain,
              "apg_old_proj_eff": self.apg_old_proj * gain, ...}
        if gsg_on:
            sb, sbn, sw, swn = separability_terms(old_mu, after_mu, old_cov, after_cov)
            gain_legacy = exposure_gain_from_sep(sep_legacy, hooks.cfg.amap_separability_scale)
            self._c098_calls += 1
            emit {"event": "h6_c098_gsg", "phase": "boundary", "task": int(t),
                  "c098_gsg_active": 1, "c098_gsg_calls": self._c098_calls,
                  "c098_sep_legacy": sep_legacy, "c098_sep_gauge": sep_loss,
                  "c098_gain_legacy": gain_legacy, "c098_gain_gauge": gain,
                  "c098_gauge_excess": sep_loss - sep_legacy,
                  "c098_sb": sb, "c098_sw": sw, "c098_sbn": sbn, "c098_swn": swn,
                  "c098_swn_over_sw": swn / max(sw, 1e-12),
                  "c098_sbn_over_sb": sbn / max(sb, 1e-12)}

# ---------------------------------------------------------------- bicyc_lebt_apg._current_operator (unchanged)
    _proj = apg_old_proj * exposure_gain        # now driven by the gauge-consistent sep_loss
    P_old = I - _proj * (Q_eff Q_eff^T)
    P = (1 - apg_old_mix) * P + apg_old_mix * P_old
```

Notes.
- The readout, the transport write, every training loss and the prototype/covariance state are untouched:
  only the scalar `exposure_gain` that scales the APG old-class projector changes.
- `swn` is read from the transported covariances (`self.covs[:old_n]`) that the parent already wrote at
  this boundary; no extra forward pass, no stored extra state, no data or labels.
- The clip `[0, 1]` and `exposure_gain = 1/(1+sep)` are the parent's; `exposure_gain in [0.5, 1]`.
