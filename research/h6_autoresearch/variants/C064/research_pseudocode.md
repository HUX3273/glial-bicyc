# C064 — statement-level pseudocode (within-task KD anchor ramp)

```text
# src/approach/h6_c064_kd_ramp.py

def kd_ramp_multiplier(epoch, nepochs, floor=0.5):
    floor = float(floor)
    if not (0.0 <= floor <= 1.0):
        raise ValueError("kd_ramp_floor must be in [0,1]")
    N = int(nepochs)
    if N <= 1:
        return 1.0
    e = min(max(int(epoch), 0), N - 1)
    frac = float(e) / float(N - 1)
    return float(floor + (1.0 - floor) * frac)


class KDRampTracker:
    def __init__(self, floor=0.5):
        self.floor = float(floor)
        self.reset()

    def reset(self):
        self.calls = 0
        self.min = None
        self.max = None
        self.sum = 0.0
        self.last = None

    def observe(self, value):
        v = float(value)
        self.calls += 1
        self.last = v
        self.sum += v
        self.min = v if self.min is None else min(self.min, v)
        self.max = v if self.max is None else max(self.max, v)

    def summary(self):
        return {"calls": int(self.calls), "min": self.min, "max": self.max,
                "mean": (self.sum / self.calls) if self.calls else None,
                "last": self.last, "floor": self.floor}
```

## Hook 1 — construction (`bicyc_lebt_apg.Appr.__init__`, after `_h6_hooks`)

```text
if (self._h6_cfg is not None
        and getattr(self._h6_cfg, "use_kd_within_task_ramp", False)):
    self._h6_kd_ramp = KDRampTracker(floor=float(getattr(self._h6_cfg, "kd_ramp_floor", 0.5)))
else:
    self._h6_kd_ramp = None
```

## Hook 2 — task start (`bicyc_lebt_apg.Appr.pre_train_process`)

```text
_ramp_tracker = getattr(self, "_h6_kd_ramp", None)
if _ramp_tracker is not None:
    _ramp_tracker.reset()
```

## Hook 3 — routed KD weight (`bicyc_lebt.Appr._distill_routed`, before `kd = ...`)

```text
_ramp_mult = 1.0
_ramp_hooks = getattr(self, "_h6_hooks", None)
_ramp_cfg = getattr(_ramp_hooks, "cfg", None) if _ramp_hooks is not None else None
if _ramp_cfg is not None and getattr(_ramp_cfg, "use_kd_within_task_ramp", False):
    _ramp_mult = kd_ramp_multiplier(
        int(getattr(self, "_apg_epoch", 0)),
        int(self.nepochs),
        float(getattr(_ramp_cfg, "kd_ramp_floor", 0.5)))
    _ramp_tracker = getattr(self, "_h6_kd_ramp", None)
    if _ramp_tracker is not None:
        _ramp_tracker.observe(_ramp_mult)
kd = _ramp_mult * (lam_bi * (L_new2old + L_old2new)
                   + self.lambda_cycle * (L_cycle_new + L_cycle_old)
                   + self.lambda_pair * L_pair)
```

## Hook 4 — task end telemetry (`bicyc_lebt_apg.Appr.post_train_process`)

```text
_ramp_tracker = getattr(self, "_h6_kd_ramp", None)
if _ramp_tracker is not None:
    _summ = _ramp_tracker.summary()
    self._apg_emit({
        "event": "h6_c064_kd_ramp",
        "phase": "task_end",
        "task": int(t),
        "calls": int(_summ["calls"]),
        "min": _summ["min"],
        "max": _summ["max"],
        "mean": _summ["mean"],
        "last": _summ["last"],
        "floor": float(_summ["floor"]),
        "nepochs": int(self.nepochs),
        "lebt_active": bool(getattr(self, "lebt_active", False)),
    })
```

## Configuration

```text
# h6_invariant_ops.H6InvariantConfig (appended at the end of the dataclass)
use_kd_within_task_ramp: bool = False
kd_ramp_floor: float = 0.5

# glia61/config.py, inside the "H6-AR" entry only:
use_kd_within_task_ramp=True, kd_ramp_floor=0.5
```

Legacy/other variants: flag False -> `_h6_kd_ramp` None and `_ramp_mult = 1.0`
-> `kd` is bit-identical to the parent expression.
