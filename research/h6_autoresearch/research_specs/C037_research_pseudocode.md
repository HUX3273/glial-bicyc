# C037 Statement-Level Implementation Pseudocode

This is the authoritative pseudocode for C037. Translate it literally into Python. The algorithm changes only adaptation-time A-map optimization on `H6-AR`. Names prefixed `c037` are diagnostics and must not control training.

## 1. New module: `src/approach/h6_amap_curvature.py`

### 1.1 Imports and constants

```python
from __future__ import annotations
import math
import torch

C037_STATE_VERSION = 1
C037_RHO = 0.99
C037_EPS = 1e-8
C037_NONUNIT_TOL = 1e-6
```

### 1.2 Pure gain formula

```python
def relative_curvature_gain(v_hat: torch.Tensor, eps: float = C037_EPS) -> torch.Tensor:
    # INPUT: v_hat has any parameter shape, is float32, finite, and nonnegative.
    # OUTPUT: q with the same shape/device/dtype, detached, 0 < q <= 2.
    if v_hat.ndim < 0:                         # tensor rank check; scalar is allowed
        raise ValueError("invalid v_hat")
    if not bool(torch.isfinite(v_hat).all()):
        raise FloatingPointError("non-finite v_hat")
    if bool((v_hat < 0).any()):
        raise ValueError("negative v_hat")
    if float(eps) <= 0.0:
        raise ValueError("eps must be positive")
    work = v_hat.detach().float()
    r = work.mean().sqrt()                    # scalar; RMS over every coordinate
    q = (2.0 * (r + float(eps))) / (work.sqrt() + r + 2.0 * float(eps))
    if not bool(torch.isfinite(q).all()):
        raise FloatingPointError("non-finite relative curvature gain")
    if bool((q <= 0).any()) or bool((q > 2.0 + 1e-6).any()):
        raise FloatingPointError("relative curvature gain outside (0,2]")
    return q
```

Do not clamp `q`: the formula itself supplies the bounds. Do not replace per-tensor `r` with a global RMS.

### 1.3 Optimizer constructor and state rehydration

```python
class CurvatureContinuitySGD(torch.optim.Optimizer):
    def __init__(
        self,
        params,
        lr: float,
        momentum: float = 0.9,
        weight_decay: float = 5e-4,
        rho: float = C037_RHO,
        eps: float = C037_EPS,
        curvature_state=None,
    ):
        if float(lr) < 0.0:
            raise ValueError("lr must be nonnegative")
        if not (0.0 <= float(momentum) < 1.0):
            raise ValueError("C037 requires heavy-ball momentum in [0,1)")
        if float(weight_decay) < 0.0:
            raise ValueError("weight_decay must be nonnegative")
        if not (0.0 <= float(rho) < 1.0):
            raise ValueError("rho must be in [0,1)")
        if float(eps) <= 0.0:
            raise ValueError("eps must be positive")

        param_list = list(params)
        if not param_list:
            raise ValueError("empty parameter list")
        defaults = dict(
            lr=float(lr),
            momentum=float(momentum),
            weight_decay=float(weight_decay),
            rho=float(rho),
            eps=float(eps),
        )
        super().__init__(param_list, defaults)

        self._param_keys = {p: f"p{i}" for i, p in enumerate(param_list)}
        self._devices = {p.device for p in param_list}
        if len(self._devices) != 1:
            raise ValueError("C037 adapter parameters must share one device")
        self._diag_device = param_list[0].device
        self._loaded_tensors = 0
        self._steps = 0

        # Detached scalar diagnostics; no .item() synchronization inside steps.
        self._q_min = torch.tensor(float("inf"), dtype=torch.float32, device=self._diag_device)
        self._q_max = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)
        self._q_sum = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)
        self._q_count = torch.tensor(0, dtype=torch.int64, device=self._diag_device)
        self._nonunit = torch.tensor(0, dtype=torch.int64, device=self._diag_device)
        self._log_gain_abs_sum = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)
        self._reference_sq = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)
        self._actual_sq = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)

        snapshot = curvature_state
        if snapshot is None:
            snapshot = {"format_version": C037_STATE_VERSION, "entries": {}}
        if not isinstance(snapshot, dict):
            raise ValueError("curvature_state must be a dictionary")
        if int(snapshot.get("format_version", -1)) != C037_STATE_VERSION:
            raise ValueError("unsupported C037 curvature-state version")
        entries = snapshot.get("entries", {})
        if not isinstance(entries, dict):
            raise ValueError("C037 entries must be a dictionary")
        expected_keys = set(self._param_keys.values())
        if any(str(key) not in expected_keys for key in entries):
            raise ValueError("unexpected parameter key in C037 state")

        for p in param_list:
            key = self._param_keys[p]
            if key not in entries:
                continue
            entry = entries[key]
            if not isinstance(entry, dict):
                raise ValueError("malformed C037 state entry")
            if tuple(entry.get("shape", ())) != tuple(p.shape):
                raise ValueError(f"C037 shape mismatch for {key}")
            n = int(entry.get("n", 0))
            if n < 1:
                raise ValueError("a persisted C037 entry requires n >= 1")
            v_saved = entry.get("v")
            if not isinstance(v_saved, torch.Tensor):
                raise ValueError("persisted v must be a tensor")
            if tuple(v_saved.shape) != tuple(p.shape):
                raise ValueError(f"C037 tensor shape mismatch for {key}")
            v = v_saved.detach().to(device=p.device, dtype=torch.float32).clone()
            if not bool(torch.isfinite(v).all()) or bool((v < 0).any()):
                raise ValueError("invalid persisted second moment")
            state = self.state[p]
            state["c037_v"] = v
            state["c037_n"] = n
            self._loaded_tensors += 1
```

