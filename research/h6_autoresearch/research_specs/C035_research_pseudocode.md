# C035 Statement-Level Implementation Pseudocode

This is the authoritative pseudocode for the Research Engineer. It specifies only the new C035 logic and its exact insertion points. Existing statements not shown in the integration excerpts must remain unchanged and in their current order. No production code is included in this delivery.

## 1. Configuration edits

### 1.1 `src/approach/h6_invariant_ops.py`

At the end of `H6InvariantConfig`, immediately after the existing `use_apg_support_refresh` field, append:

```text
use_reactivation_ca_readout: bool = False
```

Do not reorder, rename, or change any existing field.

### 1.2 `src/approach/glia61/config.py`

In `candidate_h6_config(key)`, add the following entry only to the dictionary returned for key `H6-AR`:

```text
use_reactivation_ca_readout=True
```

Do not add it to `base`, `C015`, `QMC-GC`, `QMC-GC-C003`, or any other entry. Do not add a C035 variant to `candidate_h6_config_ids`; the registered experimental identity remains `H6-AR`.

## 2. New helper methods on `bicyc_lebt.Appr`

Add the following methods to `src/approach/bicyc_lebt.py`, inside `Appr`. They may be placed immediately before `_adapt_routed` for locality. All tensor writes to `class_ca_states` are detached and occur under `torch.no_grad()`.

### 2.1 Enablement predicate

```text
method _c035_ca_enabled(self) -> bool:
    hooks = getattr(self, "_h6_hooks", None)
    cfg = getattr(hooks, "cfg", None)
    if cfg is None:
        return False
    return bool(getattr(cfg, "use_reactivation_ca_readout", False))
```

No environment variable is read by this predicate. Direct LEBT instances without `_h6_hooks` therefore remain disabled.

### 2.2 Begin one routed reactivation boundary

```text
method _c035_begin_reactivation(self, n_old: int) -> None:
    if not self._c035_ca_enabled():
        return

    n_old = int(n_old)
    if n_old < 0:
        raise ValueError("n_old must be non-negative")

    self._c035_ca_sum = torch.zeros(
        n_old, dtype=torch.float64, device=self.device
    )
    self._c035_ca_batches = 0
    self._c035_ca_old_updates = 0
    self._c035_ca_ready_n_old = None
    self._c035_ca_birth_assignments = 0
    self._c035_ca_birth_prior = 0.0
```

Side effects: replaces all temporary boundary metadata. It does not modify `class_ca_states`, model parameters, loaders, or RNG.

### 2.3 Accumulate one current adaptation batch

```text
method _c035_accumulate_reactivation(
    self,
    z_new: torch.Tensor,
    old_means: torch.Tensor,
) -> None:
    if not self._c035_ca_enabled():
        return

    if not hasattr(self, "_c035_ca_sum") or not hasattr(self, "_c035_ca_batches"):
        raise RuntimeError("C035 begin must precede reactivation accumulation")
    if z_new.ndim != 2 or old_means.ndim != 2:
        raise ValueError("z_new and old_means must both be rank-2")
    if z_new.shape[0] <= 0:
        raise ValueError("reactivation requires a non-empty current batch")
    if z_new.shape[1] != old_means.shape[1]:
        raise ValueError("feature dimensions differ between z_new and old_means")
    if old_means.shape[0] != self._c035_ca_sum.shape[0]:
        raise ValueError("old class count changed within a C035 boundary")
    if z_new.device != old_means.device or z_new.device != self._c035_ca_sum.device:
        raise ValueError("C035 reactivation tensors must share one device")
    if not bool(torch.isfinite(z_new).all()):
        raise FloatingPointError("non-finite current features for C035")
    if not bool(torch.isfinite(old_means).all()):
        raise FloatingPointError("non-finite old means for C035")

    with torch.no_grad():
        # This is the existing native method at bicyc_lebt.py:_reactivation.
        # It L2-normalizes both inputs, clamps cosine similarity at zero,
        # and takes the maximum over the current batch for every old class.
        reactivation = self._reactivation(z_new.detach(), old_means.detach())

    if reactivation.shape != self._c035_ca_sum.shape:
        raise RuntimeError("native reactivation returned an unexpected shape")
    if not bool(torch.isfinite(reactivation).all()):
        raise FloatingPointError("non-finite native reactivation")
    if reactivation.numel() > 0:
        if float(reactivation.min()) < -1e-6 or float(reactivation.max()) > 1.0 + 1e-6:
            raise FloatingPointError("native reactivation escaped [0,1]")

    self._c035_ca_sum = self._c035_ca_sum + reactivation.detach().to(torch.float64)
    self._c035_ca_batches = int(self._c035_ca_batches) + 1
```

