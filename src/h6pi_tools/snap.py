"""H6-PI per-task state snapshots (side-effect-only instrumentation).

The mixin wraps ``train_loop`` ONLY: the official / H6 ``train_loop`` is called
unchanged and, after it has returned (i.e. after the prototypes and
``covs_inverted`` of this boundary are final), the current boundary state is
written to ``H6PI_SNAP_DIR``.  Nothing else is touched:

* no extra forward / backward / loader iteration (the DataLoader worker seeding
  consumes the global torch RNG, so an extra pass would shift the trajectory);
* no RNG use (``torch.save`` / ``np.savez`` are deterministic);
* no change of any attribute read by training or evaluation.

With ``H6PI_SNAP_DIR`` unset the mixin is a transparent pass-through.
"""
from __future__ import annotations

import os

import numpy as np
import torch


def _np(t):
    if t is None:
        return np.zeros(0, dtype=np.float32)
    return t.detach().float().cpu().numpy().astype(np.float32)


def dump_snapshot(appr, t: int) -> str:
    d = os.environ.get("H6PI_SNAP_DIR", "").strip()
    if not d:
        return ""
    os.makedirs(d, exist_ok=True)
    n = int(appr.means.shape[0])
    payload = {
        "t": np.int64(t),
        "means": _np(appr.means),
        "covs": _np(appr.covs),
        "covs_raw": _np(appr.covs_raw),
        "covs_inverted": _np(getattr(appr, "covs_inverted", None)),
        "task_offset": np.asarray(appr.task_offset, dtype=np.int64),
        "classes_in_tasks": np.asarray(appr.classes_in_tasks, dtype=np.int64),
        "is_normalization": np.bool_(bool(appr.is_normalization)),
        "shrink": np.float64(float(appr.shrink)),
        "adaptation_strategy": str(appr.adaptation_strategy),
        "S": np.int64(int(appr.S)),
        "lambda_bi": np.float64(float(appr.lambda_bi)),
        "N": np.int64(int(appr.N)),
    }
    ca = getattr(appr, "class_ca_states", None)
    if ca is not None:
        payload["class_ca_states"] = _np(ca[:n])
    ctl = getattr(appr, "_lebt", None)
    if ctl is not None:
        payload["lebt_active"] = np.bool_(bool(getattr(appr, "lebt_active", False)))
        for k in ("P_A", "P_D", "U_old", "U_new", "M_A", "M_D", "W_cyc", "W_cyc_new"):
            v = getattr(ctl, k, None)
            if v is not None:
                payload["lebt_" + k] = _np(v)
    ag = getattr(appr, "_apg", None)
    if ag is not None:
        for k in ("K",):
            v = getattr(ag, k, None)
            if v is not None:
                payload["apg_" + k] = np.asarray(v, dtype=np.float32)
    try:
        payload["apg_operator"] = np.asarray(appr._current_operator(), dtype=np.float32)
    except Exception:
        pass
    stem = os.path.join(d, "task%02d" % int(t))
    tmp = stem + ".tmp.npz"   # np.savez appends .npz itself
    np.savez(tmp, **payload)
    os.replace(tmp, stem + ".npz")
    mt = stem + "_model.pth.tmp"
    torch.save(appr.model.state_dict(), mt)
    os.replace(mt, stem + "_model.pth")
    for name in ("adapter_module", "distiller_module"):
        mod = getattr(appr, name, None)
        if mod is not None:
            pt = stem + "_%s.pth.tmp" % name
            torch.save(mod.state_dict(), pt)
            os.replace(pt, stem + "_%s.pth" % name)
    return stem


class SnapshotMixin:
    """Mixin listed FIRST in the bases: ``class Appr(SnapshotMixin, BaseAppr)``."""

    def train_loop(self, t, trn_loader, val_loader, all_val_loader=None):
        out = super().train_loop(t, trn_loader, val_loader, all_val_loader)
        dump_snapshot(self, int(t))
        return out
