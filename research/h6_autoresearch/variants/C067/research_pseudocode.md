# C067 — FATD: statement-level pseudocode (directly translatable to code)

Candidate: C067 (FATD — Frame-Aligned Teacher Distillation).
Worktree: `evolve_C067_01_ed5156cf_g3` (base `c4f644e589caf1c29547f8d073640d67246279bf`).
No formal-training claims; the pseudocode is the implementation contract for the
Worker's engineering phase.

```
# ------------------------------------------------------------------
# New module: src/approach/h6_c067_fatd.py
# ------------------------------------------------------------------

_BN_BASE = torch.nn.modules.batchnorm._BatchNorm


def collect_bn_state(model):
    # Snapshot (module, running_mean, running_var, num_batches_tracked, eps)
    # for every BatchNorm layer, detached clones.
    out = []
    for module in model.modules():
        if isinstance(module, _BN_BASE):
            out.append((module,
                        module.running_mean.detach().clone(),
                        module.running_var.detach().clone(),
                        module.num_batches_tracked.detach().clone(),
                        float(module.eps)))
    return out


def teacher_features_aligned(appr, images):
    # Evaluate the frozen old_model under the SAME BatchNorm regime as the
    # student: train mode (batch statistics). Restore every BN buffer and
    # the eval flag bit-identically in a finally block.
    old = getattr(appr, "old_model", None)
    if old is None:
        return None
    saved = collect_bn_state(old)
    if not saved:
        return None
    try:
        for (module, _rm, _rv, _nb, _eps) in saved:
            module.train()                 # BN uses batch statistics
        with torch.no_grad():
            z = old(images)                # frozen teacher, aligned regime
    finally:
        for (module, rm, rv, nb, eps) in saved:
            with torch.no_grad():
                module.running_mean.copy_(rm)
                module.running_var.copy_(rv)
                module.num_batches_tracked.copy_(nb)
            module.eps = eps
            module.eval()                  # restore the frozen eval flag
    return z


class FATDTracker:
    def __init__(self, enabled: bool = False):
        self.enabled = bool(enabled)
        self.calls = 0
        self.restored_ok = 0
        self._offset_norm_sum = 0.0
        self._offset_cos_sum = 0.0
        self._offset_n = 0
        self._diag_interval = 20

    def should_sample(self):
        # True on the call before a sampling call (calls are 1-indexed after
        # increment): call 1, 21, 41, ...
        return (self.calls % self._diag_interval) == 0

    def on_distill_batch(self, t, z_old_eval, z_old_train, sample: bool = False):
        self.calls += 1
        self.restored_ok += 1
        if not sample:
            return
        if z_old_eval is None or z_old_train is None:
            return
        with torch.no_grad():
            eval_z = z_old_eval.detach().float()
            train_z = z_old_train.detach().float()
            delta = eval_z - train_z
            rel = delta.norm(dim=-1).mean() / max(eval_z.norm(dim=-1).mean(), 1e-12)
            cos = cosine_similarity(eval_z.reshape(1, -1), train_z.reshape(1, -1), dim=-1).mean()
        self._offset_norm_sum += float(rel)
        self._offset_cos_sum += float(cos)
        self._offset_n += 1

    def record(self, appr, t):
        if not self.enabled:
            return None
        rec = {"event": "h6_c067_fatd", "task": int(t),
               "fatd_calls": int(self.calls),
               "fatd_offset_norm_mean": self.offset_norm_mean,
               "fatd_offset_cos_mean": self.offset_cos_mean,
               "fatd_restored_ok": int(self.restored_ok)}
        if callable(getattr(appr, "_apg_emit", None)):
            appr._apg_emit(rec)
        return rec

    def reset_task(self):
        self.calls = 0; self.restored_ok = 0
        self._offset_norm_sum = 0.0; self._offset_cos_sum = 0.0; self._offset_n = 0


# ------------------------------------------------------------------
# Wiring: bicyc_lebt.py::_distill_routed (H6-AR only, flag-gated)
# ------------------------------------------------------------------

def _distill_routed(self, t, base_loss, features, distiller, adapter, images):
    ctl = self._lebt
    if t == 0 or ctl.P_A is None:
        ...  # unchanged parent branch
    fatd = getattr(self, "_c067_fatd", None)
    if fatd is not None and fatd.enabled:
        with torch.no_grad():
            z_old = h6_c067_fatd.teacher_features_aligned(self, images)
            if z_old is None:
                z_old = self.old_model(images)
        # Diagnostic-only eval-mode teacher forward; sampled every 20th call
        # so the main path costs exactly one teacher forward per batch.
        if fatd.should_sample():
            with torch.no_grad():
                z_old_eval = self.old_model(images)
            fatd.on_distill_batch(int(t), z_old_eval, z_old, sample=True)
        else:
            fatd.on_distill_batch(int(t), None, z_old, sample=False)
    else:
        with torch.no_grad():
            z_old = self.old_model(images)
    ctl._laa_batch(t, base_loss, z_old)
    ctl.ecaf_batch(t, base_loss, z_old)
    ...  # all downstream uses of z_old (D_g/A_g, L_new2old, L_old2new,
    # cycle terms, pair terms, engram loss) are unchanged


# ------------------------------------------------------------------
# Wiring: bicyc_lebt_apg.py (tracker construction + task-end telemetry)
# ------------------------------------------------------------------

def __init__(self, *args, **kwargs):
    ...  # existing code (including self._h6_cfg / self._h6_hooks)
    from approach import h6_c067_fatd as _fatd
    _h6h = getattr(self, "_h6_hooks", None)
    _flag = bool(_h6h is not None
                 and getattr(_h6h.cfg, "use_frame_aligned_teacher", False))
    self._c067_fatd = _fatd.FATDTracker(enabled=_flag)


def post_train_process(self, t, trn_loader):
    super().post_train_process(t, trn_loader)
    _tr = getattr(self, "_c067_fatd", None)
    if _tr is not None and _tr.enabled:
        _tr.record(self, int(t))
        _tr.reset_task()
```

Invariants checked by the verification contract:

1. Every BN buffer (running_mean, running_var, num_batches_tracked) and the
   eval flag of the frozen teacher are restored **bit-identically** after every
   aligned evaluation; the teacher is never trained.
2. With the flag off, every added line is inert: `z_old =
   self.old_model(images)` is the exact parent expression.
3. `z_new`, all loss weights, masks, transport operators, state writes, the
   boundary adapter refit and the readout are untouched — the mechanism changes
   only the evaluation regime of the frozen teacher in the routed distillation.
4. Telemetry (`h6_c067_fatd` records with event, task, calls, offset norm/cos,
   restore counter) is written through `_apg_emit` so it survives evidence sync.
