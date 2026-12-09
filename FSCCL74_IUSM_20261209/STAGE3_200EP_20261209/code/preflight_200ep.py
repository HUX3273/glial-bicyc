#!/usr/bin/env python3
"""Preflight identity audit for FSCCL-74 Stage 3 (200ep paired runs)."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np

ROOT = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1")
REPO = ROOT / "autoresearch" / "fsccl74_dev"
RUN_ROOT = ROOT / "runs_fsccl74" / "iusm_200ep"
TASKS = list(range(10))


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def git(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(REPO), *args], text=True).strip()


def metrics_from_acc(path: pathlib.Path) -> dict:
    a = np.loadtxt(path) * 100.0
    final = a[-1]
    diag = np.diag(a)
    forget = [float(a[: t + 1, t].max() - a[-1, t]) for t in TASKS]
    return {
        "A_last": float(final.mean()),
        "A_inc": float(diag.mean()),
        "Forget": float(np.mean(forget)),
        "cur9": float(a[9, 9]),
        "final": [float(x) for x in final],
        "diag": [float(x) for x in diag],
        "forget_task": forget,
    }


def main() -> int:
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    repo = {
        "path": str(REPO),
        "url": git("config", "--get", "remote.origin.url"),
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "head": git("rev-parse", "HEAD"),
        "status_porcelain": git("status", "--porcelain"),
        "clean": git("status", "--porcelain") == "",
        "last_commit": git("log", "-1", "--oneline"),
    }
    files = {}
    for rel in (
        "src/approach/bicyc_iusm.py",
        "src/approach/bicyc.py",
        "src/approach/bicyc_lebt.py",
        "src/approach/bicyc_apg.py",
        "src/approach/bicyc_lebt_apg.py",
        "src/approach/glia61/config.py",
        "fsccl74/run_iusm.py",
        "fsccl74/aggregate_iusm_30ep.py",
    ):
        p = REPO / rel
        files[rel] = {"exists": p.is_file(), "sha256": sha(p) if p.is_file() else None}

    sys.path.insert(0, str(REPO / "src"))
    from approach.glia61.config import FROZEN_H6_EFF, config_hash

    frozen_base = dict(FROZEN_H6_EFF)
    base = dict(frozen_base)
    base["GLIA_FSCCL61_PURE_BASE"] = "1"
    reset_cfg = dict(base)
    iusm_cfg = dict(base)
    iusm_cfg["GLIA_IUSM"] = "1"
    configs = {
        "frozen_h6_eff": {"hash": config_hash(frozen_base), "keys": frozen_base},
        "run_base": {"hash": config_hash(base), "keys": base},
        "reset": {"hash": config_hash(reset_cfg), "keys": reset_cfg},
        "iusm": {"hash": config_hash(iusm_cfg), "keys": iusm_cfg},
        "expected_from_30ep": {
            "base_config_hash": "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287",
            "reset_config_hash": "c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6",
            "iusm_config_hash": "b5aa234e6b051474e2efc50797964a34142aad946645e7934e979e13556675db",
        },
        "matches_30ep": {
            "base": config_hash(frozen_base) == "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287",
            "reset": config_hash(reset_cfg) == "c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6",
            "iusm": config_hash(iusm_cfg) == "b5aa234e6b051474e2efc50797964a34142aad946645e7934e979e13556675db",
        },
    }
    data = {}
    for name in ("train", "test"):
        p = ROOT / "data" / "cifar100" / "cifar-100-python" / name
        data[name] = {"path": str(p), "md5": hashlib.md5(p.read_bytes()).hexdigest()}

    official_json = ROOT / "runs_fsccl61" / "stage1c" / "official5_paired_baseline.json"
    official = json.loads(official_json.read_text(encoding="utf-8"))
    official_summary = ROOT / "results" / "historical_200ep" / "official_phase_summary.json"
    official_args0 = ROOT / "results" / "historical_200ep" / "official_s0_args.json"
    official_args = json.loads(official_args0.read_text(encoding="utf-8"))
    official_info = {
        "paired_baseline_path": str(official_json),
        "paired_baseline_sha256": sha(official_json),
        "phase_summary_path": str(official_summary),
        "phase_summary_sha256": sha(official_summary),
        "args_s0_path": str(official_args0),
        "args_s0_sha256": sha(official_args0),
        "protocol": official.get("protocol"),
        "n_runs": len(official.get("seeds", {})),
        "seeds": sorted(official.get("seeds", {}), key=int),
        "mean": {k: official.get(k) for k in ("A_last", "A_inc", "Forget")},
        "per_task_mean": official.get("per_task_official_mean"),
        "args_s0": {
            k: official_args.get(k) for k in (
                "seed", "nepochs", "num_tasks", "nc_first_task", "datasets",
                "approach", "use_test_as_val", "eval_on_train", "lambda_bi",
                "lambda_cycle", "lr", "lr_backbone", "batch_size", "S",
                "classifier", "criterion", "distillation", "momentum",
                "weight_decay", "normalize", "rotation",
            )
        },
        "protocol_checks_all_seeds": all(
            v.get("nepochs") and v.get("approach") and v.get("seed")
            for v in official.get("protocol_checks", {}).values()
        ),
    }

    hist = []
    for seed in (0, 1, 2):
        cand = sorted(
            (ROOT / "runs_autoresearch" / f"gate_h6_200ep_s{seed}").glob("*/results/acc_tag-*.txt"),
            key=lambda p: p.stat().st_mtime,
        )
        if len(cand) != 1:
            raise RuntimeError(f"historical H6 s{seed}: expected exactly one acc_tag, got {len(cand)}")
        m = metrics_from_acc(cand[0])
        hist.append({"seed": seed, "acc_tag": str(cand[0]), "acc_tag_sha256": sha(cand[0]), **m})
    hist_mean = {k: float(np.mean([r[k] for r in hist])) for k in ("A_last", "A_inc", "Forget", "cur9")}
    hist_info = {
        "source": "runs_autoresearch/gate_h6_200ep_s{0,1,2}",
        "seeds": hist,
        "mean": hist_mean,
        "matches_taskbook_rounding": {
            "A_last": round(hist_mean["A_last"], 3) == 53.310,
            "A_inc": round(hist_mean["A_inc"], 3) == 67.990,
            "Forget": round(hist_mean["Forget"], 3) == 14.690,
        },
    }

    env = {
        "python": sys.version,
        "executable": sys.executable,
        "cwd": os.getcwd(),
        "CUDA_VISIBLE_DEVICES": os.environ.get("CUDA_VISIBLE_DEVICES", ""),
        "cuda_home": os.environ.get("CUDA_HOME", ""),
        "pkgs": {},
    }
    for mod in ("torch", "numpy", "scipy", "sklearn"):
        try:
            m = __import__(mod)
            env["pkgs"][mod] = getattr(m, "__version__", None)
        except Exception as exc:
            env["pkgs"][mod] = f"missing: {exc}"
    try:
        import torch
        env["torch_cuda"] = torch.version.cuda
        env["torch_cuda_available"] = torch.cuda.is_available()
        env["torch_device_count"] = torch.cuda.device_count()
        env["torch_devices"] = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    except Exception as exc:
        env["torch_error"] = str(exc)

    payload = {
        "created_utc": utc(),
        "stage": "200ep",
        "run_root": str(RUN_ROOT),
        "repo": repo,
        "files": files,
        "configs": configs,
        "data": data,
        "official_200ep": official_info,
        "historical_h6_200ep": hist_info,
        "environment": env,
        "planned_runs": [
            {"arm": arm, "seed": seed, "gpu": gpu, "nepochs": 200}
            for arm, seed, gpu in (
                ("H6-RESET", 0, 1), ("H6-IUSM", 0, 3),
                ("H6-RESET", 1, 4), ("H6-IUSM", 1, 5),
                ("H6-RESET", 2, 6), ("H6-IUSM", 2, 7),
            )
        ],
        "gpu_policy": "GPU0 excluded (unstable, no >1h); GPU2 occupied; runs on 1/3/4/5/6/7",
        "official_reference_is_same_hyperparameters": False,
    }
    out = RUN_ROOT / "PREFLIGHT.json"
    out.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print("[preflight]", json.dumps({
        "out": str(out),
        "commit": repo["head"],
        "clean": repo["clean"],
        "config_match": configs["matches_30ep"],
        "hist_mean": hist_mean,
        "official_mean": official_info["mean"],
        "official_n_runs": official_info["n_runs"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
