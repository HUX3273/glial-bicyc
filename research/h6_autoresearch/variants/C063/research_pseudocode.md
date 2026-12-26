# C063 — statement-level pseudocode (Drift-Ratio Parameter Anchor)

All functions below are the exact operational semantics to implement in
`src/approach/h6_c063_drift_anchor.py` and the guarded hook points.

```text
class DriftRatioAnchor:
    init(rho=0.5, eps=1e-12, min_radius=1e-8):
        self.rho = float(rho)
        self.eps = float(eps)
        self.min_radius = float(min_radius)
        self.prev_params = None      # list[Tensor] detached clones of theta^(t-1)
        self.prev_norm2 = None       # float ||theta^(t-1)||^2
        self.radius = None           # float d_t = r_t * ||theta^(t)||
        self.drift = None            # float r_t
        self.task = None
        self.penalty_calls = 0
        self.last_penalty = 0.0

    observe_task_start(model, task):        # @torch.no_grad()
        params = [p for p in model.parameters() if p.requires_grad]
        norm2  = sum_{p in params} sum(p^2)                  # float, detached
        if self.prev_params is not None and self.prev_norm2 is not None:
            diff2 = sum_{p,q in zip(params, self.prev_params)} sum((p - q)^2)
            r_t   = sqrt(max(diff2, 0) / max(self.prev_norm2, eps))
            self.drift  = r_t
            self.radius = max(r_t * sqrt(max(norm2, eps)), self.min_radius)
        else:
            self.drift  = None
            self.radius = None
        self.task = int(task)
        self.prev_params = [p.detach().clone() for p in params]
        self.prev_norm2  = norm2
        self.last_penalty = 0.0
        return {"task": int(task), "drift": self.drift, "radius": self.radius,
                "prev_norm2": self.prev_norm2}

    penalty(model, active):                 # differentiable; returns scalar Tensor or None
        if (not active) or self.rho <= 0 or self.radius is None or self.prev_params is None:
            return None
        params = [p for p in model.parameters() if p.requires_grad]
        if len(params) != len(self.prev_params):
            raise RuntimeError("C063 drift anchor parameter count changed")
        sq = sum_{p, p0 in zip(params, self.prev_params)} sum((p - p0.detach())^2)
        pen = 0.5 * self.rho * sq / (self.radius + self.eps)
        self.penalty_calls += 1
        self.last_penalty = float(pen.detach())
        return pen

    state():
        return {"task", "rho", "radius", "drift", "penalty_calls", "last_penalty"}
```

## Hook 1 — construction (`bicyc_lebt_apg.Appr.__init__`, after `_h6_hooks` built)

```text
if self._h6_cfg is not None and getattr(self._h6_cfg, "use_drift_ratio_anchor", False):
    self._h6_drift_anchor = DriftRatioAnchor(rho=float(self._h6_cfg.drift_anchor_rho))
else:
    self._h6_drift_anchor = None
```

## Hook 2 — task start (`bicyc_lebt_apg.Appr.pre_train_process`, after `super()`)

```text
_anchor = getattr(self, "_h6_drift_anchor", None)
if _anchor is not None:
    _obs = _anchor.observe_task_start(self.model, int(t))
    self._apg_emit({
        "event": "h6_c063_drift_anchor",
        "phase": "task_start",
        "task": int(t),
        "rho": float(_anchor.rho),
        "drift": _obs["drift"],
        "radius": _obs["radius"],
        "prev_norm2": _obs["prev_norm2"],
        "lebt_active": bool(getattr(self, "lebt_active", False)),
    })
```

## Hook 3 — per-batch penalty (`bicyc_apg.Appr.train_backbone`, before `total_loss.backward()`)

```text
if getattr(self, "_h6_drift_anchor", None) is not None:
    _h6_pen = self._h6_drift_anchor.penalty(
        self.model, active=bool(getattr(self, "lebt_active", False)))
    if _h6_pen is not None:
        total_loss = total_loss + _h6_pen
```

The penalty is added once per mini-batch, before `total_loss.backward()` and
before `clip_grad_norm_(flat_params, 1.0)`. No other loss term, gradient path,
optimizer step, feature state or readout state is modified.

## Hook 4 — task end telemetry (`bicyc_lebt_apg.Appr.post_train_process`)

```text
if getattr(self, "_h6_drift_anchor", None) is not None:
    _a = self._h6_drift_anchor
    self._apg_emit({
        "event": "h6_c063_drift_anchor",
        "phase": "task_end",
        "task": int(t),
        "rho": float(_a.rho),
        "drift": _a.drift,
        "radius": _a.radius,
        "penalty_calls": int(_a.penalty_calls),
        "last_penalty": float(_a.last_penalty),
    })
```

## Configuration

```text
# h6_invariant_ops.H6InvariantConfig (appended at the end of the dataclass)
use_drift_ratio_anchor: bool = False
drift_anchor_rho: float = 0.5

# glia61/config.py, inside the "H6-AR" entry only:
use_drift_ratio_anchor=True, drift_anchor_rho=0.5
```

Legacy/other variants: `use_drift_ratio_anchor=False` -> `_h6_drift_anchor` is
`None` -> hooks are no-ops -> bit-identical parent arithmetic.
