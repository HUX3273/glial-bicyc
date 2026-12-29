# C116 — HIBR statement-level pseudocode

## Module `src/approach/h6_c116_refit_gate.py`

```
ENV_FLAG = "GLIA_H6_C116"
DEFAULT_MIN_EPOCHS = 3
DEFAULT_MAX_EPOCHS = 6          # fixed horizon-invariant boundary refit cap
DEFAULT_REL_TOL    = 0.01
DEFAULT_PATIENCE   = 2

function flag_enabled(cfg):
    if env[ENV_FLAG] == "0": return False
    return bool(getattr(cfg, "use_convergence_gated_refit", False))

function gate_params(cfg):
    return (int(getattr(cfg, "refit_gate_min_epochs", 3)),
            int(getattr(cfg, "refit_gate_max_epochs", 6)),
            float(getattr(cfg, "refit_gate_rel_tol", 0.01)),
            int(getattr(cfg, "refit_gate_patience", 2)))

function refit_epoch_budget(nepochs, enabled, max_epochs=6):
    if not enabled: return int(nepochs) // 2          # parent 5 / 15 / 100
    return int(max_epochs)                            # fixed 6

class RefitStoppingGate(min_epochs=3, max_epochs=6, rel_tol=0.01, patience=2):
    validate: 1 <= min_epochs <= max_epochs, rel_tol >= 0, patience >= 1
    history = []; epochs_run = 0; stopped_early = False; low_streak = 0
    first_loss = last_loss = best_loss = None

    function observe(mean_loss) -> bool:              # True iff stop
        epochs_run += 1
        v = float(mean_loss) if convertible else NaN
        if not isfinite(v):
            low_streak = 0; history.append(None)
            return epochs_run >= max_epochs
        history.append(v); first_loss ??= v; last_loss = v; best_loss = min(best_loss, v)
        if epochs_run >= max_epochs: return True
        if epochs_run >= min_epochs and len(history) >= 2:
            prev = history[-2]
            if prev is not None and abs(prev) > 1e-12:
                rel = (prev - v) / max(abs(prev), 1e-12)
                low_streak = low_streak + 1 if rel < rel_tol else 0
                if low_streak >= patience:
                    stopped_early = True
                    return True
        return False

    function rel_gain(): return (first_loss - last_loss) / max(|first_loss|, 1e-12)

function build_gate(cfg):
    if not flag_enabled(cfg): return None
    return RefitStoppingGate(*gate_params(cfg))

function telemetry_record(gate, budget, task):
    return {event: "h6_c116_refit_gate", phase: "boundary_refit", task: task,
            c116_gate_active: 1, c116_refit_epochs_run: gate.epochs_run,
            c116_refit_epochs_cap: budget,
            c116_refit_stopped_early: int(gate.stopped_early),
            c116_refit_first_loss: ..., c116_refit_last_loss: ...,
            c116_refit_best_loss: ..., c116_refit_rel_gain: ...}
```

## `bicyc_lebt.Appr` boundary refit loops (both `_adapt_unrouted_quadrature` and `_adapt_routed`)

```
# before the loop
_c116_cfg    = hooks.cfg if hooks is not None else None
_c116_gate   = build_gate(_c116_cfg)                       # None -> parent path
_c116_epochs = (self.nepochs // 2) if _c116_gate is None else _c116_gate.max_epochs
_c116_loss_sum = 0.0; _c116_loss_n = 0

for epoch in range(_c116_epochs):
    adapter.train()
    for images, targets in trn_loader:
        ... (parent batch body unchanged: z_old/z_new, loss, affine anchor, AC, margin) ...
        if _c116_gate is not None:
            _c116_loss_sum += float(loss.detach()); _c116_loss_n += 1
        loss.backward(); clip_grad_norm_(adapter.parameters(), 1.0); optimizer.step()
    lr_scheduler.step()
    ... (parent epoch-end diagnostics unchanged) ...
    if _c116_gate is not None:
        _c116_mean = _c116_loss_sum / _c116_loss_n if _c116_loss_n > 0 else NaN
        _c116_loss_sum, _c116_loss_n = 0.0, 0
        if _c116_gate.observe(_c116_mean):
            break

if _c116_gate is not None and getattr(self, "_apg_emit", None) is not None:
    try: self._apg_emit(telemetry_record(_c116_gate, _c116_epochs, int(t)))
    except Exception as e: print("[c116-refit-gate] telemetry skipped", repr(e))
```

## Budget table

```
nepochs    parent E=nepochs//2    HIBR E_cap    P3 steps parent/HIBR    P0 steps parent/HIBR
10         5                      6             45 / <=54                95 / <=114
30         15                     6             135 / <=54               285 / <=114
200        100                    6             900 / <=54               1900 / <=114
```
