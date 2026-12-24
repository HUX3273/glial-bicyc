# C034 Statement-Level Research Pseudocode

Authority: this file is the complete algorithmic pseudocode for `C034_research_spec.md` Section 8. It is Python-like design notation for the Research Engineer, not a production patch. Existing functions not listed here remain unchanged. No task index, protocol label, epoch number or future information enters the new mathematics.

## 1. Configuration and names

Add the following field at the end of `H6InvariantConfig` in `src/approach/h6_invariant_ops.py`:

```python
use_apg_transport_conflict_projection: bool = False
```

In `candidate_h6_config(name)` in `src/approach/glia61/config.py`, leave every table entry unchanged except `H6-AR`, which receives:

```python
use_apg_transport_conflict_projection=True
```

Do not add a command-line argument, environment variable, variant name or runner setting. All diagnostic counters below are written only to the already configured `apg_s<seed>.jsonl` stream through `_apg_emit`. Do not write a second diagnostics file or attempt to inject `c034_*` keys into Controller `diag_counts`.

Controller `diag_counts` contains only the nonempty-line counts `pgq`, `pgq_eval`, `lebt`, and `apg`. Therefore the candidate-card `H6_MECHANISM_EVIDENCE` contract uses exactly `activation_counts=["apg","lebt"]` and `effect_counters={}`. No `c034_*` field and no `active_rows>0` condition is a prepromotion guard threshold. The exact task-end JSONL records, rather than generic line counts, carry the scientific activation and effect evidence.

## 2. Pure row-wise projection in `apg_geometry.py`

Public mathematical helper:

```python
def project_transport_conflict_rows(
    grad_plastic: torch.Tensor,
    grad_transport: torch.Tensor,
    eps: float = 1e-12,
) -> tuple[torch.Tensor, dict[str, float]]:
    # INPUT CONTRACT
    # grad_plastic = H = G P.T, shape [B,D], after inherited APG routing.
    # grad_transport = T, shape [B,D], before any C034 modification.
    # Both must have the same device and dtype and be detached first-order gradients.
    if grad_plastic.ndim != 2:
        raise ValueError("grad_plastic must be [B,D]")
    if grad_transport.shape != grad_plastic.shape:
        raise ValueError("grad_plastic and grad_transport shapes must match")
    if grad_plastic.device != grad_transport.device:
        raise ValueError("gradient devices must match")
    if grad_plastic.dtype != grad_transport.dtype:
        raise ValueError("gradient dtypes must match")
    if not math.isfinite(float(eps)) or float(eps) <= 0.0:
        raise ValueError("eps must be finite and positive")
    if not bool(torch.isfinite(grad_plastic).all()):
        raise FloatingPointError("non-finite APG-routed plastic gradient")
    if not bool(torch.isfinite(grad_transport).all()):
        raise FloatingPointError("non-finite transport gradient")

    B = int(grad_plastic.shape[0])
    if B == 0:
        return grad_plastic.clone(), {
            "c034_transport_conflict_calls": 1.0,
            "c034_transport_conflict_rows": 0.0,
            "c034_transport_conflict_active_rows": 0.0,
            "c034_transport_conflict_removed_norm": 0.0,
            "c034_transport_conflict_plastic_norm_before": 0.0,
            "c034_transport_conflict_plastic_norm_after": 0.0,
            "c034_transport_conflict_transport_norm": 0.0,
            "c034_transport_conflict_post_dot_violation": 0.0,
        }

    # Upcast low-precision gradients. Preserve float64 test/computation fixtures.
    if grad_plastic.dtype == torch.float64:
        work_dtype = torch.float64
    else:
        work_dtype = torch.float32
    H = grad_plastic.to(dtype=work_dtype)
    T = grad_transport.to(dtype=work_dtype)

    # ROW-WISE DOTS AND NORMS; no batch-wide cancellation.
    dot = (H * T).sum(dim=1)                         # [B], d_i
    transport_sq = (T * T).sum(dim=1)                # [B], s_i
    eligible = transport_sq > float(eps)              # [B] bool
    active = eligible & (dot < 0.0)                   # [B] bool

    # Avoid division everywhere except a safe denominator. The mask, not clamping,
    # decides whether a correction is scientifically defined.
    coefficient = torch.zeros_like(dot)               # [B], a_i
    coefficient[active] = dot[active] / transport_sq[active]
    Q = H - coefficient.unsqueeze(1) * T              # [B,D]

    # Enforce exact selection semantics for all inactive rows, including near-zero T.
    Q = torch.where(active.unsqueeze(1), Q, H)
    post_dot = (Q * T).sum(dim=1)
    negative_post = (-post_dot[eligible]).clamp_min(0.0)
    if negative_post.numel() > 0:
        post_violation = float(negative_post.max().detach())
    else:
        post_violation = 0.0

    removed = (H - Q).norm(dim=1)                     # [B]
    stats = {
        "c034_transport_conflict_calls": 1.0,
        "c034_transport_conflict_rows": float(B),
        "c034_transport_conflict_active_rows": float(active.sum().detach()),
        "c034_transport_conflict_removed_norm": float(removed.sum().detach()),
        "c034_transport_conflict_plastic_norm_before": float(H.norm(dim=1).sum().detach()),
        "c034_transport_conflict_plastic_norm_after": float(Q.norm(dim=1).sum().detach()),
        "c034_transport_conflict_transport_norm": float(T.norm(dim=1).sum().detach()),
        "c034_transport_conflict_post_dot_violation": post_violation,
    }
    values = list(stats.values())
    if not all(math.isfinite(float(v)) for v in values):
        raise FloatingPointError("non-finite C034 diagnostic")
    return Q.to(dtype=grad_plastic.dtype), stats
```

