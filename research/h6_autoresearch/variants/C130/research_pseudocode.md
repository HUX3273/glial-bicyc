# C130 SCTW — statement-level pseudocode

## 1. Module state (on the Appr owner; reset at every task start)

    owner._sctw_new_sum    := 0.0    # sum_b ||z_new,b||^2 over refit pairs
    owner._sctw_old_sum    := 0.0    # sum_b ||z_old,b||^2
    owner._sctw_pairs      := 0
    owner._sctw_tr_new_sum := 0.0    # sum_c tr(Sigma_c^trans)
    owner._sctw_tr_old_sum := 0.0    # sum_c tr(Sigma_c^old)
    owner._sctw_classes    := 0
    owner._sctw_last       := {}

## 2. accumulate_pairs(owner, z_new, z_old)     # epoch 0 of the routed refit only

    with no_grad:
        n_new := sum(z_new.detach().float()^2)
        n_old := sum(z_old.detach().float()^2)
        n     := z_new.shape[0]
    if finite(n_new) and finite(n_old) and n > 0:
        owner._sctw_new_sum += n_new
        owner._sctw_old_sum += n_old
        owner._sctw_pairs   += n

## 3. accumulate_class(owner, tr_new, tr_old)   # once per transported old class

    if finite(tr_new) and finite(tr_old) and tr_old > 1e-8 and tr_new > 0:
        owner._sctw_tr_new_sum += tr_new
        owner._sctw_tr_old_sum += tr_old
        owner._sctw_classes    += 1

## 4. feature_scale_ratio(owner) / cohort_dilation(owner)

    r := owner._sctw_new_sum / owner._sctw_old_sum       if pairs > 0 and old_sum > eps else 0
    d := owner._sctw_tr_new_sum / owner._sctw_tr_old_sum if classes > 0 and old_sum > eps else 0

## 5. gauge_of(dilation, r)

    if not (dilation > 0 and r > 0 and finite(dilation) and finite(r)):
        return (1.0, 0.0)
    x := log(dilation / r)
    if not finite(x):
        return (1.0, 0.0)
    if |x| <= 0.05:
        return (1.0, x)
    g := exp(-sign(x) * (|x| - 0.05))
    g := clip(g, 0.5, 2.0)
    return (g, x)

## 6. compute_gauge(owner)

    r := feature_scale_ratio(owner)
    d := cohort_dilation(owner)
    (g, x) := gauge_of(d, r)
    rec := { "sctw_active": 1,
             "sctw_classes": classes,
             "sctw_pairs": pairs,
             "sctw_r": r,
             "sctw_dilation": d,
             "sctw_log_dev": x,
             "sctw_gain": g,
             "sctw_applied": 1.0 if |g - 1| > 1e-12 else 0.0 }
    owner._sctw_last := rec
    return rec

## 7. Hook A — bicyc_lebt.Appr.pre_train_process (after LEBT build)

    if flag_enabled(self._h6_hooks.cfg):
        reset_task(self)          # zero all _sctw_* accumulators

## 8. Hook B — bicyc_lebt.Appr._adapt_routed

    ...
    old_means := self.means.clone()
    old_covs  := self.covs.clone()
    if flag_enabled(cfg):
        sctw_on := True
    else:
        sctw_on := False
    ...
    for epoch in range(self.nepochs // 2):
        for images, targets in trn_loader:
            with no_grad:
                z_new := self.model(images)
                z_old := self.old_model(images)
            if sctw_on and epoch == 0:
                accumulate_pairs(self, z_new, z_old)
            ... parent adapter refit (unchanged) ...
    ...
    with no_grad:
        for c in range(self.means.size(0)):
            samples_new := _pgq.map_class(c, old_means[c], old_covs[c], A_g, device)
            mu_new      := samples_new.mean(0)
            cov_raw_new := cov(samples_new.T)
            cov_new     := shrink_cov(cov_raw_new, self.shrink)   # parent
            ...
            self.means[c] := mu_new
            self.covs[c]  := cov_new
            if sctw_on:
                accumulate_class(self, trace(cov_new), trace(old_covs[c]))
            ...
            self.covs_raw[c] := cov_raw_new
        if sctw_on:
            rec := compute_gauge(self)
            g   := rec["sctw_gain"]
            if |g - 1| > 1e-12:
                for c in range(self.means.size(0)):      # all transported old classes
                    self.covs[c]     := self.covs[c] * g
                    self.covs_raw[c] := self.covs_raw[c] * g
            self._apg_emit(telemetry_record(self, t))    # try/except, never raises
        ... parent tail (pgq.record_task, diagnostics, shadow) ...

## 9. Flag / config

    H6InvariantConfig.use_transport_scale_consistency: bool = False   # appended last
    candidate_h6_config("H6-AR")["use_transport_scale_consistency"] = True
    flag_enabled(cfg) := GLIA_H6_SCTW != "0" and bool(cfg.use_transport_scale_consistency)
