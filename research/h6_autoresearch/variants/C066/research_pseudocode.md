# C066 — statement-level pseudocode (task-balanced cumulative BatchNorm statistics, BNC)

```text
# ---------------------------------------------------------------------------
# src/approach/h6_c066_bn_cumulative.py
# ---------------------------------------------------------------------------

def _is_running_stat_bn(module):
    return isinstance(module, nn.modules.batchnorm._BatchNorm)
           and bool(getattr(module, "track_running_stats", False))


def enable_cumulative_bn_stats(model):
    eligible = 0; changed = []
    for name, mod in model.named_modules():
        if _is_running_stat_bn(mod):
            eligible += 1
            if mod.momentum is not None:
                mod.momentum = None            # PyTorch cumulative running avg
                changed.append(name)
    none_layers = count(name, mod in named_modules(model):
                        _is_running_stat_bn(mod) and mod.momentum is None)
    return {"eligible_layers": eligible,
            "momentum_none_layers": none_layers,
            "changed_layers": len(changed),
            "changed_names": changed}


def snapshot_bn_stats(model):
    snap = {}
    for name, mod in model.named_modules():
        if _is_running_stat_bn(mod):
            snap[name] = {"mean": detach(mod.running_mean).float().clone(),
                          "var":  detach(mod.running_var).float().clone(),
                          "nbt":  int(mod.num_batches_tracked.item()) or 0}
    return snap


def bn_stat_change(prev, curr):
    mean_rels = []; var_rels = []; nbt_prev = nbt_curr = 0
    for name, cur in curr.items():
        p = prev.get(name) if prev else None
        if p is None: continue
        nbt_curr = max(nbt_curr, cur["nbt"]); nbt_prev = max(nbt_prev, p["nbt"])
        mean_rels.append(||cur.mean - p.mean|| / (||p.mean|| + 1e-12))
        var_rels.append(||cur.var - p.var|| / (||p.var|| + 1e-12))
    if not mean_rels:
        return {layers_compared: 0, mean_rel_mean: 0, mean_rel_max: 0,
                var_rel_mean: 0, var_rel_max: 0,
                num_batches_tracked_max: nbt_curr, batches_delta_max: 0}
    return {layers_compared: len(mean_rels),
            mean_rel_mean: mean(mean_rels), mean_rel_max: max(mean_rels),
            var_rel_mean: mean(var_rels), var_rel_max: max(var_rels),
            num_batches_tracked_max: nbt_curr,
            batches_delta_max: nbt_curr - nbt_prev}


class BNCTracker:
    reset(): tasks = layers = 0; sums/maxes = 0; nbt_max = 0
    observe(activation, change):
        tasks += 1
        layers = activation.momentum_none_layers
        last_mean_rel = change.mean_rel_mean; last_var_rel = change.var_rel_mean
        mean_rel_sum += last_mean_rel; var_rel_sum += last_var_rel
        max_mean_rel = max(max_mean_rel, change.mean_rel_max)
        max_var_rel  = max(max_var_rel,  change.var_rel_max)
        nbt_max = max(nbt_max, change.num_batches_tracked_max)
    summary(): {tasks, cumulative_layers, mean_rel_sum, var_rel_sum,
                max_mean_rel, max_var_rel, num_batches_tracked_max}
```

## Hook 1 — configuration (`h6_invariant_ops.py`, `glia61/config.py`)

```text
# H6InvariantConfig (append last, default off)
use_bn_cumulative_stats: bool = False

# candidate_h6_config table, H6-AR entry only
"H6-AR": dict(..., use_apg_support_refresh=True,
              use_bn_cumulative_stats=True)
# FROZEN_H6_EFF unchanged (hash 2d93f81d...b287); all other variants False
```

## Hook 2 — backbone activation (`bicyc_lebt_apg.Appr.__init__`, after `_h6_cfg`)

```text
self._h6_bnc = None
self._h6_bnc_activation = None
self._h6_bnc_snapshot = None
if self._h6_cfg is not None and self._h6_cfg.use_bn_cumulative_stats:
    act = enable_cumulative_bn_stats(self.model)      # walks ResNet18 BN layers
    if act.eligible_layers <= 0 or act.momentum_none_layers != act.eligible_layers:
        raise RuntimeError("C066 cumulative BN statistics failed closed ...")
    self._h6_bnc = BNCTracker()
    self._h6_bnc_activation = act
# every other variant: nothing touched (bit-identical parent)
```

## Hook 3 — task start (`bicyc_lebt_apg.Appr.pre_train_process`, before super)

```text
_bnc = getattr(self, "_h6_bnc", None)
if _bnc is not None:
    _bnc.reset()
    self._h6_bnc_snapshot = snapshot_bn_stats(self.model)   # frame before task
```

## PyTorch update semantics used (unchanged code, new momentum value)

```text
# torch.nn.modules.batchnorm._BatchNorm.forward (train mode, track_running_stats)
num_batches_tracked += 1
if momentum is None:
    factor = 1.0 / float(num_batches_tracked)     # cumulative moving average
else:
    factor = momentum                              # parent: 0.1
running_mean = (1 - factor) * running_mean + factor * batch_mean
running_var  = (1 - factor) * running_var  + factor * batch_var_unbiased
# train forward normalises with batch statistics either way (bn_training=True)
```

## Hook 4 — task end snapshot / change / telemetry (`bicyc_lebt_apg.Appr.post_train_process`)

```text
_bnc = getattr(self, "_h6_bnc", None)
if _bnc is not None:
    act  = self._h6_bnc_activation or {}
    prev = self._h6_bnc_snapshot
    curr = snapshot_bn_stats(self.model)
    chg  = bn_stat_change(prev, curr)
    _bnc.observe(act, chg)
    self._apg_emit({
        "event": "h6_c066_bn_cumulative", "phase": "task_end", "task": int(t),
        "lebt_active": bool(getattr(self, "lebt_active", False)),
        "cumulative_layers": act.momentum_none_layers,
        "eligible_layers": act.eligible_layers,
        "layers_compared": chg.layers_compared,
        "num_batches_tracked_max": chg.num_batches_tracked_max,
        "batches_delta_max": chg.batches_delta_max,
        "bn_mean_rel_delta_mean": chg.mean_rel_mean,
        "bn_mean_rel_delta_max": chg.mean_rel_max,
        "bn_var_rel_delta_mean": chg.var_rel_mean,
        "bn_var_rel_delta_max": chg.var_rel_max})
```

Notes on state:
- `num_batches_tracked` is a persistent buffer of every BatchNorm module; it
  is never reset at task boundaries, so the cumulative average after k total
  batches is `(1/k) sum_{j<=k} b_j` over the whole run.
- `self.old_model = copy.deepcopy(self.model)` (in `bicyc.train_loop`) copies
  the `momentum=None` setting and is in eval mode, so its buffers stay frozen.
- Prototype creation (`create_distributions`), boundary adaptation
  (`_adapt_routed`), the LEBT `_collect` basis and evaluation all run under
  `model.eval()` and therefore use the cumulative running statistics.
- Flag off keeps every BatchNorm module at its parent momentum (0.1).