Implementation notes: do not use `torch.no_grad()` to bypass finite checks; ordinary custom backward already runs in first-order mode. Do not mutate `grad_plastic`, `grad_transport`, `dot`, or `transport_sq` in place. Boolean-index assignment into the newly created `coefficient` is required; an equivalent masked `torch.where` expression is allowed only if it produces the same active/inactive values and safe denominator behavior.

## 3. Dual-output identity autograd node

Add this class in `apg_geometry.py`; it is separate from the existing `GradientPrecondition` so every control path remains unchanged:

```python
class TransportConflictPrecondition(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, P, probe_cls=None, probe_kd=None, eps=1e-12):
        if x.ndim != 2:
            raise ValueError("x must be [B,D]")
        if P.ndim != 2 or P.shape != (x.shape[1], x.shape[1]):
            raise ValueError("P must be [D,D]")
        if P.device != x.device:
            raise ValueError("P and x devices must match")
        if not bool(torch.isfinite(P).all()):
            raise FloatingPointError("non-finite APG operator")
        ctx.save_for_backward(P.detach())
        ctx.probe_cls = probe_cls
        ctx.probe_kd = probe_kd
        ctx.eps = float(eps)
        # Two consumers, but identical forward values and no numerical operation on x.
        return x.view_as(x), x.view_as(x)

    @staticmethod
    def backward(ctx, grad_cls, grad_kd):
        (P,) = ctx.saved_tensors
        if grad_cls is None and grad_kd is None:
            raise RuntimeError("C034 dual-output node received no upstream gradient")

        # Determine a representative shape/device/dtype when one output was unused.
        representative = grad_cls if grad_cls is not None else grad_kd
        if grad_cls is None:
            grad_cls = torch.zeros_like(representative)
        if grad_kd is None:
            grad_kd = torch.zeros_like(representative)
        if grad_cls.shape != grad_kd.shape:
            raise RuntimeError("C034 upstream gradient shapes differ")
        if grad_cls.device != grad_kd.device or grad_cls.device != P.device:
            raise RuntimeError("C034 upstream gradient/P devices differ")
        if grad_cls.dtype != grad_kd.dtype:
            raise RuntimeError("C034 upstream gradient dtypes differ")
        if grad_cls.shape[1] != P.shape[0]:
            raise RuntimeError("C034 feature/operator dimension mismatch")

        # Match the existing GradientPrecondition row-vector convention: G @ P.T.
        work_dtype = torch.float64 if grad_cls.dtype == torch.float64 else torch.float32
        G = grad_cls.to(dtype=work_dtype)
        T = grad_kd.to(dtype=work_dtype)
        P_work = P.to(dtype=work_dtype)
        H = G @ P_work.transpose(0, 1)

        Q, c034_stats = project_transport_conflict_rows(H, T, eps=ctx.eps)
        combined = Q + T                              # protected plastic + untouched transport

        if ctx.probe_cls is not None:
            ctx.probe_cls["before"] = float(grad_cls.detach().norm())
            ctx.probe_cls["after"] = float(Q.detach().norm())
            ctx.probe_cls.update(c034_stats)
        if ctx.probe_kd is not None:
            ctx.probe_kd["before"] = float(grad_kd.detach().norm())
            ctx.probe_kd["after"] = float(grad_kd.detach().norm())

        # One gradient for x; no gradients for P, dictionaries or scalar eps.
        return combined.to(dtype=grad_cls.dtype), None, None, None, None
```

Public wrapper:

