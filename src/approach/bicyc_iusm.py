"""FSCCL-74 Implicit Update-State Memory (IUSM).

This is a NEW sibling module.  It does not modify the official BiCyC code or
the H6 base classes (``bicyc.py`` / ``bicyc_apg.py`` /
``bicyc_lebt_apg.py``).

Mechanism surface (the only change relative to H6):

    get_optimizer()      create the optimizer exactly as H6 does, then
                         restore the previous task's backbone momentum buffers
                         by stable parameter name.
    train_backbone()     call H6 unchanged, then snapshot the backbone
                         momentum buffers at the task boundary.

Nothing else is changed: no loss, no distillation, no adapter, no classifier,
no data order, no learning rate, no scheduler, and no extra hyper-parameter.
Classifier heads, criterion, distiller and adapter parameters are excluded
from the memory; only ``self.model.model`` (the ResNet backbone) is carried.

The audit is write-only evidence.  It is not a damage proxy, not a controller
input, and not used for model selection.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from typing import Any, Dict, Iterable, Tuple

import torch

from approach.bicyc_lebt_apg import Appr as H6Appr


def _copy_state_value(value: Any) -> Any:
    if torch.is_tensor(value):
        return value.detach().cpu().clone()
    if isinstance(value, dict):
        return {k: _copy_state_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_copy_state_value(v) for v in value)
    return copy.deepcopy(value)


def _bytes_sha256(value: Any) -> str:
    if torch.is_tensor(value):
        t = value.detach().cpu().contiguous()
        # float32/float64/int are directly convertible; bfloat16/float16 use
        # the raw byte view so the checksum remains exact.
        try:
            raw = t.numpy().tobytes()
        except TypeError:
            raw = t.view(torch.uint8).numpy().tobytes()
        return hashlib.sha256(raw).hexdigest()
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str).encode()
    ).hexdigest()


def state_checksum(state: Dict[str, Dict[str, Any]]) -> str:
    """Stable checksum over named parameter state, independent of optimizer IDs."""
    h = hashlib.sha256()
    for name in sorted(state):
        h.update(b"PARAM\0")
        h.update(name.encode())
        h.update(b"\0")
        for key in sorted(state[name]):
            h.update(b"KEY\0")
            h.update(str(key).encode())
            h.update(b"\0")
            value = state[name][key]
            if torch.is_tensor(value):
                h.update(str(value.dtype).encode())
                h.update(b"\0")
                h.update(str(tuple(value.shape)).encode())
                h.update(b"\0")
            h.update(_bytes_sha256(value).encode())
            h.update(b"\0")
    return h.hexdigest()


def resolve_backbone_module(model: torch.nn.Module) -> torch.nn.Module:
    """H6 stores the ResNet directly in ``self.model``.

    Some older wrappers nest it under ``self.model.model``; support both without
    assuming a class name or an attribute that H6 does not actually have.
    """
    inner = getattr(model, "model", None)
    if isinstance(inner, torch.nn.Module) and inner is not model:
        return inner
    return model


class BackboneOptimizerMemory:
    """Save/restore only backbone optimizer state, keyed by parameter name."""

    def __init__(self, backbone: torch.nn.Module, audit_path: str = "",
                 state_dir: str = "") -> None:
        self.backbone = backbone
        self.audit_path = str(audit_path or "")
        self.state_dir = str(state_dir or "")
        self.last_state_file = ""
        self.last_task = -1
        self.last_checksum = ""
        self.last_file_sha256 = ""
        self.last_param_names = []
        self.last_state_tensors = 0
        if self.state_dir:
            os.makedirs(self.state_dir, exist_ok=True)
        if self.audit_path:
            os.makedirs(os.path.dirname(os.path.abspath(self.audit_path)) or ".",
                        exist_ok=True)
            self._audit("start", enabled=True)

    # ------------------------------------------------------------- mapping
    def _named_backbone(self) -> Dict[str, torch.nn.Parameter]:
        return {name: p for name, p in self.backbone.named_parameters()}

    def _entries(self, optimizer: torch.optim.Optimizer
                 ) -> Tuple[list[Tuple[str, torch.nn.Parameter]], int]:
        id_to_name = {id(p): n for n, p in self._named_backbone().items()}
        entries: list[Tuple[str, torch.nn.Parameter]] = []
        total = 0
        for group in optimizer.param_groups:
            for p in group["params"]:
                total += 1
                name = id_to_name.get(id(p))
                if name is not None:
                    entries.append((name, p))
        if len({name for name, _ in entries}) != len(entries):
            raise RuntimeError("duplicate backbone parameter name in optimizer")
        return entries, total

    def _state_from_optimizer(self, optimizer: torch.optim.Optimizer
                              ) -> Dict[str, Dict[str, Any]]:
        entries, _ = self._entries(optimizer)
        state: Dict[str, Dict[str, Any]] = {}
        for name, p in entries:
            raw = optimizer.state.get(p)
            if raw:
                state[name] = {str(k): _copy_state_value(v)
                               for k, v in raw.items()}
        return state

    def _tensor_specs(self, state: Dict[str, Dict[str, Any]]) -> list[dict]:
        specs = []
        for name in sorted(state):
            for key in sorted(state[name]):
                value = state[name][key]
                if torch.is_tensor(value):
                    specs.append({
                        "name": name,
                        "key": str(key),
                        "dtype": str(value.dtype),
                        "shape": [int(x) for x in value.shape],
                        "sha256": _bytes_sha256(value),
                    })
        return specs

    def _optimizer_meta(self, optimizer: torch.optim.Optimizer) -> dict:
        entries, total = self._entries(optimizer)
        groups = []
        for i, group in enumerate(optimizer.param_groups):
            groups.append({
                "index": int(i),
                "n_params": int(len(group.get("params", []))),
                "lr": float(group.get("lr", 0.0)),
                "momentum": float(group.get("momentum", 0.0) or 0.0),
                "weight_decay": float(group.get("weight_decay", 0.0) or 0.0),
            })
        return {
            "optimizer_class": type(optimizer).__name__,
            "optimizer_total_params": int(total),
            "optimizer_backbone_params": int(len(entries)),
            "optimizer_param_groups": groups,
        }

    # ------------------------------------------------------------- audit
    def _audit(self, event: str, **fields: Any) -> None:
        if not self.audit_path:
            return
        rec = {"event": event}
        rec.update(fields)
        with open(self.audit_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")

    # ------------------------------------------------------------- lifecycle
    def capture(self, optimizer: torch.optim.Optimizer, task: int) -> dict:
        state = self._state_from_optimizer(optimizer)
        if not state:
            raise RuntimeError(
                f"IUSM task {task}: backbone optimizer state is empty; "
                "refusing to continue without real momentum state")
        checksum = state_checksum(state)
        specs = self._tensor_specs(state)
        n_tensors = len(specs)
        names = sorted(state)
        path = os.path.join(self.state_dir, f"task{int(task):02d}_backbone_optimizer.pt")
        payload = {
            "task": int(task),
            "checksum": checksum,
            "param_names": names,
            "state": state,
            "n_state_tensors": n_tensors,
            "optimizer_meta": self._optimizer_meta(optimizer),
        }
        tmp = path + ".tmp"
        torch.save(payload, tmp)
        os.replace(tmp, path)
        with open(path, "rb") as fh:
            file_sha = hashlib.sha256(fh.read()).hexdigest()
        self.last_state_file = path
        self.last_task = int(task)
        self.last_checksum = checksum
        self.last_file_sha256 = file_sha
        self.last_param_names = names
        self.last_state_tensors = n_tensors
        self._audit(
            "save",
            task=int(task),
            n_named_backbone_params=len(self._named_backbone()),
            n_state_params=len(state),
            n_state_tensors=n_tensors,
            state_checksum=checksum,
            state_file=path,
            state_file_sha256=file_sha,
            param_names=names,
            tensor_specs=specs,
            **self._optimizer_meta(optimizer),
        )
        return payload

    def restore(self, optimizer: torch.optim.Optimizer, task: int) -> bool:
        if not self.last_state_file:
            self._audit(
                "restore_skipped",
                task=int(task),
                reason="no_previous_state",
                n_named_backbone_params=len(self._named_backbone()),
                **self._optimizer_meta(optimizer),
            )
            return False
        if not os.path.isfile(self.last_state_file):
            raise RuntimeError(f"IUSM previous state file missing: {self.last_state_file}")
        payload = torch.load(self.last_state_file, map_location="cpu")
        if payload.get("checksum") != state_checksum(payload.get("state", {})):
            raise RuntimeError("IUSM state file checksum does not match its content")
        with open(self.last_state_file, "rb") as fh:
            file_sha = hashlib.sha256(fh.read()).hexdigest()
        if file_sha != self.last_file_sha256:
            raise RuntimeError("IUSM state file changed since it was written")

        current = self._named_backbone()
        restored = 0
        for name, saved_state in payload["state"].items():
            p = current.get(name)
            if p is None:
                raise RuntimeError(f"IUSM parameter name missing in current backbone: {name}")
            optimizer.state.setdefault(p, {})
            for key, value in saved_state.items():
                if torch.is_tensor(value):
                    if tuple(value.shape) != tuple(p.shape):
                        raise RuntimeError(
                            f"IUSM shape mismatch for {name}/{key}: "
                            f"{tuple(value.shape)} vs {tuple(p.shape)}")
                    value = value.to(device=p.device, dtype=p.dtype)
                optimizer.state[p][key] = value
            restored += 1

        after = self._state_from_optimizer(optimizer)
        after_checksum = state_checksum(after)
        if after_checksum != payload["checksum"]:
            raise RuntimeError(
                "IUSM restored optimizer state checksum mismatch: "
                f"{after_checksum} != {payload['checksum']}")
        self._audit(
            "restore",
            task=int(task),
            from_task=int(payload["task"]),
            n_named_backbone_params=len(current),
            n_state_params=int(restored),
            n_state_tensors=int(payload.get("n_state_tensors", 0)),
            state_checksum=payload["checksum"],
            restored_checksum=after_checksum,
            state_file=self.last_state_file,
            state_file_sha256=file_sha,
            param_names=sorted(payload.get("param_names", [])),
            tensor_specs=self._tensor_specs(after),
            **self._optimizer_meta(optimizer),
        )
        return True


class Appr(H6Appr):
    """H6_eff + cross-task backbone optimizer-state carry-over."""

    def __init__(self, *args, **kwargs):
        if os.environ.get("GLIA_IUSM", "0") != "1":
            raise RuntimeError("bicyc_iusm requires GLIA_IUSM=1")
        if os.environ.get("GLIA_FSCCL61_PURE_BASE", "0") != "1":
            raise RuntimeError(
                "bicyc_iusm requires GLIA_FSCCL61_PURE_BASE=1; "
                "the frozen H6_eff base must be selected before IUSM")
        super().__init__(*args, **kwargs)
        self._iusm_optimizer: torch.optim.Optimizer | None = None
        self._iusm_optimizer_task = -1
        self._iusm_task = -1
        self._iusm_backbone = resolve_backbone_module(self.model)
        self._iusm = BackboneOptimizerMemory(
            self._iusm_backbone,
            audit_path=os.environ.get("GLIA_IUSM_AUDIT_PATH", ""),
            state_dir=os.environ.get("GLIA_IUSM_STATE_DIR", ""),
        )

    def get_optimizer(self, parameters, t, wd):
        optimizer, scheduler = super().get_optimizer(parameters, t, wd)
        self._iusm_optimizer = optimizer
        self._iusm_optimizer_task = int(t)
        self._iusm.restore(optimizer, int(t))
        return optimizer, scheduler

    def train_backbone(self, t, trn_loader, val_loader, num_classes_in_t):
        self._iusm_task = int(t)
        result = super().train_backbone(
            t, trn_loader, val_loader, num_classes_in_t)
        if self._iusm_optimizer is None:
            raise RuntimeError("IUSM task ended without a captured optimizer")
        if self._iusm_optimizer_task != int(t):
            raise RuntimeError(
                f"IUSM optimizer task mismatch: {self._iusm_optimizer_task} vs {t}")
        self._iusm.capture(self._iusm_optimizer, int(t))
        return result
