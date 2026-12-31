# C136 ARPR-A — statement-level pseudocode

Constants: `EMA_CE=0.95`, `EMA_R=0.05`, `R0=1.0`, `S_MIN=0.25`,
`D_RAMP=20.0`, `ENV_FLAG="GLIA_H6_C136_ARPR"`.

```
function flag_enabled(cfg):
    if env(GLIA_H6_C136_ARPR) == "0": return False
    return bool(cfg is not None and cfg.use_anchor_redundant_protection_release)

function init_state(owner):
    if owner has _arpr_B: return
    owner._arpr_B = 1 ; owner._arpr_ema = None
    owner._arpr_ref_sum = 0.0 ; owner._arpr_ref_n = 0 ; owner._arpr_ref = None
    owner._arpr_D = 0.0 ; owner._arpr_batches = 0
    owner._arpr_r_ema = None ; owner._arpr_r_n = 0
    owner._arpr_s_sum = 0.0 ; owner._arpr_s_min = 1.0 ; owner._arpr_s_max = 1.0
    owner._arpr_release_n = 0 ; owner._arpr_proj_delta_sum = 0.0
    owner._arpr_s_last = 1.0 ; owner._arpr_reported = {}

function reset_task(owner, B):                       # once per task
    init_state(owner) ; reset all task fields (D=0, r_ema=None, counters=0,
    s bounds = 1, reported = {}), owner._arpr_B = max(1, B)

function mastery_gate(D):                            # g(D), no dead zone
    if not finite(D) or D <= 0: return 0.0
    u = D / 20.0
    if u >= 1: return 1.0
    return u * u

function force_release(r_ema):
    if r_ema is None or not finite(r_ema) or r_ema <= 0: return 1.0
    return 1.0 / (1.0 + (r_ema / 1.0)^2)

function release_factor(owner):                      # s in [0.25, 1]
    if not hasattr(owner, "_arpr_D"): return 1.0
    g = mastery_gate(owner._arpr_D)
    if g <= 0: return 1.0
    rho = force_release(owner._arpr_r_ema)
    s = 1.0 - g * (1.0 - rho)
    if not finite(s): return 1.0
    return min(1.0, max(0.25, s))

function observe_batch(owner, base_loss, probe_cls, probe_kd):
    init_state(owner)
    l = float(base_loss); if not finite(l) or l < 0: l = 0.0
    owner._arpr_ema = l if None else 0.95*owner._arpr_ema + 0.05*l
    B = max(1, owner._arpr_B)
    owner._arpr_batches += 1
    if owner._arpr_ref is None:
        owner._arpr_ref_sum += l ; owner._arpr_ref_n += 1
        if owner._arpr_ref_n >= B: owner._arpr_ref = max(mean, 1e-12)
    else:
        mu = clamp(1 - owner._arpr_ema / max(owner._arpr_ref, 1e-12), 0, 1)
        owner._arpr_D += mu / B
    gc = probe_cls.get("before", 0.0) ; gk = probe_kd.get("before", 0.0)
    if finite(gc, gk) and gc > 0 and gk > 0:
        r = gk / gc
        owner._arpr_r_ema = r if None else 0.95*owner._arpr_r_ema + 0.05*r
        owner._arpr_r_n += 1
    s = release_factor(owner)
    owner._arpr_s_last = s ; owner._arpr_s_sum += s
    owner._arpr_s_min = min(owner._arpr_s_min, s)
    owner._arpr_s_max = max(owner._arpr_s_max, s)
    if s < 1 - 1e-9: owner._arpr_release_n += 1
    wsum = sum(owner._h6_apg_pold_weights or [])
    owner._arpr_proj_delta_sum += 0.375 * (1 - s) * wsum
    return s

function telemetry_record(owner, task):
    deltas of batches, r_n, s_sum, release_n, proj_delta_sum vs snapshot
    emit {event: "h6_c136_arpr", phase: "task_end", task,
          arpr_active: 1.0 if batches_delta > 0 else 0.0,
          arpr_batches_delta, arpr_r_n_delta, arpr_r_ema_delta,
          arpr_s_mean_delta, arpr_s_last_delta, arpr_s_min_delta,
          arpr_release_frac_delta, arpr_proj_trace_delta_mean_delta,
          arpr_mastery_epochs_delta: D, arpr_gate_g_delta: mastery_gate(D)}
    update snapshot
```

Integration:

```
pre_train_process(t, trn_loader):
    super().pre_train_process(t, trn_loader)
    if flag_enabled(cfg):
        B = len(trn_loader) or len(dataset)//batch_size or 1
        reset_task(self, B)
    ... rest of parent pre_train_process (APG basis, support prior) ...

train_backbone(t, ...):
    for epoch, batch:
        ...
        probe_cls, probe_kd from _route_features hooks
        total_loss.backward()
        if flag_enabled(cfg):
            observe_batch(self, cls_loss, probe_cls, probe_kd)

_current_operator():
    P = super()._current_operator()
    ... blend / old-class projection ...
    _proj = apg_old_proj
    if cfg.use_amap_separability_apg: _proj *= exposure_gain
    if flag_enabled(cfg): _proj *= release_factor(self)
    P_old = I - _proj * (q_eff q_eff^T)
    P = (1 - apg_old_mix) * P + apg_old_mix * P_old
    return P

post_train_process(t, trn_loader):
    super().post_train_process(t, trn_loader)
    if flag_enabled(cfg):
        self._apg_emit(telemetry_record(self, t))
```
