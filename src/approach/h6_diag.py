"""H6-TC2 instrumentation-only diagnostics.

This module observes the frozen H6 path.  It never changes a loss, an
optimizer, a parameter update, a data order, or an evaluation metric.  Every
write is gated by ``GLIA_H6_DIAG_DIR``; when the variable is unset the helper
does not create a directory or a file and the H6 path is unchanged.

The artifact layout follows
``H6_GENERALIZATION/H6_TC2_INSTRUMENTATION_EXECUTOR_TASKBOOK_20261212.md``:

    manifest.json
    state/task_XX_gaussian_prepost.npz
    state/task_XX_adapters.npz
    state/task_XX_operators_start_end.npz
    identity/task_XX_backbone_hashes.json
    support/task_XX_class_conditional.json
    readout/task_XX_per_class.json

The support/readout audits use only existing validation datasets.  They save
aggregate scalar summaries and class identifiers, never images or labels.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import random
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import torch
import torch.nn.functional as F


SCHEMA = "h6_tc2_instrumentation_v1"
ENV_DIR = "GLIA_H6_DIAG_DIR"
_EPS = 1e-8


# ---------------------------------------------------------------------------
# deterministic JSON / NPZ helpers
# ---------------------------------------------------------------------------
def _json_text(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def _write_json_file(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(_json_text(payload), encoding="utf-8")
    os.replace(str(tmp), str(path))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _to_numpy(value: Any, empty_shape: Optional[Tuple[int, ...]] = None) -> np.ndarray:
    if value is None:
        shape = empty_shape if empty_shape is not None else (0,)
        return np.empty(shape, dtype=np.float32)
    if torch.is_tensor(value):
        array = value.detach().cpu().numpy()
    else:
        array = np.asarray(value)
    if array.dtype == object:
        raise TypeError("H6 diagnostics refuses object dtype; NPZ must be pickle-free")
    return array


def save_npz_arrays(path: Path, arrays: Mapping[str, Any]) -> None:
    """Save named arrays without pickle support.

    ``np.savez`` is a zip archive of ``.npy`` payloads.  All values are
    converted to non-object NumPy arrays first, so loading with
    ``allow_pickle=False`` is possible.
    """
    converted: Dict[str, np.ndarray] = {}
    for key, value in arrays.items():
        array = _to_numpy(value)
        if array.dtype == object:
            raise TypeError("H6 diagnostics refuses object dtype: " + str(key))
        converted[str(key)] = array
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as handle:
        np.savez_compressed(handle, **converted)
    os.replace(str(tmp), str(path))


# ---------------------------------------------------------------------------
# state hashes
# ---------------------------------------------------------------------------
def _tensor_sha256(tensor: torch.Tensor) -> str:
    array = tensor.detach().cpu().contiguous().numpy()
    digest = hashlib.sha256()
    digest.update(str(tuple(array.shape)).encode("ascii"))
    digest.update(str(array.dtype).encode("ascii"))
    digest.update(array.tobytes())
    return digest.hexdigest()


def state_dict_hashes(state_dict: Mapping[str, Any]) -> Dict[str, Any]:
    """Return deterministic per-layer and whole-state hashes."""
    layers: Dict[str, str] = {}
    whole = hashlib.sha256()
    for name in sorted(state_dict.keys()):
        value = state_dict[name]
        if not torch.is_tensor(value):
            raise TypeError("state_dict value is not a tensor: " + str(name))
        layer_hash = _tensor_sha256(value)
        layers[str(name)] = layer_hash
        whole.update(str(name).encode("utf-8"))
        whole.update(str(tuple(value.shape)).encode("ascii"))
        whole.update(str(value.dtype).encode("ascii"))
        whole.update(value.detach().cpu().contiguous().numpy().tobytes())
    return {"layers": layers, "whole": whole.hexdigest()}


def module_state_hashes(module: torch.nn.Module) -> Dict[str, Any]:
    return state_dict_hashes(module.state_dict())


# ---------------------------------------------------------------------------
# RNG and module-flag isolation
# ---------------------------------------------------------------------------
class _RngSnapshot(object):
    def __init__(self, python_state, numpy_state, torch_cpu_state, cuda_states):
        self.python_state = python_state
        self.numpy_state = numpy_state
        self.torch_cpu_state = torch_cpu_state
        self.cuda_states = cuda_states


def snapshot_rng() -> _RngSnapshot:
    cuda_states = None
    # Touching torch.cuda.is_available() does not initialize a GPU context.
    # Only an already-initialized CUDA context has RNG state worth restoring.
    if torch.cuda.is_available() and torch.cuda.is_initialized():
        cuda_states = [state.clone() for state in torch.cuda.get_rng_state_all()]
    return _RngSnapshot(
        random.getstate(),
        np.random.get_state(),
        torch.get_rng_state().clone(),
        cuda_states,
    )


def restore_rng(state: _RngSnapshot) -> None:
    random.setstate(state.python_state)
    np.random.set_state(state.numpy_state)
    torch.set_rng_state(state.torch_cpu_state)
    if state.cuda_states is not None:
        if not (torch.cuda.is_available() and torch.cuda.is_initialized()):
            raise RuntimeError("CUDA RNG state exists but CUDA is not initialized")
        torch.cuda.set_rng_state_all([item.clone() for item in state.cuda_states])


def _numpy_rng_equal(left, right) -> bool:
    if left[0] != right[0]:
        return False
    if not np.array_equal(left[1], right[1]):
        return False
    if int(left[2]) != int(right[2]):
        return False
    if int(left[3]) != int(right[3]):
        return False
    return float(left[4]) == float(right[4])


def rng_states_equal(left: _RngSnapshot, right: _RngSnapshot) -> bool:
    if left.python_state[0] != right.python_state[0]:
        return False
    if left.python_state[1] != right.python_state[1]:
        return False
    if not _numpy_rng_equal(left.numpy_state, right.numpy_state):
        return False
    if not torch.equal(left.torch_cpu_state, right.torch_cpu_state):
        return False
    if left.cuda_states is None or right.cuda_states is None:
        return left.cuda_states is None and right.cuda_states is None
    if len(left.cuda_states) != len(right.cuda_states):
        return False
    return all(torch.equal(a, b) for a, b in zip(left.cuda_states, right.cuda_states))


def _module_flags(module: torch.nn.Module) -> Dict[str, bool]:
    return {name: bool(sub.training) for name, sub in module.named_modules()}


def _restore_module_flags(module: torch.nn.Module, flags: Mapping[str, bool]) -> None:
    for name, sub in module.named_modules():
        if name in flags:
            sub.training = bool(flags[name])


def _module_fingerprints(modules: Sequence[torch.nn.Module]) -> List[Dict[str, Any]]:
    return [module_state_hashes(module) for module in modules]


def _fingerprints_unchanged(before: Sequence[Mapping[str, Any]],
                            after: Sequence[Mapping[str, Any]]) -> bool:
    return [dict(item) for item in before] == [dict(item) for item in after]


# ---------------------------------------------------------------------------
# operator helpers
# ---------------------------------------------------------------------------
_LEBT_NAMES = ("P_A", "P_D", "U_old", "U_new", "M_A", "M_D")
_OPERATOR_NAMES = tuple("lebt_" + name for name in _LEBT_NAMES) + ("apg_K", "apg_P")


def _lebt_parts(appr: Any) -> Dict[str, Any]:
    controller = getattr(appr, "_lebt", None)
    return {name: getattr(controller, name, None) if controller is not None else None
            for name in _LEBT_NAMES}


def _apg_parts(appr: Any) -> Dict[str, Any]:
    apg = getattr(appr, "_apg", None)
    exact_k = getattr(apg, "K", None) if apg is not None else None
    operator = None
    if apg is not None:
        fn = getattr(appr, "_current_operator", None)
        if callable(fn):
            operator = fn()
    return {"K": exact_k, "P": operator}


def _feature_dim(appr: Any) -> int:
    value = getattr(appr, "S", None)
    if value is None:
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _expected_operator_shape(name: str, feature_dim: int) -> Tuple[int, ...]:
    if name.endswith("lebt_M_A") or name.endswith("lebt_M_D"):
        return (int(feature_dim),)
    return (int(feature_dim), int(feature_dim))


def _operator_actual_shape(value: Any) -> Tuple[int, ...]:
    if torch.is_tensor(value):
        return tuple(int(dim) for dim in value.shape)
    return tuple(int(dim) for dim in np.shape(value))


def _attach_operator_array(payload: Dict[str, Any], key: str, value: Any,
                           expected_shape: Tuple[int, ...]) -> None:
    """Store one operator with an explicit presence flag and actual shape.

    Absence is represented by ``*_matrix_available=0`` plus an empty
    ``*_matrix_shape``.  A present matrix with the wrong feature dimension is
    a malformed diagnostic artifact, not a usable mechanism observation, so it
    fails closed before anything is written.
    """
    present = value is not None
    actual_shape = _operator_actual_shape(value) if present else ()
    if present and actual_shape != tuple(expected_shape):
        raise RuntimeError(
            "H6 diagnostics operator %s has shape %s, expected %s"
            % (key, actual_shape, tuple(expected_shape)))
    payload[key] = _to_numpy(value)
    payload[key + "_matrix_available"] = np.asarray(int(present), dtype=np.int64)
    if present:
        payload[key + "_matrix_shape"] = np.asarray(actual_shape, dtype=np.int64)
    else:
        payload[key + "_matrix_shape"] = np.empty((0,), dtype=np.int64)


def _operator_arrays(prefix: str, appr: Any,
                     feature_dim: Optional[int] = None) -> Dict[str, Any]:
    """Serialize LEBT/APG matrices and audit presence plus exact dimensions.

    The H6 feature width is ``appr.S``.  Every present matrix must match its
    natural shape: P_A/P_D/U_old/U_new and APG K/P are ``(S, S)``; M_A/M_D are
    ``(S,)``.  A missing matrix is recorded as ``available=0`` with an empty
    shape array rather than being inferred from an empty payload.
    """
    dim = int(_feature_dim(appr) if feature_dim is None else feature_dim)
    lebt = _lebt_parts(appr)
    apg = _apg_parts(appr)
    payload: Dict[str, Any] = {
        prefix + "operator_feature_dim": np.asarray(dim, dtype=np.int64),
        prefix + "operator_audit_ok": np.asarray(0, dtype=np.int64),
    }
    for name in _LEBT_NAMES:
        key = prefix + "lebt_" + name
        _attach_operator_array(
            payload, key, lebt.get(name), _expected_operator_shape(key, dim))
    for name in ("K", "P"):
        key = prefix + "apg_" + name
        _attach_operator_array(
            payload, key, apg.get(name), _expected_operator_shape(key, dim))
    payload[prefix + "operator_audit_ok"] = np.asarray(1, dtype=np.int64)
    return payload


def _apg_p_to_pre_train(payload: Dict[str, Any]) -> None:
    """Relabel a task-start APG P capture as the pre-refresh diagnostic.

    ``start_apg_P_available`` remains the operator-level metadata field owned
    by ``_apg_metadata``.  The matrix-level audit is moved together with the
    array so the later first-batch capture cannot inherit the pre-refresh shape
    flag by accident.
    """
    payload["start_apg_P_pre_train"] = payload.pop("start_apg_P")
    payload["start_apg_P_pre_train_matrix_available"] = payload.pop(
        "start_apg_P_matrix_available")
    payload["start_apg_P_pre_train_matrix_shape"] = payload.pop(
        "start_apg_P_matrix_shape")
    payload["start_apg_P"] = _to_numpy(None)
    payload["start_apg_P_matrix_available"] = np.asarray(0, dtype=np.int64)
    payload["start_apg_P_matrix_shape"] = np.empty((0,), dtype=np.int64)


def _matrix_audit_entry(payload: Mapping[str, Any], key: str) -> Dict[str, Any]:
    value = np.asarray(payload[key + "_matrix_available"])
    available = int(value.item()) if value.size == 1 else 0
    shape = [int(item) for item in np.asarray(
        payload[key + "_matrix_shape"]).reshape(-1).tolist()]
    return {"available": bool(available), "shape": shape}


def _operator_audit_metadata(payload: Mapping[str, Any],
                             prefix: str) -> Dict[str, Any]:
    """Build a JSON-safe per-matrix availability/shape audit for the manifest."""
    audit: Dict[str, Any] = {}
    for name in _OPERATOR_NAMES:
        key = prefix + name
        if key + "_matrix_available" in payload:
            audit[name] = _matrix_audit_entry(payload, key)
    pre_train = prefix + "apg_P_pre_train"
    if pre_train + "_matrix_available" in payload:
        audit["apg_P_pre_train"] = _matrix_audit_entry(payload, pre_train)
    return audit


def _apg_metadata(prefix: str, appr: Any, task: int,
                  features: Optional[torch.Tensor] = None) -> Dict[str, Any]:
    """Describe whether an APG operator exists and whether it routed the batch.

    ``P available`` and ``P applied`` are deliberately separate.  A route is
    applied only under the exact first checks in ``bicyc_apg._route_features``:
    task > 0, APG enabled, inside the task/epoch window, and features carrying
    gradients.  A non-identity P alone is not evidence that it was applied.
    """
    apg = getattr(appr, "_apg", None)
    p = _apg_parts(appr).get("P") if apg is not None else None
    available = bool(apg is not None and p is not None)
    mode = str(getattr(appr, "apg_mode", "off"))
    start_task = int(getattr(appr, "apg_start_task", 0))
    end_task = int(getattr(appr, "apg_end_task", 999999))
    epoch_start = int(getattr(appr, "apg_epoch_start", 0))
    epoch_end = int(getattr(appr, "apg_epoch_end", 999999))
    epoch = int(getattr(appr, "_apg_epoch", 0))
    requires_grad = None if features is None else bool(features.requires_grad)
    applied = bool(
        available and int(task) > 0 and mode != "off"
        and int(task) >= start_task and int(task) <= end_task
        and epoch >= epoch_start and epoch <= epoch_end
        and requires_grad is True
    )
    return {
        prefix + "apg_P_available": int(available),
        prefix + "apg_P_applied_first_batch": int(applied),
        prefix + "apg_start_task": int(start_task),
        prefix + "apg_end_task": int(end_task),
        prefix + "apg_epoch_start": int(epoch_start),
        prefix + "apg_epoch_end": int(epoch_end),
        prefix + "apg_epoch_first_batch": int(epoch),
        prefix + "apg_features_requires_grad": (
            -1 if requires_grad is None else int(requires_grad)),
    }


# ---------------------------------------------------------------------------
# official Bayes readout, mirrored exactly for the diagnostic pass
# ---------------------------------------------------------------------------
def diagnostic_covs_inverted(means: torch.Tensor,
                             covs: torch.Tensor,
                             shrink_cov,
                             symmetrize,
                             norm_cov,
                             is_normalization: bool) -> torch.Tensor:
    """Build the official covariance inverse without touching appr state."""
    diag = covs.detach().clone()
    for index in range(diag.shape[0]):
        diag[index] = symmetrize(shrink_cov(diag[index], 3))
    if is_normalization:
        diag = norm_cov(diag)
    return torch.linalg.inv(diag)


def bayes_predictions(features: torch.Tensor,
                      means: torch.Tensor,
                      covs_inverted: torch.Tensor,
                      is_normalization: bool) -> torch.Tensor:
    """The exact distance expression used by the official BiCyC eval path."""
    if is_normalization:
        diff = F.normalize(features.unsqueeze(1), p=2, dim=-1) - \
            F.normalize(means.unsqueeze(0), p=2, dim=-1)
    else:
        diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    dist = res.squeeze(2).squeeze(2)
    return torch.argmin(dist, dim=1)


def _first_task_for_class(class_id: int, task_offset: Sequence[int]) -> int:
    for task, boundary in enumerate(list(task_offset)[1:]):
        if int(class_id) < int(boundary):
            return int(task)
    return -1


def _loader_batch_size(loader: Any, fallback: int = 128) -> int:
    value = int(getattr(loader, "batch_size", 0) or 0)
    return value if value > 0 else int(fallback)


def _deterministic_loader(loader: Any, fallback_batch_size: int = 128):
    dataset = getattr(loader, "dataset", None)
    if dataset is None:
        return None
    generator = torch.Generator()
    generator.manual_seed(0)
    return torch.utils.data.DataLoader(
        dataset,
        batch_size=_loader_batch_size(loader, fallback_batch_size),
        shuffle=False,
        num_workers=0,
        drop_last=False,
        generator=generator,
    )


# ---------------------------------------------------------------------------
# CPU shadow and class-coverage helpers
# ---------------------------------------------------------------------------
def _cpu_tensor(value: Any) -> torch.Tensor:
    """Copy a tensor/value to CPU; never calls a live module operation."""
    if torch.is_tensor(value):
        return value.detach().cpu().clone()
    return torch.as_tensor(value, dtype=torch.float32).cpu().clone()


def _cpu_copy(module: Optional[torch.nn.Module]) -> Optional[torch.nn.Module]:
    """Deep-copy a module and move *the copy* to CPU for audit inference.

    The live module is only read through ``deepcopy``/``state_dict``.  It is
    never moved, forwarded, or switched between train/eval by the diagnostic.
    """
    if module is None:
        return None
    shadow = copy.deepcopy(module)
    shadow = shadow.cpu()
    shadow.eval()
    for parameter in shadow.parameters():
        parameter.requires_grad_(False)
    return shadow


class _CpuSpectralTransport(torch.nn.Module):
    """CPU-only copy of LEBTSpectralTransport.forward, without the live controller."""

    def __init__(self, net: torch.nn.Module, P: Any):
        super(_CpuSpectralTransport, self).__init__()
        self.net = net
        matrix = torch.as_tensor(P, dtype=torch.float32).detach().cpu().clone()
        self.register_buffer("P", matrix, persistent=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x + (self.net(x) - x) @ self.P


def _loader_class_ids(loader: Any) -> List[int]:
    """Read class ids from an existing validation dataset without a model forward."""
    dataset = getattr(loader, "dataset", None)
    labels = getattr(dataset, "labels", None) if dataset is not None else None
    if labels is not None:
        if torch.is_tensor(labels):
            values = labels.detach().cpu().reshape(-1).tolist()
        else:
            values = list(labels)
        return sorted({int(value) for value in values})
    # Fallback for a dataset that does not expose labels: read targets only.
    values: List[int] = []
    for _, targets in loader:
        if torch.is_tensor(targets):
            values.extend(int(v) for v in targets.detach().cpu().reshape(-1).tolist())
        else:
            values.extend(int(v) for v in targets)
    return sorted(set(values))


def _expected_classes(val_loaders: Sequence[Any]) -> List[int]:
    classes = set()
    for loader in val_loaders:
        classes.update(_loader_class_ids(loader))
    return sorted(classes)


def _class_coverage(expected: Sequence[int],
                    observed: Sequence[int],
                    task_offset: Sequence[int]) -> Dict[str, Any]:
    expected_set = {int(value) for value in expected}
    observed_set = {int(value) for value in observed}
    missing = sorted(expected_set - observed_set)
    extra = sorted(observed_set - expected_set)
    order = [
        {
            "class_id": int(class_id),
            "first_task": int(_first_task_for_class(int(class_id), task_offset)),
        }
        for class_id in sorted(expected_set)
    ]
    order_valid = all(
        item["first_task"] >= 0 and item["first_task"] < len(list(task_offset)) - 1
        for item in order)
    return {
        "expected_classes": sorted(expected_set),
        "observed_classes": sorted(observed_set),
        "missing_classes": missing,
        "extra_classes": extra,
        "class_task_order": order,
        "class_task_order_valid": bool(order_valid),
        "classes_complete": bool(expected_set and observed_set
                                 and not missing and not extra and order_valid),
    }


def _cpu_shrink_cov(cov: torch.Tensor, alpha1: float = 1.0,
                    alpha2: float = 0.0) -> torch.Tensor:
    """Exact CPU mirror of Appr.shrink_cov, using the input tensor's device."""
    if alpha2 == -1.0:
        return cov + alpha1 * torch.eye(
            cov.shape[0], device=cov.device, dtype=cov.dtype)
    diag_mean = torch.mean(torch.diagonal(cov))
    eye = torch.eye(cov.shape[0], device=cov.device, dtype=cov.dtype)
    mask = eye == 0.0
    off_diag_mean = (
        torch.mean(cov[mask]) if mask.any()
        else torch.tensor(0.0, device=cov.device, dtype=cov.dtype))
    return (cov + (alpha1 * diag_mean * eye)
            + (alpha2 * off_diag_mean * (1 - eye)) + 1e-8 * eye)