```python
def route_transport_conflict_gradient(
    x: torch.Tensor,
    P: torch.Tensor,
    probe_cls: dict[str, float] | None = None,
    probe_kd: dict[str, float] | None = None,
    eps: float = 1e-12,
) -> tuple[torch.Tensor, torch.Tensor]:
    if x.ndim != 2:
        raise ValueError("route_transport_conflict_gradient expects [B,D]")
    if P.shape != (x.shape[1], x.shape[1]):
        raise ValueError("P dimension mismatch")
    return TransportConflictPrecondition.apply(x, P.detach(), probe_cls, probe_kd, float(eps))
```

## 4. APG application state and dispatch in `bicyc_apg.py`

Import `route_transport_conflict_gradient` beside the existing geometry imports. Initialize the diagnostic-only ledger near the other APG attributes in `Appr.__init__` by calling `_c034_reset_task()` after that method has been added; no config object exists in the base APG class, so the enable check must tolerate its absence.

Add these methods to `bicyc_apg.Appr`:

```python
def _c034_enabled(self) -> bool:
    hooks = getattr(self, "_h6_hooks", None)
    cfg = getattr(hooks, "cfg", None)
    return bool(getattr(cfg, "use_apg_transport_conflict_projection", False))

def _c034_reset_task(self) -> None:
    self._c034_task = {
        "calls": 0.0,
        "rows": 0.0,
        "active_rows": 0.0,
        "removed_norm": 0.0,
        "plastic_before": 0.0,
        "plastic_after": 0.0,
        "transport_norm": 0.0,
        "post_dot_violation": 0.0,
    }

def _c034_accumulate(self, probe_cls: dict) -> None:
    if not self._c034_enabled():
        return
    if "c034_transport_conflict_calls" not in probe_cls:
        return                                      # parent/control path: no-op
    ledger = self._c034_task
    ledger["calls"] += float(probe_cls["c034_transport_conflict_calls"])
    ledger["rows"] += float(probe_cls["c034_transport_conflict_rows"])
    ledger["active_rows"] += float(probe_cls["c034_transport_conflict_active_rows"])
    ledger["removed_norm"] += float(probe_cls["c034_transport_conflict_removed_norm"])
    ledger["plastic_before"] += float(probe_cls["c034_transport_conflict_plastic_norm_before"])
    ledger["plastic_after"] += float(probe_cls["c034_transport_conflict_plastic_norm_after"])
    ledger["transport_norm"] += float(probe_cls["c034_transport_conflict_transport_norm"])
    ledger["post_dot_violation"] = max(
        float(ledger["post_dot_violation"]),
        float(probe_cls["c034_transport_conflict_post_dot_violation"]),
    )

def _c034_task_end_record(self, t: int) -> dict:
    x = self._c034_task
    rows = float(x["rows"])
    before = float(x["plastic_before"])
    return {
        "event": "h6_c034_transport_conflict",
        "phase": "task_end",
        "task": int(t),                              # log metadata only, never a control input
        "c034_inherited_task_gate_open": bool(t > 0 and self._apg_gate_open(t)),
        "c034_transport_conflict_calls": float(x["calls"]),
        "c034_transport_conflict_rows": rows,
        "c034_transport_conflict_active_rows": float(x["active_rows"]),
        "c034_transport_conflict_removed_norm": float(x["removed_norm"]),
        "c034_transport_conflict_plastic_norm_before": before,
        "c034_transport_conflict_plastic_norm_after": float(x["plastic_after"]),
        "c034_transport_conflict_transport_norm": float(x["transport_norm"]),
        "c034_transport_conflict_post_dot_violation": float(x["post_dot_violation"]),
        "c034_transport_conflict_fraction": float(x["active_rows"]) / max(rows, 1.0),
        "c034_transport_conflict_norm_ratio": float(x["plastic_after"]) / max(before, 1e-12),
    }
```

In `Appr.pre_train_process(self, t, trn_loader)`, preserve every existing instruction. Immediately after the existing `if self.apg_mode == "off": return` guard, call `self._c034_reset_task()` before the task-0/task-boundary branches. This resets diagnostics even before APG onset and changes no scientific state.

## 5. Exact insertion in `_route_features`

Keep all existing early returns, `_route_calls`, `_routed_batches`, task/epoch gate checks and P conversion in their current order. Immediately after `P = torch.as_tensor(P_np, device=features.device, dtype=features.dtype)` and after the probe/handle initializations, insert:

```python
if self._c034_enabled():
    if self.apg_mode != "plastic":
        raise RuntimeError("C034 requires the transport-aware plastic APG branch")
    features_cls, features_kd = route_transport_conflict_gradient(
        features, P, probe_cls=probe_cls, probe_kd=probe_kd, eps=1e-12
    )
    return features_cls, features_kd, probe_cls, probe_kd, handles  # handles == []
```

