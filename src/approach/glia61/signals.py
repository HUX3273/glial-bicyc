"""Bounded, sample-free online signals for FSCCL-61.

Only summaries of the current training batch are returned.  No image, feature
row, logit row, or label sequence is retained.  Hash-sketch projections are
deterministic and do not consume Python, NumPy, or Torch training RNG state.
"""
from __future__ import annotations

import math
from typing import Mapping, Optional

import numpy as np


def signed_hash_sketch(values, width: int = 16) -> np.ndarray:
    """Deterministic CountSketch-like projection with no mutable RNG."""
    x = np.asarray(values, dtype=np.float64).reshape(-1)
    width = max(1, int(width))
    out = np.zeros(width, dtype=np.float64)
    if x.size == 0:
        return out
    idx = np.arange(x.size, dtype=np.uint64)
    # Integer mixing is deterministic across processes and independent of RNG.
    h = (idx * np.uint64(0x9E3779B185EBCA87) + np.uint64(0xC2B2AE3D27D4EB4F))
    h ^= h >> np.uint64(29)
    buckets = (h % np.uint64(width)).astype(np.int64)
    signs = np.where((h >> np.uint64(63)) == 0, 1.0, -1.0)
    np.add.at(out, buckets, x * signs)
    out /= math.sqrt(max(1.0, float(x.size) / float(width)))
    return out


def layer_gradient_summaries(store: Mapping, registered) -> tuple[dict, np.ndarray]:
    """Summarise activation-gradient hooks into four bounded layer records."""
    result = {}
    sketch_parts = []
    any_gradient = False
    registered = set(registered or ())
    for layer in ("layer1", "layer2", "layer3", "layer4"):
        new = store.get((layer, "new"))
        old = store.get((layer, "old"))
        if new is None:
            new = np.zeros(0, dtype=np.float64)
        if old is None:
            old = np.zeros(0, dtype=np.float64)
        new = np.asarray(new, dtype=np.float64).reshape(-1)
        old = np.asarray(old, dtype=np.float64).reshape(-1)
        nn = float(np.linalg.norm(new))
        no = float(np.linalg.norm(old))
        dot = float(np.dot(new, old)) if new.size and old.size and new.size == old.size else 0.0
        cos = dot / max(nn * no, 1e-12)
        # Negative projection magnitude: only conflict, not alignment.
        neg_proj = max(0.0, -dot / max(no * no, 1e-12))
        new_sketch = signed_hash_sketch(new, 16)
        old_sketch = signed_hash_sketch(old, 16)
        any_gradient = any_gradient or bool(new.size or old.size)
        result[layer] = {
            "new_norm": nn,
            "old_norm": no,
            "cosine": float(np.clip(cos, -1.0, 1.0)),
            "negative_projection": float(neg_proj),
            "norm_ratio": nn / max(no, 1e-12),
            "new_sketch": new_sketch.tolist(),
            "old_sketch": old_sketch.tolist(),
            "registered": bool(layer in registered),
            "observed": bool(layer in registered and new.size and old.size
                             and new.size == old.size),
        }
        sketch_parts.extend((new_sketch, old_sketch))
    sketch = (np.concatenate(sketch_parts).astype(np.float64)
              if any_gradient else None)
    return result, sketch


def class_batch_summaries(logits, targets_local, targets_global,
                          features=None, feature_width: int = 16) -> dict:
    """Per-global-class training-batch statistics; retains no samples.

    targets_local are used only to compute the current head's CE/margin.
    targets_global are the dataset class labels used as stable class keys.
    """
    if logits is None or targets_local is None or targets_global is None:
        return {}
    try:
        import torch
        import torch.nn.functional as F

        z = logits.detach().float()
        yl = targets_local.detach().reshape(-1).long().to(z.device)
        yg = targets_global.detach().reshape(-1).long().to(z.device)
        if z.ndim != 2 or z.shape[0] != yl.numel() or yl.numel() != yg.numel():
            return {}
        if yl.numel() == 0 or int(yl.min()) < 0 or int(yl.max()) >= z.shape[1]:
            return {}
        per_loss = F.cross_entropy(z, yl, reduction="none")
        top = z.argmax(1)
        true = z.gather(1, yl[:, None]).squeeze(1)
        masked = z.clone()
        masked.scatter_(1, yl[:, None], float("-inf"))
        margin = true - masked.max(1).values
        f = None if features is None else features.detach().float()
        out = {}
        for class_id in torch.unique(yg, sorted=True).tolist():
            sel = yg == int(class_id)
            n = int(sel.sum())
            if n <= 0:
                continue
            rec = {
                "count": n,
                "ce_mean": float(per_loss[sel].mean().cpu()),
                "accuracy": float((top[sel] == yl[sel]).float().mean().cpu()),
                "logit_margin_mean": float(margin[sel].mean().cpu()),
            }
            if f is not None and f.ndim == 2 and f.shape[0] == yg.numel():
                mean = f[sel].mean(0).cpu().numpy().astype(np.float64)
                rec["feature_mean_sketch"] = signed_hash_sketch(
                    mean, feature_width).tolist()
                rec["feature_mean_norm"] = float(np.linalg.norm(mean))
            out[str(int(class_id))] = rec
        return out
    except Exception:
        # Missing/invalid current-batch summaries are explicit absence, not
        # fabricated zeros. Mechanisms requiring class signals must fail closed.
        return {}


def functional_margin_jacobian_sketch(features, prototype_means,
                                      width: int = 64) -> Optional[np.ndarray]:
    """Sketch d(min prototype distance)/d(feature-mean) for current features.

    This is the current-batch local derivative of the existing
    prototype-distance proxy, not a Jacobian of held-out old-task accuracy or
    a full parameter-space Jacobian. M10/M11 store successive observed
    sketches as historical functional memory; consumers must preserve the
    training-proxy qualification.
    """
    if features is None or prototype_means is None:
        return None
    try:
        f = (features.detach().float().mean(0).cpu().numpy().astype(np.float64)
             if hasattr(features, "detach")
             else np.asarray(features, dtype=np.float64).mean(0))
        p = (prototype_means.detach().float().cpu().numpy().astype(np.float64)
             if hasattr(prototype_means, "detach")
             else np.asarray(prototype_means, dtype=np.float64))
        if f.ndim != 1 or p.ndim != 2 or p.shape[0] == 0 or p.shape[1] != f.size:
            return None
        delta = f[None, :] - p
        dist = np.linalg.norm(delta, axis=1)
        i = int(np.argmin(dist))
        jac = delta[i] / max(float(dist[i]), 1e-8)
        return signed_hash_sketch(jac, width)
    except Exception:
        return None