For `n_old=0`, the native operation is not needed in the registered run; if called with an empty old population, the shape checks must be adapted only by skipping the cosine/max computation and leaving the empty sum unchanged. The normal C035 hook calls this method only when `old_means.shape[0]>0`.

### 2.4 Finalize old-class Ca atomically

```text
method _c035_finish_reactivation(self) -> None:
    if not self._c035_ca_enabled():
        return
    if not hasattr(self, "_c035_ca_sum") or not hasattr(self, "_c035_ca_batches"):
        raise RuntimeError("C035 begin must precede finalization")

    n_old = int(self._c035_ca_sum.shape[0])
    if n_old == 0:
        self._c035_ca_old_updates = 0
        self._c035_ca_ready_n_old = 0
        return
    if int(self._c035_ca_batches) <= 0:
        raise RuntimeError("enabled routed C035 boundary observed zero batches")
    if self.class_ca_states.shape[0] < n_old:
        raise RuntimeError("class_ca_states is smaller than the old population")

    ca_old = self._c035_ca_sum / float(self._c035_ca_batches)
    ca_old = ca_old.to(device=self.class_ca_states.device, dtype=self.class_ca_states.dtype)

    if ca_old.shape != (n_old,):
        raise RuntimeError("final C035 Ca shape mismatch")
    if not bool(torch.isfinite(ca_old).all()):
        raise FloatingPointError("non-finite finalized C035 Ca")
    if float(ca_old.min()) < -1e-6 or float(ca_old.max()) > 1.0 + 1e-6:
        raise FloatingPointError("finalized C035 Ca escaped [0,1]")
    ca_old = ca_old.detach().clamp(0.0, 1.0)

    # All validation precedes this single persistent slice write. An exception
    # above therefore leaves the previous persistent state untouched.
    with torch.no_grad():
        self.class_ca_states[:n_old].copy_(ca_old)

    self._c035_ca_old_updates = n_old
    self._c035_ca_ready_n_old = n_old
```

Do not replace the `class_ca_states` tensor object; preserve its identity for existing consumers and snapshot code.

### 2.5 Assign the neutral prior to newborn classes

```text
method _c035_assign_birth_ca(self, n_seen: int, n_new: int) -> None:
    if not self._c035_ca_enabled():
        return

    n_seen = int(n_seen)
    n_new = int(n_new)
    n_old = n_seen - n_new
    if n_seen < 0 or n_new < 0 or n_old < 0:
        raise ValueError("invalid C035 seen/new class counts")
    if self.class_ca_states.shape[0] < n_seen:
        raise RuntimeError("class_ca_states is smaller than n_seen")

    # Ca is consumed only on the existing LEBT raw-gate path. On that path,
    # an old population must have completed reactivation before new classes
    # are created; otherwise fail closed rather than silently using stale Ca.
    gate_consumed = bool(self.lebt_active and self.lebt_scope != "train")
    if gate_consumed and n_old > 0:
        if getattr(self, "_c035_ca_ready_n_old", None) != n_old:
            raise RuntimeError("C035 gated readout lacks current old-class reactivation")

    if n_old > 0:
        old_ca = self.class_ca_states[:n_old].detach()
        if not bool(torch.isfinite(old_ca).all()):
            raise FloatingPointError("non-finite old Ca at class birth")
        # torch.median intentionally uses its lower-median convention for an
        # even number of old classes. Do not replace it with mean-of-middle-two.
        birth_prior = torch.median(old_ca)
    else:
        birth_prior = torch.zeros(
            (), dtype=self.class_ca_states.dtype, device=self.class_ca_states.device
        )

    if not bool(torch.isfinite(birth_prior)):
        raise FloatingPointError("non-finite C035 birth prior")

    if n_new > 0:
        with torch.no_grad():
            self.class_ca_states[n_old:n_seen].fill_(birth_prior)

    self._c035_ca_birth_assignments = n_new
    self._c035_ca_birth_prior = float(birth_prior.detach())
```

This method changes only `class_ca_states[n_old:n_seen]`; it must not modify any entry before `n_old`.