The snapshot contains no momentum. The normal `torch.optim.Optimizer.state[p]` may contain `momentum_buffer`, `c037_v`, and `c037_n`, but only the latter two are exported.

### 1.4 Atomic optimizer step

```python
    @torch.no_grad()
    def step(self, closure=None):
        loss = None
        if closure is not None:
            with torch.enable_grad():
                loss = closure()

        # PASS 1: collect and validate every active gradient before any mutation.
        active = []
        for group in self.param_groups:
            for p in group["params"]:
                grad = p.grad
                if grad is None:
                    continue
                if grad.is_sparse:
                    raise RuntimeError("C037 does not support sparse gradients")
                g_data = grad.detach()
                if not bool(torch.isfinite(g_data).all()):
                    raise FloatingPointError("non-finite adapter gradient")
                active.append((group, p, g_data))

        if not active:
            return loss

        # PASS 2: all operations below are detached and ordered exactly as written.
        for group, p, g_data in active:
            lr = float(group["lr"])
            mu = float(group["momentum"])
            wd = float(group["weight_decay"])
            rho = float(group["rho"])
            eps = float(group["eps"])
            state = self.state[p]

            # Existing SGD semantics: weight decay enters momentum, not second moment.
            if wd != 0.0:
                g_opt = g_data.add(p.detach(), alpha=wd)
            else:
                g_opt = g_data

            if "momentum_buffer" not in state:
                state["momentum_buffer"] = torch.zeros_like(p)
            m = state["momentum_buffer"]
            m.mul_(mu).add_(g_opt)              # first step m=g_opt; no imported momentum

            if "c037_v" not in state:
                state["c037_v"] = torch.zeros_like(p, dtype=torch.float32)
                state["c037_n"] = 0
            v = state["c037_v"]
            n = int(state["c037_n"])

            g_float = g_data.float()
            v.mul_(rho).addcmul_(g_float, g_float, value=1.0 - rho)
            n += 1
            state["c037_n"] = n
            bias_denominator = 1.0 - math.pow(rho, n)  # Python float64 scalar
            v_hat = v / float(bias_denominator)
            q = relative_curvature_gain(v_hat, eps=eps).to(dtype=m.dtype)

            reference_update = m * lr
            actual_update = reference_update * q
            if not bool(torch.isfinite(actual_update).all()):
                raise FloatingPointError("non-finite C037 parameter update")
            p.add_(actual_update, alpha=-1.0)   # p <- p - lr*q*m

            # Diagnostics describe this same update, not an extra forward/backward pass.
            q_float = q.detach().float()
            self._q_min = torch.minimum(self._q_min, q_float.min())
            self._q_max = torch.maximum(self._q_max, q_float.max())
            self._q_sum += q_float.sum()
            self._q_count += q_float.numel()
            self._nonunit += ((q_float - 1.0).abs() > C037_NONUNIT_TOL).sum()
            self._log_gain_abs_sum += q_float.clamp_min(1e-38).log().abs().sum()
            self._reference_sq += reference_update.detach().float().pow(2).sum()
            self._actual_sq += actual_update.detach().float().pow(2).sum()

        self._steps += 1                         # once per optimizer.step, not per parameter
        return loss
```

Implementation constraint: the formal float32 path uses the formula exactly. Do not add Nesterov momentum, dampening, `maximize`, foreach/fused behavior, another clip, or an extra learning-rate scale.

### 1.5 State export

```python
    def export_curvature_state(self):
        entries = {}
        for group in self.param_groups:
            for p in group["params"]:
                state = self.state[p]
                if "c037_v" not in state:
                    continue
                key = self._param_keys[p]
                v = state["c037_v"].detach().to("cpu", dtype=torch.float32).clone()
                n = int(state["c037_n"])
                if n < 1 or not bool(torch.isfinite(v).all()) or bool((v < 0).any()):
                    raise RuntimeError("invalid C037 state at export")
                entries[key] = {"shape": tuple(p.shape), "v": v, "n": n}
        return {"format_version": C037_STATE_VERSION, "entries": entries}
```

