"""FSCCL-75 B0-native Implicit Update-State Memory (IUSM).

This module is a sibling of the official ``bicyc.Appr``.  It changes exactly
two lifecycle points:

    get_optimizer()   create the official B0 optimizer unchanged, then restore
                      the previous task's backbone SGD momentum buffers.
    train_backbone()  run the official B0 training loop unchanged, then save
                      the backbone SGD momentum buffers.

Only ``self.model.model`` (the ResNet backbone inside ``LLL_Net``) is carried.
Classifier heads, criterion, distiller, adapter, scheduler and all other
optimizer state are excluded.  The module does not modify ``bicyc.py`` and
does not import any H6/LEBT code.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, Tuple

import torch

from approach.bicyc import Appr as B0Appr


STATE_KEY = "momentum_buffer"


def _canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      default=str).encode("utf-8")


def _tensor_sha256(tensor: torch.Tensor) -> str:
    t = tensor.detach().cpu().contiguous()
    try:
        raw = t.numpy().tobytes()
    except TypeError:
        raw = t.view(torch.uint8).numpy().tobytes()
    return hashlib.sha256(raw).hexdigest()


def state_checksum(state: Dict[str, torch.Tensor]) -> str:
    """Stable checksum over named momentum buffers."""
    h = hashlib.sha256()
    for name in sorted(state):
        value = state[name]
        h.update(b"PARAM\0")
        h.update(name.encode("utf-8"))
        h.update(b"\0")
        h.update(str(value.dtype).encode("utf-8"))
        h.update(b"\0")
        h.update(str(tuple(value.shape)).encode("utf-8"))
        h.update(b"\0")
        h.update(_tensor_sha256(value).encode("ascii"))
        h.update(b"\0")
    return h.hexdigest()


def tensor_specs(state: Dict[str, torch.Tensor]) -> list[dict]:
    return [
        {
            "name": name,
            "dtype": str(state[name].dtype),
            "shape": [int(x) for x in state[name].shape],
            "sha256": _tensor_sha256(state[name]),
        }
        for name in sorted(state)
    ]


def resolve_b0_backbone(model: torch.nn.Module) -> torch.nn.Module:
    """Return the ResNet backbone held by the official B0 ``Appr``.

    In this repository ``Appr.model`` is the ResNet itself.  Older wrapper
    layouts with an inner ``model.model`` are also accepted so the same helper
    works in CPU tests.
    """
    inner = getattr(model, "model", None)
    if isinstance(inner, torch.nn.Module) and inner is not model:
        return inner
    return model


class BackboneOptimizerMemory:
    """Save/restore only backbone SGD ``momentum_buffer`` state."""

    def __init__(self, backbone: torch.nn.Module, audit_path: str = "",
                 state_dir: str = "") -> None:
        if not state_dir:
            raise ValueError("B0-IUSM requires a persistent state directory")
        self.backbone = backbone
        self.audit_path = str(audit_path or "")
        self.state_dir = str(state_dir)
        self.last_state_file = ""
        self.last_task = -1
        self.last_checksum = ""
        self.last_file_sha256 = ""
        self.last_param_names: list[str] = []
        self.last_state_tensors = 0
        os.makedirs(self.state_dir, exist_ok=True)
        if self.audit_path:
            parent = os.path.dirname(os.path.abspath(self.audit_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            self._audit("start", enabled=True)

    def _named_backbone(self) -> Dict[str, torch.nn.Parameter]:
        return {name: p for name, p in self.backbone.named_parameters()}

    def _entries(
        self, optimizer: torch.optim.Optimizer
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

    def _state_from_optimizer(
        self, optimizer: torch.optim.Optimizer
    ) -> Tuple[Dict[str, torch.Tensor], list[Tuple[str, torch.nn.Parameter]]]:
        entries, _ = self._entries(optimizer)
        state: Dict[str, torch.Tensor] = {}
        missing: list[str] = []
        for name, p in entries:
            raw = optimizer.state.get(p)
            if not raw:
                missing.append(name)
                continue
            extra = set(raw.keys()) - {STATE_KEY}
            if extra:
                raise RuntimeError(
                    f"B0-IUSM unexpected optimizer state keys for {name}: "
                    f"{sorted(str(k) for k in extra)}")
            value = raw.get(STATE_KEY)
            if not torch.is_tensor(value):
                raise RuntimeError(
                    f"B0-IUSM missing tensor {STATE_KEY} for {name}")
            state[name] = value.detach().cpu().clone()
        if missing:
            raise RuntimeError(
                "B0-IUSM backbone parameters have no momentum state: "
                f"{missing[:8]} (n_missing={len(missing)})")
        return state, entries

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

    def _audit(self, event: str, **fields: Any) -> None:
        if not self.audit_path:
            return
        rec = {"event": event}
        rec.update(fields)
        with open(self.audit_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")

    def capture(self, optimizer: torch.optim.Optimizer, task: int) -> dict:
        state, entries = self._state_from_optimizer(optimizer)
        if not state:
            raise RuntimeError(f"B0-IUSM task {task}: empty backbone state")
        if len(state) != len(entries):
            raise RuntimeError(
                f"B0-IUSM task {task}: state count {len(state)} != "
                f"backbone optimizer params {len(entries)}")
        checksum = state_checksum(state)
        specs = tensor_specs(state)
        names = sorted(state)
        path = os.path.join(
            self.state_dir, f"task{int(task):02d}_backbone_optimizer.pt")
        payload = {
            "task": int(task),
            "checksum": checksum,
            "param_names": names,
            "state": state,
            "n_state_tensors": len(specs),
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
        self.last_state_tensors = len(specs)
        self._audit(
            "save",
            task=int(task),
            n_named_backbone_params=len(self._named_backbone()),
            n_state_params=len(state),
            n_state_tensors=len(specs),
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
            raise RuntimeError(
                f"B0-IUSM previous state file missing: {self.last_state_file}")
        payload = torch.load(self.last_state_file, map_location="cpu")
        state = payload.get("state", {})
        if payload.get("checksum") != state_checksum(state):
            raise RuntimeError("B0-IUSM state file checksum does not match content")
        with open(self.last_state_file, "rb") as fh:
            file_sha = hashlib.sha256(fh.read()).hexdigest()
        if file_sha != self.last_file_sha256:
            raise RuntimeError("B0-IUSM state file changed since it was written")

        entries, _ = self._entries(optimizer)
        current = {name: p for name, p in entries}
        saved_names = set(payload.get("param_names", []))
        if set(current) != saved_names:
            missing = sorted(saved_names - set(current))
            extra = sorted(set(current) - saved_names)
            raise RuntimeError(
                "B0-IUSM parameter-name set mismatch: "
                f"missing={missing[:8]} extra={extra[:8]}")

        backbone_params = set(current.values())
        for p, raw in optimizer.state.items():
            if p not in backbone_params and raw:
                raise RuntimeError(
                    "B0-IUSM refuses to touch non-backbone optimizer state")

        restored = 0
        for name in sorted(saved_names):
            p = current[name]
            value = state[name]
            if tuple(value.shape) != tuple(p.shape):
                raise RuntimeError(
                    f"B0-IUSM shape mismatch for {name}: "
                    f"{tuple(value.shape)} vs {tuple(p.shape)}")
            if value.dtype != p.dtype:
                raise RuntimeError(
                    f"B0-IUSM dtype mismatch for {name}: "
                    f"{value.dtype} vs {p.dtype}")
            value = value.to(device=p.device, dtype=p.dtype)
            optimizer.state.setdefault(p, {})[STATE_KEY] = value
            restored += 1

        after, _ = self._state_from_optimizer(optimizer)
        after_checksum = state_checksum(after)
        if after_checksum != payload["checksum"]:
            raise RuntimeError(
                "B0-IUSM restored state checksum mismatch: "
                f"{after_checksum} != {payload['checksum']}")
        self._audit(
            "restore",
            task=int(task),
            from_task=int(payload["task"]),
            n_named_backbone_params=len(self._named_backbone()),
            n_state_params=int(restored),
            n_state_tensors=int(payload.get("n_state_tensors", 0)),
            state_checksum=payload["checksum"],
            restored_checksum=after_checksum,
            state_file=self.last_state_file,
            state_file_sha256=file_sha,
            param_names=sorted(payload.get("param_names", [])),
            tensor_specs=tensor_specs(after),
            **self._optimizer_meta(optimizer),
        )
        return True


class Appr(B0Appr):
    """Official BiCyC B0 plus cross-task backbone momentum carry-over."""

    def __init__(self, *args, **kwargs):
        if os.environ.get("GLIA_IUSM_B0", "0") != "1":
            raise RuntimeError("bicyc_iusm_b0 requires GLIA_IUSM_B0=1")
        super().__init__(*args, **kwargs)
        self._b0_optimizer: torch.optim.Optimizer | None = None
        self._b0_optimizer_task = -1
        self._b0_iusm_task = -1
        self._b0_backbone = resolve_b0_backbone(self.model)
        self._b0_iusm = BackboneOptimizerMemory(
            self._b0_backbone,
            audit_path=os.environ.get("GLIA_IUSM_B0_AUDIT_PATH", ""),
            state_dir=os.environ.get("GLIA_IUSM_B0_STATE_DIR", ""),
        )

    def get_optimizer(self, parameters, t, wd):
        optimizer, scheduler = super().get_optimizer(parameters, t, wd)
        if not isinstance(optimizer, torch.optim.SGD):
            raise RuntimeError(
                f"B0-IUSM expected SGD, got {type(optimizer).__name__}")
        self._b0_optimizer = optimizer
        self._b0_optimizer_task = int(t)
        restored = self._b0_iusm.restore(optimizer, int(t))
        if int(t) > 0 and not restored:
            raise RuntimeError(f"B0-IUSM task {t}: missing previous state")
        return optimizer, scheduler

    def train_backbone(self, t, trn_loader, val_loader, num_classes_in_t):
        self._b0_iusm_task = int(t)
        result = super().train_backbone(
            t, trn_loader, val_loader, num_classes_in_t)
        if self._b0_optimizer is None:
            raise RuntimeError("B0-IUSM task ended without optimizer")
        if self._b0_optimizer_task != int(t):
            raise RuntimeError(
                f"B0-IUSM optimizer task mismatch: "
                f"{self._b0_optimizer_task} vs {t}")
        self._b0_iusm.capture(self._b0_optimizer, int(t))
        return result
