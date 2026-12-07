#!/usr/bin/env python3
"""Run one T05 trial for codex-autoresearch.

This is the same training/eval path as ``run_t05_bicyc.py`` but it does not
pin the source commit: autoresearch commits each trial before measuring it.
The only eval-side change remains ``GLIA_EVAL_PRIMARY=official``.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_T05 = ROOT / "code" / "fullbudget200"
DATA = ROOT / "data" / "cifar100"
ENV_LIB = "/home/hxz/miniconda3/envs/jittor_env/lib"

BASE_ENV = {
    "GLIA_VAR": "lebt",
    "GLIA_GLIAL": "off",
    "GLIA_LEBT_SHARED": "0",
    "GLIA_LAMBDA_BI": "1",
    "GLIA_LEBT_START_TASK": "5",
    "GLIA_LEBT_R1": "off",
    "GLIA_LEBT_SHADOW": "0",
    "GLIA_LEBT_LAMBDA_TASK_SCALES": (
        "0.339,0.339,0.339,0.339,0.339,"
        "1.0339,1.0339,1.0339,1.0339,1.0339"
    ),
    "GLIA_LEBT_K": "8",
    "GLIA_LEBT_N": "512",
    "GLIA_LEBT_TAU": "0.5",
    "GLIA_LEBT_FLOOR_A": "0.15",
    "GLIA_LEBT_FLOOR_D": "0.15",
    "GLIA_LEBT_BRIDGE_D": "0.55",
    "GLIA_LEBT_CA_WIDTH": "0.7",
    "GLIA_LEBT_OV_WIDTH": "1.0",
    "GLIA_LEBT_SHUFFLE": "0",
    "GLIA_LEBT_SEED": "1993",
    "GLIA_LEBT_LAA": "off",
    "GLIA_TCTC_GEOM": "0",
    "GLIA_APG_START_TASK": "5",
    "GLIA_APG_BLEND": "0.25",
    "GLIA_APG_OLD_PROJ": "0.75",
    "GLIA_APG_OLD_MIX": "0.75",
    "GLIA_APG_OLD_K": "16",
    "GLIA_APG_TOPK": "0",
    "GLIA_APG_FREE_GAIN": "0.5",
    "GLIA_APG_REFRESH": "10",
    "GLIA_EVAL_PRIMARY": "official",
}


def check_repo(repo: pathlib.Path) -> dict:
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=repo, text=True
    ).strip()
    return {"commit": commit, "dirty": bool(dirty), "source_tree": str(repo / "src")}


def patch_eval_official() -> None:
    import approach.bicyc_lebt as lebt_mod

    original = lebt_mod.Appr.eval

    def official_eval(self, t, val_loader):
        if getattr(self, "lebt_active", False):
            self._lebt.snapshot("eval_before")
            try:
                out = super(lebt_mod.Appr, self).eval(t, val_loader)
            finally:
                self._lebt.snapshot("eval_after")
            try:
                self._official_history.append(
                    {"task": int(t), "acc_official": float(out[2])}
                )
            except Exception:
                pass
            return out
        return original(self, t, val_loader)

    lebt_mod.Appr.eval = official_eval


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--gpu", type=int, default=4)
    ap.add_argument("--nepochs", type=int, default=10)
    ap.add_argument("--repo", default=str(DEFAULT_T05))
    ap.add_argument("--stop-at-task", type=int, default=0)
    ap.add_argument("--results-path", required=True)
    ap.add_argument("--data-root", type=str, default=str(DATA))
    ap.add_argument("--tag", type=str, default="trial")
    ap.add_argument("--env-json", type=str, default="")
    ap.add_argument("--eval-mode", choices=["official", "hybrid", "raw"], default="official")
    ap.add_argument("--approach", default="bicyc_lebt_apg")
    ap.add_argument("--lamb", type=float, default=1.0)
    ap.add_argument("--lambda-bi", type=float, default=2.95)
    args = ap.parse_args()
    repo_path = pathlib.Path(args.repo).resolve()
    src = repo_path / "src"

    repo = check_repo(repo_path)
    if repo["dirty"]:
        raise RuntimeError(f"autoresearch trial source tree is dirty:\n{repo}")

    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    os.environ["PYTHONHASHSEED"] = str(args.seed)
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["MKL_NUM_THREADS"] = "4"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    old_ld = os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["LD_LIBRARY_PATH"] = ENV_LIB + ((":" + old_ld) if old_ld else "")

    for key in list(os.environ):
        if key.startswith("GLIA_"):
            del os.environ[key]
    os.environ.update(BASE_ENV)
    if args.env_json:
        overrides = json.loads(pathlib.Path(args.env_json).read_text())
        for key, value in overrides.items():
            if not key.startswith("GLIA_"):
                raise ValueError(f"only GLIA_* overrides allowed, got {key}")
            os.environ[key] = str(value)

    results_root = pathlib.Path(args.results_path)
    if not results_root.is_absolute():
        results_root = (ROOT / results_root).resolve()
    results_root.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(src))
    os.chdir(src)
    from datasets.dataset_config import dataset_config

    dataset_config["cifar100_icarl"]["path"] = str(args.data_root)

    run_name = f"T05_AR_{args.tag}_s{args.seed}"
    diag_root = results_root / "diag"
    diag_root.mkdir(parents=True, exist_ok=True)

    argv = [
        "--gpu", "0",
        "--approach", str(args.approach),
        "--datasets", "cifar100_icarl",
        "--num-tasks", "10",
        "--nc-first-task", "10",
        "--nepochs", str(args.nepochs),
        "--batch-size", "256",
        "--criterion", "ce",
        "--classifier", "bayes",
        "--S", "64",
        "--lamb", str(args.lamb),
        "--lambda-bi", str(args.lambda_bi),
        "--lambda-cycle", "2.0",
        "--pair-preserve",
        "--lambda-pair", "0.05",
        "--lr", "0.1",
        "--weight-decay", "5e-4",
        "--lr-backbone", "0.01",
        "--lr-adapter", "0.01",
        "--momentum", "0.9",
        "--clipping", "1.0",
        "--alpha", "1.0",
        "--beta", "1.0",
        "--normalize",
        "--rotation",
        "--distillation", "projected_bi",
        "--num-workers", "4",
        "--log", "disk",
        "--seed", str(args.seed),
        "--exp-name", run_name,
        "--results-path", str(results_root),
    ]
    if "apg" in str(args.approach):
        argv += [
            "--apg-mode", "lebt_apg_transport_aware",
            "--apg-beta", "1.0",
            "--apg-seed", str(args.seed),
            "--apg-horizon-tasks", "1.0",
            "--apg-stage", "AR10",
            "--apg-diag-path", str(diag_root / f"apg_s{args.seed}.jsonl"),
        ]
    if args.stop_at_task > 0:
        argv += ["--stop-at-task", str(args.stop_at_task)]
    os.environ["GLIA_APG_DIAG_PATH"] = str(diag_root / f"apg_s{args.seed}.jsonl")
    os.environ["GLIA_DIAG_PATH"] = str(diag_root / f"lebt_s{args.seed}.jsonl")

    patch_eval_official() if args.eval_mode == "official" else None

    meta = {
        "protocol": f"autoresearch_t05_10ep_seed0_{args.eval_mode}_eval",
        "run_name": run_name,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "seed": args.seed,
        "physical_gpu": args.gpu,
        "nepochs": args.nepochs,
        "argv": argv,
        "glia_env": {k: v for k, v in os.environ.items() if k.startswith("GLIA_")},
        "cwd": str(src),
        "data_root": str(args.data_root),
        "repo": repo,
        "expected_validation": "train-val (validation=0.1, no --use-test-as-val)",
        "expected_readout": "official BiCyC Bayes/Mahalanobis (eval-only switch)",
    }
    meta_dir = results_root / "_meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / f"{run_name}.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("[T05_AR]", json.dumps(meta, ensure_ascii=False), flush=True)

    import main_incremental
    main_incremental.main(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