def _cpu_symmetrize(cov: torch.Tensor) -> torch.Tensor:
    return 0.5 * (cov + cov.T)


def _cpu_norm_cov(cov: torch.Tensor) -> torch.Tensor:
    diag = torch.diagonal(cov, dim1=1, dim2=2)
    std = torch.sqrt(diag + 1e-12)
    return cov / (std.unsqueeze(2) @ std.unsqueeze(1) + 1e-12)


# ---------------------------------------------------------------------------
# support-domain audit
# ---------------------------------------------------------------------------
def run_support_audit(task: int,
                      model: torch.nn.Module,
                      old_model: Optional[torch.nn.Module],
                      adapter: Optional[torch.nn.Module],
                      lebt_controller: Any,
                      lebt_active: bool,
                      val_loaders: Sequence[Any],
                      task_offset: Sequence[int],
                      device: Any = None) -> Dict[str, Any]:
    """Per-class feature-mapping audit.  This is not a Gaussian transport error.

    All inference runs on deep-copied CPU shadows.  The live model, old_model,
    adapter, and LEBT controller are never moved, forwarded, or switched between
    train/eval; only their state_dict/tensor values are read for copies.
    """
    del device  # retained for callers; the audit is CPU-only by contract.
    rng_before = snapshot_rng()
    try:
        expected = _expected_classes(val_loaders)
        if old_model is None:
            coverage = _class_coverage(expected, [], task_offset)
            coverage["classes_complete"] = False
            return {
                "task": int(task),
                "lebt_active": bool(lebt_active),
                "adapter_available": adapter is not None,
                "audit_device": "cpu",
                "live_forward_used": False,
                "classes": [],
                "expected_classes": coverage["expected_classes"],
                "observed_classes": [],
                "missing_classes": coverage["missing_classes"],
                "extra_classes": coverage["extra_classes"],
                "class_task_order": coverage["class_task_order"],
                "coverage_complete": None,
                "coverage_status": "not_applicable_old_model_unavailable",
                "num_samples": 0,
                "rng_restored": True,
                "parameters_unchanged": True,
                "buffers_unchanged": True,
                "note": "old_model_unavailable",
            }

        if model is None:
            raise RuntimeError("support audit requires a model")

        mapped_adapter: Optional[torch.nn.Module] = None
        p_a_cpu: Optional[torch.Tensor] = None
        if adapter is not None:
            adapter_cpu = _cpu_copy(adapter)
            if lebt_active:
                p_a = getattr(lebt_controller, "P_A", None)
                if p_a is None:
                    raise RuntimeError(
                        "LEBT-active support audit requires the exact P_A")
                p_a_cpu = _cpu_tensor(p_a)
                mapped_adapter = _CpuSpectralTransport(adapter_cpu, p_a_cpu)
            else:
                mapped_adapter = adapter_cpu

        model_cpu = _cpu_copy(model)
        old_model_cpu = _cpu_copy(old_model)
        if model_cpu is None or old_model_cpu is None:
            raise RuntimeError("support audit could not create CPU shadows")

        live_modules = [model, old_model]
        if adapter is not None:
            live_modules.append(adapter)
        fingerprints_before = _module_fingerprints(live_modules)

        sums: Dict[int, Dict[str, float]] = {}
        total_samples = 0
        with torch.no_grad():
            for source_loader in val_loaders:
                loader = _deterministic_loader(source_loader)
                if loader is None:
                    continue
                for images, targets in loader:
                    images = images.detach().cpu()
                    targets = targets.detach().cpu()
                    z_old = old_model_cpu(images)
                    z_new = model_cpu(images)
                    z_map = mapped_adapter(z_old) if mapped_adapter is not None else None
                    if z_map is not None:
                        if z_map.shape != z_new.shape:
                            raise RuntimeError("adapter output shape differs from backbone features")
                    for class_id in torch.unique(targets):
                        mask = targets == class_id
                        count = int(mask.sum().item())
                        if count <= 0:
                            continue
                        key = int(class_id.item())
                        item = sums.setdefault(key, {
                            "count": 0.0,
                            "raw_sum": 0.0,
                            "mapped_sum": 0.0,
                            "normalized_sum": 0.0,
                            "cosine_sum": 0.0,
                        })
                        raw = ((z_old[mask] - z_new[mask]) ** 2).mean(dim=1)
                        item["count"] += float(count)
                        item["raw_sum"] += float(raw.sum().item())
                        total_samples += count
                        if z_map is not None:
                            mapped = ((z_map[mask] - z_new[mask]) ** 2).mean(dim=1)
                            energy = (z_new[mask] ** 2).mean(dim=1)
                            normalized = mapped / (energy + _EPS)
                            cosine = F.cosine_similarity(
                                z_map[mask], z_new[mask], dim=1, eps=_EPS)
                            item["mapped_sum"] += float(mapped.sum().item())
                            item["normalized_sum"] += float(normalized.sum().item())
                            item["cosine_sum"] += float(cosine.sum().item())
    finally:
        restore_rng(rng_before)

    rng_after = snapshot_rng()
    rng_ok = rng_states_equal(rng_before, rng_after)
    if not rng_ok:
        raise RuntimeError("support audit did not restore Python/NumPy/Torch RNG state")
    fingerprints_after = _module_fingerprints(live_modules)
    if not _fingerprints_unchanged(fingerprints_before, fingerprints_after):
        raise RuntimeError("support audit changed a model/adapter parameter or buffer")

    coverage = _class_coverage(expected, sorted(sums.keys()), task_offset)
    if total_samples <= 0:
        coverage["classes_complete"] = False

    classes: List[Dict[str, Any]] = []
    for class_id in sorted(sums.keys()):
        item = sums[class_id]
        count = int(item["count"])
        first_task = _first_task_for_class(class_id, task_offset)
        record = {
            "class_id": int(class_id),
            "first_task": int(first_task),
            "task_age": int(task) - int(first_task) if first_task >= 0 else None,
            "split": "current" if first_task == int(task) else "historical",
            "count": count,
            "raw_backbone_drift_mse": item["raw_sum"] / max(count, 1),
            "mapped_mse": None,
            "normalized_mapped_mse": None,
            "mean_cosine_similarity": None,
        }
        if mapped_adapter is not None:
            record["mapped_mse"] = item["mapped_sum"] / max(count, 1)
            record["normalized_mapped_mse"] = item["normalized_sum"] / max(count, 1)
            record["mean_cosine_similarity"] = item["cosine_sum"] / max(count, 1)
        classes.append(record)

    return {
        "task": int(task),
        "lebt_active": bool(lebt_active),
        "adapter_available": adapter is not None,
        "lebt_transport_applied": bool(lebt_active and mapped_adapter is not None),
        "lebt_P_A_available": p_a_cpu is not None,
        "audit_device": "cpu",
        "live_forward_used": False,
        "feature_mse_definition": "per-sample mean over feature dimensions; mapped_mse is not Gaussian transport error",
        "classes": classes,
        "expected_classes": coverage["expected_classes"],
        "observed_classes": coverage["observed_classes"],
        "missing_classes": coverage["missing_classes"],
        "extra_classes": coverage["extra_classes"],
        "class_task_order": coverage["class_task_order"],
        "class_task_order_valid": coverage["class_task_order_valid"],
        "coverage_complete": bool(coverage["classes_complete"]),
        "num_samples": int(total_samples),
        "rng_restored": bool(rng_ok),
        "parameters_unchanged": True,
        "buffers_unchanged": True,
    }


