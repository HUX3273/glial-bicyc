#!/usr/bin/env python3
"""Pure audit helpers for FSCCL-76.

This module deliberately contains no training loop and no H6 math.  It is safe
to unit-test on CPU and is imported by the protocol runner.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Iterable, Mapping

import numpy as np

EXPECTED_H6_HASH = "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287"
EXPECTED_PHASE20_HASH = "a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4"
H6_KEYS = (
    "GLIA_APG_BLEND",
    "GLIA_APG_FREE_GAIN",
    "GLIA_APG_OLD_K",
    "GLIA_APG_OLD_MIX",
    "GLIA_APG_OLD_PROJ",
    "GLIA_APG_REFRESH",
    "GLIA_APG_START_TASK",
    "GLIA_APG_TOPK",
    "GLIA_EVAL_PRIMARY",
    "GLIA_GLIAL",
    "GLIA_LAMBDA_BI",
    "GLIA_LEBT_BRIDGE_D",
    "GLIA_LEBT_CA_WIDTH",
    "GLIA_LEBT_FLOOR_A",
    "GLIA_LEBT_FLOOR_D",
    "GLIA_LEBT_K",
    "GLIA_LEBT_LAA",
    "GLIA_LEBT_LAMBDA_TASK_SCALES",
    "GLIA_LEBT_N",
    "GLIA_LEBT_OV_WIDTH",
    "GLIA_LEBT_SEED",
    "GLIA_LEBT_SHARED",
    "GLIA_LEBT_SHUFFLE",
    "GLIA_LEBT_START_TASK",
    "GLIA_LEBT_TAU",
    "GLIA_TCTC_GEOM",
    "GLIA_VAR",
)


def utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_file(path: str | Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def config_hash(cfg: Mapping[str, Any]) -> str:
    payload = json.dumps(dict(cfg), sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def load_json(path: str | Path) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: str | Path, obj: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def append_jsonl(path: str | Path, obj: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, sort_keys=True, ensure_ascii=False) + "\n")


def task_slices(flat_order: Iterable[int], num_tasks: int, classes_per_task: int) -> list[list[int]]:
    order = [int(x) for x in flat_order]
    if len(order) != num_tasks * classes_per_task:
        raise ValueError(
            f"class order length {len(order)} != {num_tasks}×{classes_per_task}")
    if sorted(order) != list(range(100)):
        raise ValueError("class order is not a permutation of 0..99")
    return [order[i * classes_per_task:(i + 1) * classes_per_task]
            for i in range(num_tasks)]


def validate_protocol(protocol: Mapping[str, Any]) -> dict[str, Any]:
    num_tasks = int(protocol["num_tasks"])
    classes = int(protocol["classes_per_task"])
    order = [int(x) for x in protocol["flat_order"]]
    expected_sha = str(protocol["flat_order_csv_sha256"])
    actual_sha = hashlib.sha256(",".join(str(x) for x in order).encode()).hexdigest()
    if actual_sha != expected_sha:
        raise ValueError(
            f"flat_order_csv_sha256 mismatch: {actual_sha} != {expected_sha}")
    slices = task_slices(order, num_tasks, classes)
    declared = [[int(y) for y in x] for x in protocol["task_order"]]
    if declared != slices:
        raise ValueError("task_order does not match flat_order slices")
    if "nc_first_task" in protocol and int(protocol["nc_first_task"]) != classes:
        raise ValueError("nc_first_task != classes_per_task")
    if num_tasks * classes != 100:
        raise ValueError(f"num_tasks×classes_per_task={num_tasks * classes} != 100")
    return {
        "num_tasks": num_tasks,
        "classes_per_task": classes,
        "flat_order": order,
        "task_order": slices,
        "flat_order_csv_sha256": actual_sha,
        "n_classes": len(set(order)),
    }


def matrix_metrics(matrix: Any, *, scale: float = 1.0) -> dict[str, Any]:
    a = np.asarray(matrix, dtype=np.float64) * float(scale)
    if a.ndim != 2 or a.shape[0] != a.shape[1]:
        raise ValueError(f"acc_tag must be square, got {a.shape}")
    t = a.shape[0]
    if t < 2:
        raise ValueError(f"acc_tag needs at least 2 tasks, got {t}")
    if not np.allclose(np.triu(a, 1), 0.0, atol=1e-9):
        raise ValueError("acc_tag upper triangle is not zero; task matrix is not causal")
    diag = np.diag(a)
    final = a[-1, :]
    forget_task = np.array([np.max(a[:i + 1, i]) - a[-1, i] for i in range(t)])
    out = {
        "T": int(t),
        "A_last": float(np.mean(final)),
        "A_inc": float(np.mean(diag)),
        "F_last": float(np.mean(forget_task)),
        "F_old": float(np.mean(forget_task[:-1])),
        "forget_task": [float(x) for x in forget_task],
        "mean_final": [float(x) for x in final],
        "mean_diag": [float(x) for x in diag],
        "matrix": [[float(x) for x in row] for row in a],
        "upper_triangle_zero": True,
    }
    if t == 10:
        out["F10"] = out["F_last"]
        out["F9"] = out["F_old"]
    if t == 20:
        out["F20"] = out["F_last"]
        out["F19"] = out["F_old"]
    return out


def env_snapshot(prefixes: tuple[str, ...] = ("GLIA_",), extra: Mapping[str, str] | None = None) -> dict[str, str]:
    out = {k: v for k, v in os.environ.items() if any(k.startswith(p) for p in prefixes)}
    if extra:
        out.update({str(k): str(v) for k, v in extra.items()})
    return out


def filter_h6(cfg: Mapping[str, Any]) -> dict[str, str]:
    return {k: str(cfg[k]) for k in H6_KEYS if k in cfg}


def assert_h6_profile(cfg: Mapping[str, Any], expected_hash: str, name: str) -> None:
    got = filter_h6(cfg)
    if len(got) != len(H6_KEYS):
        missing = sorted(set(H6_KEYS) - set(got))
        raise ValueError(f"{name}: missing H6 fields: {missing}")
    h = config_hash(got)
    if h != expected_hash:
        raise ValueError(f"{name}: config hash {h} != expected {expected_hash}")


def phase20_from_h6(h6: Mapping[str, Any]) -> dict[str, str]:
    cfg = filter_h6(h6)
    cfg["GLIA_LEBT_START_TASK"] = "10"
    cfg["GLIA_APG_START_TASK"] = "12"
    cfg["GLIA_LEBT_LAMBDA_TASK_SCALES"] = ",".join(["1.0"] * 20)
    return cfg


def assert_phase20(cfg: Mapping[str, Any]) -> None:
    assert_h6_profile(cfg, EXPECTED_PHASE20_HASH, "H6-EFF-PHASE20")
    if int(cfg["GLIA_LEBT_START_TASK"]) != 10:
        raise ValueError("phase20 LEBT start != 10")
    if int(cfg["GLIA_APG_START_TASK"]) != 12:
        raise ValueError("phase20 APG start != 12")
    scales = str(cfg["GLIA_LEBT_LAMBDA_TASK_SCALES"]).split(",")
    if len(scales) != 20 or any(float(x) != 1.0 for x in scales):
        raise ValueError("phase20 scales must be 20 × 1.0")


def task_proj_value(environ: Mapping[str, str] | None = None) -> float:
    env = os.environ if environ is None else environ
    raw = str(env.get("GLIA_APG_TASK_PROJ", "0") or "0").strip()
    if raw == "":
        return 0.0
    value = float(raw)
    if value < 0.0:
        raise ValueError(f"GLIA_APG_TASK_PROJ must be >= 0, got {value}")
    return value


def assert_task_proj_disabled(stage: str = "preflight", environ: Mapping[str, str] | None = None) -> None:
    value = task_proj_value(environ)
    if value != 0.0:
        raise ValueError(f"{stage}: GLIA_APG_TASK_PROJ={value} must be 0 for FSCCL-76")



def _shape(x: Any) -> list[int]:
    if x is None:
        return []
    if hasattr(x, "shape"):
        return [int(v) for v in tuple(x.shape)]
    try:
        return [int(len(x))]
    except Exception:
        return []


def _as_list(x: Any) -> list[Any]:
    if x is None:
        return []
    if hasattr(x, "detach"):
        x = x.detach().cpu()
    if hasattr(x, "tolist"):
        return list(x.tolist())
    return list(x)


def audit_task_state(
    appr: Any,
    t: int,
    trn_loader: Any,
    *,
    expected_classes: list[int],
    num_tasks: int,
    classes_per_task: int,
    feature_dim: int = 64,
    expect_class_ca: bool = False,
) -> dict[str, Any]:
    """Audit task boundary, class indices, prototypes and adapter dimension.

    The official BiCyC ``Appr`` owns its own ResNet and *not* the framework
    ``LLL_Net``; therefore ``model.heads``/``model.task_cls`` are not valid
    task-boundary evidence here.  The authoritative task boundary is
    ``appr.task_offset`` + ``appr.classes_in_tasks`` plus the dataset's
    global ``class_indices`` slice and local labels.

    Returns a record.  Non-empty ``errors`` must abort the run.
    """
    errors: list[str] = []
    ds = getattr(trn_loader, "dataset", None)
    global_classes = _as_list(getattr(ds, "class_indices", []))
    global_classes = [int(x) for x in global_classes]
    if len(global_classes) != 100:
        errors.append(f"dataset.class_indices length {len(global_classes)} != 100")

    appr_offsets = _as_list(getattr(appr, "task_offset", []))
    classes_in_tasks = _as_list(getattr(appr, "classes_in_tasks", []))
    n_existing = int(t)
    expected_offsets = [i * classes_per_task for i in range(n_existing + 1)]
    expected_task_cls = [classes_per_task] * n_existing
    if [int(x) for x in appr_offsets] != expected_offsets:
        errors.append(f"appr.task_offset mismatch: {appr_offsets} != {expected_offsets}")
    if [int(x) for x in classes_in_tasks] != expected_task_cls:
        errors.append(f"appr.classes_in_tasks mismatch: {classes_in_tasks} != {expected_task_cls}")
    offset = int(appr_offsets[t]) if len(appr_offsets) > t else int(t) * classes_per_task

    # Official BiCyC's MemoryDataset keeps labels in *global order index*
    # space (0..99); ``Appr.train_loop`` subtracts ``task_offset[t]``.
    local_labels = sorted(set(int(x) for x in _as_list(getattr(ds, "labels", []))))
    expected_local = list(range(offset, offset + classes_per_task))
    if local_labels != expected_local:
        errors.append(f"dataset global-order labels mismatch: {local_labels} != {expected_local}")

    actual_classes = global_classes[offset:offset + classes_per_task]
    if actual_classes != [int(x) for x in expected_classes]:
        errors.append(
            f"global class slice mismatch at offset {offset}: {actual_classes} != {expected_classes}")

    s = int(getattr(appr, "S", -1))
    if s != feature_dim:
        errors.append(f"appr.S {s} != {feature_dim}")
    ca = getattr(appr, "class_ca_states", None)
    ca_shape = _shape(ca)
    if expect_class_ca:
        if ca_shape != [100]:
            errors.append(f"class_ca_states shape {ca_shape} != [100]")
    means_shape = _shape(getattr(appr, "means", None))
    covs_shape = _shape(getattr(appr, "covs", None))
    expected_old = n_existing * classes_per_task
    if means_shape and means_shape[0] != expected_old:
        errors.append(f"prototype means rows {means_shape[0]} != {expected_old} before task {t}")
    if means_shape and len(means_shape) > 1 and means_shape[1] != feature_dim:
        errors.append(f"prototype means feature dim {means_shape[1]} != {feature_dim}")
    if covs_shape and covs_shape[0] != expected_old:
        errors.append(f"prototype covs rows {covs_shape[0]} != {expected_old} before task {t}")

    return {
        "event": "task_pre",
        "task": int(t),
        "expected_classes_global": [int(x) for x in expected_classes],
        "actual_classes_global": actual_classes,
        "dataset_global_order_head": global_classes[:10],
        "dataset_local_labels": local_labels,
        "appr_task_offset": [int(x) for x in appr_offsets],
        "classes_in_tasks": [int(x) for x in classes_in_tasks],
        "S": s,
        "class_ca_states_shape": ca_shape,
        "means_shape": means_shape,
        "covs_shape": covs_shape,
        "num_tasks_declared": int(num_tasks),
        "classes_per_task_declared": int(classes_per_task),
        "errors": errors,
    }


def audit_task_post(
    appr: Any,
    t: int,
    *,
    num_tasks: int,
    classes_per_task: int,
    feature_dim: int = 64,
) -> dict[str, Any]:
    errors: list[str] = []
    appr_offsets = _as_list(getattr(appr, "task_offset", []))
    classes_in_tasks = _as_list(getattr(appr, "classes_in_tasks", []))
    expected_offsets = [i * classes_per_task for i in range(t + 2)]
    if [int(x) for x in appr_offsets] != expected_offsets:
        errors.append(f"post appr.task_offset mismatch: {appr_offsets} != {expected_offsets}")
    if len(classes_in_tasks) != t + 1 or [int(x) for x in classes_in_tasks] != [classes_per_task] * (t + 1):
        errors.append(f"post classes_in_tasks mismatch: {classes_in_tasks}")
    means_shape = _shape(getattr(appr, "means", None))
    covs_shape = _shape(getattr(appr, "covs", None))
    expected_rows = (t + 1) * classes_per_task
    if means_shape and means_shape[0] != expected_rows:
        errors.append(f"post prototype means rows {means_shape[0]} != {expected_rows}")
    if means_shape and len(means_shape) > 1 and means_shape[1] != feature_dim:
        errors.append(f"post means feature dim {means_shape[1]} != {feature_dim}")
    if covs_shape and covs_shape[0] != expected_rows:
        errors.append(f"post prototype covs rows {covs_shape[0]} != {expected_rows}")
    if t + 1 > num_tasks:
        errors.append(f"task {t} exceeds num_tasks {num_tasks}")
    return {
        "event": "task_post",
        "task": int(t),
        "appr_task_offset": [int(x) for x in appr_offsets],
        "classes_in_tasks": [int(x) for x in classes_in_tasks],
        "means_shape": means_shape,
        "covs_shape": covs_shape,
        "errors": errors,
    }


def compare_configs(
    expected: Mapping[str, Any],
    observed: Mapping[str, Any],
    keys: Iterable[str] | None = None,
) -> list[str]:
    keys = list(keys) if keys is not None else sorted(set(expected) & set(observed))
    errors = []
    for key in keys:
        if str(expected[key]) != str(observed.get(key)):
            errors.append(f"{key}: {observed.get(key)!r} != {expected[key]!r}")
    return errors
