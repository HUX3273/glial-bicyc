# -*- coding: utf-8 -*-
"""C076 full-diagnostic read-only telemetry (default-off, new diagnostic SHA).

Enabled only when GLIA_FULL_DIAG_DIR is set (per-cell path assigned by
fsccl74/run_h6_reset.py). All hooks only read detached tensors / optimizer
metadata and append JSONL; no training arithmetic, RNG, optimizer state,
data order, or official evaluation is changed.
"""
from __future__ import annotations

import json
import math
import os
import time

import numpy as np
import torch

ENV_DIR = "GLIA_FULL_DIAG_DIR"


def enabled() -> bool:
    return bool(str(os.environ.get(ENV_DIR, "") or "").strip())


def emit(name: str, rec: dict) -> None:
    if not enabled():
        return
    d = str(os.environ.get(ENV_DIR, "")).strip()
    try:
        os.makedirs(d, exist_ok=True)
        rec["utc_epoch"] = time.time()
        with open(os.path.join(d, name), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False, default=_json_default) + "\n")
    except Exception:
        pass


def _json_default(x):
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, torch.Tensor):
        return x.detach().cpu().tolist()
    return str(x)


def _clean(v):
    if v is None:
        return None
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except Exception:
        return None


def np_matrix_stats(M, full_spectrum: bool = True) -> dict:
    A = np.asarray(M, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return {"shape": list(A.shape), "error": "not_square"}
    n = A.shape[0]
    sym = 0.5 * (A + A.T)
    ev = np.linalg.eigvalsh(sym)
    svals = np.linalg.svd(A, compute_uv=False)
    out = {
        "shape": [int(n), int(n)],
        "trace": _clean(np.trace(A)),
        "fro_norm": _clean(np.linalg.norm(A, ord="fro")),
        "eig_min": _clean(ev.min()) if n else None,
        "eig_max": _clean(ev.max()) if n else None,
        "eig_mean": _clean(ev.mean()) if n else None,
        "sv_min": _clean(svals.min()) if n else None,
        "sv_max": _clean(svals.max()) if n else None,
        "condition": _clean(float(svals.max()) / max(float(svals.min()), 1e-12)) if n else None,
        "effective_rank": _clean((svals.sum() ** 2) / max(float((svals ** 2).sum()), 1e-12)) if n else None,
        "finite": bool(np.all(np.isfinite(A))),
    }
    if full_spectrum and n <= 128:
        out["eigenvalues"] = [float(x) for x in ev]
        out["singular_values"] = [float(x) for x in svals]
    return out


def tensor_stats(T, full_spectrum: bool = True) -> dict:
    if T is None or not torch.is_tensor(T):
        return None
    x = T.detach().float().cpu()
    out = {"shape": list(x.shape), "dtype": str(T.dtype),
           "norm": _clean(x.norm()), "mean": _clean(x.mean()) if x.numel() else None,
           "std": _clean(x.std()) if x.numel() > 1 else None,
           "min": _clean(x.min()) if x.numel() else None,
           "max": _clean(x.max()) if x.numel() else None,
           "finite": bool(torch.isfinite(x).all())}
    if x.ndim == 2 and x.shape[0] == x.shape[1] and full_spectrum and x.shape[0] <= 128:
        out["matrix"] = np_matrix_stats(x.numpy(), full_spectrum=True)
    elif x.ndim == 2 and full_spectrum and min(x.shape) <= 128:
        svals = np.linalg.svd(x.numpy().astype(np.float64), compute_uv=False)
        out["singular_values"] = [float(v) for v in svals]
        out["rank"] = int((svals > 1e-8 * max(float(svals.max()) if len(svals) else 1.0, 1e-12)).sum())
    return out


def apg_batch(rec: dict, K, P, task: int, epoch: int, batch: int, refreshed: bool) -> None:
    if not enabled():
        return
    every = max(1, int(os.environ.get("GLIA_FULL_DIAG_EVERY", "1000") or "1000"))
    if not refreshed and (batch % every != 0):
        return
    emit("full_apg_spectrum.jsonl", {
        "event": "apg_spectrum", "task": int(task), "epoch": int(epoch), "batch": int(batch),
        "apg_refreshed": bool(refreshed),
        "K": np_matrix_stats(K, full_spectrum=True),
        "P": np_matrix_stats(P, full_spectrum=True),
        "grad_cls_norm_before": rec.get("grad_cls_norm_before"),
        "grad_cls_norm_after": rec.get("grad_cls_norm_after"),
        "grad_distill_norm_before": rec.get("grad_distill_norm_before"),
        "grad_distill_norm_after": rec.get("grad_distill_norm_after"),
        "P_delta_fro": rec.get("P_delta_fro"),
        "op_refresh_count": rec.get("op_refresh_count"),
    })


def optimizer_state(task: int, epoch: int, batch: int, optimizer, scheduler=None) -> None:
    if not enabled() or optimizer is None:
        return
    every = max(1, int(os.environ.get("GLIA_FULL_DIAG_OPT_EVERY", "500") or "500"))
    if batch % every != 0:
        return
    groups = []
    for gi, g in enumerate(optimizer.param_groups):
        groups.append({"group": gi, "lr": _clean(g.get("lr")),
                       "weight_decay": _clean(g.get("weight_decay")),
                       "momentum": _clean(g.get("momentum")),
                       "param_count": sum(int(p.numel()) for p in g.get("params", []))})
    buf = []
    for p in optimizer.param_groups[0].get("params", []):
        st = optimizer.state.get(p)
        if isinstance(st, dict):
            row = {"param_shape": list(p.shape)}
            for k in ("exp_avg", "exp_avg_sq", "momentum_buffer"):
                if k in st:
                    t = st[k]
                    if torch.is_tensor(t):
                        row[k + "_norm"] = _clean(t.detach().float().norm())
            buf.append(row)
    emit("full_optimizer_state.jsonl", {
        "event": "optimizer_state", "task": int(task), "epoch": int(epoch), "batch": int(batch),
        "param_groups": groups, "state_buffers": buf[:200],
        "scheduler_last_lr": ([_clean(x) for x in scheduler.get_last_lr()] if scheduler is not None and hasattr(scheduler, "get_last_lr") else None),
    })


def boundary_state(appr, task: int, phase: str) -> None:
    if not enabled():
        return
    post = str(phase) == "post"
    rec = {"event": "boundary_state", "task": int(task), "phase": str(phase),
           "lebt_active": bool(getattr(appr, "lebt_active", False)),
           "lebt_scope": getattr(appr, "lebt_scope", None),
           "class_counts": list(getattr(appr, "class_counts", [])) if hasattr(appr, "class_counts") else None,
           "task_offset": list(getattr(appr, "task_offset", [])) if hasattr(appr, "task_offset") else None,
           "classes_in_tasks": list(getattr(appr, "classes_in_tasks", [])) if hasattr(appr, "classes_in_tasks") else None}
    for attr in ("means", "covs", "covs_raw", "covs_inverted", "class_ca_states"):
        val = getattr(appr, attr, None)
        if torch.is_tensor(val):
            if post and attr == "covs" and val.ndim == 3 and val.shape[0] <= 200 and val.shape[1] <= 128:
                rec[attr] = {"shape": list(val.shape),
                             "per_class": [np_matrix_stats(val[i].detach().cpu().numpy(), full_spectrum=True)
                                           for i in range(val.shape[0])]}
            elif val.ndim == 3:
                tr = val.detach().float().cpu()
                rec[attr] = {"shape": list(val.shape),
                             "mean_norm": _clean(tr.flatten(1).norm(dim=1).mean()),
                             "max_norm": _clean(tr.flatten(1).norm(dim=1).max()),
                             "finite": bool(torch.isfinite(tr).all()),
                             "first_class": np_matrix_stats(tr[0].numpy(), full_spectrum=post),
                             "last_class": np_matrix_stats(tr[-1].numpy(), full_spectrum=post)}
            else:
                rec[attr] = tensor_stats(val, full_spectrum=post)
    for attr in ("_vmmp_means", "_vmmp_covs", "_vmmp_view_means"):
        val = getattr(appr, attr, None)
        if torch.is_tensor(val):
            x = val.detach().float().cpu()
            rec[attr] = {"shape": list(val.shape), "mean": _clean(x.mean()), "std": _clean(x.std()),
                         "norm": _clean(x.norm()), "finite": bool(torch.isfinite(x).all()),
                         "per_class": ([tensor_stats(x[i], full_spectrum=False) for i in range(min(x.shape[0], 200))]
                                       if post else None)}
    for attr in ("_vmmp_eval_queries", "_vmmp_eval_changed", "_vmmp_eval_view_disagree",
                 "_vmmp_reported_queries", "_vmmp_reported_changed", "_vmmp_reported_disagree"):
        if hasattr(appr, attr):
            rec[attr] = _clean(getattr(appr, attr))
    ctl = getattr(appr, "_lebt", None)
    if ctl is not None:
        ctl_rec = {}
        for attr in ("P_A", "P_D", "P_A_base", "P_D_base", "U_old", "U_new", "M_A", "M_D", "A", "D"):
            val = getattr(ctl, attr, None)
            if val is not None:
                ctl_rec[attr] = tensor_stats(val, full_spectrum=post) if torch.is_tensor(val) else str(val)
        rec["lebt_ctl"] = ctl_rec
    apg = getattr(appr, "_apg", None)
    if apg is not None:
        apg_rec = {}
        for attr in ("U", "U_old", "u", "v", "K", "P", "Q", "rho"):
            val = getattr(apg, attr, None)
            if val is not None:
                apg_rec[attr] = tensor_stats(val, full_spectrum=post) if torch.is_tensor(val) else (
                    np_matrix_stats(val, full_spectrum=post) if isinstance(val, np.ndarray) else str(val))
        rec["apg_support"] = apg_rec
    emit("full_boundary_state.jsonl", rec)
