#!/usr/bin/env python3
"""FSCCL-75 B0-native IUSM runner.

Runs the official BiCyC B0 protocol with two arms:

    B0-RESET   official ``bicyc``; optimizer state dies at task boundaries
    B0-IUSM    ``bicyc_iusm_b0``; only backbone SGD momentum buffers persist

The runner starts from the five-seed official metadata audit
(``OFFICIAL_CONFIG_AUDIT.json``), writes an immutable run directory, and
records the official ``acc_tag`` matrix, config identity, source manifest,
runtime identity and IUSM lifecycle audit.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import pathlib
import subprocess
import sys
import traceback
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ENV_LIB = "/home/hxz/miniconda3/envs/jittor_env/lib"
DEFAULT_DATA = "/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100"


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


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_hash(obj) -> str:
    return sha256_bytes(json.dumps(
        obj, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False).encode("utf-8"))


def git_text(repo: pathlib.Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=repo, text=True).strip()


def check_repo(repo: pathlib.Path) -> dict:
    commit = git_text(repo, "rev-parse", "HEAD")
    parents = git_text(repo, "show", "-s", "--format=%P", "HEAD").split()
    branch = git_text(repo, "rev-parse", "--abbrev-ref", "HEAD")
    tree = git_text(repo, "rev-parse", "HEAD^{tree}")
    dirty = bool(git_text(repo, "status", "--porcelain"))
    return {
        "commit": commit,
        "parents": parents,
        "branch": branch,
        "tree": tree,
        "dirty": dirty,
        "source_tree": str(repo / "src"),
    }


def source_manifest(repo: pathlib.Path) -> dict:
    raw = git_text(repo, "ls-files", "src", "fsccl75", "fsccl61/pipeline")
    files = [line for line in raw.splitlines() if line]
    out = {}
    for rel in files:
        p = repo / rel
        if p.is_file():
            out[rel] = sha256_file(p)
    payload = json.dumps(out, sort_keys=True, separators=(",", ":")).encode()
    return {
        "files": out,
        "n_files": len(out),
        "manifest_sha256": sha256_bytes(payload),
        "generated_utc": utc(),
        "commit": check_repo(repo)["commit"],
    }


def reserve_run_dir(root: pathlib.Path, run_id: str) -> pathlib.Path:
    root.mkdir(parents=True, exist_ok=True)
    path = root / run_id
    path.mkdir(parents=False, exist_ok=False)
    return path


def find_acc_tag(run_dir: pathlib.Path) -> pathlib.Path:
    hits = sorted(run_dir.rglob("acc_tag-*.txt"), key=lambda p: p.stat().st_mtime)
    if not hits:
        raise FileNotFoundError(f"no acc_tag-*.txt under {run_dir}")
    return hits[-1]


def compute_metrics(acc_tag: pathlib.Path) -> dict:
    import numpy as np
    a = np.loadtxt(acc_tag) * 100.0
    if a.ndim != 2 or a.shape != (10, 10):
        raise ValueError(f"acc_tag must be a 10x10 task matrix, got {a.shape}")
    final = a[-1]
    diag = np.diag(a)
    forget_task = [
        float(np.max(a[: t + 1, t]) - a[-1, t]) for t in range(10)
    ]
    return {
        "A_last": float(np.mean(final)),
        "A_inc": float(np.mean(diag)),
        "ForgetF9": float(np.mean(forget_task[:9])),
        "ForgetF10": float(np.mean(forget_task)),
        "mean_final": [float(x) for x in final],
        "mean_diag": [float(x) for x in diag],
        "forget_task": forget_task,
        "matrix": [[float(x) for x in row] for row in a],
    }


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


def build_argv(cfg: dict, approach: str, seed: int, nepochs: int,
               run_dir: pathlib.Path, exp_name: str) -> list[str]:
    if cfg.get("approach") != "bicyc":
        raise RuntimeError(
            f"official config approach is not bicyc: {cfg.get('approach')}")
    if cfg.get("use_test_as_val") is not False:
        raise RuntimeError("official config must have use_test_as_val=False")
    argv = [
        "--gpu", "0",
        "--approach", approach,
        "--datasets", str(cfg["datasets"][0]),
        "--num-tasks", str(cfg["num_tasks"]),
        "--nc-first-task", str(cfg["nc_first_task"]),
        "--nepochs", str(nepochs),
        "--batch-size", str(cfg["batch_size"]),
        "--criterion", str(cfg["criterion"]),
        "--classifier", str(cfg["classifier"]),
        "--S", str(cfg["S"]),
        "--lamb", str(cfg["lamb"]),
        "--lambda-bi", str(cfg["lambda_bi"]),
        "--lambda-cycle", str(cfg["lambda_cycle"]),
        "--lambda-pair", str(cfg["lambda_pair"]),
        "--lr", str(cfg["lr"]),
        "--weight-decay", str(cfg["weight_decay"]),
        "--lr-backbone", str(cfg["lr_backbone"]),
        "--lr-adapter", str(cfg["lr_adapter"]),
        "--momentum", str(cfg["momentum"]),
        "--clipping", str(cfg["clipping"]),
        "--alpha", str(cfg["alpha"]),
        "--beta", str(cfg["beta"]),
        "--distillation", str(cfg["distillation"]),
        "--num-workers", str(cfg["num_workers"]),
        "--log", str(cfg["log"][0] if isinstance(cfg["log"], list)
                   else cfg["log"]),
        "--seed", str(seed),
        "--exp-name", exp_name,
        "--results-path", str(run_dir),
        "--network", str(cfg.get("network", "resnet18")),
    ]
    if cfg.get("pair_preserve") is True:
        argv.append("--pair-preserve")
    if cfg.get("normalize") is True:
        argv.append("--normalize")
    if cfg.get("rotation") is True:
        argv.append("--rotation")
    return argv


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["B0-RESET", "B0-IUSM"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--gpu", type=int, required=True)
    ap.add_argument("--nepochs", type=int, default=200)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--tag", default="fsccl75")
    ap.add_argument("--official-config", required=True,
                    help="OFFICIAL_CONFIG_AUDIT.json")
    ap.add_argument("--data-root", default=DEFAULT_DATA)
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--expected-commit", default="")
    ap.add_argument("--official-ref-acc-tag", default="")
    args = ap.parse_args()

    repo_path = pathlib.Path(args.repo).resolve()
    repo = check_repo(repo_path)
    if repo["dirty"]:
        raise RuntimeError(f"FSCCL-75 source tree is dirty: {repo}")
    if args.expected_commit and repo["commit"] != args.expected_commit:
        raise RuntimeError(
            f"commit mismatch: {repo['commit']} != {args.expected_commit}")

    audit = json.loads(pathlib.Path(args.official_config).read_text(
        encoding="utf-8"))
    if audit.get("consistent") is not True:
        raise RuntimeError("official config audit is not consistent")
    cfg = audit["common_config"]
    official_config_sha = sha256_file(pathlib.Path(args.official_config))

    iusm = args.arm == "B0-IUSM"
    approach = "bicyc_iusm_b0" if iusm else "bicyc"
    protocol = dict(cfg)
    protocol.update({
        "approach": approach,
        "seed": int(args.seed),
        "nepochs": int(args.nepochs),
        "arm": args.arm,
        "iusm_enabled": bool(iusm),
    })
    base_protocol_hash = canonical_hash(cfg)
    protocol_hash = canonical_hash(protocol)
    run_id = (
        f"{args.arm}_s{args.seed}_{repo['commit'][:12]}_"
        f"{protocol_hash[:12]}_{args.tag}")
    run_dir = reserve_run_dir(pathlib.Path(args.run_root), run_id)
    exp_name = f"B0_SMOKE_{args.nepochs}EP_s{args.seed}_{args.arm}"
    argv = build_argv(cfg, approach, args.seed, args.nepochs, run_dir, exp_name)

    requested = {
        "arm": args.arm,
        "approach": approach,
        "seed": int(args.seed),
        "nepochs": int(args.nepochs),
        "iusm_enabled": bool(iusm),
        "official_config": cfg,
        "official_config_path": str(args.official_config),
        "official_config_sha256": official_config_sha,
        "argv": argv,
        "repo": repo,
        "data_root": args.data_root,
        "tag": args.tag,
    }
    write_json(run_dir / "requested_config.json", requested)
    effective = dict(requested)
    effective["resolved"] = {
        "CUDA_VISIBLE_DEVICES": str(args.gpu),
        "PYTHONPATH": str(SRC) + ":" + str(repo_path / "fsccl61" / "pipeline"),
        "LD_LIBRARY_PATH": ENV_LIB,
    }
    write_json(run_dir / "effective_config.json", effective)
    config_hashes = {
        "official_config_sha256": official_config_sha,
        "base_protocol_hash": base_protocol_hash,
        "run_protocol_hash": protocol_hash,
    }
    write_json(run_dir / "config_hash.json", config_hashes)
    manifest = source_manifest(repo_path)
    write_json(run_dir / "source_manifest.json", manifest)
    write_json(run_dir / "env.json", {
        k: v for k, v in os.environ.items()
        if k.startswith("GLIA_") or k in
        ("CUDA_VISIBLE_DEVICES", "PYTHONPATH", "LD_LIBRARY_PATH")
    })

    started = {
        "status": "STARTED",
        "created_utc": utc(),
        "run_id": run_dir.name,
        "arm": args.arm,
        "approach": approach,
        "seed": int(args.seed),
        "nepochs": int(args.nepochs),
        "commit": repo["commit"],
        "parents": repo["parents"],
        "branch": repo["branch"],
        "tree": repo["tree"],
        "argv": argv,
        "base_protocol_hash": base_protocol_hash,
        "run_protocol_hash": protocol_hash,
        "official_config_sha256": official_config_sha,
        "source_manifest_sha256": manifest["manifest_sha256"],
        "source_manifest_n_files": manifest["n_files"],
    }
    write_json(run_dir / "run_record.json", started)

    # B0 only: remove all H6/LEBT variables before importing the official path.
    for key in list(os.environ):
        if key.startswith("GLIA_"):
            del os.environ[key]
    if iusm:
        os.environ["GLIA_IUSM_B0"] = "1"
        os.environ["GLIA_IUSM_B0_AUDIT_PATH"] = str(run_dir / "iusm_audit.jsonl")
        os.environ["GLIA_IUSM_B0_STATE_DIR"] = str(run_dir / "iusm_states")
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    os.environ["PYTHONHASHSEED"] = str(args.seed)
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["MKL_NUM_THREADS"] = "4"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    old_ld = os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["LD_LIBRARY_PATH"] = ENV_LIB + ((":" + old_ld) if old_ld else "")
    os.environ["PYTHONPATH"] = str(SRC) + ":" + str(repo_path / "fsccl61" / "pipeline")
    sys.path.insert(0, str(repo_path / "fsccl61" / "pipeline"))
    sys.path.insert(0, str(SRC))

    os.chdir(repo_path / "src")
    from datasets.dataset_config import dataset_config
    dataset_config["cifar100_icarl"]["path"] = args.data_root

    try:
        import main_incremental
        main_incremental.main(argv)
    except Exception as exc:
        failed = dict(started)
        failed.update({
            "status": "FAILED",
            "failed_utc": utc(),
            "error_type": type(exc).__name__,
            "error": str(exc),
            "traceback": traceback.format_exc(),
        })
        write_json(run_dir / "run_record.json", failed)
        raise

    acc_tag = find_acc_tag(run_dir)
    metrics = compute_metrics(acc_tag)
    audit_path = run_dir / "iusm_audit.jsonl"
    lifecycle = parse_audit(audit_path)
    if iusm:
        if lifecycle["saves"] != 10 or lifecycle["restores"] != 9:
            raise RuntimeError(
                f"IUSM lifecycle incomplete: {lifecycle['saves']} saves, "
                f"{lifecycle['restores']} restores")
        if lifecycle["save_tasks"] != list(range(10)):
            raise RuntimeError(f"invalid save tasks: {lifecycle['save_tasks']}")
        if lifecycle["restore_tasks"] != list(range(1, 10)):
            raise RuntimeError(f"invalid restore tasks: {lifecycle['restore_tasks']}")
        if not lifecycle["all_state_params_positive"]:
            raise RuntimeError("IUSM captured empty state")

    mod = importlib.import_module(f"approach.{approach}")
    cls = mod.Appr
    mro = [f"{x.__module__}.{x.__name__}" for x in cls.__mro__[:4]]
    identity = {
        "requested_arm": args.arm,
        "instantiated_approach": f"approach.{approach}.Appr",
        "mro_head": mro,
        "iusm_enabled": bool(iusm),
        "seed": int(args.seed),
        "nepochs": int(args.nepochs),
        "runtime_commit": repo["commit"],
        "runtime_branch": repo["branch"],
        "runtime_tree": repo["tree"],
        "bicyc": {
            "path": str(repo_path / "src" / "approach" / "bicyc.py"),
            "sha256": sha256_file(repo_path / "src" / "approach" / "bicyc.py"),
            "git_blob_sha": git_text(
                repo_path, "hash-object", "src/approach/bicyc.py"),
        },
        "base_protocol_hash": base_protocol_hash,
        "run_protocol_hash": protocol_hash,
        "official_config_sha256": official_config_sha,
        "source_manifest_sha256": manifest["manifest_sha256"],
        "iusm_audit_path": str(audit_path) if iusm else "",
        "iusm_state_dir": str(run_dir / "iusm_states") if iusm else "",
        "iusm_audit": lifecycle,
    }
    write_json(run_dir / "runtime_identity.json", identity)

    summary = {
        "arm": args.arm,
        "approach": approach,
        "stage": f"{args.nepochs}ep",
        "seed": int(args.seed),
        "gpu": int(args.gpu),
        "A_last": metrics["A_last"],
        "A_inc": metrics["A_inc"],
        "ForgetF9": metrics["ForgetF9"],
        "ForgetF10": metrics["ForgetF10"],
        "mean_final": metrics["mean_final"],
        "mean_diag": metrics["mean_diag"],
        "forget_task": metrics["forget_task"],
        "matrix": metrics["matrix"],
        "acc_tag": str(acc_tag),
        "acc_tag_sha256": sha256_file(acc_tag),
        "runtime_identity": str(run_dir / "runtime_identity.json"),
        "config_hash": protocol_hash,
        "base_protocol_hash": base_protocol_hash,
        "official_config_sha256": official_config_sha,
        "source_manifest_sha256": manifest["manifest_sha256"],
        "iusm_enabled": bool(iusm),
        "iusm_audit": lifecycle,
    }
    if args.official_ref_acc_tag:
        ref = pathlib.Path(args.official_ref_acc_tag)
        if not ref.is_file():
            raise RuntimeError(f"official reference acc_tag missing: {ref}")
        ref_metrics = compute_metrics(ref)
        summary["official_ref"] = {
            "acc_tag": str(ref),
            "acc_tag_sha256": sha256_file(ref),
            "A_last": ref_metrics["A_last"],
            "A_inc": ref_metrics["A_inc"],
            "ForgetF9": ref_metrics["ForgetF9"],
            "ForgetF10": ref_metrics["ForgetF10"],
            "delta_A_last": metrics["A_last"] - ref_metrics["A_last"],
            "delta_A_inc": metrics["A_inc"] - ref_metrics["A_inc"],
            "delta_ForgetF9": metrics["ForgetF9"] - ref_metrics["ForgetF9"],
            "delta_ForgetF10": metrics["ForgetF10"] - ref_metrics["ForgetF10"],
            "per_task_final_delta": [
                a - b for a, b in zip(metrics["mean_final"],
                                     ref_metrics["mean_final"])
            ],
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
        "summary_sha256": sha256_file(run_dir / "summary.json"),
    })
    write_json(run_dir / "run_record.json", completed)
    print("[FSCCL75_RUNNER]", json.dumps({
        "arm": args.arm, "seed": args.seed, "run_id": run_dir.name,
        "A_last": metrics["A_last"], "A_inc": metrics["A_inc"],
        "ForgetF9": metrics["ForgetF9"], "ForgetF10": metrics["ForgetF10"],
        "iusm_saves": lifecycle["saves"],
        "iusm_restores": lifecycle["restores"],
    }, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
