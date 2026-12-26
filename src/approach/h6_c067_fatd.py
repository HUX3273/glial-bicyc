"""C067 FATD: Frame-Aligned Teacher Distillation.

The routed KD anchor ``L_new2old = ||D_g(z_new) - z_old||^2`` compares the
student's **train-mode** features ``z_new`` (BatchNorm normalizes with the
current batch's statistics) against the frozen ``old_model`` teacher's
**eval-mode** features ``z_old`` (BatchNorm normalizes with the stale running
statistics accumulated through the end of the previous task). The systematic
train/eval regime mismatch between the two sides injects a component into the
anchor error that is not representation drift.

FATD re-expresses the SAME frozen teacher under the SAME BatchNorm regime as
the student: the teacher is evaluated in **train mode** (batch statistics), so
the anchor compares two train-mode features and the error contains only
genuine representation drift. All BatchNorm buffers (running_mean,
running_var, num_batches_tracked, eps) and the module training flags are
saved and restored bit-identically in a finally block; the teacher is never
trained and is never left in a modified state.

Scope: only the routed distillation path (``_distill_routed``). The boundary
adapter refit is left untouched — there both models are already in eval mode,
and the old->new frame change the adapter must model is exactly the running-
statistic change. The official (pre-LEBT) distillation path is untouched.

Flag: ``use_frame_aligned_teacher`` in H6InvariantConfig, enabled on the
H6-AR variant only. Flag off -> the exact parent expression
``z_old = self.old_model(images)``.

Telemetry (candidate-specific, survives evidence sync via ``_apg_emit``):
``h6_c067_fatd`` records with event, task, fatd_calls, fatd_offset_norm_mean,
fatd_offset_cos_mean, fatd_restored_ok.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F


_BN_BASE = torch.nn.modules.batchnorm._BatchNorm


def collect_bn_state(model) -> list:
    """Snapshot (module, running_mean, running_var, num_batches_tracked, eps)
    of every BatchNorm layer (detached clones)."""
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
    """Evaluate the frozen old_model in train mode (batch-statistic BN),
    restoring every BatchNorm buffer and training flag in a finally block.

    Returns None (and no-ops) when the mechanism cannot be applied.
    """
    old = getattr(appr, "old_model", None)
    if old is None:
        return None
    saved = collect_bn_state(old)
    if not saved:
        return None
    try:
        # Only the BatchNorm layers switch to train mode (batch statistics);
        # every other module keeps its current train/eval flag.
        for (module, _rm, _rv, _nb, _eps) in saved:
            module.train()
        with torch.no_grad():
            z = old(images)
    finally:
        for (module, rm, rv, nb, eps) in saved:
            with torch.no_grad():
                module.running_mean.copy_(rm)
                module.running_var.copy_(rv)
                module.num_batches_tracked.copy_(nb)
            module.eps = eps
            module.eval()
    return z


class FATDTracker:
    """Per-task accumulation of the FATD mechanism activation telemetry."""

    def __init__(self, enabled: bool = False):
        self.enabled = bool(enabled)
        self.calls = 0
        self.restored_ok = 0
        self._offset_norm_sum = 0.0
        self._offset_cos_sum = 0.0
        self._offset_n = 0
        self._diag_interval = 20

    def should_sample(self) -> bool:
        """True on the call before a sampling call (calls are 1-indexed after
        increment): call 1, 21, 41, ..."""
        return (self.calls % self._diag_interval) == 0

    def on_distill_batch(self, t, z_old_eval, z_old_train, sample: bool = False):
        self.calls += 1
        self.restored_ok += 1
        if not sample:
            return
        if z_old_eval is None or z_old_train is None:
            return
        try:
            with torch.no_grad():
                eval_z = z_old_eval.detach().float()
                train_z = z_old_train.detach().float()
                delta = eval_z - train_z
                rel = float(delta.norm(dim=-1).mean()
                            / max(float(eval_z.norm(dim=-1).mean()), 1e-12))
                cos = float(F.cosine_similarity(
                    eval_z.reshape(1, -1), train_z.reshape(1, -1),
                    dim=-1).mean())
            self._offset_norm_sum += rel
            self._offset_cos_sum += cos
            self._offset_n += 1
        except Exception:  # diagnostics must never break training
            return

    @property
    def offset_norm_mean(self) -> float:
        if self._offset_n == 0:
            return 0.0
        return self._offset_norm_sum / float(self._offset_n)

    @property
    def offset_cos_mean(self) -> float:
        if self._offset_n == 0:
            return 0.0
        return self._offset_cos_sum / float(self._offset_n)

    def record(self, appr, t):
        if not self.enabled:
            return None
        rec = {
            "event": "h6_c067_fatd",
            "task": int(t),
            "fatd_calls": int(self.calls),
            "fatd_offset_norm_mean": self.offset_norm_mean,
            "fatd_offset_cos_mean": self.offset_cos_mean,
            "fatd_restored_ok": int(self.restored_ok),
        }
        emit = getattr(appr, "_apg_emit", None)
        if callable(emit):
            try:
                emit(rec)
            except Exception:  # telemetry must never break training
                return rec
        return rec

    def reset_task(self):
        self.calls = 0
        self.restored_ok = 0
        self._offset_norm_sum = 0.0
        self._offset_cos_sum = 0.0
        self._offset_n = 0
