# C093 — DABC statement-level pseudocode

## 1. Parameter partition validation (`h6_dabc_clip.validate_parameter_partition`)

```
FUNCTION validate_parameter_partition(flat_params, shared_params, private_params):
    flat_ids   = [id(p) for p in flat_params]
    shared_ids = [id(p) for p in shared_params]
    private_ids= [id(p) for p in private_params]
    IF len(flat_ids) != len(set(flat_ids)): RAISE ValueError duplicate flat params
    IF len(shared_ids + private_ids) != len(set(shared_ids + private_ids)):
        RAISE ValueError blocks overlap
    IF set(flat_ids) != set(shared_ids + private_ids):
        RAISE ValueError blocks do not cover flat_params
    RETURN {flat_parameter_tensors: len(flat_ids),
            shared_parameter_tensors: len(shared_ids),
            private_parameter_tensors: len(private_ids)}
```

## 2. Dominance-aware block clip (`h6_dabc_clip.dominance_aware_block_clip`)

```
FUNCTION dominance_aware_block_clip(flat_params, shared_params, private_params, max_norm=1.0):
    tau = float(max_norm); IF not finite or tau <= 0: RAISE ValueError
    shared_norm  = float(clip_grad_norm_(shared_params,  inf, error_if_nonfinite=True))  # norm only, no scaling
    private_norm = float(clip_grad_norm_(private_params, inf, error_if_nonfinite=True))
    global_norm  = hypot(shared_norm, private_norm)
    global_reference_scale = min(1.0, tau / (global_norm + 1e-6))
    active_blocks = (shared_norm > 0) + (private_norm > 0)
    private_dominant = (private_norm > shared_norm and shared_norm > 0 and private_norm > 0)

    IF global_norm <= tau:
        strategy = "no_clip"; shared_scale = 1.0; private_scale = 1.0   # exact no-op
    ELIF private_dominant:
        strategy = "private_dominant_balanced"
        block_radius = tau / sqrt(2)
        shared_scale  = min(1.0, block_radius / (shared_norm  + 1e-6))
        private_scale = min(1.0, block_radius / (private_norm + 1e-6))
        scale_gradients(shared_params,  shared_scale)     # g *= scale (only if scale < 1)
        scale_gradients(private_params, private_scale)
    ELSE:
        strategy = "global"
        shared_scale = private_scale = global_reference_scale
        scale_gradients(flat_params, global_reference_scale)   # exact parent rule

    shared_post  = shared_norm  * shared_scale
    private_post = private_norm * private_scale
    global_post  = hypot(shared_post, private_post)
    IF global_post > tau + 1e-5: RAISE RuntimeError bound exceeded
    RETURN {strategy, private_dominant, active_blocks, global_bound=tau,
            block_radius, shared_pre_norm, private_pre_norm, global_pre_norm,
            shared_scale, private_scale, global_reference_scale,
            shared_post_norm, private_post_norm, global_post_norm}
```

## 3. Training-loop dispatch (`bicyc_apg.Appr._clip_training_gradients`)

```
FUNCTION _clip_training_gradients(self, flat_params, criterion, distiller, adapter, task, epoch, batch):
    cfg = getattr(self, "_h6_cfg", None)
    IF NOT bool(getattr(cfg, "use_dominance_aware_block_clip", False)):
        self._dabc_last_clip = None
        clip_grad_norm_(flat_params, 1.0)          # exact parent path (flag off)
        RETURN None
    shared  = list(self.model.parameters()) + list(criterion.parameters())
    private = list(distiller.parameters()) + list(adapter.parameters())
    IF NOT self._dabc_partition_validated:
        self._dabc_partition = validate_parameter_partition(flat_params, shared, private)
        self._dabc_partition_validated = True
    trace = dominance_aware_block_clip(flat_params, shared, private, max_norm=1.0)
    trace.update({task: int(task), epoch: int(epoch), batch: int(batch)})
    self._dabc_last_clip = trace
    self._dabc_task_traces.append(trace)
    RETURN trace
```

## 4. Integration inside `bicyc_apg.Appr.train_backbone`

```
flat_params = model.params + criterion.params + distiller.params + adapter.params
optimizer, lr_scheduler = get_optimizer(flat_params if not pretrained else param_groups, t, wd)

_dabc_enabled = cfg.use_dominance_aware_block_clip
self._dabc_last_clip = None; self._dabc_task_traces = []; self._dabc_partition_validated = False

FOR epoch IN range(nepochs):
    FOR batch_idx, (images, targets) IN enumerate(trn_loader):
        optimizer.zero_grad()
        ...
        total_loss = distill_bidirectional(...)   # unchanged: CE + alpha*AC + KD/cycle/pair
        total_loss.backward()
        self._apg_capture_gradients(param_groups, batch_idx, len(trn_loader))
        _dabc_trace = self._clip_training_gradients(
            flat_params, criterion, distiller, adapter, int(t), int(epoch), int(batch_idx))
        self._apg_capture_postclip(param_groups)
        optimizer.step()
        self._apg_capture_updates(param_groups)
        ...
        IF _dabc_enabled OR batch_idx % 100 == 0 OR batch_idx == len(trn_loader) - 1:
            self._apg_emit(self._apg_batch_record(t, epoch, batch_idx, q, P_np,
                                                  probe_cls, probe_kd, refreshed_delta))
            # _apg_batch_record appends rec["dabc_clip"] = dict(self._dabc_last_clip)

IF _dabc_enabled and self._dabc_task_traces:
    emit event "h6_dabc_task_summary" with task, batches,
         private_dominant_fraction = mean(row["private_dominant"]),
         balanced_clip_fraction    = mean(row["strategy"] == "private_dominant_balanced"),
         mean_shared_scale, mean_private_scale, mean_global_reference_scale,
         mean_shared_pre_norm, mean_private_pre_norm,
         mean_shared_post_norm, mean_private_post_norm,
         max_global_post_norm, partition
```

## 5. Telemetry contract

- `param_groups.clip_scale` stays the counterfactual global-reference scale and is
  tagged `clip_scale_is_reference = True` under DABC; the applied scales are
  `dabc_clip.shared_scale` and `dabc_clip.private_scale`.
- Per-batch `dabc_clip.task/epoch/batch` equals the enclosing APG batch record.
- Per-task `h6_dabc_task_summary` is emitted only when DABC is enabled and at least one
  batch was traced.

## 6. Config registration

```
table["H6-AR"] = dict(..., use_dominance_aware_block_clip=True)   # Controller variant
table["H6-AR-DABC"] = dict(table["H6-AR"])                        # identical alias
VARIANT_TO_MODE["H6-AR-DABC"] = "qmc_gaussian_closure"
candidate_h6_config_ids() includes "H6-AR-DABC"
```
