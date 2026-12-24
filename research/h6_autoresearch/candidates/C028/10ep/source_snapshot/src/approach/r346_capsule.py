# -*- coding: utf-8 -*-
"""R346 opt-in boundary capsule writer (diagnostic sidecar only).

Default-off. When GLIA_H6_CAPSULE_DIR is unset, begin_capture() returns None
and no capture code allocates tensors or touches RNG/training state.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

import torch

ENV_DIR = "GLIA_H6_CAPSULE_DIR"
FORMAT_VERSION = "r346-boundary-capsule-v1"


def enabled() -> bool:
    return bool(str(os.environ.get(ENV_DIR, "") or "").strip())


def begin_capture(appr, task: int):
    """Return a mutable staging dict, or None when capture is disabled."""
    if not enabled():
        return None
    cap = {
        "task": int(task),
        "tensors": {},
        "meta": {
            "format_version": FORMAT_VERSION,
            "task": int(task),
            "variant": str(os.environ.get("GLIA_H6_VARIANT", "legacy")),
            "seed": int(os.environ.get("GLIA_H6_RUN_SEED", "0") or 0),
            "python_hash_seed": int(os.environ.get("PYTHONHASHSEED", "0") or 0),
            "nepochs": int(getattr(appr, "nepochs", 0)),
        },
        "pair_count": 0,
    }
    if getattr(appr, "covs_inverted", None) is not None:
        cap["tensors"]["pre_covs_inverted"] = appr.covs_inverted.detach().to(
            "cpu", dtype=torch.float32).clone()
    if getattr(appr, "class_ca_states", None) is not None:
        cap["tensors"]["pre_class_ca_states"] = appr.class_ca_states.detach().to(
            "cpu", dtype=torch.float32).clone()
    try:
        cap["meta"]["source_commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            text=True).strip()
    except Exception:
        cap["meta"]["source_commit"] = ""
    return cap


def capture_pair(cap, z_old, z_new, targets):
    """Detach-copy paired features from the EXISTING adapter epoch. No RNG/forward."""
    if cap is None:
        return
    with torch.no_grad():
        old = z_old.detach().to("cpu", dtype=torch.float32).clone()
        new = z_new.detach().to("cpu", dtype=torch.float32).clone()
        y = targets.detach().to("cpu", dtype=torch.long).clone()
    cap["tensors"].setdefault("z_old_pairs", []).append(old)
    cap["tensors"].setdefault("z_new_pairs", []).append(new)
    cap["tensors"].setdefault("pair_labels", []).append(y)
    cap["pair_count"] += int(y.numel())


def finish_capture(appr, cap):
    """Write one immutable capsule from the staged tensors; never abort training."""
    if cap is None:
        return None
    try:
        root = Path(str(os.environ.get(ENV_DIR, "")).strip())
        d = root / f"task{int(cap['task']):02d}"
        d.mkdir(parents=True, exist_ok=True)
        tensors = dict(cap["tensors"])
        # v2 semantic schema: pre-adaptation tensors are never overwritten.
        if "old_means" in tensors:
            tensors["pre_adapt_means"] = tensors["old_means"]
            tensors["pre_adapt_covs"] = tensors["old_covs"]
        tensors["post_task_means"] = appr.means.detach().to("cpu", dtype=torch.float32).clone()
        tensors["post_task_covs"] = appr.covs.detach().to("cpu", dtype=torch.float32).clone()
        tensors["post_covs_inverted"] = appr.covs_inverted.detach().to("cpu", dtype=torch.float32).clone()
        tensors["post_class_ca_states"] = appr.class_ca_states.detach().to("cpu", dtype=torch.float32).clone()
        tensors["covs_inverted"] = tensors["post_covs_inverted"]  # backward-compatible alias
        tensors["class_ca_states"] = tensors["post_class_ca_states"]
        tensors["task_offset"] = torch.tensor(list(appr.task_offset), dtype=torch.long)
        tensors["classes_in_tasks"] = torch.tensor(list(appr.classes_in_tasks), dtype=torch.long)
        if "z_old_pairs" in tensors:
            tensors["z_old_pairs"] = torch.cat(tensors["z_old_pairs"], 0)
            tensors["z_new_pairs"] = torch.cat(tensors["z_new_pairs"], 0)
            tensors["pair_labels"] = torch.cat(tensors["pair_labels"], 0)

        meta = dict(cap["meta"])
        n_tasks = int(len(appr.task_offset) - 1)
        meta.update({
            "n_tasks": n_tasks,
            "protocol": "P0" if n_tasks == 10 else "P3" if n_tasks == 20 else "UNKNOWN",
            "n_seen_classes": int(appr.means.shape[0]),
            "paired_feature_count": int(cap["pair_count"]),
            "lebt_active": bool(getattr(appr, "lebt_active", False)),
            "lebt_scope": str(getattr(appr, "lebt_scope", "full")),
            "is_normalization": bool(getattr(appr, "is_normalization", False)),
            "hybrid_tasks": int(os.environ.get("GLIA_EVAL_HYBRID_EARLY_TASKS", "0") or 0),
            "hybrid_weight": float(os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0") or 1.0),
            "beta_asg_prot": float(os.environ.get("GLIA_ASG_PROT", "0.08") or 0.08),
        })
        # Identity from the runner's sidecars when available (no algorithm input).
        telemetry = str(os.environ.get("GLIA_H6_TELEMETRY_PATH", "") or "").strip()
        if telemetry:
            run_dir = Path(telemetry).parent
            meta["run_id"] = run_dir.name
            for fn, key in (("source_manifest.json", "source_manifest_sha256"),
                            ("config_hash.json", "config_hash")):
                p = run_dir / fn
                if p.is_file():
                    obj = json.loads(p.read_text(encoding="utf-8"))
                    meta[key] = obj.get("manifest_sha256") if fn.startswith("source") else obj
        pgq = getattr(appr, "_pgq", None)
        if pgq is not None:
            meta["quadrature"] = {
                "mode": pgq.mode, "seed": int(pgq.seed), "N": int(pgq.N), "S": int(pgq.S),
                "Z_sha256": pgq.design_meta["sha256"],
                "Z_mean_absmax": pgq.design_meta["mean_absmax"],
                "Z_cov_fro_dev": pgq.design_meta["cov_fro_dev"],
                "cholesky_policy": "safe_cholesky_pgq (official retry/clamp policy)",
                "per_class_map_hashes": {str(c): h for c, h in sorted(pgq.cloud_hashes.items())},
                "persistent_cloud_count": 0 if pgq.mode == "qmc_gaussian_closure" else len(pgq.clouds),
            }
        # flatten nested state_dicts into named tensors
        flat = {}
        for name, value in tensors.items():
            if isinstance(value, dict):
                for k, v in value.items():
                    flat[f"{name}.{k}"] = v
            else:
                flat[name] = value
        files = {}
        for name, t in flat.items():
            t = t.detach().cpu().contiguous()
            path = d / f"{name}.pt"
            tmp = path.with_suffix(".pt.tmp")
            torch.save(t, tmp)
            os.replace(tmp, path)
            h = hashlib.sha256(path.read_bytes()).hexdigest()
            files[name] = {"sha256": h, "shape": list(t.shape), "dtype": str(t.dtype),
                           "finite": bool(torch.isfinite(t.float()).all())}
        if any(k.startswith("adapter_state.") for k in flat) and "P_A" in flat:
            h = hashlib.sha256()
            for k in sorted(x for x in flat if x.startswith("adapter_state.")):
                h.update(k.encode()); h.update(flat[k].detach().cpu().numpy().tobytes())
            h.update(flat["P_A"].detach().cpu().numpy().tobytes())
            meta["wrapped_A_fingerprint"] = h.hexdigest()
        semantic_ok = (all(k in files for k in ("pre_adapt_means", "pre_adapt_covs",
                                                 "post_task_means", "post_task_covs"))
                       and int(cap["pair_count"]) > 0)
        if "pre_adapt_means" in files and "post_task_means" in files:
            semantic_ok = semantic_ok and (files["pre_adapt_means"]["shape"][0]
                                           <= files["post_task_means"]["shape"][0])
        manifest = {"complete": all(v["finite"] for v in files.values()) and semantic_ok,
                    "format_version": FORMAT_VERSION, "meta": meta, "files": files}
        tmp_manifest = d / "manifest.json.tmp"
        tmp_manifest.write_text(json.dumps(manifest, sort_keys=True, indent=1), encoding="utf-8")
        os.replace(tmp_manifest, d / "manifest.json")
        return {"path": str(d), "complete": manifest["complete"],
                "paired": int(cap["pair_count"]), "n_tensors": len(files)}
    except Exception as exc:
        print(f"[r346-capsule] write failed for task {cap['task']}: {exc!r}", flush=True)
        return {"path": "", "complete": False, "error": f"{type(exc).__name__}:{exc}"}