Never include `momentum_buffer`, scheduler state, `p`, `q`, diagnostic accumulators, task index, protocol, or class identity in this snapshot.

### 1.6 Boundary diagnostics

```python
    def diagnostics(self):
        count = int(self._q_count.detach().cpu())
        if count == 0:
            return {
                "steps": int(self._steps),
                "loaded_tensors": int(self._loaded_tensors),
                "nonunit_elements": 0,
                "q_min": 1.0,
                "q_max": 1.0,
                "q_mean": 1.0,
                "log_gain_absmean": 0.0,
                "reference_update_norm": 0.0,
                "actual_update_norm": 0.0,
                "update_norm_ratio": 1.0,
            }
        reference_norm = float(self._reference_sq.detach().cpu().sqrt())
        actual_norm = float(self._actual_sq.detach().cpu().sqrt())
        if reference_norm > 0.0:
            ratio = actual_norm / reference_norm
        else:
            ratio = 1.0 if actual_norm == 0.0 else 0.0
        return {
            "steps": int(self._steps),
            "loaded_tensors": int(self._loaded_tensors),
            "nonunit_elements": int(self._nonunit.detach().cpu()),
            "q_min": float(self._q_min.detach().cpu()),
            "q_max": float(self._q_max.detach().cpu()),
            "q_mean": float((self._q_sum / count).detach().cpu()),
            "log_gain_absmean": float((self._log_gain_abs_sum / count).detach().cpu()),
            "reference_update_norm": reference_norm,
            "actual_update_norm": actual_norm,
            "update_norm_ratio": ratio,
        }
```

## 2. Configuration changes

### 2.1 Append to `H6InvariantConfig` in `src/approach/h6_invariant_ops.py`

```python
use_amap_curvature_continuity: bool = False
amap_curvature_rho: float = 0.99
amap_curvature_eps: float = 1e-8
```

Append after existing fields to avoid changing positional layout.

### 2.2 Edit only the `H6-AR` table entry in `src/approach/glia61/config.py`

```python
"H6-AR": dict(
    # preserve every existing key/value verbatim
    use_amap_curvature_continuity=True,
),
```

In actual translation, merge this one new key into the existing entry; do not replace or reorder existing settings. Do not add a new candidate variant, environment variable, CLI argument, or protocol-specific value.

## 3. `src/approach/bicyc_lebt.py` integration

### 3.1 Imports

```python
from approach.h6_amap_curvature import CurvatureContinuitySGD
```

### 3.2 State initialization at the end of `Appr.__init__`

```python
self._h6_amap_curvature_state = {"format_version": 1, "entries": {}}
self._h6_amap_curvature_boundaries = 0
self._h6_amap_curvature_steps_total = 0
self._h6_amap_curvature_nonunit_total = 0
self._h6_amap_curvature_carry_events = 0
```

These are lightweight Python containers even on legacy; no curvature tensor is allocated unless the enabled optimizer is constructed.

### 3.3 Enablement predicate

```python
def _c037_amap_curvature_enabled(self) -> bool:
    hooks = getattr(self, "_h6_hooks", None)
    cfg = getattr(hooks, "cfg", None)
    if cfg is None:
        return False
    return bool(getattr(cfg, "use_amap_curvature_continuity", False))
```

Do not infer enablement from the candidate ID, task index, or `nepochs`.

### 3.4 Optimizer factory override

```python
def get_adapter_optimizer(self, parameters, milestones=(30, 60, 90)):
    if not self._c037_amap_curvature_enabled():
        return super().get_adapter_optimizer(parameters, milestones=milestones)

    param_list = list(parameters)
    cfg = self._h6_hooks.cfg
    optimizer = CurvatureContinuitySGD(
        param_list,
        lr=float(self.lr_adapter),
        momentum=0.9,
        weight_decay=5e-4,
        rho=float(cfg.amap_curvature_rho),
        eps=float(cfg.amap_curvature_eps),
        curvature_state=self._h6_amap_curvature_state,
    )
    scheduler = torch.optim.lr_scheduler.MultiStepLR(
        optimizer=optimizer,
        milestones=milestones,
        gamma=0.1,
    )
    return optimizer, scheduler
```

The factory is called by both `_adapt_unrouted_quadrature` and `_adapt_routed`. Keep their existing call signatures unchanged.

### 3.5 Finalizer

