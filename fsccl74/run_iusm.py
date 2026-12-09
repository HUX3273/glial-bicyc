#!/usr/bin/env python3
"""FSCCL-74 IUSM 10ep runner.

This runner is deliberately separate from the FSCCL-61/Stage-1C selector and
from the legacy T05 runner.  It executes the frozen H6_eff base through the
current Stage-1C source tree, with two arms:

    H6-RESET   exact H6_eff; optimizer state dies at every task boundary
    H6-IUSM    exact H6_eff + backbone optimizer-state carry-over

The only candidate-side code is ``approach/bicyc_iusm.py``.  No H6 file is
modified.  The runner writes an immutable run directory, a source/config
manifest, the official acc_tag matrix, and the IUSM lifecycle audit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
PIPELINE = ROOT / "fsccl61" / "pipeline"
DATA = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100")
ENV_LIB = "/home/hxz/miniconda3/envs/jittor_env/lib"


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: pathlib.Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_repo(repo: pathlib.Path) -> dict:
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=repo, text=True).strip()
    return {"commit": commit, "dirty": bool(dirty), "source_tree": str(repo / "src")}


def source_manifest(repo: pathlib.Path) -> dict:
    raw = subprocess.check_output(
        ["git", "ls-files", "src", "fsccl74", "fsccl61/pipeline"],
        cwd=repo, text=True)
    files = [line.strip() for line in raw.splitlines() if line.strip()]
    out = {}
    for rel in files:
        p = repo / rel
        if p.is_file():
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    payload = json.dumps(out, sort_keys=True, separators=(",", ":")).encode()
    return {"files": out, "n_files": len(out),
            "manifest_sha256": sha256_bytes(payload),
            "generated_utc": utc(), "commit": check_repo(repo)["commit"]}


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
                    {"task": int(t), "acc_official": float(out[2])})
            except Exception:
                pass
            return out
        return original(self, t, val_loader)

    lebt_mod.Appr.eval = official_eval


def collect_matrix(acc_tag_path: pathlib.Path) -> dict:
    import numpy as np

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


def parse_audit(path: pathlib.Path) -> dict:
    recs = []
    if path.is_file():
        with open(path, encoding="utf-8") as fh:
            recs = [json.loads(line) for line in fh if line.strip()]
    saves = [r for r in recs if r.get("event") == "save"]
    restores = [r for r in recs if r.get("event") == "restore"]
    skipped = [r for r in recs if r.get("event") == "restore_skipped"]
    return {
        "events": len(recs),
        "saves": len(saves),
        "restores": len(restores),
        "restore_skipped": len(skipped),
        "save_tasks": [int(r["task"]) for r in saves],
        "restore_tasks": [int(r["task"]) for r in restores],
        "restore_from_tasks": [int(r["from_task"]) for r in restores],
        "save_state_tensors": [int(r["n_state_tensors"]) for r in saves],
        "save_state_params": [int(r["n_state_params"]) for r in saves],
        "save_checksums": [r["state_checksum"] for r in saves],
        "restore_checksums": [r["restored_checksum"] for r in restores],
        "all_state_params_positive": all(
            int(r.get("n_state_params", 0)) > 0 for r in saves),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["H6-RESET", "H6-IUSM"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--gpu", type=int, required=True)
    ap.add_argument("--nepochs", type=int, default=10)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--tag", default="fsccl74_10ep")
    ap.add_argument("--data-root", default=str(DATA))
    ap.add_argument("--repo", default=str(ROOT))
    args = ap.parse_args()

    repo_path = pathlib.Path(args.repo).resolve()
    repo = check_repo(repo_path)
    if repo["dirty"]:
        raise RuntimeError(f"FSCCL-74 source tree is dirty:\n{repo}")

    sys.path.insert(0, str(PIPELINE))
    sys.path.insert(0, str(SRC))
    from run_manager import reserve_run_dir, make_run_id, write_run_record
    from approach.glia61.config import FROZEN_H6_EFF, apply_policy61, config_hash

    base_cfg = dict(FROZEN_H6_EFF)
    base_cfg["GLIA_FSCCL61_PURE_BASE"] = "1"
    run_cfg = dict(base_cfg)
    iusm = args.arm == "H6-IUSM"
    if iusm:
        run_cfg["GLIA_IUSM"] = "1"
    run_cfg_hash = config_hash(run_cfg)
    base_cfg_hash = config_hash(FROZEN_H6_EFF)
    run_id = make_run_id(args.arm, args.seed, repo["commit"], run_cfg_hash, args.tag)
    run_root = pathlib.Path(args.run_root).resolve()
    run_dir = pathlib.Path(reserve_run_dir(str(run_root), run_id))

    # Freeze the base before training.  ``bicyc_lebt_apg`` calls the same
    # apply_policy61() when PURE_BASE is set; this call also writes the
    # pre-training config files.
    os.environ["GLIA_FSCCL61_PURE_BASE"] = "1"
    os.environ["GLIA_FSCCL61_RUN_DIR"] = str(run_dir)
    apply_policy61()
    for key, value in base_cfg.items():
        os.environ[key] = str(value)
    os.environ["GLIA_IUSM"] = "1" if iusm else "0"
    if iusm:
        audit_path = run_dir / "iusm_audit.jsonl"
        state_dir = run_dir / "iusm_states"
        os.environ["GLIA_IUSM_AUDIT_PATH"] = str(audit_path)
        os.environ["GLIA_IUSM_STATE_DIR"] = str(state_dir)

    requested = dict(run_cfg)
    effective = dict(run_cfg)
    write_json(run_dir / "requested_config.json", requested)
    write_json(run_dir / "effective_config.json", effective)
    write_json(run_dir / "config_hash.json",
               {"base_config_hash": base_cfg_hash,
                "run_config_hash": run_cfg_hash,
                "effective_config": effective})
    manifest = source_manifest(repo_path)
    write_json(run_dir / "source_manifest.json", manifest)
    write_json(run_dir / "env.json",
               {k: v for k, v in os.environ.items() if k.startswith("GLIA_")})

    started = {
        "status": "STARTED",
        "created_utc": utc(),
        "run_id": run_dir.name,
        "arm": args.arm,
        "seed": int(args.seed),
        "commit": repo["commit"],
        "base_config_hash": base_cfg_hash,
        "run_config_hash": run_cfg_hash,
        "repo": repo,
        "argv": sys.argv,
        "source_manifest_sha256": manifest["manifest_sha256"],
        "source_manifest_n_files": manifest["n_files"],
    }
    write_run_record(str(run_dir), started)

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

    run_name = f"T05_AR_FSCCL74_{args.arm}_s{args.seed}"
    diag_root = run_dir / "diag"
    diag_root.mkdir(parents=True, exist_ok=True)
    approach = "bicyc_iusm" if iusm else "bicyc_lebt_apg"
    argv = [
        "--gpu", "0",
        "--approach", approach,
        "--datasets", "cifar100_icarl",
        "--num-tasks", "10",
        "--nc-first-task", "10",
        "--nepochs", str(args.nepochs),
        "--batch-size", "256",
        "--criterion", "ce",
        "--classifier", "bayes",
        "--S", "64",
        "--lamb", "1.0",
        "--lambda-bi", "2.95",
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
        "--apg-mode", "lebt_apg_transport_aware",
        "--apg-beta", "1.0",
        "--apg-seed", str(args.seed),
        "--apg-horizon-tasks", "1.0",
        "--apg-stage", "AR10",
        "--apg-diag-path", str(diag_root / f"apg_s{args.seed}.jsonl"),
    ]
    os.environ["GLIA_APG_DIAG_PATH"] = str(diag_root / f"apg_s{args.seed}.jsonl")
    os.environ["GLIA_DIAG_PATH"] = str(diag_root / f"lebt_s{args.seed}.jsonl")

    patch_eval_official()
    import main_incremental
    main_incremental.main(argv)

    acc_tag = find_acc_tag(run_dir)
    metrics = collect_matrix(acc_tag)
    audit_path = run_dir / "iusm_audit.jsonl"
    audit = parse_audit(audit_path)
    if iusm:
        if audit["saves"] != 10 or audit["restores"] != 9:
            raise RuntimeError(
                f"IUSM lifecycle incomplete: saves={audit['saves']} restores={audit['restores']}")
        if audit["save_tasks"] != list(range(10)):
            raise RuntimeError(f"IUSM save task sequence invalid: {audit['save_tasks']}")
        if audit["restore_tasks"] != list(range(1, 10)):
            raise RuntimeError(f"IUSM restore task sequence invalid: {audit['restore_tasks']}")
        if not audit["all_state_params_positive"]:
            raise RuntimeError("IUSM captured an empty state at least once")
        for r in audit["restore_checksums"] + audit["save_checksums"]:
            if not r:
                raise RuntimeError("IUSM checksum missing")
    identity = {
        "requested_arm": args.arm,
        "instantiated_arm": args.arm,
        "approach": approach,
        "iusm_enabled": bool(iusm),
        "seed": int(args.seed),
        "runtime_commit": repo["commit"],
        "base_config_hash": base_cfg_hash,
        "run_config_hash": run_cfg_hash,
        "iusm_audit_path": str(audit_path) if iusm else "",
        "iusm_state_dir": str(run_dir / "iusm_states") if iusm else "",
        "iusm_audit": audit,
    }
    write_json(run_dir / "runtime_identity.json", identity)

    summary = {
        "arm": args.arm,
        "stage": f"{args.nepochs}ep",
        "seed": int(args.seed),
        "A_last": metrics["A_last"],
        "A_inc": metrics["A_inc"],
        "Forget": metrics["Forget"],
        "mean_final": metrics["mean_final"],
        "mean_diag": metrics["mean_diag"],
        "forget_task": metrics["forget_task"],
        "matrix": metrics["matrix"],
        "acc_tag": str(acc_tag),
        "acc_tag_sha256": hashlib.sha256(acc_tag.read_bytes()).hexdigest(),
        "runtime_identity": str(run_dir / "runtime_identity.json"),
        "iusm_enabled": bool(iusm),
        "iusm_audit": audit,
        "config_hash": run_cfg_hash,
        "base_config_hash": base_cfg_hash,
    }
    write_json(run_dir / "summary.json", summary)

    completed = dict(started)
    completed.update({
        "status": "COMPLETED",
        "completed_utc": utc(),
        "summary": str(run_dir / "summary.json"),
        "acc_tag": str(acc_tag),
        "runtime_identity": str(run_dir / "runtime_identity.json"),
        "source_manifest": str(run_dir / "source_manifest.json"),
        "summary_sha256": hashlib.sha256(
            (run_dir / "summary.json").read_bytes()).hexdigest(),
    })
    write_run_record(str(run_dir), completed)
    print("[FSCCL74_RUNNER]", json.dumps({
        "arm": args.arm, "seed": args.seed,
        "run_id": run_dir.name, "A_last": metrics["A_last"],
        "A_inc": metrics["A_inc"], "Forget": metrics["Forget"],
        "iusm_saves": audit["saves"], "iusm_restores": audit["restores"],
    }, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
