#!/usr/bin/env python3
"""R1-FULL Stage A: run one 30-epoch/task Official or T05 diagnostic.

The diagnostic itself is implemented in ``src/approach/bicyc_lebt.py``:
  * GLIA_DUAL_READOUT_PATH -> JSONL with same-state official/raw accuracies.
  * GLIA_CHECKPOINT_DIR     -> task-4/5/9 model + prototype checkpoints.

This runner does not change training loss, optimizer, data, augmentation, or
the original T05 configuration.  It writes only under ``--results-root``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
DEFAULT_PYTHON = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
DEFAULT_LD = "/home/hxz/miniconda3/envs/jittor_env/lib"
DEFAULT_DATA = "/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100"

COMMON = [
    "--datasets", "cifar100_icarl", "--num-tasks", "10", "--nc-first-task", "10",
    "--nepochs", "30", "--batch-size", "256", "--criterion", "ce",
    "--classifier", "bayes", "--S", "64", "--lr", "0.1",
    "--weight-decay", "0.0005", "--normalize", "--rotation",
    "--distillation", "projected_bi", "--lambda-cycle", "2.0",
    "--lr-backbone", "0.01", "--lr-adapter", "0.01", "--momentum", "0.9",
    "--clipping", "1", "--pair-preserve", "--lambda-pair", "0.05",
    "--alpha", "1.0", "--beta", "1.0", "--num-workers", "4", "--log", "disk",
]


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build(method: str, seed: int, outroot: pathlib.Path):
    exp = f"DIAG30_{method.upper()}_s{seed}"
    raw_root = outroot / "raw_logs"
    argv = ["--approach",
            "bicyc" if method == "official" else "bicyc_lebt_apg",
            *COMMON, "--seed", str(seed), "--exp-name", exp,
            "--results-path", str(raw_root)]
    env = {
        "PYTHONUNBUFFERED": "1",
        "PYTHONPATH": str(SRC),
        "LD_LIBRARY_PATH": DEFAULT_LD,
        "CUDA_VISIBLE_DEVICES": "",
    }
    if method == "official":
        argv += ["--lamb", "5.0", "--lambda-bi", "5.0"]
        _ck = os.environ.get("GLIA_OFFICIAL_CHECKPOINT_DIR", "").strip()
        if _ck:
            env["GLIA_OFFICIAL_CHECKPOINT_DIR"] = _ck
    elif method == "t05":
        argv += [
            "--lamb", "1.0", "--lambda-bi", "2.95",
            "--apg-mode", "lebt_apg_transport_aware", "--apg-beta", "1.0",
            "--apg-seed", str(seed), "--apg-horizon-tasks", "1.0",
            "--apg-stage", "DIAG30",
            "--apg-diag-path", str(outroot / "apg_diag" / f"{exp}.jsonl"),
        ]
        env.update({
            "GLIA_VAR": "lebt", "GLIA_GLIAL": "off",
            "GLIA_LEBT_SHARED": "1", "GLIA_LAMBDA_BI": "1",
            "GLIA_LEBT_START_TASK": "5", "GLIA_LEBT_R1": "off",
            "GLIA_LEBT_SHADOW": "1",
            "GLIA_LEBT_LAMBDA_TASK_SCALES":
                "0.339,0.339,0.339,0.339,0.339,1.0339,1.0339,1.0339,1.0339,1.0339",
            "GLIA_LEBT_K": "8", "GLIA_LEBT_N": "512", "GLIA_LEBT_TAU": "0.5",
            "GLIA_LEBT_FLOOR_A": "0.15", "GLIA_LEBT_FLOOR_D": "0.15",
            "GLIA_LEBT_BRIDGE_D": "0.55", "GLIA_LEBT_CA_WIDTH": "0.7",
            "GLIA_LEBT_OV_WIDTH": "1.0", "GLIA_LEBT_SHUFFLE": "0",
            "GLIA_LEBT_SEED": "1993", "GLIA_LEBT_LAA": "off",
            "GLIA_TCTC_GEOM": "0", "GLIA_APG_START_TASK": "5",
            "GLIA_APG_BLEND": "0.25", "GLIA_APG_OLD_PROJ": "0.75",
            "GLIA_APG_OLD_MIX": "0.75", "GLIA_APG_OLD_K": "16",
            "GLIA_APG_TOPK": "0", "GLIA_APG_FREE_GAIN": "0.5",
            "GLIA_APG_REFRESH": "10",
            "GLIA_DIAG_PATH": str(outroot / "lebt_diag" / f"{exp}.jsonl"),
            "GLIA_APG_DIAG_PATH": str(outroot / "apg_diag" / f"{exp}.jsonl"),
            "GLIA_DUAL_READOUT_PATH": str(outroot / "dual_readout" / f"{exp}.jsonl"),
            "GLIA_CHECKPOINT_DIR": str(outroot / "checkpoints" / exp),
        })
        # Candidate environment overrides (Stage B / autoresearch).  The
        # default T05 configuration above is untouched when this is empty.
        _cfg_path = os.environ.get("GLIA_TRIAL_CONFIG", "").strip()
        _extra = os.environ.get("GLIA_TRIAL_ENV", "").strip()
        if _cfg_path:
            with open(_cfg_path, "r", encoding="utf-8") as _fh:
                _obj = json.load(_fh)
            if not isinstance(_obj, dict):
                raise ValueError("GLIA_TRIAL_CONFIG must contain a JSON object")
            _obj = _obj.get("env", _obj)
            env.update({str(k): str(v) for k, v in _obj.items()})
        elif _extra:
            _obj = json.loads(_extra)
            if not isinstance(_obj, dict):
                raise ValueError("GLIA_TRIAL_ENV must be a JSON object")
            env.update({str(k): str(v) for k, v in _obj.items()})
    else:
        raise ValueError(method)
    return exp, argv, env


def run_worker(method: str, seed: int, gpu: int, data_root: pathlib.Path,
               outroot: pathlib.Path):
    exp, argv, env = build(method, seed, outroot)
    os.environ.update(env)
    os.environ["CUDA_VISIBLE_DEVICES"] = str(gpu)
    os.chdir(ROOT)
    sys.path.insert(0, str(SRC))
    from datasets.dataset_config import dataset_config
    dataset_config["cifar100_icarl"]["path"] = str(data_root)
    import main_incremental
    print(f"[R1-DIAG] method={method} seed={seed} gpu={gpu} exp={exp}", flush=True)
    main_incremental.main(argv)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", choices=["official", "t05"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--gpu", type=int, default=1)
    ap.add_argument("--data-root", default=DEFAULT_DATA)
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--worker", action="store_true")
    args = ap.parse_args()
    outroot = pathlib.Path(args.results_root).expanduser().resolve()
    data_root = pathlib.Path(args.data_root).expanduser().resolve()
    for sub in ("raw_logs", "args", "metrics", "apg_diag", "lebt_diag",
                "dual_readout", "checkpoints"):
        (outroot / sub).mkdir(parents=True, exist_ok=True)
    if args.worker:
        return run_worker(args.method, args.seed, args.gpu, data_root, outroot)

    exp, argv, env = build(args.method, args.seed, outroot)
    (outroot / "args").mkdir(exist_ok=True)
    (outroot / "args" / f"{exp}.json").write_text(
        json.dumps({"method": args.method, "seed": args.seed,
                    "argv": argv, "env": env,
                    "python": sys.executable,
                    "root": str(ROOT),
                    "src_sha256": sha256(SRC / "main_incremental.py"),
                    "bicyc_lebt_sha256": sha256(SRC / "approach" / "bicyc_lebt.py")},
                   indent=2), encoding="utf-8")
    log = outroot / "logs" / f"{exp}.stdout.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(pathlib.Path(__file__).resolve()),
           "--worker", "--method", args.method, "--seed", str(args.seed),
           "--gpu", str(args.gpu), "--results-root", str(outroot),
           "--data-root", str(data_root)]
    t0 = time.time()
    with log.open("w", encoding="utf-8") as fh:
        proc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=fh,
                              stderr=subprocess.STDOUT)
    print(json.dumps({"exp": exp, "returncode": proc.returncode,
                      "seconds": round(time.time() - t0, 1),
                      "log": str(log)}, ensure_ascii=False), flush=True)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
