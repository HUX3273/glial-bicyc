# C068 — IWO: statement-level pseudocode (directly translatable to code)

Candidate: C068 (IWO — Identity-structured Warm-start Operator).
Worktree: `evolve_C067_01_ed5156cf_v2_g3` (base
`c4f644e589caf1c29547f8d073640d67246279bf`). No formal-training claims; the
pseudocode is the implementation contract for the Worker's engineering phase.

```
# ------------------------------------------------------------------
# New module: src/approach/h6_c068_iwo.py
# ------------------------------------------------------------------

import torch
import torch.nn as nn


def _as_seq3(mlp):
    # Validate the companion MLP is Sequential[Linear, GELU, Linear] with
    # matching dimensions (S -> m*S -> S).  Returns (lin1, gelu, lin2, S, m)
    # or None on mismatch.
    if not isinstance(mlp, nn.Sequential) or len(mlp) != 3:
        return None
    lin1, mid, lin2 = mlp[0], mlp[1], mlp[2]
    if not (isinstance(lin1, nn.Linear) and isinstance(mid, nn.GELU)
            and isinstance(lin2, nn.Linear)):
        return None
    if lin1.out_features != lin2.in_features:
        return None
    if lin1.in_features <= 0 or lin1.out_features % lin1.in_features != 0:
        return None
    m = lin1.out_features // lin1.in_features
    if m <= 0:
        return None
    return lin1, mid, lin2, lin1.in_features, m


def warm_start_mlp(mlp, multiplier=None):
    # Set block-replication first layer and block-mean second layer so the
    # fresh operator's forward equals GELU(z) deterministically.  No-op
    # (returns False) on structure mismatch.
    parsed = _as_seq3(mlp)
    if parsed is None:
        return False
    lin1, _gelu, lin2, S, m = parsed
    if multiplier is not None and int(multiplier) != m:
        return False
    with torch.no_grad():
        # Block-replication: hidden index j (block i = j // m) receives x_i.
        lin1.weight.zero_()
        for i in range(S):
            lin1.weight[i * m:(i + 1) * m, i] = 1.0
        lin1.bias.zero_()
        # Block-mean: output i averages the m hidden units of block i.
        lin2.weight.zero_()
        for i in range(S):
            lin2.weight[i, i * m:(i + 1) * m] = 1.0 / float(m)
        lin2.bias.zero_()
    return True


def identity_deviation(mlp, probe, m=None):
    # Deterministic observable: mean ||D(probe) - probe|| under no_grad.
    # probe: (B, S) tensor.  Returns a float; NaN-safe (returns float('nan')
    # on a broken module).
    try:
        with torch.no_grad():
            d = mlp(probe.float())
            return float((d - probe.float()).norm(dim=-1).mean())
    except Exception:
        return float("nan")


class IWOTracker:
    def __init__(self, enabled: bool = False):
        self.enabled = bool(enabled)
        self.calls = 0
        self.skipped = 0
        self._dev_sum = 0.0
        self._dev_max = 0.0
        self._dev_n = 0

    def on_warm_start(self, ok: bool, deviation: float):
        self.calls += 1
        if not ok:
            self.skipped += 1
            return
        if deviation is None or not (deviation == deviation):  # NaN guard
            return
        self._dev_sum += float(deviation)
        self._dev_max = max(self._dev_max, float(deviation))
        self._dev_n += 1

    @property
    def deviation_mean(self) -> float:
        if self._dev_n == 0:
            return 0.0
        return self._dev_sum / float(self._dev_n)

    def record(self, appr, t):
        if not self.enabled:
            return None
        rec = {"event": "h6_c068_iwo", "task": int(t),
               "iwo_calls": int(self.calls),
               "iwo_skipped": int(self.skipped),
               "iwo_identity_deviation_mean": self.deviation_mean,
               "iwo_identity_deviation_max": float(self._dev_max)}
        emit = getattr(appr, "_apg_emit", None)
        if callable(emit):
            try:
                emit(rec)
            except Exception:  # telemetry must never break training
                return rec
        return rec

    def reset_task(self):
        self.calls = 0
        self.skipped = 0
        self._dev_sum = 0.0
        self._dev_max = 0.0
        self._dev_n = 0


# ------------------------------------------------------------------
# Wiring: bicyc_apg.py::Appr.train_backbone (H6-AR only, flag-gated)
# ------------------------------------------------------------------

def train_backbone(self, t, trn_loader, val_loader):
    ...
    distiller = self._build_mlp().to(self.device, non_blocking=True)
    adapter = self._build_mlp().to(self.device, non_blocking=True)

    iwo = getattr(self, "_c068_iwo", None)
    if iwo is not None and iwo.enabled:
        from approach import h6_c068_iwo as _iwo
        # Deterministic fixed probe (seeded local generator; independent of the
        # global RNG state) so the identity-deviation observable is
        # reproducible across tasks and runs.
        _gen = torch.Generator(device=self.device).manual_seed(0)
        _probe = torch.randn(8, self.S, device=self.device, generator=_gen)
        for _op in (distiller, adapter):
            _ok = _iwo.warm_start_mlp(_op, multiplier=self.multiplier)
            _dev = _iwo.identity_deviation(_op, _probe)
            iwo.on_warm_start(_ok, _dev)
    ...

# ------------------------------------------------------------------
# Wiring: bicyc_lebt_apg.py (tracker construction + task-end telemetry)
# ------------------------------------------------------------------

def __init__(self, *args, **kwargs):
    ...  # existing code (including self._h6_cfg / self._h6_hooks)
    from approach import h6_c068_iwo as _iwo
    _h6h = getattr(self, "_h6_hooks", None)
    _flag = bool(_h6h is not None
                 and getattr(_h6h.cfg, "use_identity_warm_start_operator", False))
    self._c068_iwo = _iwo.IWOTracker(enabled=_flag)


def post_train_process(self, t, trn_loader):
    super().post_train_process(t, trn_loader)
    _tr = getattr(self, "_c068_iwo", None)
    if _tr is not None and _tr.enabled:
        _tr.record(self, int(t))
        _tr.reset_task()
```

Invariants checked by the verification contract:

1. The warm-started operator's forward equals `GELU(z)` for every input
   (block-replication + block-mean + zero biases).
2. The warm start is deterministic and parameter-free (no new randomness, no
   new learnable state).
3. Structure mismatch → no-op, the operator keeps its default initialization.
4. With the flag off, the training path is bit-identical to the parent (the
   operators keep their default random init).
5. Only the training-side fresh companion operators are warm-started; the
   boundary adapter warm-start and the deep-copied
   `distiller_module`/`adapter_module` are untouched.
6. Telemetry (`h6_c068_iwo` records with event, task, calls, skipped,
   identity-deviation mean/max) is written through `_apg_emit` so it survives
   evidence sync.
