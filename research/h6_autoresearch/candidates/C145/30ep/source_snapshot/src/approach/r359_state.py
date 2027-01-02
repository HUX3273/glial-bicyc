# -*- coding: utf-8 -*-
"""R359 default-off boundary state capture (pure telemetry, no training change).

Saves, per task boundary:
  - backbone checkpoint and deterministic weight hash;
  - validation features/labels for the current task;
  - old Gaussian state before and after A transport;
  - final means/covs/precisions/Ca state/readout config after new prototypes.

All operations are no_grad/read-only; model modes are restored.
"""
from __future__ import annotations

import hashlib
import json
import os

import torch

ENV_DIR = "GLIA_R359_STATE_DIR"


def enabled() -> bool:
    return bool(str(os.environ.get(ENV_DIR, "") or "").strip())


def _root() -> str:
    p = str(os.environ.get(ENV_DIR, "")).strip()
    os.makedirs(p, exist_ok=True)
    return p


def _boundary_dir(t: int) -> str:
    p = os.path.join(_root(), f"task{t:02d}")
    os.makedirs(p, exist_ok=True)
    return p


def _hash_state(model: torch.nn.Module) -> str:
    h = hashlib.sha256()
    for k, v in sorted(model.state_dict().items()):
        h.update(k.encode("utf-8"))
        a = v.detach().cpu().contiguous().numpy()
        h.update(a.tobytes())
    return h.hexdigest()


def _readout_config(appr) -> dict:
    return {
        "GLIA_ASG_PROT": os.environ.get("GLIA_ASG_PROT", "0.08"),
        "GLIA_EVAL_HYBRID_EARLY_TASKS": os.environ.get("GLIA_EVAL_HYBRID_EARLY_TASKS", "0"),
        "GLIA_EVAL_HYBRID_WEIGHT": os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0"),
        "lebt_active": bool(getattr(appr, "lebt_active", False)),
        "task_offset": list(map(int, getattr(appr, "task_offset", []))),
        "classes_in_tasks": list(map(int, getattr(appr, "classes_in_tasks", []))),
    }


def capture_pre(appr, t: int, trn_loader, val_loader) -> None:
    if not enabled():
        return
    d = _boundary_dir(int(t))
    old_n = int(getattr(appr, "task_offset", [0] * (int(t) + 1))[int(t)])
    was_training = bool(appr.model.training)
    with torch.no_grad():
        appr.model.eval()
        h = _hash_state(appr.model)
        torch.save({k: v.detach().cpu() for k, v in appr.model.state_dict().items()},
                   os.path.join(d, "backbone.pt"))
        feats, labels = [], []
        # Do NOT iterate val_loader: creating a DataLoader iterator with
        # num_workers>0 consumes the global torch RNG (worker seeding) and
        # would shift training RNG in later tasks. Access the deterministic
        # validation dataset directly with its exact deterministic transform.
        ds = val_loader.dataset
        arr = getattr(ds, "images", None)
        labs = getattr(ds, "labels", None)
        transform = getattr(ds, "transform", None)
        if arr is not None and labs is not None and transform is not None:
            from PIL import Image
            n_val = len(arr)
            for start in range(0, n_val, 256):
                end = min(start + 256, n_val)
                xs = []
                for i in range(start, end):
                    item = arr[i]
                    if isinstance(item, str):
                        im = Image.open(item).convert("RGB")
                    else:
                        im = Image.fromarray(item)
                    xs.append(transform(im))
                xb = torch.stack(xs).to(appr.device, non_blocking=True)
                z = appr.model(xb)
                feats.append(z.detach().cpu())
                labels.append(torch.as_tensor(labs[start:end], dtype=torch.long))
        torch.save({
            "z": torch.cat(feats, 0) if feats else torch.empty(0, int(appr.S)),
            "y": torch.cat(labels, 0) if labels else torch.empty(0, dtype=torch.long),
            "task": int(t),
        }, os.path.join(d, "val_features.pt"))
        appr.model.train(was_training)
    torch.save({
        "task": int(t), "old_n": old_n, "backbone_sha256": h,
        "old_means": appr.means[:old_n].detach().cpu().clone(),
        "old_covs": appr.covs[:old_n].detach().cpu().clone(),
        "readout_config": _readout_config(appr),
    }, os.path.join(d, "pre_state.pt"))
    with open(os.path.join(d, "pre_meta.json"), "w", encoding="utf-8") as fh:
        json.dump({"task": int(t), "old_n": old_n, "backbone_sha256": h,
                   "readout_config": _readout_config(appr)}, fh, indent=1, sort_keys=True)


def capture_mid(appr, t: int, old_n: int) -> None:
    if not enabled():
        return
    d = _boundary_dir(int(t))
    torch.save({
        "task": int(t), "old_n": int(old_n),
        "old_means_transported": appr.means[:old_n].detach().cpu().clone(),
        "old_covs_transported": appr.covs[:old_n].detach().cpu().clone(),
    }, os.path.join(d, "mid_state.pt"))


def capture_post(appr, t: int, val_loader) -> None:
    if not enabled():
        return
    d = _boundary_dir(int(t))
    if os.path.isfile(os.path.join(d, "post_state.pt")):
        return
    old_n = int(getattr(appr, "task_offset", [0] * (int(t) + 1))[int(t)])
    n = int(appr.means.shape[0])
    torch.save({
        "task": int(t), "old_n": old_n, "n_classes": n,
        "means": appr.means.detach().cpu().clone(),
        "covs": appr.covs.detach().cpu().clone(),
        "covs_inverted": appr.covs_inverted.detach().cpu().clone(),
        "class_ca_states": appr.class_ca_states[:n].detach().cpu().clone(),
        "task_offset": torch.tensor(list(map(int, appr.task_offset)), dtype=torch.long),
        "classes_in_tasks": torch.tensor(list(map(int, appr.classes_in_tasks)), dtype=torch.long),
        "readout_config": _readout_config(appr),
    }, os.path.join(d, "post_state.pt"))
