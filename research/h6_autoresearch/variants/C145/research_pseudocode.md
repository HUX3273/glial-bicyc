# C145 AGO — statement-level pseudocode

Constants (module `h6_c145_ago`): `ENV_FLAG = "GLIA_H6_AGO"`,
`D_START = 10.0`, `D_RAMP = 20.0`.

## 1. Flag

```
def flag_enabled(cfg):
    if env(GENV_FLAG) == "0": return False
    return bool(getattr(cfg, "use_c145_boundary_adapter_gate_opening", False))
```

## 2. Opening ramp

```
def open_fraction(D):
    if D is None or not finite(D) or D <= 0: return 0.0
    u = (D - 10.0) / 20.0
    if u <= 0.0: return 0.0
    if u >= 1.0: return 1.0
    return u * u

def current_mastery(owner):
    D = getattr(owner, "_mgo_D", None)        # task mastery-integrated epochs
    if D is None: return 0.0
    return open_fraction(float(D))
```

## 3. Gate-open adapter map

```
class GateOpenedAdapter(nn.Module):
    def __init__(self, net, P, m):
        self.net = net
        self.m = float(m)
        Pm = (1 - m) * P.float() + m * I
        self.register_buffer("P", Pm.detach(), persistent=False)
    def forward(self, x):
        return x + (self.net(x) - x) @ self.P.to(x.dtype)

def open_adapter_map(ctl, adapter, m):
    if m <= 1e-12 or getattr(ctl, "P_A", None) is None:
        return ctl.wrap(adapter, "A")           # exact parent object
    return GateOpenedAdapter(adapter, ctl.P_A, m)
```

## 4. Boundary (`bicyc_lebt.Appr._adapt_routed`, once per task t > 0)

```
adapter = warm_start_from(adapter_module)
...
P_A = ctl.P_A                                   # built at pre_train_process(t)
if flag_enabled(h6_cfg):
    m = current_mastery(self)                   # from _mgo_D of this task
    if m > 0:
        A_g = GateOpenedAdapter(adapter, P_A, m)
    else:
        A_g = ctl.wrap(adapter, "A")            # parent routed map
    emit(h6_c145_ago.telemetry_record(self, t, m, P_A))
else:
    A_g = ctl.wrap(adapter, "A")

# boundary refit (unchanged objective/optimizer; only A_g is the opened map)
for epoch in range(nepochs // 2):
    for (images, _) in trn_loader:
        z_new = model(images); z_old = old_model(images)      # no_grad
        loss = MSE(A_g(z_old), z_new) + support_anchor_term
        loss.backward(); clip(adapter.params, 1.0); opt.step()

# optional AVP closure (unchanged)

# QMC transport write (unchanged loop; same A_g)
for c in range(means.size(0)):
    samples_new, meta = pgq.map_class(c, old_means[c], old_covs[c], A_g, device)
    means[c] = samples_new.mean(0)
    covs_raw[c] = cov(samples_new); covs[c] = shrink_cov(covs_raw[c], shrink)
```

## 5. Telemetry record

```
def telemetry_record(owner, task, m, P_A):
    tr_pa = tr(P_A) if P_A is not None else 0
    bypass = S - tr_pa
    return {
      event: "h6_c131_ago", phase: "boundary", task: task,
      ago_active: 1,
      ago_m_last_delta: m,
      ago_opened_delta: 1 if m > 0 else 0,
      ago_boundaries_delta: 1,
      ago_pa_trace_delta: tr_pa,
      ago_pa_bypass_dim_delta: bypass,
      ago_gate_trace_delta: m * bypass,
      ago_gate_trace_last_delta: m * bypass,
      ago_mastery_epochs_delta: owner._mgo_D or 0,
    }
```

## 6. Invariant checks (tests T1–T7)

* `m == 0` -> `open_adapter_map` returns `ctl.wrap(adapter, "A")`;
  `A_g(x) == x + (A(x)-x) P_A` bit-for-bit.
* `m == 1` -> `A_g(x) == A(x)`.
* `tr(P_m) - tr(P_A) == m (S - tr(P_A))`.
* `gate` gradients flow to `adapter` parameters with the chain rule through
  `P_m`; no parameter is added or mutated by the wrapper.