The pre-existing `if self.apg_mode == "all"` / `elif plastic...` block follows unchanged and handles every C034-disabled call. In particular, the existing early line `if t == 0 or not features.requires_grad: return ...` precedes this insertion; no C034 autograd node is created in those cases.

## 6. Exact insertion in `train_backbone`

Preserve the current forward, loss construction, `try/finally`, clipping and optimizer order. Immediately after the existing `finally` removes all registered handles and before `_apg_capture_gradients(...)`, insert:

```python
self._c034_accumulate(probe_cls)
```

The backward call remains exactly `total_loss.backward()`. Do not call `torch.autograd.grad`, perform a second backward, manually assign parameter gradients, or change `flat_params`, clipping, optimizer groups or scheduler.

At the end of `train_backbone`, retain the existing generic `task_end` emission. Immediately after that emission, add:

```python
if self._c034_enabled():
    self._apg_emit(self._c034_task_end_record(t))
```

Then keep the existing distiller/adapter snapshot and Stage-A diagnostic behavior unchanged (if source ordering places snapshots before the generic task-end emission, preserve that source ordering and place this C034 emission directly after the generic task-end emission only). Emit exactly one C034 task-end record per task; it is the authoritative aggregate over every eligible backward. Existing batch records remain sampled at `batch_idx%100==0` or the final batch and are not totals. Do not add any `c034_*` name or numeric threshold to the card's Controller `activation_counts`/`effect_counters`; those remain exactly `["apg","lebt"]` and `{}` respectively.

## 7. Batch diagnostics

At the end of `_apg_batch_record`, before `return rec`, copy the current batch's C034 fields when present:

```python
for key in (
    "c034_transport_conflict_calls",
    "c034_transport_conflict_rows",
    "c034_transport_conflict_active_rows",
    "c034_transport_conflict_removed_norm",
    "c034_transport_conflict_plastic_norm_before",
    "c034_transport_conflict_plastic_norm_after",
    "c034_transport_conflict_transport_norm",
    "c034_transport_conflict_post_dot_violation",
):
    if key in probe_cls:
        rec[key] = float(probe_cls[key])
```

Do not overwrite the existing `grad_cls_norm_before/after`, `grad_distill_norm_before/after`, P/K statistics, refresh deltas or parameter-group ledger. The exact task-end event, not generic `diag_counts` or sampled batch records, is the candidate-specific activation source. For an official postmortem, obtain `run_dir` from the corresponding `result.json` per-seed cell, read `<run_dir>/diag/apg_s<seed>.jsonl`, and select `event=="h6_c034_transport_conflict"` with `phase=="task_end"`. GitHub evidence does not contain this JSONL; only external cleanup of the server file constitutes missing activation evidence. `diag_counts["apg"]` includes these extra lines but remains only a generic module/file line count.

## 8. Unchanged H6 call sequence

For every eligible H6-AR batch, the final order is exactly:

```python
P_np = self._current_operator()                     # previous-batch APG state
features = self.model(images)
apply inherited early detach if scheduled
features_cls, features_kd, probe_cls, probe_kd, handles = self._route_features(features, t, P_np)
cls_loss, logits = criterion(features_cls, targets)
total_loss, kd_loss = self.distill_bidirectional(
    t=t, base_loss=cls_loss, features=features_kd,
    distiller=distiller, adapter=adapter, images=images,
)
add inherited anti-collapse through features_cls
run inherited optional diagnostics without enabling Stage-A for C034
total_loss.backward()                               # custom node returns Q+T to backbone only
remove handles
self._c034_accumulate(probe_cls)
capture inherited gradient diagnostics
clip_grad_norm_(flat_params, 1.0)
optimizer.step()
capture inherited update diagnostics
update EventCapture and APG from features.detach() after the optimizer step
emit sampled batch record
```

Task-end adaptation still calls the inherited `adapt_distributions`; old means/covs/covs_raw, QMC-GC and `C_slow` are not C034 inputs. New-class creation and canonical evaluation are unchanged.

## 9. Required behavioral checks for translation

The Research Engineer must translate the formulas, not introduce a “small conflict” threshold, relaxation coefficient, norm rescaling, transport amplification, global-batch projection or fallback to the parent on non-finite values. The only no-op conditions are disabled config, inherited routing gates, inactive rows defined by `d_i>=0` or `s_i<=eps`, and empty input. All other eligible negative rows use the exact coefficient `d_i/s_i`.
