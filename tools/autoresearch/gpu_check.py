#!/usr/bin/env python3
"""Minimal GPU idle / memory / disk check for Host Executor experiment queueing.

Deliberately NOT a GPU lease service and NOT a resource pool:
  * stateless queries via nvidia-smi + local disk usage;
  * lifecycle (Host Executor) alone decides whether to launch or queue based on
    its own running-experiment records and the live device state;
  * Workers never call this module to manage experiments themselves.
"""
from __future__ import annotations

import csv
import io
import shutil
import subprocess

NO_WINDOW = 0x08000000 if __import__("os").name == "nt" else 0

DEFAULT_POLICY = {
    "enabled": False,
    "max_running_experiments": 2,
    "one_experiment_per_gpu": True,
    "gpu_idle_memory_mib_max": 800,
    "gpu_idle_util_percent_max": 10,
    "min_disk_free_gb": 20,
    "retry_poll_seconds": 20,
}


def merged_policy(cfg=None):
    out = dict(DEFAULT_POLICY)
    out.update((cfg or {}).get("gpu_policy") or {})
    return out


def _default_run(cmd, timeout):
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=timeout, creationflags=NO_WINDOW)
    return int(p.returncode), (p.stdout or b"").decode("utf-8", errors="replace"), \
        (p.stderr or b"").decode("utf-8", errors="replace")


def query_gpus(run_cmd=None, timeout=10):
    run = run_cmd or _default_run
    try:
        rc, out, err = run(
            ["nvidia-smi", "--query-gpu=index,uuid,name,memory.used,memory.total,utilization.gpu",
             "--format=csv,noheader,nounits"], timeout)
    except Exception as exc:
        return {"ok": False, "gpus": [], "error": repr(exc)}
    if rc != 0:
        return {"ok": False, "gpus": [], "error": (err or out)[:300]}
    gpus = []
    for row in csv.reader(io.StringIO(out)):
        if not row or len(row) < 6:
            continue
        try:
            gpus.append({
                "index": int(row[0].strip()),
                "uuid": row[1].strip(),
                "name": row[2].strip(),
                "memory_used_mib": float(row[3].strip()),
                "memory_total_mib": float(row[4].strip()),
                "util_percent": float(row[5].strip()),
            })
        except Exception:
            continue
    return {"ok": True, "gpus": gpus}


def query_compute_apps(run_cmd=None, timeout=10):
    run = run_cmd or _default_run
    try:
        rc, out, err = run(
            ["nvidia-smi", "--query-compute-apps=pid,gpu_uuid,used_memory",
             "--format=csv,noheader,nounits"], timeout)
    except Exception as exc:
        return {"ok": False, "apps": [], "error": repr(exc)}
    text = out or ""
    if "No running processes found" in text:
        return {"ok": True, "apps": []}
    if rc != 0:
        return {"ok": False, "apps": [], "error": (err or text)[:300]}
    apps = []
    for row in csv.reader(io.StringIO(text)):
        if not row or len(row) < 2:
            continue
        try:
            apps.append({"pid": int(row[0].strip()), "gpu_uuid": row[1].strip(),
                         "used_memory_mib": (float(row[2].strip()) if len(row) > 2 and row[2].strip() else None)})
        except Exception:
            continue
    return {"ok": True, "apps": apps}


def disk_free_gb(path):
    u = shutil.disk_usage(str(path))
    return float(u.free) / (1024.0 ** 3)


def active_gpu_experiments(state):
    """Count currently active (launched, non-terminal) experiments in Controller state."""
    out = []
    for rec in (state.get("experiments") or {}).values():
        if not isinstance(rec, dict):
            continue
        if rec.get("state") in ("PROCESS_STARTED", "RUNNING"):
            out.append(rec)
    return out


def evaluate_capacity(state, policy=None, disk_path=".", run_cmd=None, disk_free_fn=None):
    """Decide launch vs queue from live GPU/disk state + Controller's own records.

    Returns {'allow_launch': bool, 'reason': str, ...}.  Never allocates a lease
    or mutates state; only lifecycle calls it on its single main thread.
    """
    pol = merged_policy({"gpu_policy": policy} if policy is not None else None)
    dfn = disk_free_fn or disk_free_gb
    try:
        free_gb = float(dfn(disk_path))
    except Exception as exc:
        return {"allow_launch": False, "reason": "disk_probe_failed", "detail": repr(exc)}
    if free_gb < float(pol["min_disk_free_gb"]):
        return {"allow_launch": False, "reason": "disk_headroom_low", "disk_free_gb": free_gb,
                "min_disk_free_gb": pol["min_disk_free_gb"]}
    running = active_gpu_experiments(state)
    if len(running) >= int(pol["max_running_experiments"]):
        return {"allow_launch": False, "reason": "max_running_experiments_reached",
                "running_count": len(running), "max_running": int(pol["max_running_experiments"]),
                "disk_free_gb": free_gb}
    gq = query_gpus(run_cmd=run_cmd)
    if not gq.get("ok") or not gq.get("gpus"):
        return {"allow_launch": False, "reason": "gpu_probe_unavailable",
                "detail": gq.get("error") or "no_gpus", "disk_free_gb": free_gb}
    cq = query_compute_apps(run_cmd=run_cmd)
    if not cq.get("ok"):
        # Cannot verify existing GPU processes -> fail closed, do not stack blindly.
        return {"allow_launch": False, "reason": "gpu_process_probe_unavailable",
                "detail": cq.get("error"), "disk_free_gb": free_gb}
    used_uuids = {r.get("assigned_gpu_uuid") for r in running if r.get("assigned_gpu_uuid")}
    apps_by_uuid = {}
    for a in cq["apps"]:
        apps_by_uuid.setdefault(a["gpu_uuid"], []).append(a)
    candidates = []
    for g in gq["gpus"]:
        if float(g["memory_used_mib"]) > float(pol["gpu_idle_memory_mib_max"]):
            continue
        if float(g["util_percent"]) > float(pol["gpu_idle_util_percent_max"]):
            continue
        if apps_by_uuid.get(g["uuid"]):
            continue  # compute process present even if memory momentarily low
        if pol.get("one_experiment_per_gpu", True) and g["uuid"] in used_uuids:
            continue
        candidates.append(g)
    candidates.sort(key=lambda g: (g["memory_used_mib"], g["util_percent"], g["index"]))
    if not candidates:
        return {"allow_launch": False, "reason": "no_idle_gpu_available",
                "disk_free_gb": free_gb, "running_count": len(running)}
    chosen = candidates[0]
    return {"allow_launch": True, "reason": "gpu_idle", "gpu": dict(chosen),
            "disk_free_gb": free_gb, "running_count": len(running)}
