"""Opt-in zero-side-effect artifact recorder for R330 latent-state diagnostics.

With GLIA_TALS_DUMP_DIR unset every public method is a strict no-op: no disk IO,
no tensor cloning, no RNG access, no module/controller state change. When set,
task-boundary bundles are written with atomic rename, per-file SHA256 and an
explicit completion manifest. Heavy probes are deliberately NOT run inline;
offline processes consume the saved tensors later.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
from contextlib import contextmanager

import numpy as np
import torch

ENV_KEY = "GLIA_TALS_DUMP_DIR"
CURRENT_PROBE_N = 32
OLD_PROBE_PER_TASK = 8

REQUIRED_KEYS = (
    "model_state", "old_model_state", "criterion_state", "criterion_meta",
    "backbone_distiller_state", "backbone_adapter_state", "transport_adapter_state",
    "stats_pre", "stats_post", "covs_inverted", "router", "probe_current",
    "probe_old", "loss_flags",
)


@contextmanager
def rng_guard():
    """Restore all RNG states after deterministic dataset materialization."""
    py_state = random.getstate()
    np_state = np.random.get_state()
    cpu_state = torch.get_rng_state()
    cuda_states = None
    if torch.cuda.is_available():
        cuda_states = torch.cuda.get_rng_state_all()
    try:
        yield
    finally:
        random.setstate(py_state)
        np.random.set_state(np_state)
        torch.set_rng_state(cpu_state)
        if cuda_states is not None:
            torch.cuda.set_rng_state_all(cuda_states)


def _cpu_clone(obj):
    if isinstance(obj, torch.Tensor):
        return obj.detach().cpu().clone()
    if isinstance(obj, dict):
        return {str(k): _cpu_clone(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_cpu_clone(v) for v in obj]
    return obj


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _atomic_save(obj, path, kind):
    tmp = f"{path}.tmp.{os.getpid()}"
    if kind == "torch":
        torch.save(obj, tmp)
    elif kind == "json":
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=1, sort_keys=True, default=str)
            fh.write("\n")
    else:
        raise ValueError(f"unknown kind {kind}")
    os.replace(tmp, path)
    return {"sha256": _sha256(path), "bytes": os.path.getsize(path)}


class TALSRecorder:
    def __init__(self):
        self._enabled = None
        self._dir = ""
        self._pending = {}

    def reset(self):
        """For tests only: re-read the environment and drop pending captures."""
        self._enabled = None
        self._pending.clear()

    def enabled(self):
        if self._enabled is None:
            self._dir = str(os.environ.get(ENV_KEY, "") or "").strip()
            self._enabled = bool(self._dir)
        return self._enabled

    # ---------------- in-scope capture (no training effect) ----------------
    def note_backbone(self, t, criterion, distiller, adapter, meta):
        if not self.enabled():
            return
        self._pending.setdefault(int(t), {})["backbone"] = {
            "criterion_state": _cpu_clone(criterion.state_dict()),
            "distiller_state": _cpu_clone(distiller.state_dict()),
            "adapter_state": _cpu_clone(adapter.state_dict()),
            "meta": dict(meta),
        }

    def note_pre_adaptation(self, t, means, covs, covs_raw, task_offset):
        if not self.enabled():
            return
        self._pending.setdefault(int(t), {})["pre"] = {
            "means": _cpu_clone(means),
            "covs": _cpu_clone(covs),
            "covs_raw": _cpu_clone(covs_raw),
            "task_offset": _cpu_clone(task_offset),
        }

    def note_transport(self, t, adapter, routed, meta):
        if not self.enabled():
            return
        self._pending.setdefault(int(t), {})["transport"] = {
            "adapter_state": _cpu_clone(adapter.state_dict()),
            "routed": bool(routed),
            "meta": dict(meta),
        }

    # ---------------- boundary write ----------------
    def write_boundary(self, t, appr, trn_loader):
        if not self.enabled():
            return None
        t = int(t)
        out_dir = os.path.join(self._dir, f"task{t:02d}")
        errors = []
        manifest = {"task": t, "complete": False, "errors": errors, "files": {}}
        pending = self._pending.get(t, {})
        try:
            os.makedirs(out_dir, exist_ok=True)

            def put(name, obj, kind):
                manifest["files"][name] = _atomic_save(obj, os.path.join(out_dir, name), kind)

            # models / local modules
            model = getattr(appr, "model", None)
            old_model = getattr(appr, "old_model", None)
            if model is not None:
                put("model_state.pt", _cpu_clone(model.state_dict()), "torch")
            else:
                errors.append("model_state")
            if old_model is not None:
                put("old_model_state.pt", _cpu_clone(old_model.state_dict()), "torch")
            else:
                errors.append("old_model_state")
            bb = pending.get("backbone")
            if bb is not None:
                put("criterion_state.pt", bb["criterion_state"], "torch")
                put("backbone_distiller_state.pt", bb["distiller_state"], "torch")
                put("backbone_adapter_state.pt", bb["adapter_state"], "torch")
            else:
                errors.extend(["criterion_state", "backbone_distiller_state", "backbone_adapter_state"])
            tr = pending.get("transport")
            if tr is not None:
                put("transport_adapter_state.pt", tr["adapter_state"], "torch")
            elif t == 0:
                # Task 0 has no prototype adaptation/transport by design; record
                # an explicit absent marker so the bundle is still complete.
                put("transport_adapter_state.pt", {
                    "absent": True,
                    "reason": "task0 has no adaptation/transport by protocol",
                }, "torch")
            else:
                errors.append("transport_adapter_state")
            put("criterion_meta.json", bb["meta"] if bb is not None else {}, "json")

            # Gaussian state, pre/post adaptation and exact readout precision inputs
            pre = pending.get("pre")
            if pre is None:
                pre = {
                    "means": _cpu_clone(getattr(appr, "means", None)),
                    "covs": _cpu_clone(getattr(appr, "covs", None)),
                    "covs_raw": _cpu_clone(getattr(appr, "covs_raw", None)),
                    "task_offset": _cpu_clone(getattr(appr, "task_offset", None)),
                }
            put("stats_pre.pt", pre, "torch")
            post = {
                "means": _cpu_clone(getattr(appr, "means", None)),
                "covs": _cpu_clone(getattr(appr, "covs", None)),
                "covs_raw": _cpu_clone(getattr(appr, "covs_raw", None)),
                "task_offset": _cpu_clone(getattr(appr, "task_offset", None)),
            }
            put("stats_post.pt", post, "torch")
            pinv = getattr(appr, "covs_inverted", None)
            put("covs_inverted.pt", _cpu_clone(pinv), "torch")

            # Router operators; B0 records explicit absence
            ctl = getattr(appr, "_lebt", None)
            if ctl is not None:
                router_tensors = {}
                for name in ("U_old", "U_new", "P_D", "P_A", "M_D", "M_A", "_e_old"):
                    value = getattr(ctl, name, None)
                    router_tensors[name] = _cpu_clone(value) if value is not None else None
                router_tensors["version"] = int(getattr(ctl, "version", -1))
                router_tensors["kind"] = "lebt"
                records = getattr(ctl, "records", None)
                if records:
                    last = records[-1]
                    router_tensors["old_basis_src"] = last.get("old_basis_src")
                    router_tensors["old_basis_geometry"] = last.get("old_basis_geometry")
            else:
                router_tensors = {"kind": "absent", "note": "B0/official path has no LEBT router"}
            put("router.pt", router_tensors, "torch")

            # Fixed deterministic probe tensors (materialized under restored RNG)
            with rng_guard():
                ds = getattr(trn_loader, "dataset", None)
                cur_x, cur_y, cur_idx = [], [], []
                if ds is not None:
                    for i in range(min(CURRENT_PROBE_N, len(ds))):
                        x, y = ds[i]
                        cur_x.append(_cpu_clone(x))
                        cur_y.append(int(y))
                        cur_idx.append(int(i))
                put("probe_current.pt", {
                    "x": torch.stack(cur_x) if cur_x else None,
                    "y": torch.tensor(cur_y, dtype=torch.long),
                    "indices": torch.tensor(cur_idx, dtype=torch.long),
                    "transform": repr(getattr(ds, "transform", None))[:1000],
                }, "torch")

                old_x, old_y, old_idx, old_task = [], [], [], []
                offsets = list(getattr(appr, "task_offset", []) or [])
                loaders = list(getattr(appr, "val_data_loaders", []) or [])
                for task_id in range(int(t)):
                    if task_id >= len(loaders):
                        break
                    ods = getattr(loaders[task_id], "dataset", None)
                    if ods is None:
                        continue
                    base = int(offsets[task_id]) if task_id < len(offsets) else 0
                    for j in range(min(OLD_PROBE_PER_TASK, len(ods))):
                        x, y = ods[j]
                        old_x.append(_cpu_clone(x))
                        old_y.append(int(y) + base)
                        old_idx.append(int(j))
                        old_task.append(task_id)
                put("probe_old.pt", {
                    "x": torch.stack(old_x) if old_x else None,
                    "y": torch.tensor(old_y, dtype=torch.long),
                    "indices": torch.tensor(old_idx, dtype=torch.long),
                    "task_ids": torch.tensor(old_task, dtype=torch.long),
                    "note": "post-hoc diagnostic split only; never used for training/selection",
                    "transform": repr(getattr(loaders[0], "dataset", None).transform)[:1000]
                    if loaders and getattr(loaders[0], "dataset", None) is not None else None,
                }, "torch")

            # Effective coefficients and active flags
            glia_env = {k: v for k, v in os.environ.items() if k.startswith("GLIA_")}
            flags = {
                "variant": glia_env.get("GLIA_H6_VARIANT", "legacy"),
                "loss": {
                    "lambda_bi": getattr(appr, "lambda_bi", None),
                    "lambda_cycle": getattr(appr, "lambda_cycle", None),
                    "lambda_pair": getattr(appr, "lambda_pair", None),
                    "alpha": getattr(appr, "alpha", None),
                    "beta": getattr(appr, "beta", None),
                    "pair_preserve": getattr(appr, "pair_preserve", None),
                    "lebt_active": getattr(appr, "lebt_active", None),
                    "adaptation_strategy": getattr(appr, "adaptation_strategy", None),
                    "nepochs": getattr(appr, "nepochs", None),
                    "S": getattr(appr, "S", None),
                    "normalize": getattr(appr, "is_normalization", None),
                },
                "env": glia_env,
                "transport": {
                    "routed": tr["routed"] if tr is not None else None,
                    "meta": tr["meta"] if tr is not None else {},
                },
            }
            put("loss_flags.json", flags, "json")

            required = set(REQUIRED_KEYS)
            have = {name.split(".")[0] for name in manifest["files"]}
            missing = sorted(required - have)
            errors.extend(f"missing:{k}" for k in missing)
        except Exception as exc:
            errors.append(f"write_error:{type(exc).__name__}:{exc}")
        manifest["complete"] = not errors
        # manifest itself is always written; if the first write failed, retry once
        try:
            _atomic_save(manifest, os.path.join(out_dir, "manifest.json"), "json")
        except Exception as exc:
            print(f"[tals-recorder] manifest write failed task {t}: {exc!r}", flush=True)
        self._pending.pop(t, None)
        return manifest


tals_recorder = TALSRecorder()