# ---------------------------------------------------------------------------
# readout audit
# ---------------------------------------------------------------------------
def run_readout_audit(task: int,
                      model: torch.nn.Module,
                      means: torch.Tensor,
                      covs: torch.Tensor,
                      shrink_cov,
                      symmetrize,
                      norm_cov,
                      is_normalization: bool,
                      val_loaders: Sequence[Any],
                      task_offset: Sequence[int],
                      device: Any = None) -> Dict[str, Any]:
    """Per-class diagnostic of the official H6 Bayes readout on CPU shadows.

    The live model is never forwarded or moved.  Features, means, covariances,
    and the covariance inverse are all CPU tensors.
    """
    del device  # retained for callers; the audit is CPU-only by contract.
    if model is None or means is None or covs is None:
        raise RuntimeError("readout audit requires model, means, and covs")

    rng_before = snapshot_rng()
    try:
        expected = _expected_classes(val_loaders)
        model_cpu = _cpu_copy(model)
        means_cpu = _cpu_tensor(means)
        covs_cpu = _cpu_tensor(covs)
        fingerprints_before = _module_fingerprints([model])
        if model_cpu is None:
            raise RuntimeError("readout audit could not create a CPU shadow")
        with torch.no_grad():
            covs_inverted = diagnostic_covs_inverted(
                means_cpu, covs_cpu, shrink_cov, symmetrize, norm_cov,
                is_normalization)
        counts: Dict[int, int] = {}
        correct: Dict[int, int] = {}
        total = 0
        total_correct = 0
        with torch.no_grad():
            for source_loader in val_loaders:
                loader = _deterministic_loader(source_loader)
                if loader is None:
                    continue
                for images, targets in loader:
                    images = images.detach().cpu()
                    targets = targets.detach().cpu()
                    features = model_cpu(images)
                    predictions = bayes_predictions(
                        features, means_cpu, covs_inverted, is_normalization)
                    hits = predictions.eq(targets)
                    total += int(targets.numel())
                    total_correct += int(hits.sum().item())
                    for class_id in torch.unique(targets):
                        mask = targets == class_id
                        key = int(class_id.item())
                        counts[key] = counts.get(key, 0) + int(mask.sum().item())
                        correct[key] = correct.get(key, 0) + int(hits[mask].sum().item())
    finally:
        restore_rng(rng_before)

    rng_after = snapshot_rng()
    if not rng_states_equal(rng_before, rng_after):
        raise RuntimeError("readout audit did not restore RNG state")
    if not _fingerprints_unchanged(fingerprints_before, _module_fingerprints([model])):
        raise RuntimeError("readout audit changed a model parameter or buffer")

    coverage = _class_coverage(expected, sorted(counts.keys()), task_offset)
    classes_in_readout = int(means_cpu.shape[0])
    readout_count_matches = classes_in_readout == len(expected)
    coverage_complete = bool(
        coverage["classes_complete"] and total > 0 and readout_count_matches)

    classes: List[Dict[str, Any]] = []
    for class_id in sorted(counts.keys()):
        count = int(counts[class_id])
        first_task = _first_task_for_class(class_id, task_offset)
        classes.append({
            "class_id": int(class_id),
            "first_task": int(first_task),
            "task_age": int(task) - int(first_task) if first_task >= 0 else None,
            "count": count,
            "correct": int(correct.get(class_id, 0)),
            "accuracy": float(correct.get(class_id, 0)) / float(max(count, 1)),
            "classes_in_readout": classes_in_readout,
        })
    return {
        "task": int(task),
        "is_normalization": bool(is_normalization),
        "covariance_shrink": 3,
        "norm_cov": bool(is_normalization),
        "audit_device": "cpu",
        "live_forward_used": False,
        "classes_in_readout": classes_in_readout,
        "readout_class_count_matches": bool(readout_count_matches),
        "expected_classes": coverage["expected_classes"],
        "observed_classes": coverage["observed_classes"],
        "missing_classes": coverage["missing_classes"],
        "extra_classes": coverage["extra_classes"],
        "class_task_order": coverage["class_task_order"],
        "class_task_order_valid": coverage["class_task_order_valid"],
        "coverage_complete": coverage_complete,
        "classes": classes,
        "num_samples": int(total),
        "correct": int(total_correct),
        "accuracy": float(total_correct) / float(max(total, 1)),
        "rng_restored": True,
        "parameters_unchanged": True,
        "buffers_unchanged": True,
    }