### 2.6 Compute diagnostic fields

```text
method _c035_ca_diagnostics(self, n_seen: int, n_new: int) -> dict:
    n_seen = int(n_seen)
    n_new = int(n_new)
    n_old = n_seen - n_new

    if n_seen > 0:
        ca = self.class_ca_states[:n_seen].detach().float()
        if not bool(torch.isfinite(ca).all()):
            raise FloatingPointError("non-finite Ca in C035 diagnostics")
        ca_min = float(ca.min())
        ca_max = float(ca.max())
        ca_mean = float(ca.mean())
        ca_std = float(ca.std(unbiased=False))

        # ca_protect_gate ignores dists values and uses only their batch shape.
        dummy_dists = torch.zeros(
            (1, n_seen), dtype=ca.dtype, device=ca.device
        )
        beta = float(os.environ.get("GLIA_ASG_PROT", 0.08))
        gate = ca_protect_gate(dummy_dists, ca, beta).squeeze(0)
        nonunit = int((gate.abs() - 1.0).abs().gt(1e-7).sum())
        gate_min = float(gate.min())
        gate_max = float(gate.max())
        gate_mean = float(gate.mean())
    else:
        ca_min = 0.0
        ca_max = 0.0
        ca_mean = 0.0
        ca_std = 0.0
        nonunit = 0
        gate_min = 1.0
        gate_max = 1.0
        gate_mean = 1.0

    gate_consumed = bool(self.lebt_active and self.lebt_scope != "train")
    ready = (not gate_consumed) or n_old == 0 or (
        getattr(self, "_c035_ca_ready_n_old", None) == n_old
    )

    record = {
        "c035_reactivation_ca_old_updates": int(
            getattr(self, "_c035_ca_old_updates", 0)
        ),
        "c035_reactivation_ca_batches": int(
            getattr(self, "_c035_ca_batches", 0)
        ),
        "c035_reactivation_ca_birth_assignments": int(
            getattr(self, "_c035_ca_birth_assignments", 0)
        ),
        "c035_reactivation_ca_birth_prior": float(
            getattr(self, "_c035_ca_birth_prior", 0.0)
        ),
        "c035_reactivation_ca_mean": ca_mean,
        "c035_reactivation_ca_std": ca_std,
        "c035_reactivation_ca_min": ca_min,
        "c035_reactivation_ca_max": ca_max,
        "c035_reactivation_ca_span": ca_max - ca_min,
        "c035_reactivation_ca_nonunit_classes": nonunit,
        "c035_reactivation_ca_gate_min": gate_min,
        "c035_reactivation_ca_gate_max": gate_max,
        "c035_reactivation_ca_gate_mean": gate_mean,
        "c035_reactivation_ca_ready": bool(ready),
    }
    for key, value in record.items():
        if isinstance(value, float) and not math.isfinite(value):
            raise FloatingPointError("non-finite C035 diagnostic: " + key)
    return record
```

`math` may be imported locally in this method if the module does not already import it. Do not change numerical behavior to avoid importing it globally.

### 2.7 Emit only a non-unit activation record

```text
method _c035_emit_ca_diagnostics(self, t: int, n_seen: int, n_new: int) -> None:
    if not self._c035_ca_enabled():
        return

    record = self._c035_ca_diagnostics(n_seen, n_new)
    if int(record["c035_reactivation_ca_nonunit_classes"]) <= 0:
        return

    path = str(os.environ.get("GLIA_DIAG_PATH", "") or "").strip()
    if not path:
        return

    record["event"] = "c035_reactivation_ca"
    record["task"] = int(t)             # diagnostic metadata only
    record["n_seen"] = int(n_seen)
    record["n_new"] = int(n_new)

    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
```

`json` may be imported locally, matching existing module practice. The method returns no value and never changes Ca or model state. With the parent's one ordinary LEBT record per task, each emitted C035 record increases the generic immutable `lebt` line count by one.

## 3. Integration into `_adapt_routed`

Modify only the indicated points in `bicyc_lebt.Appr._adapt_routed`.

### 3.1 After old means are cloned and before the adaptation epoch loop

The existing method already executes:

```text
old_means = self.means.clone()
old_covs = self.covs.clone()
```

Retain those statements and all existing router/support setup. Immediately before the existing outer loop `for epoch in range(self.nepochs // 2):`, insert:

```text
_c035_on = self._c035_ca_enabled()
if _c035_on:
    self._c035_begin_reactivation(int(old_means.shape[0]))
```

### 3.2 Inside every adaptation batch

Keep the existing block:

```text
with torch.no_grad():
    z_new = self.model(images)
    z_old = self.old_model(images)
```

Immediately after that block, before `z_old_to_new = A_g(z_old)` and before any loss/backward statement, insert:

```text
if _c035_on and int(old_means.shape[0]) > 0:
    self._c035_accumulate_reactivation(z_new, old_means)
```

This call is read-only with respect to training. Keep all existing shadow diagnostics, `A_g`, support losses, anti-collapse loss, backward, clipping, scheduler, and optimizer statements unchanged.

### 3.3 After the final adaptation batch and before transport/evaluation

Immediately after the existing epoch loop has completed and before `adapter.eval()`, insert:

```text
if _c035_on:
    self._c035_finish_reactivation()
```

The subsequent existing `adapter.eval()`, old-Gaussian QMC transport, covariance updates, and diagnostics remain unchanged. If any batch or finalization raises, ordinary exception propagation stops the run before prototype creation; do not catch it and substitute zero Ca.

## 4. Integration into `create_distributions`

### 4.1 Birth assignment directly after inherited prototype creation

The existing method begins with settlement and then calls:

```text
out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
```

Immediately after that call, before PGQ `on_birth` processing and before any evaluation can occur, insert:

```text
_c035_n_seen = int(self.means.shape[0])
_c035_n_new = int(num_classes_in_t)
self._c035_assign_birth_ca(_c035_n_seen, _c035_n_new)
```

The helper itself is a no-op for disabled configurations. Do not modify `out`, `means`, `covs`, or `covs_raw` here.

### 4.2 Candidate diagnostic at method end

Keep all existing PGQ, LEBT, ECAF, state-dump, and model-dump statements unchanged. Immediately before `return out`, insert:

```text
self._c035_emit_ca_diagnostics(
    t, _c035_n_seen, _c035_n_new
)
return out
```

Thus the separate C035 record follows the ordinary LEBT record for the same boundary. It exists only for non-unit gates, making `B_nonunit` directly recoverable as `diag_counts["lebt"] - T` when raw JSONL is unavailable.

## 5. Consumer path — no code change

Do not edit `_reactivation`, `ca_protect_gate`, `_evaluate_raw_gate`, `pgq_state.telemetry_scores`, `h6_margin.deployed_scores`, or `bicyc.Appr.eval`.

At evaluation, the existing path must remain exactly:

```text
features = self.model(images)
diff = features.unsqueeze(1) - self.means.unsqueeze(0)
res = diff.unsqueeze(2) @ self.covs_inverted.unsqueeze(0)
res = res @ diff.unsqueeze(3)
dist = res.squeeze(2).squeeze(2).clamp_min(0)
beta = float(os.environ.get("GLIA_ASG_PROT", 0.08))
gate = ca_protect_gate(dist, self.class_ca_states[:n], beta)
logits = -(dist * gate)
tag_preds = torch.argmax(logits, dim=1)
taw_preds = torch.argmax(
    logits[:, offset:offset + self.classes_in_tasks[t]], dim=1
) + offset
```

Only the contents of `class_ca_states` differ from the parent. Covariance inversion still occurs in the inherited `train_loop` after `create_distributions` and before `main_incremental` invokes evaluation.

## 6. Required behavior checklist for direct translation

1. Do not add a new loss, backward call, optimizer, hyperparameter search, epoch schedule, task-position branch, class-age signal, replay buffer, or protocol branch.
2. Do not change the existing reactivation formula to a batch mean; it is a per-class maximum within each batch, followed by a mean over batches.
3. Do not replace lower `torch.median` with arithmetic median for even populations.
4. Do not write persistent old Ca before every batch; accumulate first and commit once after all adaptation batches.
5. Do not silently skip a required old update or emit a fictitious `c035` generic `diag_counts` key.
6. Do not add `c035_reactivation_ca_*` names to `mechanism_evidence.activation_counts`, because protected `diag_counts` contains only `pgq`, `pgq_eval`, `lebt`, and `apg`.
7. Verify both odd and even old-class populations, all-equal Ca, non-unit Ca, non-finite input, zero batches, disabled legacy behavior, and no gradient through the new path.