```python
def _c037_finish_amap_optimizer(self, optimizer, t, route):
    if not self._c037_amap_curvature_enabled():
        return
    if not isinstance(optimizer, CurvatureContinuitySGD):
        raise RuntimeError("C037 enabled but adapter optimizer has the wrong type")

    # Export only after a successful complete adaptation loop.
    self._h6_amap_curvature_state = optimizer.export_curvature_state()
    d = optimizer.diagnostics()
    self._h6_amap_curvature_boundaries += 1
    self._h6_amap_curvature_steps_total += int(d["steps"])
    self._h6_amap_curvature_nonunit_total += int(d["nonunit_elements"])
    if int(d["loaded_tensors"]) > 0:
        self._h6_amap_curvature_carry_events += 1

    record = {
        "event": "c037_curvature_boundary",
        "task": int(t),                              # diagnostic metadata only
        "route": str(route),                         # "unrouted" or "routed"
        "c037_curvature_enabled": True,
        "c037_curvature_steps": int(d["steps"]),
        "c037_curvature_steps_total": int(self._h6_amap_curvature_steps_total),
        "c037_curvature_loaded_tensors": int(d["loaded_tensors"]),
        "c037_curvature_carry_events": int(self._h6_amap_curvature_carry_events),
        "c037_curvature_nonunit_elements": int(d["nonunit_elements"]),
        "c037_curvature_nonunit_total": int(self._h6_amap_curvature_nonunit_total),
        "c037_curvature_q_min": float(d["q_min"]),
        "c037_curvature_q_max": float(d["q_max"]),
        "c037_curvature_q_mean": float(d["q_mean"]),
        "c037_curvature_log_gain_absmean": float(d["log_gain_absmean"]),
        "c037_curvature_reference_update_norm": float(d["reference_update_norm"]),
        "c037_curvature_actual_update_norm": float(d["actual_update_norm"]),
        "c037_curvature_update_norm_ratio": float(d["update_norm_ratio"]),
        "c037_curvature_momentum_carried": 0,
    }
    numeric_values = [v for v in record.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not all(math.isfinite(float(v)) for v in numeric_values):
        raise FloatingPointError("non-finite C037 diagnostic")
    emit = getattr(self, "_apg_emit", None)
    if not callable(emit):
        raise RuntimeError("C037 requires the fused APG diagnostic stream")
    emit(record)
```

`math` is already imported by the current module; if not, add `import math`. Do not swallow finalizer errors: silent evidence loss or silent legacy fallback invalidates attribution.

### 3.6 Exact call-site placement

In `_adapt_unrouted_quadrature`, immediately after the outer `for epoch in range(self.nepochs // 2)` loop completes (after its logging block and before capsule extraction / `adapter.eval()`):

```python
self._c037_finish_amap_optimizer(optimizer, t, "unrouted")
```

In `_adapt_routed`, immediately after the outer epoch loop completes (after shadow accumulation/logging and before capsule extraction / `adapter.eval()`):

```python
self._c037_finish_amap_optimizer(optimizer, t, "routed")
```

Do not insert the finalizer inside the epoch loop, inside a batch loop, in `train_backbone`, in `create_distributions`, or in `eval`.

## 4. Required unchanged statements

The following parent operations remain verbatim and in their current order:

```python
# Adapter creation and within-task warm start remain unchanged.
adapter = self._build_mlp().to(self.device, non_blocking=True)
if self.adapter_module is not None:
    adapter.load_state_dict(self.adapter_module.state_dict(), strict=True)

# Existing optimizer factory now dispatches as specified above.
optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())

# Existing per-batch loss construction, backward, and clip remain unchanged.
loss.backward()
torch.nn.utils.clip_grad_norm_(adapter.parameters(), 1.0)
optimizer.step()

# Existing scheduler behavior remains unchanged.
lr_scheduler.step()

# Existing A_g transport and all Gaussian state writes remain unchanged.
samples_new, pmeta = self._pgq.map_class(c, old_means[c], old_covs[c], A_g, self.device)
self.means[c] = samples_new.mean(0)
self.covs[c] = self.shrink_cov(torch.cov(samples_new.t()), self.shrink)
```

The last three lines are a semantic excerpt of the existing consumers, not permission to rewrite them. Preserve the actual current source, including `covs_raw`, diagnostics, and routed/unrouted differences.

## 5. Boundary and edge rules summary

- Empty run state: no carry on the first adaptation; `v` initializes on the first active gradient.
- First active gradient: `m=g̃+λp`, `v=(1-ρ)g̃²`, `n=1`, `v̂=g̃²`.
- Uniform `v̂`: exact parent update; zero `v̂`: `q=1`, including nonzero weight decay.
- `grad=None`: no change to that tensor's `p`, `m`, `v`, or `n`.
- NaN/Inf/sparse gradient: raise before any active tensor is mutated.
- Unsupported resume: retain the existing QMC fail-closed behavior; do not silently drop the new state.
- Disabled switch: exact parent optimizer factory and no finalizer effect.
- Scientific activation: require positive steps, non-unit elements on anisotropic data, loaded state after the first boundary, and raw C037 records. Generic `apg` counts alone are not sufficient attribution.