# ---------------------------------------------------------------------------
# diagnostic recorder
# ---------------------------------------------------------------------------
class H6Diagnostics(object):
    """Environment-gated recorder attached to one LEBT/H6 Appr instance."""

    def __init__(self, appr: Any = None, root: Optional[str] = None,
                 enabled: Optional[bool] = None,
                 run_identity: Optional[Mapping[str, Any]] = None):
        if root is None:
            root = os.environ.get(ENV_DIR, "").strip()
        self.appr = appr
        self.root: Optional[Path] = Path(root).resolve() if root else None
        self.enabled = bool(self.root) if enabled is None else bool(enabled and self.root)
        self.run_identity: Dict[str, Any] = dict(run_identity or {})
        if not self.run_identity:
            self.run_identity = self._load_run_identity()
        self._artifacts: Dict[str, Dict[str, Any]] = {}
        self._start_ops: Dict[int, Dict[str, Any]] = {}
        self._start_written: Dict[int, bool] = {}
        self._gaussian_pre: Dict[int, Dict[str, Any]] = {}
        self._gaussian_post: Dict[int, Dict[str, Any]] = {}
        self._gaussian_meta: Dict[int, Dict[str, Any]] = {}
        self._adapters_written: Dict[int, bool] = {}
        self._transport_adapters: Dict[int, torch.nn.Module] = {}
        self._adapter_names: Dict[int, List[str]] = {}
        self._capture_depth = 0
        self._capture_task = -1
        self._captured: List[torch.nn.Module] = []
        self._tasks_completed: List[int] = []
        self._primary_readout_written: set = set()
        self._primary_context: Optional[Dict[str, Any]] = None
        self._previous_new_hashes: Optional[Dict[str, Any]] = None
        if self.enabled:
            self.root.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(cls, appr: Any = None) -> "H6Diagnostics":
        return cls(appr=appr, root=os.environ.get(ENV_DIR, "").strip())

    # ---------------------------------------------------------------- identity
    def _load_run_identity(self) -> Dict[str, Any]:
        if self.root is None:
            return {}
        # root = <run_dir>/diag/h6_internal
        candidate = self.root.parent.parent / "run_identity.json"
        if not candidate.exists():
            return {}
        try:
            return dict(json.loads(candidate.read_text(encoding="utf-8")))
        except Exception:
            return {}

    # ---------------------------------------------------------------- artifacts
    def _relative(self, path: Path) -> str:
        if self.root is None:
            return str(path)
        try:
            return path.resolve().relative_to(self.root).as_posix()
        except Exception:
            return path.name

    def _register(self, path: Path, kind: str, metadata: Optional[Mapping[str, Any]] = None) -> None:
        if self.root is None or not self.enabled:
            return
        rel = self._relative(path)
        item = {
            "path": rel,
            "kind": str(kind),
            "bytes": int(path.stat().st_size),
            "sha256": _sha256_file(path),
        }
        if metadata:
            item["metadata"] = dict(metadata)
        self._artifacts[rel] = item

    def _write_json(self, path: Path, payload: Any, kind: str,
                    metadata: Optional[Mapping[str, Any]] = None) -> None:
        _write_json_file(path, payload)
        self._register(path, kind, metadata)

    def _write_npz(self, path: Path, arrays: Mapping[str, Any], kind: str,
                   metadata: Optional[Mapping[str, Any]] = None) -> None:
        save_npz_arrays(path, arrays)
        self._register(path, kind, metadata)

    def _write_manifest(self) -> None:
        if not self.enabled or self.root is None:
            return
        artifacts = [self._artifacts[key] for key in sorted(self._artifacts.keys())]
        payload = {
            "schema": SCHEMA,
            "run": {
                key: self.run_identity.get(key)
                for key in ("run_id", "protocol", "method", "seed", "commit",
                            "base_config_hash", "run_config_hash", "h6_profile",
                            "num_tasks", "classes_per_task", "created_utc", "stage")
                if key in self.run_identity
            },
            "diagnostic_dir": str(self.root),
            "tasks_completed": sorted(int(t) for t in self._tasks_completed),
            "artifact_count": len(artifacts),
            "artifacts": artifacts,
            "byte_sizes": {item["path"]: int(item["bytes"]) for item in artifacts},
            "sha256": {item["path"]: item["sha256"] for item in artifacts},
        }
        _write_json_file(self.root / "manifest.json", payload)

    # ---------------------------------------------------------------- capture
    def observe_built_mlp(self, module: torch.nn.Module) -> None:
        if not self.enabled:
            return
        if self._capture_depth > 0:
            self._captured.append(module)

    def begin_transport_adapter_capture(self, task: int) -> None:
        if not self.enabled:
            return
        if self._capture_depth != 0:
            raise RuntimeError("transport adapter capture is already active")
        self._capture_depth = 1
        self._capture_task = int(task)
        self._captured = []

    def end_transport_adapter_capture(self, task: int) -> Optional[torch.nn.Module]:
        if not self.enabled:
            return None
        if self._capture_depth != 1 or self._capture_task != int(task):
            raise RuntimeError("transport adapter capture is not active for this task")
        self._capture_depth = 0
        captured = list(self._captured)
        self._captured = []
        if len(captured) != 1:
            raise RuntimeError(
                "expected exactly one transport adapter, got %d" % len(captured))
        return captured[0]

    # ---------------------------------------------------------------- task start
    def on_task_start(self, task: int, appr: Any) -> None:
        if not self.enabled:
            return
        task = int(task)
        payload = _operator_arrays("start_", appr)
        # H6's subclass refreshes _apg_old_q after the LEBT pre_train hook
        # returns, so this pre_train P is not necessarily the operator used by
        # the first training batch.  Keep it explicitly labelled and finalize
        # start_apg_P at the first batch (see on_first_training_batch).
        _apg_p_to_pre_train(payload)
        payload.update(_apg_metadata("start_", appr, task, features=None))
        payload["start_apg_P_applied_first_batch"] = np.asarray(0, dtype=np.int64)
        payload["start_lebt_active"] = np.asarray(
            int(bool(getattr(appr, "lebt_active", False))), dtype=np.int64)
        payload["start_apg_present"] = np.asarray(
            int(getattr(appr, "_apg", None) is not None), dtype=np.int64)
        payload["start_apg_P_capture"] = np.asarray(0, dtype=np.int64)
        self._start_ops[task] = payload
        self._start_written[task] = False

    def on_first_training_batch(self, task: int, appr: Any,
                                features: Optional[torch.Tensor] = None) -> None:
        """Finalize the exact APG operator after H6 has refreshed its old basis.

        H6's subclass updates ``_apg_old_q`` after the allowed LEBT
        ``pre_train_process`` hook returns.  The first training batch is the
        earliest point where ``_current_operator()`` is the operator actually
        used for that task; at this point no APG update has happened yet.
        ``features`` is the tensor entering distill_bidirectional (the KD path),
        used only to mirror ``_route_features``' requires_grad guard.
        """
        if not self.enabled:
            return
        task = int(task)
        if task not in self._start_ops or self._start_written.get(task):
            return
        payload = dict(self._start_ops[task])
        payload.update(_operator_arrays("start_", appr))
        payload["start_apg_P_capture"] = np.asarray(1, dtype=np.int64)
        payload.update(_apg_metadata("start_", appr, task, features=features))
        payload["start_lebt_active"] = np.asarray(
            int(bool(getattr(appr, "lebt_active", False))), dtype=np.int64)
        payload["start_apg_present"] = np.asarray(
            int(getattr(appr, "_apg", None) is not None), dtype=np.int64)
        self._start_ops[task] = payload
        end_payload = {("end_" + key[len("start_"):] if key.startswith("start_") else key): _to_numpy(None)
                       for key in payload.keys()}
        # End arrays are placeholder empties until on_task_end rewrites the file.
        for name in ("lebt_P_A", "lebt_P_D", "lebt_U_old", "lebt_U_new",
                     "lebt_M_A", "lebt_M_D", "apg_K", "apg_P"):
            end_payload["end_" + name] = _to_numpy(None)
            end_payload["end_" + name + "_matrix_available"] = np.asarray(
                0, dtype=np.int64)
            end_payload["end_" + name + "_matrix_shape"] = np.empty(
                (0,), dtype=np.int64)
        end_payload["end_operator_audit_ok"] = np.asarray(0, dtype=np.int64)
        end_payload["end_apg_P_pre_train"] = _to_numpy(None)
        end_payload["end_apg_P_pre_train_matrix_available"] = np.asarray(
            0, dtype=np.int64)
        end_payload["end_apg_P_pre_train_matrix_shape"] = np.empty(
            (0,), dtype=np.int64)
        end_payload["end_lebt_active"] = np.asarray(-1, dtype=np.int64)
        end_payload["end_apg_present"] = np.asarray(-1, dtype=np.int64)
        combined = dict(payload)
        combined.update(end_payload)
        path = self.root / "state" / ("task_%02d_operators_start_end.npz" % task)
        applied = payload.get("start_apg_P_applied_first_batch", 0)
        if hasattr(applied, "item"):
            applied = applied.item()
        self._write_npz(path, combined, "operators_start_end",
                        {"capture": "start_at_first_training_batch",
                         "start_apg_P_pre_train": "stale_pre_refresh_diagnostic_only",
                         "start_apg_P_applied_first_batch": int(applied),
                         "operator_audit": "available_and_shape_per_matrix",
                         "operator_feature_dim": int(_feature_dim(appr)),
                         "start_operator_matrix_audit": _operator_audit_metadata(
                             combined, "start_"),
                         "end_operator_matrix_audit": _operator_audit_metadata(
                             combined, "end_")})
        self._start_written[task] = True
        self._write_manifest()

    # ---------------------------------------------------------------- transport
    def on_transport_pre(self, task: int, appr: Any) -> None:
        if not self.enabled:
            return
        task = int(task)
        old_n = int(appr.task_offset[task])
        size = int(getattr(appr, "S", 0) or 0)
        pre = {
            "pre_means": _to_numpy(
                appr.means[:old_n] if old_n > 0 else None, (old_n, size)),
            "pre_covs": _to_numpy(
                appr.covs[:old_n] if old_n > 0 else None, (old_n, size, size)),
            "pre_covs_raw": _to_numpy(
                appr.covs_raw[:old_n] if old_n > 0 else None, (old_n, size, size)),
        }
        self._gaussian_pre[task] = pre
        self._gaussian_meta[task] = {
            "old_class_count": int(old_n),
            "feature_dim": int(size),
            "transport_applied": 1,
        }

    def on_transport_post(self, task: int, appr: Any,
                          captured_adapter: Optional[torch.nn.Module]) -> None:
        if not self.enabled:
            return
        task = int(task)
        old_n = int(appr.task_offset[task])
        size = int(getattr(appr, "S", 0) or 0)
        pre = self._gaussian_pre.get(task, {
            "pre_means": _to_numpy(None, (old_n, size)),
            "pre_covs": _to_numpy(None, (old_n, size, size)),
            "pre_covs_raw": _to_numpy(None, (old_n, size, size)),
        })
        post = {
            "post_means": _to_numpy(
                appr.means[:old_n] if old_n > 0 else None, (old_n, size)),
            "post_covs": _to_numpy(
                appr.covs[:old_n] if old_n > 0 else None, (old_n, size, size)),
            "post_covs_raw": _to_numpy(
                appr.covs_raw[:old_n] if old_n > 0 else None, (old_n, size, size)),
        }
        self._gaussian_post[task] = post
        self._gaussian_meta[task] = {
            "old_class_count": int(old_n),
            "feature_dim": int(size),
            "transport_applied": 1,
        }
        payload = dict(pre)
        payload.update(post)
        payload["task_offset"] = np.asarray(appr.task_offset, dtype=np.int64)
        payload["transport_applied"] = np.asarray(1, dtype=np.int64)
        self._write_npz(
            self.root / "state" / ("task_%02d_gaussian_prepost.npz" % task),
            payload, "gaussian_prepost",
            {"pre_count": int(old_n), "post_count": int(old_n)})

        joint = getattr(appr, "adapter_module", None)
        arrays: Dict[str, Any] = {}
        names: List[str] = []
        if joint is not None:
            for name, value in joint.state_dict().items():
                key = "a_joint__" + str(name).replace(".", "__")
                arrays[key] = _to_numpy(value)
                names.append(str(name))
        if captured_adapter is not None:
            for name, value in captured_adapter.state_dict().items():
                key = "a_transport__" + str(name).replace(".", "__")
                arrays[key] = _to_numpy(value)
                if str(name) not in names:
                    names.append(str(name))
        arrays["a_joint_available"] = np.asarray(int(joint is not None), dtype=np.int64)
        arrays["a_transport_available"] = np.asarray(
            int(captured_adapter is not None), dtype=np.int64)
        arrays["transport_executed"] = np.asarray(1, dtype=np.int64)
        arrays["task_offset"] = np.asarray(appr.task_offset, dtype=np.int64)
        self._adapter_names[task] = sorted(names)
        self._write_npz(
            self.root / "state" / ("task_%02d_adapters.npz" % task),
            arrays, "adapters",
            {"parameter_names": sorted(names),
             "a_joint_available": bool(joint is not None),
             "a_transport_available": bool(captured_adapter is not None),
             "transport_executed": True})
        self._adapters_written[task] = True
        if captured_adapter is not None:
            self._transport_adapters[task] = captured_adapter
        self._write_manifest()

    # ---------------------------------------------------------------- task end
    def _write_operators_end(self, task: int, appr: Any) -> None:
        start = dict(self._start_ops.get(task, {}))
        if not start:
            start = _operator_arrays("start_", appr)
            _apg_p_to_pre_train(start)
            start.update(_apg_metadata("start_", appr, task, features=None))
            start["start_apg_P_applied_first_batch"] = np.asarray(0, dtype=np.int64)
            start["start_lebt_active"] = np.asarray(
                int(bool(getattr(appr, "lebt_active", False))), dtype=np.int64)
            start["start_apg_present"] = np.asarray(
                int(getattr(appr, "_apg", None) is not None), dtype=np.int64)
            start["start_apg_P_capture"] = np.asarray(0, dtype=np.int64)
        end = _operator_arrays("end_", appr)
        end.update(_apg_metadata("end_", appr, task, features=None))
        end["end_lebt_active"] = np.asarray(
            int(bool(getattr(appr, "lebt_active", False))), dtype=np.int64)
        end["end_apg_present"] = np.asarray(
            int(getattr(appr, "_apg", None) is not None), dtype=np.int64)
        payload = dict(start)
        payload.update(end)
        capture = payload.get("start_apg_P_capture", 0)
        if hasattr(capture, "item"):
            capture = capture.item()
        self._write_npz(
            self.root / "state" / ("task_%02d_operators_start_end.npz" % task),
            payload, "operators_start_end",
            {"start_apg_P_capture": int(capture),
             "operator_audit": "available_and_shape_per_matrix",
             "operator_feature_dim": int(_feature_dim(appr)),
             "start_operator_matrix_audit": _operator_audit_metadata(
                 payload, "start_"),
             "end_operator_matrix_audit": _operator_audit_metadata(
                 payload, "end_")})

    def _write_full_gaussians(self, task: int, appr: Any) -> None:
        size = int(getattr(appr, "S", 0) or 0)
        old_n = int(appr.task_offset[task])
        pre = self._gaussian_pre.get(task, {
            "pre_means": _to_numpy(None, (old_n, size)),
            "pre_covs": _to_numpy(None, (old_n, size, size)),
            "pre_covs_raw": _to_numpy(None, (old_n, size, size)),
        })
        post = self._gaussian_post.get(task, {
            "post_means": _to_numpy(None, (old_n, size)),
            "post_covs": _to_numpy(None, (old_n, size, size)),
            "post_covs_raw": _to_numpy(None, (old_n, size, size)),
        })
        payload = dict(pre)
        payload.update(post)
        payload["full_means"] = _to_numpy(appr.means)
        payload["full_covs"] = _to_numpy(appr.covs)
        payload["full_covs_raw"] = _to_numpy(appr.covs_raw)
        payload["task_offset"] = np.asarray(appr.task_offset, dtype=np.int64)
        payload["transport_applied"] = np.asarray(
            int(task in self._gaussian_post), dtype=np.int64)
        self._write_npz(
            self.root / "state" / ("task_%02d_gaussian_prepost.npz" % task),
            payload, "gaussian_prepost",
            {"old_class_count": int(old_n),
             "full_class_count": int(appr.means.shape[0]),
             "transport_applied": bool(task in self._gaussian_post)})

    def _write_joint_adapters(self, task: int, appr: Any) -> None:
        """Serialize A_joint even when no transport adaptation ran (task 0)."""
        joint = getattr(appr, "adapter_module", None)
        arrays: Dict[str, Any] = {}
        names: List[str] = []
        if joint is not None:
            for name, value in joint.state_dict().items():
                key = "a_joint__" + str(name).replace(".", "__")
                arrays[key] = _to_numpy(value)
                names.append(str(name))
        arrays["a_joint_available"] = np.asarray(int(joint is not None), dtype=np.int64)
        arrays["a_transport_available"] = np.asarray(0, dtype=np.int64)
        arrays["transport_executed"] = np.asarray(0, dtype=np.int64)
        arrays["task_offset"] = np.asarray(appr.task_offset, dtype=np.int64)
        self._adapter_names[task] = sorted(names)
        self._write_npz(
            self.root / "state" / ("task_%02d_adapters.npz" % task),
            arrays, "adapters",
            {"parameter_names": sorted(names),
             "a_joint_available": bool(joint is not None),
             "a_transport_available": False,
             "transport_executed": False})
        self._adapters_written[task] = True

    def _write_backbone_hashes(self, task: int, appr: Any) -> None:
        old_model = getattr(appr, "old_model", None)
        model = getattr(appr, "model", None)
        if model is None:
            return
        old_hashes = module_state_hashes(old_model) if old_model is not None else None
        new_hashes = module_state_hashes(model)
        chain_ok = True
        if old_hashes is not None and self._previous_new_hashes is not None:
            chain_ok = (old_hashes.get("whole") == self._previous_new_hashes.get("whole"))
            if not chain_ok:
                raise RuntimeError(
                    "backbone hash chain broke at task %d: old_model != previous new model"
                    % int(task))
        payload = {
            "task": int(task),
            "old_model": old_hashes,
            "model": new_hashes,
            "previous_new_whole_sha256": (
                self._previous_new_hashes.get("whole")
                if self._previous_new_hashes is not None else None),
            "current_old_whole_sha256": (
                old_hashes.get("whole") if old_hashes is not None else None),
            "current_new_whole_sha256": new_hashes.get("whole"),
            "chain_ok": bool(chain_ok),
        }
        self._write_json(
            self.root / "identity" / ("task_%02d_backbone_hashes.json" % task),
            payload, "backbone_hashes")
        self._previous_new_hashes = new_hashes

    def on_task_end(self, task: int, appr: Any) -> None:
        if not self.enabled:
            return
        task = int(task)
        self._write_full_gaussians(task, appr)
        if not self._adapters_written.get(task):
            if task > 0 and str(getattr(appr, "adaptation_strategy", "none")) != "none":
                raise RuntimeError(
                    "task %d has adaptation_strategy=%s but no transport adapter artifact"
                    % (task, getattr(appr, "adaptation_strategy", "none")))
            self._write_joint_adapters(task, appr)
        self._write_operators_end(task, appr)
        self._write_backbone_hashes(task, appr)

        adapter = self._transport_adapters.get(task)
        support = run_support_audit(
            task=task,
            model=getattr(appr, "model", None),
            old_model=getattr(appr, "old_model", None),
            adapter=adapter,
            lebt_controller=getattr(appr, "_lebt", None),
            lebt_active=bool(getattr(appr, "lebt_active", False)),
            val_loaders=list(getattr(appr, "val_data_loaders", [])),
            task_offset=list(getattr(appr, "task_offset", [])),
        )
        self._write_json(
            self.root / "support" / ("task_%02d_class_conditional.json" % task),
            support, "class_conditional",
            {"adapter_available": bool(adapter is not None),
             "lebt_active": bool(getattr(appr, "lebt_active", False)),
             "coverage_complete": support.get("coverage_complete")})
        if support.get("coverage_complete") is False:
            raise RuntimeError(
                "support audit class coverage incomplete at task %d: missing=%s extra=%s"
                % (task, support.get("missing_classes"), support.get("extra_classes")))

        readout = run_readout_audit(
            task=task,
            model=getattr(appr, "model", None),
            means=getattr(appr, "means", None),
            covs=getattr(appr, "covs", None),
            shrink_cov=_cpu_shrink_cov,
            symmetrize=_cpu_symmetrize,
            norm_cov=_cpu_norm_cov,
            is_normalization=bool(getattr(appr, "is_normalization", False)),
            val_loaders=list(getattr(appr, "val_data_loaders", [])),
            task_offset=list(getattr(appr, "task_offset", [])),
        )
        self._write_json(
            self.root / "readout" / ("task_%02d_per_class.json" % task),
            readout, "per_class_readout",
            {"classes_in_readout": int(readout.get("classes_in_readout", 0)),
             "coverage_complete": readout.get("coverage_complete")})
        if readout.get("coverage_complete") is False:
            raise RuntimeError(
                "readout audit class coverage incomplete at task %d: missing=%s extra=%s"
                % (task, readout.get("missing_classes"), readout.get("extra_classes")))

        if task not in self._tasks_completed:
            self._tasks_completed.append(task)
        self._transport_adapters.pop(task, None)
        self._write_manifest()

    def finalize(self) -> None:
        if self.enabled:
            self._write_manifest()


    @contextlib.contextmanager
    def primary_readout_context(self, outer_task: int, eval_task: int,
                                split: str = "test"):
        """Set the diagnostics-only context for one test-evaluation call.

        The context is deliberately narrow: it identifies the outer training
        boundary, the evaluated task, and the evaluation split.  It is inert
        when diagnostics are disabled and is always cleared by the caller's
        ``finally`` (via context-manager exit).
        """
        if not self.enabled:
            yield
            return
        outer_task = int(outer_task)
        eval_task = int(eval_task)
        split = str(split)
        if split != "test":
            raise RuntimeError("primary readout context requires split='test'")
        if outer_task < 0 or eval_task < 0 or eval_task > outer_task:
            raise RuntimeError(
                "primary readout context requires 0 <= eval_task <= outer_task")
        if self._primary_context is not None:
            raise RuntimeError("primary readout context is already active")
        self._primary_context = {
            "outer_task": outer_task,
            "eval_task": eval_task,
            "split": split,
        }
        try:
            yield
        finally:
            self._primary_context = None

    def get_primary_context(self) -> Optional[Dict[str, Any]]:
        return None if self._primary_context is None else dict(self._primary_context)

    def record_primary_readout(self, class_counts: Sequence[int],
                               class_correct: Sequence[int],
                               metadata: Optional[Mapping[str, Any]] = None) -> None:
        """Persist one evaluated-task test readout for the active context.

        This is deliberately a metric tap: it consumes predictions already
        produced by _evaluate_raw_gate and performs no additional model
        forward, score computation, RNG use, or parameter mutation.

        The artifact key is (outer_task, eval_task, split).  For an evaluated
        task ``u``, only classes in ``task_offset[u]:task_offset[u + 1]`` may
        have nonzero counts; all other seen classes must be zero.
        """
        if not self.enabled or self.root is None:
            return
        context = self._primary_context
        if context is None:
            raise RuntimeError("primary readout context is not active")

        outer_task = int(context["outer_task"])
        eval_task = int(context["eval_task"])
        split = str(context["split"])
        if split != "test":
            raise RuntimeError("primary readout context requires split='test'")
        if outer_task < 0 or eval_task < 0 or eval_task > outer_task:
            raise RuntimeError("primary readout context is invalid")

        counts = [int(value) for value in class_counts]
        correct = [int(value) for value in class_correct]
        if len(counts) != len(correct) or not counts:
            raise RuntimeError("primary readout count/correct vectors are malformed")
        if any(value < 0 for value in counts + correct):
            raise RuntimeError("primary readout counts cannot be negative")
        if any(hit > count for hit, count in zip(correct, counts)):
            raise RuntimeError("primary readout correct count exceeds class count")

        offsets = list(getattr(self.appr, "task_offset", [])) if self.appr is not None else []
        if eval_task + 1 >= len(offsets):
            raise RuntimeError("primary readout task_offset is missing evaluated task interval")
        start = int(offsets[eval_task])
        end = int(offsets[eval_task + 1])
        if start < 0 or end <= start or end > len(counts):
            raise RuntimeError("primary readout evaluated task interval is invalid")

        for class_id, count in enumerate(counts):
            if start <= class_id < end:
                if count <= 0:
                    raise RuntimeError(
                        "primary readout has missing evaluated class %d" % class_id)
            elif count != 0:
                raise RuntimeError(
                    "primary readout has nonzero count outside evaluated task at class %d"
                    % class_id)
        for class_id in range(start, end):
            if correct[class_id] > counts[class_id]:
                raise RuntimeError("primary readout correct count exceeds evaluated class count")

        key = (outer_task, eval_task, split)
        if key in self._primary_readout_written:
            raise RuntimeError(
                "primary readout was recorded more than once for tuple %r" % (key,))

        classes = []
        for class_id in range(start, end):
            first_task = _first_task_for_class(class_id, offsets) if offsets else -1
            count = int(counts[class_id])
            hit = int(correct[class_id])
            classes.append({
                "class_id": int(class_id),
                "first_task": int(first_task),
                "task_age": int(outer_task - first_task) if first_task >= 0 else None,
                "count": count,
                "correct": hit,
                "accuracy": float(hit) / float(count),
            })
        total = int(sum(counts[start:end]))
        hits = int(sum(correct[start:end]))
        payload = {
            "schema": "h6_primary_readout_v2",
            "outer_task": int(outer_task),
            "eval_task": int(eval_task),
            "split": split,
            "readout": "H6_primary_raw_mahalanobis_ca_gate",
            "score_definition": "logit_c = -ca_gate_c * raw_feature_mahalanobis_d2; optional early-task hybrid is applied exactly as in Appr._evaluate_raw_gate",
            "capture": "same_live_eval_predictions_no_additional_forward",
            "audit_device": "existing_eval_path",
            "additional_forward": False,
            "classes_in_readout": int(end - start),
            "classes": classes,
            "num_samples": total,
            "correct": hits,
            "accuracy": float(hits) / float(max(total, 1)),
            "metadata": dict(metadata or {}),
        }
        path = (self.root / "primary_readout" /
                ("boundary_%02d" % outer_task) /
                ("eval_task_%02d_%s.json" % (eval_task, split)))
        self._write_json(path, payload, "h6_primary_per_eval_task_readout",
                         {"outer_task": int(outer_task),
                          "eval_task": int(eval_task),
                          "split": split,
                          "classes_in_readout": int(end - start),
                          "capture": "same_eval_predictions"})
        self._primary_readout_written.add(key)
        self._write_manifest()
