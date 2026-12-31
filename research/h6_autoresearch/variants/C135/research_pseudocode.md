# C135 LCT-A — statement-level pseudocode

Constants: `EMA_DECAY=0.95`, `D_RAMP=20.0`, `RIDGE_REL=1e-8`, `_EPS=1e-12`,
`ENV_FLAG="GLIA_H6_C135_LCT"`.

```
function flag_enabled(cfg):
    if env(GLIA_H6_C135_LCT) == "0": return False
    return bool(cfg is not None and cfg.use_linearized_cov_transport)

function init_state(owner):
    if owner has _lct_B: return
    owner._lct_B = 1
    owner._lct_ema = None
    owner._lct_ref_sum = 0.0 ; owner._lct_ref_n = 0 ; owner._lct_ref = None
    owner._lct_D = 0.0
    owner._lct_batches = 0 ; owner._lct_events = 0 ; owner._lct_classes = 0
    owner._lct_blend_last = 0.0
    owner._lct_reported = {}
    for name in (resid, tr_ratio, cond_mc, cond_lin, cond_old, shape_fro):
        owner._lct_sum_name = 0.0 ; owner._lct_cnt_name = 0

function reset_task(owner, B):                 # called once per task (pre_train_process)
    init_state(owner)
    owner._lct_B = max(1, int(B))
    owner._lct_ema = None ; owner._lct_ref_sum = 0.0 ; owner._lct_ref_n = 0
    owner._lct_ref = None ; owner._lct_D = 0.0 ; owner._lct_batches = 0
    owner._lct_events = 0 ; owner._lct_classes = 0 ; owner._lct_blend_last = 0.0
    owner._lct_reported = {}
    zero all sums/counts

function observe_mastery(owner, base_loss):    # called once per training batch
    init_state(owner)
    l = float(base_loss); if not finite(l) or l < 0: l = 0.0
    owner._lct_ema = l if owner._lct_ema is None else 0.95*owner._lct_ema + 0.05*l
    B = max(1, owner._lct_B)
    owner._lct_batches += 1
    if owner._lct_ref is None:
        owner._lct_ref_sum += l ; owner._lct_ref_n += 1
        if owner._lct_ref_n >= B:
            owner._lct_ref = max(owner._lct_ref_sum / owner._lct_ref_n, 1e-12)
    else:
        mu = clamp(1 - owner._lct_ema / max(owner._lct_ref, 1e-12), 0, 1)
        owner._lct_D += mu / B
    return owner._lct_D

function mastery_blend(owner):                 # g(D), no dead zone
    D = owner._lct_D
    if not finite(D) or D <= 0: return 0.0
    u = D / 20.0
    if u >= 1: return 1.0
    return u * u

function linear_covariance(X, Y):              # float64
    if X, Y not finite or X.shape != Y.shape or rows < 4: return (None, {})
    Xc = X - mean(X, 0) ; Yc = Y - mean(Y, 0) ; d = n - 1
    Sxx = sym(Xc^T Xc / d) ; Sxy = Xc^T Yc / d ; Syy = sym(Yc^T Yc / d)
    lam = 1e-8 * tr(Sxx) / S
    A = Sxx + lam * I
    W = solve(A, Sxy)                          # lstsq fallback
    Sigma_lin = sym(W^T A W) ; clip tiny negative eigenvalues
    tr_mc = tr(Syy) ; tr_lin = tr(Sigma_lin)
    stats = {tr_mc, tr_lin, tr_ratio = tr_lin/tr_mc,
             resid_frac = 1 - tr_lin/tr_mc, resid_min_eig, resid_max_eig}
    return (Sigma_lin, stats)

function transported_covariance(pgq, mu, cov_old, samples_new, blend):
    if blend <= 0: return (None, {})
    if pgq is None or pgq.mode != "qmc_gaussian_closure": return (None, {})
    X = pgq.cloud_from_gaussian(mu, cov_old)   # deterministic (fixed QMC Z)
    Y = samples_new
    if X is None or Y is None or X.shape != Y.shape: return (None, {})
    Sigma_lin, st = linear_covariance(X, Y)
    if Sigma_lin is None: return (None, {})
    Sigma_mc = sym(Cov(Y))                     # float64
    Sigma_out = sym((1 - blend) * Sigma_mc + blend * Sigma_lin)
    clip tiny negative eigenvalues
    if not finite(Sigma_out): return (None, {})
    st.blend = blend ; st.cond_old = corr_cond(cov_old)
    st.cond_mc = corr_cond(Sigma_mc) ; st.cond_lin = corr_cond(Sigma_lin)
    st.cond_out = corr_cond(Sigma_out)
    st.shape_fro_mc_lin = corr_shape_fro(Sigma_mc, Sigma_lin)
    return (float32(Sigma_out), st)

function record_boundary(owner, stats_list, blend):
    owner._lct_blend_last = blend ; owner._lct_events += 1
    for st in stats_list:
        owner._lct_classes += 1 ; accumulate finite stats

function telemetry_record(owner, task):
    dn = classes - reported.classes ; dev = events - reported.events
    emit {event: "h6_c135_lct", phase: "task_end", task,
          lct_active: 1.0 if dev > 0 else 0.0,
          lct_boundaries_delta: dev, lct_classes_delta: dn,
          lct_blend_last_delta: owner._lct_blend_last,
          lct_mastery_epochs_delta: owner._lct_D,
          lct_resid_frac_mean_delta, lct_tr_ratio_mean_delta,
          lct_cond_mc_mean_delta, lct_cond_lin_mean_delta,
          lct_cond_old_mean_delta, lct_shape_fro_mean_delta: per-task means}
    update reported snapshot
```

Integration (per task `t`):

```
pre_train_process(t, trn_loader):
    ... parent hooks ...
    if flag_enabled(cfg):
        B = len(trn_loader) or len(dataset)//batch_size or 1
        reset_task(self, B)

train_backbone(t, ...):
    for epoch, batch:
        ...
        total_loss.backward()
        if flag_enabled(cfg):
            observe_mastery(self, cls_loss)

adapt_distributions(t) -> _adapt_unrouted_quadrature (t < onset) | _adapt_routed:
    ... parent adapter refit (+ C122 AVP closure) ...
    if flag_enabled(cfg):
        g = mastery_blend(self)
    for c in old classes:
        samples_new = map_class(c, old_means[c], old_covs[c], A_g/adapter)
        cov_raw_new = Cov(samples_new)
        if flag_enabled(cfg) and g > 0:
            cov_new_candidate, st = transported_covariance(pgq, old_means[c], old_covs[c], samples_new, g)
            if cov_new_candidate is not None:
                cov_raw_new = cov_new_candidate ; collect st
            else:
                self._lct_fallback += 1
        cov_new = shrink_cov(cov_raw_new, self.shrink)
        self.means[c] = mean(samples_new) ; self.covs[c] = cov_new
        (routed path also writes self.covs_raw[c] = cov_raw_new)
    if flag_enabled(cfg) and g > 0:
        record_boundary(self, stats, g)

create_distributions(t, ...):
    ... parent create ...
    if flag_enabled(cfg):
        self._apg_emit(telemetry_record(self, t))
```
