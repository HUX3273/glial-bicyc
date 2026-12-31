# C131 MGO — research pseudocode

Notation: `self` is the `bicyc_lebt.Appr` instance running the H6-AR variant;
all functions below live in `src/approach/h6_c131_mgo.py` unless noted.

## 1. Per-task reset (called from `bicyc_lebt.Appr.pre_train_process`)

```
function reset_task(owner, batches_per_epoch):
    owner._mgo_B          = max(1, int(batches_per_epoch))
    owner._mgo_ema        = None
    owner._mgo_ref_sum    = 0.0
    owner._mgo_ref_n      = 0
    owner._mgo_ref        = None      # frozen first-epoch CE reference
    owner._mgo_D          = 0.0       # mastery-integrated epochs
    owner._mgo_batches    = 0
    owner._mgo_open_n     = 0
    owner._mgo_m_sum      = 0.0
    owner._mgo_m_last     = 0.0
    owner._mgo_trace_delta_sum  = 0.0
    owner._mgo_trace_delta_last = 0.0
    owner._mgo_bypass_dim = 0.0
    owner._mgo_reported   = {}        # delta bookkeeping for telemetry

# in pre_train_process(t, trn_loader), after the LEBT build:
cfg = hooks.cfg if hooks is not None else None
if flag_enabled(cfg):
    B = max(1, len(trn_loader.dataset) // trn_loader.batch_size)
    reset_task(self, B)
```

`flag_enabled(cfg)` returns `True` iff `GLIA_H6_MGO != "0"` and
`getattr(cfg, "use_mastery_gated_distiller_gate", False)`.

## 2. Gate opening law

```
function open_fraction(D):
    u = (D - 10.0) / 20.0
    if not finite(u) or u <= 0: return 0.0
    if u >= 1: return 1.0
    return u * u
```

## 3. Per-batch mastery update (called inside `_distill_routed`)

```
function update(owner, base_loss, P_D):
    _init_state(owner)
    l = float(base_loss.detach())            # current-task CE loss
    if not finite(l) or l < 0: l = 0
    owner._mgo_ema = l if ema is None else 0.95 * ema + 0.05 * l
    B = max(1, owner._mgo_B)
    owner._mgo_batches += 1

    if owner._mgo_ref is None:                 # first epoch = reference only
        owner._mgo_ref_sum += l
        owner._mgo_ref_n   += 1
        if owner._mgo_ref_n >= B:
            owner._mgo_ref = max(ref_sum / ref_n, 1e-8)
        m = 0.0
    else:
        mu = clamp(1 - owner._mgo_ema / max(owner._mgo_ref, 1e-8), 0, 1)
        owner._mgo_D += mu / B                 # mastery-integrated epochs
        m = open_fraction(owner._mgo_D)

    if P_D is not None:
        owner._mgo_bypass_dim = S - tr(P_D)
        td = m * owner._mgo_bypass_dim         # == tr(P_m) - tr(P_D)
        owner._mgo_trace_delta_last = td
        owner._mgo_trace_delta_sum += td
    owner._mgo_m_sum  += m
    owner._mgo_m_last  = m
    if m > 0: owner._mgo_open_n += 1
    return m
```

## 4. Gate-opened transport map

```
module GateOpenedTransport(net, P, m):
    forward(x):
        Pm = (1 - m) P + m I               # precomputed buffer
        return x + (net(x) - x) @ Pm
```

`open_gate_map(ctl, distiller, m)` returns `ctl.wrap(distiller, "D")` when
`m <= 1e-12` (the parent cached `LEBTSpectralTransport` object) and
`GateOpenedTransport(distiller, ctl.P_D, m)` otherwise.

## 5. Wiring in `bicyc_lebt.Appr._distill_routed`

```
... (existing code) ...
ctl.ecaf_batch(t, base_loss, z_old)
z_new = features
ctl.glial_step(z_new)

cfg    = hooks.cfg
mgo_on = flag_enabled(cfg)
m      = 0.0
if mgo_on:
    try:    m = update(self, base_loss, ctl.P_D)
    except: m = 0.0

D_g = ctl.wrap(distiller, "D")             # parent routed map
if mgo_on and m > 0.0:
    D_g = open_gate_map(ctl, distiller, m) # gate P_D^(m) = (1-m)P_D + mI
A_g = ctl.wrap(adapter, "A")               # unchanged

... existing L_new2old = MSE(D_g(z_new), z_old), cycles, etc. unchanged ...
```

## 6. Telemetry (called from `bicyc_lebt.Appr.create_distributions`)

```
function telemetry_delta(owner):
    dcalls = batches - prev.calls
    dmsum  = m_sum  - prev.m_sum
    dopn   = open_n - prev.open_n
    dtsum  = trace_delta_sum - prev.trace_sum
    prev   <- current accumulators
    return {mgo_batches_delta: dcalls,
            mgo_m_mean_delta: dmsum / max(dcalls, 1),
            mgo_m_last_delta: m_last,
            mgo_open_frac_delta: dopn / max(dcalls, 1),
            mgo_gate_trace_delta: dtsum / max(dcalls, 1),
            mgo_gate_trace_last_delta: trace_delta_last,
            mgo_mastery_epochs_delta: D,
            mgo_ref_delta: ref or 0.0}

function telemetry_record(owner, task):
    return {event: "h6_c131_mgo", phase: "task_end", task: task,
            mgo_active: 1, mgo_batches: owner._mgo_batches,
            mgo_mastery_epochs: owner._mgo_D, mgo_bypass_dim: ...}
           + telemetry_delta(owner)
```

Emission: in `create_distributions`, after the existing diagnostics and
before `return out`, guarded by `flag_enabled(cfg)` and only when
`getattr(self, "_apg_emit", None)` exists (it does on `bicyc_lebt_apg.Appr`).

## 7. Expected trajectories (sanity)

* 10ep (`B = 17` P0 / `8` P3): after the first epoch `D <= 9 < 10` ->
  `m == 0` for every batch -> parent object every batch (bit-identical).
* 30ep: `m = 0` until `D = 10` (~epoch 11-12), then quadratic ramp, `m ~ 0.9`
  in the final epochs (`mgo_open_frac_delta ~ 0.55`).
* 200ep: `m = 0` until ~epoch 12, ramp to `m = 1` at ~epoch 37
  (`mgo_open_frac_delta ~ 0.94`, `mgo_m_mean_delta ~ 0.85`,
  `mgo_m_last_delta = 1.0`).
