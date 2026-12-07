#!/usr/bin/env python3
"""FSCCL-61 production runner.

Every training run is forced through the immutable FSCCL-61 run manager:

  run_manager -> runtime identity/config validation -> training -> summary -> selector

There is no legacy BASE_ENV and no fallback path.  The frozen H6_eff config is
the only base; a candidate may add GLIA_FSCCL61_* mechanism parameters only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT.parents[1] / "data" / "cifar100"
ENV_LIB = "/home/hxz/miniconda3/envs/jittor_env/lib"
PIPELINE = ROOT / "fsccl61" / "pipeline"
SRC = ROOT / "src"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_json(path: pathlib.Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_repo(repo: pathlib.Path) -> dict:
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=repo, text=True
    ).strip()
    return {"commit": commit, "dirty": bool(dirty), "source_tree": str(repo / "src")}


def source_manifest(repo: pathlib.Path) -> dict:
    """Hash every tracked code file used by the runner and package.

    The runtime identity manifest is deliberately narrower (11 files); this
    manifest is the archival source manifest for the whole run.
    """
    raw = subprocess.check_output(
        ["git", "ls-files", "src", "fsccl61", "runners", "tests"],
        cwd=repo, text=True,
    )
    files = [line.strip() for line in raw.splitlines() if line.strip()]
    out = {}
    for rel in files:
        p = repo / rel
        if p.is_file():
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    payload = json.dumps(out, sort_keys=True, separators=(",", ":")).encode()
    return {
        "files": out,
        "n_files": len(out),
        "manifest_sha256": _sha256_bytes(payload),
        "generated_utc": _utc(),
        "commit": check_repo(repo)["commit"],
    }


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


def collect_matrix(acc_tag_path: pathlib.Path) -> dict:
    import numpy as np

    # acc_tag is tab/whitespace separated (the same format used by main_incremental)
    a = np.loadtxt(acc_tag_path) * 100.0
    if a.ndim != 2 or a.shape[0] < 2 or a.shape[1] != 10:
        raise ValueError(f"acc_tag must be a 10-column task matrix, got {a.shape}")
    final = a[-1]
    diag = np.diag(a)
    forget_task = []
    for t in range(a.shape[1]):
        forget_task.append(float(np.max(a[: t + 1, t]) - a[-1, t]))
    return {
        "A_last": float(np.mean(final)),
        "A_inc": float(np.mean(diag)),
        "Forget": float(np.mean(forget_task)),
        "mean_final": [float(x) for x in final],
        "mean_diag": [float(x) for x in diag],
        "forget_task": forget_task,
        "matrix": [[float(x) for x in row] for row in a],
    }


def find_acc_tag(run_dir: pathlib.Path) -> pathlib.Path:
    hits = sorted(run_dir.rglob("acc_tag-*.txt"), key=lambda p: p.stat().st_mtime)
    if not hits:
        raise FileNotFoundError(f"no acc_tag-*.txt under {run_dir}")
    return hits[-1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--gpu", type=int, default=4)
    ap.add_argument("--nepochs", type=int, default=10)
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--stop-at-task", type=int, default=0)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--data-root", type=str, default=str(DATA))
    ap.add_argument("--tag", type=str, default="trial")
    ap.add_argument("--arm", required=True)
    ap.add_argument("--mechanism-json", type=str, default="")
    ap.add_argument("--zero-intervention", action="store_true")
    ap.add_argument("--pure-base", action="store_true")
    ap.add_argument("--stage", choices=["10ep", "30ep", "200ep"], default="10ep")
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--baseline-config-hash", default="")
    ap.add_argument("--eval-mode", choices=["official", "hybrid", "raw"], default="official")
    ap.add_argument("--approach", default="bicyc_lebt_apg")
    ap.add_argument("--lamb", type=float, default=1.0)
    ap.add_argument("--lambda-bi", type=float, default=2.95)
    args = ap.parse_args()

    repo_path = pathlib.Path(args.repo).resolve()
    if not (repo_path / "src").is_dir():
        raise FileNotFoundError(f"repo has no src/: {repo_path}")
    repo = check_repo(repo_path)
    if repo["dirty"]:
        raise RuntimeError(f"FSCCL-61 source tree is dirty:\n{repo}")

    sys.path.insert(0, str(PIPELINE))
    sys.path.insert(0, str(repo_path / "src"))
    from run_manager import run_stage, write_run_record
    from approach.glia61.config import FROZEN_H6_EFF, apply_policy61, config_hash
    from approach.glia61.identity import validate_activation

    # ---- immutable run identity (before any training) -----------------
    if args.pure_base:
        arm = "R61-PURE"
        if args.arm not in ("R61-PURE", "PURE"):
            raise ValueError("--pure-base requires --arm R61-PURE")
        zero = True
    else:
        arm = str(args.arm).strip().upper()
        if not arm.startswith("R61-"):
            raise ValueError(f"FSCCL-61 arm must start with R61-, got {arm!r}")
        zero = bool(args.zero_intervention)

    mechanism = {}
    if args.mechanism_json:
        mechanism = json.loads(pathlib.Path(args.mechanism_json).read_text())
        for k in mechanism:
            if not str(k).startswith("GLIA_FSCCL61_"):
                raise ValueError(f"mechanism key must be GLIA_FSCCL61_*, got {k!r}")

    base_cfg = dict(FROZEN_H6_EFF)
    effective = dict(base_cfg)
    effective.update({str(k): str(v) for k, v in mechanism.items()})
    cfg_hash = config_hash(effective)

    run_root = pathlib.Path(args.run_root).resolve()
    run_dir = pathlib.Path(run_stage(
        str(run_root), arm, args.seed, repo["commit"], cfg_hash, args.tag,
        {
            "status": "RESERVED",
            "created_utc": _utc(),
            "runner": str(pathlib.Path(__file__).resolve()),
            "argv": sys.argv,
            "repo": repo,
            "requested_mechanism": mechanism,
            "effective_config": effective,
            "config_hash": cfg_hash,
            "stage": args.stage,
        },
    )).resolve()

    try:
        # ---- environment: frozen base only, no legacy BASE_ENV --------
        for key in list(os.environ):
            if key.startswith("GLIA_"):
                del os.environ[key]
        os.environ.update({k: str(v) for k, v in base_cfg.items()})
        os.environ.update({k: str(v) for k, v in mechanism.items()})
        os.environ["GLIA_FSCCL61_RUN_DIR"] = str(run_dir)
        os.environ["GLIA_FSCCL61_REPO"] = str(repo_path)
        os.environ["GLIA_FSCCL61_RUNTIME_COMMIT"] = repo["commit"]
        os.environ["GLIA_FSCCL61_SEED"] = str(args.seed)
        if args.pure_base:
            os.environ["GLIA_FSCCL61_PURE_BASE"] = "1"
        else:
            os.environ["GLIA_FSCCL61_ARM"] = arm
            if zero:
                os.environ["GLIA_FSCCL61_ZERO_INTERVENTION"] = "1"
        if mechanism:
            os.environ["GLIA_FSCCL61_MECHANISM_JSON"] = json.dumps(mechanism, sort_keys=True)

        # apply once before training: writes requested/effective/config_hash
        applied = apply_policy61()
        if config_hash(applied) != cfg_hash:
            raise RuntimeError("config hash changed between runner and apply_policy61")
        if os.environ.get("GLIA_FSCCL61_CONFIG_HASH") != cfg_hash:
            raise RuntimeError("GLIA_FSCCL61_CONFIG_HASH mismatch after apply_policy61")

        manifest = source_manifest(repo_path)
        _write_json(run_dir / "source_manifest.json", manifest)
        _write_json(run_dir / "requested_config.json", mechanism)
        _write_json(run_dir / "effective_config.json", effective)
        _write_json(run_dir / "config_hash.json",
                    {"config_hash": cfg_hash, "effective_config": effective})
        _write_json(run_dir / "env.json",
                    {k: v for k, v in os.environ.items() if k.startswith("GLIA_")})
        write_run_record(str(run_dir), {
            "status": "STARTED",
            "created_utc": _utc(),
            "run_id": run_dir.name,
            "arm": arm,
            "seed": args.seed,
            "commit": repo["commit"],
            "config_hash": cfg_hash,
            "stage": args.stage,
            "repo": repo,
            "argv": sys.argv,
            "requested_mechanism": mechanism,
            "effective_config": effective,
            "source_manifest_sha256": manifest["manifest_sha256"],
            "source_manifest_n_files": manifest["n_files"],
        })

        os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
        os.environ["PYTHONHASHSEED"] = str(args.seed)
        os.environ["OMP_NUM_THREADS"] = "4"
        os.environ["MKL_NUM_THREADS"] = "4"
        os.environ["PYTHONUNBUFFERED"] = "1"
        os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
        old_ld = os.environ.get("LD_LIBRARY_PATH", "")
        os.environ["LD_LIBRARY_PATH"] = ENV_LIB + ((":" + old_ld) if old_ld else "")

        os.chdir(repo_path / "src")
        from datasets.dataset_config import dataset_config
        dataset_config["cifar100_icarl"]["path"] = str(args.data_root)

        run_name = f"T05_AR_{args.tag}_s{args.seed}"
        diag_root = run_dir / "diag"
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
            "--results-path", str(run_dir),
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

        if args.eval_mode == "official":
            patch_eval_official()

        import main_incremental
        main_incremental.main(argv)

        # ---- summary collector ----------------------------------------
        acc_tag = find_acc_tag(run_dir)
        metrics = collect_matrix(acc_tag)
        identity_path = run_dir / "runtime_identity.json"
        identity_ok = False
        identity_reason = "missing_runtime_identity"
        if identity_path.is_file():
            ident = json.loads(identity_path.read_text())
            identity_ok = (
                ident.get("requested_arm") == ident.get("instantiated_arm") == arm
                and ident.get("config_hash") == cfg_hash
                and ident.get("runtime_commit") == repo["commit"]
                and int(ident.get("act_count", 0)) > 0
                and int(ident.get("observe_count", 0)) > 0
            )
            if zero:
                identity_reason = "ok_zero" if identity_ok and int(ident.get("intervention_count", 0)) == 0 else "zero_identity_failed"
            else:
                identity_reason = "ok" if identity_ok and int(ident.get("intervention_count", 0)) > 0 else "identity_failed"
            try:
                validate_activation(ident, require_intervention=not zero)
            except Exception as exc:
                identity_ok = False
                identity_reason = f"activation_failed:{exc}"
        summary = {
            "arm": arm,
            "stage": args.stage,
            "seed": args.seed,
            "seeds": {
                str(args.seed): {
                    "final": metrics["mean_final"],
                    "diag": metrics["mean_diag"],
                    "forget_task": metrics["forget_task"],
                    "acc_tag": str(acc_tag),
                    "acc_tag_sha256": hashlib.sha256(acc_tag.read_bytes()).hexdigest(),
                }
            },
            "A_last": metrics["A_last"],
            "A_inc": metrics["A_inc"],
            "Forget": metrics["Forget"],
            "mean_final": metrics["mean_final"],
            "mean_diag": metrics["mean_diag"],
            "forget_task": metrics["forget_task"],
            "matrix": metrics["matrix"],
            "config_hash": cfg_hash,
            "runtime_identity": str(identity_path) if identity_path.is_file() else "",
            "runtime_identity_ok": bool(identity_ok),
            "identity_reason": identity_reason,
            "fixed_base_behavior_delta": 0.0,
        }
        _write_json(run_dir / "summary.json", summary)

        # ---- selector (always invoked; no fallback) -------------------
        selector_input = run_dir / "selector_input"
        selector_input.mkdir(parents=True, exist_ok=True)
        _write_json(selector_input / "summary.json", {"arms": {arm: summary}})
        ident_dir = selector_input / "identity"
        (ident_dir / arm).mkdir(parents=True, exist_ok=True)
        if identity_path.is_file():
            shutil.copy2(identity_path, ident_dir / arm / "runtime_identity.json")

        from pipeline_fsccl61 import run as pipeline_run
        selector_out = run_dir / "selector.json"
        sel = pipeline_run(
            args.stage,
            str(selector_input / "summary.json"),
            args.baseline,
            str(selector_out),
            identity_dir=str(ident_dir),
            expected_baseline_hash=args.baseline_config_hash,
        )
        _write_json(run_dir / "run_record.json", {
            "status": "COMPLETED",
            "completed_utc": _utc(),
            "run_id": run_dir.name,
            "arm": arm,
            "seed": args.seed,
            "commit": repo["commit"],
            "config_hash": cfg_hash,
            "stage": args.stage,
            "repo": repo,
            "summary": str(run_dir / "summary.json"),
            "acc_tag": str(acc_tag),
            "source_manifest": str(run_dir / "source_manifest.json"),
            "source_manifest_sha256": manifest["manifest_sha256"],
            "source_manifest_n_files": manifest["n_files"],
            "selector": str(selector_out),
            "selector_keep": sel.get("keep", []),
            "selector_reasons": sel.get("reasons", {}),
            "runtime_identity_ok": bool(identity_ok),
            "identity_reason": identity_reason,
            "argv": sys.argv,
        })
        print("[FSCCL61_RUNNER]", json.dumps({
            "run_dir": str(run_dir), "arm": arm, "seed": args.seed,
            "config_hash": cfg_hash, "identity_ok": identity_ok,
            "identity_reason": identity_reason,
            "selector_keep": sel.get("keep", []),
            "selector_reasons": sel.get("reasons", {}),
        }, ensure_ascii=False), flush=True)
        return 0
    except Exception as exc:
        _write_json(run_dir / "failure.json", {
            "status": "FAILED",
            "failed_utc": _utc(),
            "run_id": run_dir.name,
            "arm": arm,
            "seed": args.seed,
            "commit": repo["commit"],
            "config_hash": cfg_hash,
            "error_type": type(exc).__name__,
            "error": str(exc),
            "argv": sys.argv,
        })
        raise


if __name__ == "__main__":
    raise SystemExit(main())
