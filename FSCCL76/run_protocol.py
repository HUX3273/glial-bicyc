#!/usr/bin/env python3
"""FSCCL-76 protocol runner: P0/P1/P2/P3 × B0/H6 × T10/T20.

Key invariants
--------------
* H6 is the frozen Stage-3 H6_eff unless protocol=P3, where the only change is
  the pre-registered H6-EFF-PHASE20 stage-boundary profile.
* Baseline H6 keeps GLIA_APG_TASK_PROJ unset/0; H6-TCR is an explicit,
  separately hashed opt-in candidate profile with runtime projection audits.
* Class orders come from the Stage-0 protocol JSON; they are never generated
  from a seed.
* Runtime config, task indices and prototype/adapter dimensions are audited.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys
import traceback
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
PIPELINE = ROOT / "fsccl61" / "pipeline"
PROTOCOL_DIR = ROOT / "FSCCL76" / "protocol"
DATA = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100")
ENV_LIB = "/home/hxz/miniconda3/envs/jittor_env/lib"

sys.path.insert(0, str(ROOT))
from FSCCL76 import audit as A  # noqa: E402

PROTOCOL_FILES = {
    "P0": "P0_CANONICAL_T10.json",
    "P1": "P1_PERMUTATION_A_T10.json",
    "P2": "P2_PERMUTATION_B_T10.json",
    "P3": "P3_CANONICAL_T20.json",
}

OFFICIAL_BLOBS = {
    "src/approach/bicyc.py": "b6b82e4308066d209fd40670d145b8052a4cec49",
    "src/main_incremental.py": "7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2",
    "src/datasets/data_loader.py": "9e189e571028d0711ded9e7fc6a48e5f109273b1",
    "src/datasets/dataset_config.py": "93982ecf518d202f07b480012c4626b53b213ba7",
    "src/approach/models/resnet18.py": "0be05d150fca538f79a13246f970e67c6971af6c",
    "src/utils.py": "a1ce737a39d7417bf76be05928c1fb529f38ddad",
    "src/approach/__init__.py": "bfc334c7f2c34407c4a70b208ac0f483a1786619",
}
OFFICIAL_BASELINE_SHA = "72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2"
OFFICIAL_METADATA_SHA = "3e9deda33eba9ca70d1915ef4108d3e20a984dcb8cf3be7557798cac5841a05e"


def git(repo: pathlib.Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()


def repo_identity(repo: pathlib.Path) -> dict[str, Any]:
    commit = git(repo, "rev-parse", "HEAD")
    dirty = bool(git(repo, "status", "--porcelain"))
    return {"commit": commit, "dirty": dirty, "source_tree": str(repo / "src")}


def source_manifest(repo: pathlib.Path) -> dict[str, Any]:
    raw = git(repo, "ls-files", "src", "FSCCL76", "fsccl61/pipeline")
    files = [x.strip() for x in raw.splitlines() if x.strip()]
    out: dict[str, str] = {}
    for rel in files:
        p = repo / rel
        if p.is_file():
            out[rel] = A.sha256_file(p)
    payload = json.dumps(out, sort_keys=True, separators=(",", ":")).encode()
    return {
        "files": out,
        "n_files": len(out),
        "manifest_sha256": A.sha256_bytes(payload),
        "commit": git(repo, "rev-parse", "HEAD"),
    }


def git_blob(repo: pathlib.Path, rel: str) -> str:
    return git(repo, "hash-object", rel)


def verify_official_source(repo: pathlib.Path, method: str) -> dict[str, Any]:
    checks = {}
    if method == "B0":
        for rel, expected in OFFICIAL_BLOBS.items():
            got = git_blob(repo, rel)
            if got != expected:
                raise RuntimeError(f"official blob mismatch {rel}: {got} != {expected}")
            checks[rel] = {"blob": got, "expected": expected, "ok": True}
    else:
        # H6 is not the official B0 source tree, but it must still use the same
        # data loader / main loop / dataset config / model definitions.
        for rel in (
            "src/main_incremental.py",
            "src/datasets/data_loader.py",
            "src/datasets/dataset_config.py",
            "src/approach/models/resnet18.py",
            "src/utils.py",
            "src/approach/__init__.py",
        ):
            got = git_blob(repo, rel)
            expected = OFFICIAL_BLOBS[rel]
            if got != expected:
                raise RuntimeError(f"shared official blob mismatch {rel}: {got} != {expected}")
            checks[rel] = {"blob": got, "expected": expected, "ok": True}
        for rel in (
            "src/approach/bicyc_lebt.py",
            "src/approach/bicyc_lebt_apg.py",
            "src/approach/bicyc_apg.py",
            "src/approach/glia61/config.py",
        ):
            checks[rel] = {"blob": git_blob(repo, rel)}
        return checks
    return checks


def check_data(data_root: pathlib.Path) -> dict[str, Any]:
    train = data_root / "cifar-100-python" / "train"
    test = data_root / "cifar-100-python" / "test"
    if not train.is_file() or not test.is_file():
        raise FileNotFoundError(f"CIFAR-100 train/test not found under {data_root}")
    train_md5 = A.md5_file(train)
    test_md5 = A.md5_file(test)
    if train_md5 != "16019d7e3df5f24257cddd939b257f8d":
        raise RuntimeError(f"train MD5 mismatch: {train_md5}")
    if test_md5 != "f0ef6b0ae62326f3e7ffdfab6717acfc":
        raise RuntimeError(f"test MD5 mismatch: {test_md5}")
    return {
        "data_root": str(data_root),
        "train": str(train),
        "test": str(test),
        "train_md5": train_md5,
        "test_md5": test_md5,
    }


def load_protocol(name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    path = PROTOCOL_DIR / PROTOCOL_FILES[name]
    protocol = A.load_json(path)
    info = A.validate_protocol(protocol)
    return protocol, info


def b0_argv(
    *,
    n_epochs: int,
    seed: int,
    run_name: str,
    run_dir: pathlib.Path,
    num_tasks: int,
    classes_per_task: int,
) -> list[str]:
    return [
        "--gpu", "0",
        "--approach", "bicyc",
        "--datasets", "cifar100_icarl",
        "--num-tasks", str(num_tasks),
        "--nc-first-task", str(classes_per_task),
        "--nepochs", str(n_epochs),
        "--batch-size", "256",
        "--criterion", "ce",
        "--classifier", "bayes",
        "--S", "64",
        "--lamb", "5.0",
        "--lambda-bi", "5.0",
        "--lambda-cycle", "2.0",
        "--pair-preserve",
        "--lambda-pair", "0.05",
        "--lr", "0.1",
        "--weight-decay", "0.0005",
        "--lr-backbone", "0.01",
        "--lr-adapter", "0.01",
        "--momentum", "0.9",
        "--clipping", "1",
        "--alpha", "1.0",
        "--beta", "1.0",
        "--normalize",
        "--rotation",
        "--distillation", "projected_bi",
        "--num-workers", "4",
        "--log", "disk",
        "--seed", str(seed),
        "--exp-name", run_name,
        "--results-path", str(run_dir),
    ]


def h6_argv(
    *,
    n_epochs: int,
    seed: int,
    run_name: str,
    run_dir: pathlib.Path,
    protocol: str,
    diag_dir: pathlib.Path,
) -> list[str]:
    t = 20 if protocol == "P3" else 10
    argv = [
        "--gpu", "0",
        "--approach", "bicyc_h6_phase20" if protocol == "P3" else "bicyc_lebt_apg",
        "--datasets", "cifar100_icarl",
        "--num-tasks", str(t),
        "--nc-first-task", "5" if t == 20 else "10",
        "--nepochs", str(n_epochs),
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
        "--seed", str(seed),
        "--exp-name", run_name,
        "--results-path", str(run_dir),
        "--apg-mode", "lebt_apg_transport_aware",
        "--apg-beta", "1.0",
        "--apg-seed", str(seed),
        "--apg-horizon-tasks", "1.0",
        "--apg-stage", "AR20" if t == 20 else "AR10",
        "--apg-diag-path", str(diag_dir / f"apg_s{seed}.jsonl"),
    ]
    return argv


def find_acc_tag(run_dir: pathlib.Path) -> pathlib.Path:
    hits = sorted(run_dir.rglob("acc_tag-*.txt"), key=lambda p: p.stat().st_mtime)
    if not hits:
        raise FileNotFoundError(f"no acc_tag-*.txt under {run_dir}")
    return hits[-1]


def _write_failure(run_dir: pathlib.Path, exc: BaseException, started: dict[str, Any]) -> None:
    path = run_dir / "failure.json"
    A.write_json(path, {
        "status": "FAILED",
        "type": type(exc).__name__,
        "message": str(exc),
        "traceback": traceback.format_exc(),
        "started": started,
        "failed_utc": A.utc_now(),
    })
    try:
        from run_manager import write_run_record
        rec = dict(started)
        rec.update({
            "status": "FAILED",
            "failed_utc": A.utc_now(),
            "failure": str(path),
            "error": f"{type(exc).__name__}: {exc}",
        })
        write_run_record(str(run_dir), rec)
    except Exception:
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True, choices=sorted(PROTOCOL_FILES))
    ap.add_argument("--method", required=True, choices=["B0", "H6", "H6-TCR", "H6-RAS", "H6-RPB", "H6-EWK", "H6-EAPG", "H6-TEMA1B"])
    ap.add_argument("--candidate-profile", default="")
    ap.add_argument("--seed", required=True, type=int)
    ap.add_argument("--gpu", required=True, type=int)
    ap.add_argument("--nepochs", required=True, type=int)
    ap.add_argument("--stage", default="validation", choices=["smoke", "validation", "formal"])
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--tag", default="")
    ap.add_argument("--data-root", default=str(DATA))
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    is_h6 = args.method in ("H6", "H6-TCR", "H6-RAS", "H6-RPB", "H6-EWK", "H6-EAPG", "H6-TEMA1B")
    is_tcr = args.method == "H6-TCR"
    is_ras = args.method == "H6-RAS"
    is_rpb = args.method == "H6-RPB"
    is_ewk = args.method == "H6-EWK"
    is_eapg = args.method == "H6-EAPG"
    is_tema1b = args.method == "H6-TEMA1B"
    is_h6_candidate = is_tcr or is_ras or is_rpb or is_ewk or is_eapg or is_tema1b

    if args.gpu in (0, 2):
        raise RuntimeError(f"GPU {args.gpu} is excluded by FSCCL-76 scheduling policy")
    repo = pathlib.Path(args.repo).resolve()
    identity = repo_identity(repo)
    if identity["dirty"]:
        raise RuntimeError(f"source tree is dirty, refusing to train:\n{identity}")

    candidate_profile_name = ""
    candidate_profile_path = ""
    candidate_profile_sha256 = ""
    candidate_env = {}
    if is_h6_candidate:
        default_profile = ("h6_tcr_v1.json" if is_tcr else
                           "h6_ras_v1.json" if is_ras else
                           "h6_rpb_v1.json" if is_rpb else
                           "h6_eapg_v1.json" if is_eapg else
                            "h6_tema_v1b.json" if is_tema1b else "h6_ewk_v1.json")
        profile_path = pathlib.Path(args.candidate_profile) if args.candidate_profile else (
            repo / "H6_GENERALIZATION" / "profiles" / default_profile
        )
        if not profile_path.is_absolute():
            profile_path = repo / profile_path
        profile_path = profile_path.resolve()
        if not profile_path.is_file() or not profile_path.is_relative_to(repo):
            raise RuntimeError(f"invalid H6 candidate profile path: {profile_path}")
        profile_data = json.loads(profile_path.read_text(encoding="utf-8"))
        candidate_profile_name = str(profile_data.get("name", "")).strip()
        candidate_env = {
            str(k): str(v) for k, v in profile_data.get("added_environment", {}).items()
        }
        if is_tcr:
            allowed_keys = {
                "GLIA_H6_TCR", "GLIA_APG_TASK_PROJ", "GLIA_APG_TASK_K",
                "GLIA_APG_TASK_TEMP", "GLIA_APG_TASK_MIX", "GLIA_APG_TASK_BASE",
            }
            if not candidate_profile_name or set(candidate_env) != allowed_keys:
                raise RuntimeError("H6-TCR profile must name exactly the six approved environment keys")
            if candidate_env["GLIA_H6_TCR"] != "1" or candidate_env["GLIA_APG_TASK_PROJ"] != "1":
                raise RuntimeError("H6-TCR profile must explicitly enable GLIA_H6_TCR=1 and TASK_PROJ=1")
            task_k = int(candidate_env["GLIA_APG_TASK_K"])
            task_temp = float(candidate_env["GLIA_APG_TASK_TEMP"])
            task_mix = float(candidate_env["GLIA_APG_TASK_MIX"])
            task_base = float(candidate_env["GLIA_APG_TASK_BASE"])
            if not (1 <= task_k <= 64 and task_temp > 0 and 0 <= task_mix <= 1 and 0 <= task_base <= 1):
                raise RuntimeError(f"invalid H6-TCR hyperparameters: {candidate_env}")
        elif is_ras:
            allowed_keys = {
                "GLIA_H6_RETENTION_SCHEDULE", "GLIA_H6_RETENTION_REFERENCE_RATIO",
                "GLIA_H6_RETENTION_ALPHA", "GLIA_H6_RETENTION_MAX_SCALE",
            }
            if not candidate_profile_name or set(candidate_env) != allowed_keys:
                raise RuntimeError("H6-RAS profile must name exactly the four approved environment keys")
            if candidate_env["GLIA_H6_RETENTION_SCHEDULE"] != "old_new_log_v1":
                raise RuntimeError("H6-RAS must enable old_new_log_v1")
            ref_ratio = float(candidate_env["GLIA_H6_RETENTION_REFERENCE_RATIO"])
            alpha = float(candidate_env["GLIA_H6_RETENTION_ALPHA"])
            max_scale = float(candidate_env["GLIA_H6_RETENTION_MAX_SCALE"])
            if not (math.isfinite(ref_ratio) and ref_ratio > 0 and math.isfinite(alpha) and alpha >= 0 and math.isfinite(max_scale) and max_scale >= 1):
                raise RuntimeError(f"invalid H6-RAS hyperparameters: {candidate_env}")
        elif is_rpb:
            allowed_keys = {
                "GLIA_APG_OLD_BUDGET_SCHEDULE",
                "GLIA_APG_OLD_BUDGET_REFERENCE_RATIO",
            }
            if not candidate_profile_name or set(candidate_env) != allowed_keys:
                raise RuntimeError("H6-RPB profile must name exactly the two approved environment keys")
            if candidate_env["GLIA_APG_OLD_BUDGET_SCHEDULE"] != "ratio_trace_v1":
                raise RuntimeError("H6-RPB must enable ratio_trace_v1")
            ref_ratio = float(candidate_env["GLIA_APG_OLD_BUDGET_REFERENCE_RATIO"])
            if not math.isfinite(ref_ratio) or abs(ref_ratio - 6.0) > 1e-12:
                raise RuntimeError("H6-RPB reference ratio is frozen at 6.0")
        elif is_eapg:
            allowed_keys = {"GLIA_H6_EARLY_APG_START_TASK"}
            if not candidate_profile_name or set(candidate_env) != allowed_keys:
                raise RuntimeError("H6-EAPG profile must name exactly GLIA_H6_EARLY_APG_START_TASK")
            if candidate_env["GLIA_H6_EARLY_APG_START_TASK"] != "1":
                raise RuntimeError("H6-EAPG start task is frozen at 1")
        elif is_tema1b:
            allowed_keys = {"GLIA_H6_TEACHER_EMA_V1B"}
            if not candidate_profile_name or set(candidate_env) != allowed_keys:
                raise RuntimeError("H6-TEMA1B profile must name exactly GLIA_H6_TEACHER_EMA_V1B")
            if candidate_env["GLIA_H6_TEACHER_EMA_V1B"] != "1":
                raise RuntimeError("H6-TEMA1B must enable the separated historical KD teacher")
        else:
            allowed_keys = {"GLIA_H6_EARLY_KD_SCHEDULE", "GLIA_H6_EARLY_KD_TARGET"}
            if not candidate_profile_name or set(candidate_env) != allowed_keys:
                raise RuntimeError("H6-EWK profile must name exactly the two approved environment keys")
            if candidate_env["GLIA_H6_EARLY_KD_SCHEDULE"] != "pre_lebt_b0_anchor_v1":
                raise RuntimeError("H6-EWK must enable pre_lebt_b0_anchor_v1")
            target = float(candidate_env["GLIA_H6_EARLY_KD_TARGET"])
            if not math.isfinite(target) or abs(target - 5.0) > 1e-12:
                raise RuntimeError("H6-EWK target lambda_bi is frozen at official B0 value 5.0")
        candidate_profile_path = str(profile_path.relative_to(repo))
        candidate_profile_sha256 = A.sha256_file(profile_path)
    elif args.candidate_profile:
        raise RuntimeError("--candidate-profile is only valid with an explicit H6 candidate method")

    protocol, pinfo = load_protocol(args.protocol)
    num_tasks = int(pinfo["num_tasks"])
    classes_per_task = int(pinfo["classes_per_task"])
    if args.protocol == "P3":
        if num_tasks != 20 or classes_per_task != 5:
            raise RuntimeError("P3 must be 20 tasks × 5 classes")
    else:
        if num_tasks != 10 or classes_per_task != 10:
            raise RuntimeError(f"{args.protocol} must be 10 tasks × 10 classes")
    flat_order = [int(x) for x in pinfo["flat_order"]]
    task_order = [[int(y) for y in x] for x in pinfo["task_order"]]

    # Set data root and class order before importing main_incremental.
    sys.path.insert(0, str(SRC))
    sys.path.insert(0, str(PIPELINE))
    from datasets.dataset_config import dataset_config
    dataset_config["cifar100_icarl"]["path"] = str(args.data_root)
    dataset_config["cifar100_icarl"]["class_order"] = list(flat_order)

    data_identity = check_data(pathlib.Path(args.data_root))
    official_checks = verify_official_source(repo, args.method)

    # Build the H6 identity/profile before any training.
    h6_profile = None
    h6_base_hash = ""
    if is_h6:
        if args.protocol == "P3":
            from approach.bicyc_h6_phase20 import PHASE20_HASH, PHASE20_PROFILE
            h6_profile = dict(PHASE20_PROFILE)
            h6_base_hash = PHASE20_HASH
            h6_name = "H6-EFF-PHASE20"
        else:
            from approach.glia61.config import FROZEN_H6_EFF, config_hash
            h6_profile = {str(k): str(v) for k, v in FROZEN_H6_EFF.items()}
            h6_base_hash = config_hash(h6_profile)
            h6_name = "H6_eff"
        A.assert_h6_profile(h6_profile, h6_base_hash, h6_name)
        if h6_base_hash == A.EXPECTED_H6_HASH:
            if int(h6_profile["GLIA_LEBT_START_TASK"]) != 5:
                raise RuntimeError("H6_eff LEBT start != 5")
            if int(h6_profile["GLIA_APG_START_TASK"]) != 6:
                raise RuntimeError("H6_eff APG start != 6")
        elif h6_base_hash == A.EXPECTED_PHASE20_HASH:
            A.assert_phase20(h6_profile)
        else:
            raise RuntimeError(f"unrecognized H6 profile hash: {h6_base_hash}")
        if len(str(h6_profile["GLIA_LEBT_LAMBDA_TASK_SCALES"]).split(",")) != num_tasks:
            raise RuntimeError(
                f"scale count {len(str(h6_profile['GLIA_LEBT_LAMBDA_TASK_SCALES']).split(','))} != {num_tasks}")

    # Run config identity.  For H6, run_config_hash mirrors the Stage-3
    # RESET convention (base + PURE_BASE); the profile name is recorded outside
    # the hash so P0/P1/P2 retain the reusable c973... identity.
    if is_h6:
        run_cfg = dict(h6_profile)
        run_cfg["GLIA_FSCCL61_PURE_BASE"] = "1"
        if is_h6_candidate:
            run_cfg.update(candidate_env)
        run_config_hash = A.config_hash(run_cfg)
        base_config_hash = h6_base_hash
    else:
        run_cfg = {
            "protocol": args.protocol,
            "method": "B0",
            "seed": str(args.seed),
            "num_tasks": str(num_tasks),
            "nc_first_task": str(classes_per_task),
            "nepochs": str(args.nepochs),
            "batch_size": "256",
            "lamb": "5.0",
            "lambda_bi": "5.0",
            "lambda_cycle": "2.0",
            "lambda_pair": "0.05",
            "lr": "0.1",
            "weight_decay": "0.0005",
            "class_order_sha256": pinfo["flat_order_csv_sha256"],
            "loader": "official_loader_v1",
        }
        run_config_hash = A.config_hash(run_cfg)
        base_config_hash = OFFICIAL_BASELINE_SHA

    run_root = pathlib.Path(args.run_root).resolve()
    run_root.mkdir(parents=True, exist_ok=True)
    from run_manager import make_run_id, reserve_run_dir, write_run_record
    arm = f"{args.protocol}_{args.method}_T{num_tasks}"
    run_id = make_run_id(arm, args.seed, identity["commit"], run_config_hash,
                         args.tag or f"fsccl76_{args.stage}")
    run_dir = pathlib.Path(reserve_run_dir(str(run_root), run_id))
    diag_dir = run_dir / "diag"
    diag_dir.mkdir(parents=True, exist_ok=True)
    audit_dir = run_dir / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    appr_policy_dir = audit_dir / "appr_policy"
    appr_policy_dir.mkdir(parents=True, exist_ok=True)

    started = {
        "status": "STARTED",
        "created_utc": A.utc_now(),
        "run_id": run_dir.name,
        "protocol": args.protocol,
        "method": args.method,
        "seed": int(args.seed),
        "gpu": int(args.gpu),
        "nepochs": int(args.nepochs),
        "stage": args.stage,
        "tag": args.tag,
        "commit": identity["commit"],
        "repo": identity,
        "base_config_hash": base_config_hash,
        "run_config_hash": run_config_hash,
        "h6_profile": h6_name if is_h6 else "",
        "candidate_profile": candidate_profile_name,
        "candidate_profile_path": candidate_profile_path,
        "candidate_profile_sha256": candidate_profile_sha256,
        "candidate_env": dict(candidate_env),
        "class_order_csv_sha256": pinfo["flat_order_csv_sha256"],
        "num_tasks": num_tasks,
        "classes_per_task": classes_per_task,
        "argv": sys.argv,
    }
    A.write_json(run_dir / "run_identity.json", started)
    A.write_json(run_dir / "protocol.json", protocol)
    A.write_json(run_dir / "class_order.json", {
        "flat_order": flat_order,
        "task_order": task_order,
        "flat_order_csv_sha256": pinfo["flat_order_csv_sha256"],
        "num_tasks": num_tasks,
        "classes_per_task": classes_per_task,
    })
    A.write_json(run_dir / "official_source.json", official_checks)
    A.write_json(run_dir / "data_identity.json", data_identity)
    A.write_json(run_dir / "source_manifest.json", source_manifest(repo))
    write_run_record(str(run_dir), started)
    print("[FSCCL76] reserved", run_dir, flush=True)

    if args.dry_run:
        print("[FSCCL76] dry-run preflight OK", flush=True)
        return 0

    # Clean slate for all GLIA_* knobs.  Historical parent-shell exports must
    # never silently change a formal run.
    for key in list(os.environ.keys()):
        if key.startswith("GLIA_"):
            del os.environ[key]

    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    os.environ["PYTHONHASHSEED"] = str(args.seed)
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["MKL_NUM_THREADS"] = "4"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    old_ld = os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["LD_LIBRARY_PATH"] = ENV_LIB + ((":" + old_ld) if old_ld else "")
    os.environ["GLIA_FSCCL61_RUN_DIR"] = str(appr_policy_dir)
    os.environ["GLIA_IUSM"] = "0"
    os.environ["GLIA_APG_DIAG_PATH"] = str(diag_dir / f"apg_s{args.seed}.jsonl")
    os.environ["GLIA_DIAG_PATH"] = str(diag_dir / f"lebt_s{args.seed}.jsonl")

    if is_h6:
        for k, v in h6_profile.items():
            os.environ[k] = str(v)
        os.environ["GLIA_FSCCL61_PURE_BASE"] = "1"
        os.environ["GLIA_FSCCL76_H6_PROFILE"] = h6_name
        if is_h6_candidate:
            os.environ.update(candidate_env)
        else:
            os.environ.pop("GLIA_APG_TASK_PROJ", None)
            os.environ.pop("GLIA_H6_TCR", None)
            os.environ.pop("GLIA_H6_TEACHER_EMA", None)
            os.environ.pop("GLIA_H6_TEACHER_EMA_V1B", None)
            A.assert_task_proj_disabled("runner_preflight")
    else:
        for k in ("GLIA_APG_TASK_PROJ", "GLIA_FSCCL76_H6_PROFILE",
                  "GLIA_FSCCL61_PURE_BASE", "GLIA_FSCCL61_ARM",
                  "GLIA_FSCCL61_MECHANISM_JSON", "GLIA_FSCCL_ARM",
                  "GLIA_H6_TEACHER_EMA", "GLIA_H6_TEACHER_EMA_V1B"):
            os.environ.pop(k, None)

    expected_cfg = {k: str(v) for k, v in (h6_profile or {}).items()}
    pre_cfg = A.filter_h6(A.env_snapshot()) if is_h6 else dict(run_cfg)
    A.write_json(audit_dir / "01_env_passed.json", {
        "stage": "passed_env",
        "scope": "H6" if is_h6 else "B0",
        "config": pre_cfg,
        "raw_glia_env": A.env_snapshot(),
    })
    A.write_json(audit_dir / "02_pre_policy.json", {
        "stage": "pre_policy",
        "scope": "H6" if is_h6 else "B0",
        "config": pre_cfg,
    })
    if is_h6:
        errs = A.compare_configs(expected_cfg, pre_cfg)
        if errs:
            raise RuntimeError(f"passed environment differs from frozen profile: {errs}")

    # Explicitly apply the profile once before main_incremental.  The Appr
    # constructor applies it again; the constructor audit verifies both.
    if is_h6:
        if args.protocol == "P3":
            from approach.glia61 import config as glia61_config
            from approach.bicyc_h6_phase20 import PHASE20_PROFILE
            glia61_config.FROZEN_H6_EFF = dict(PHASE20_PROFILE)
        from approach.glia61.config import apply_policy61
        apply_policy61()
        post_apply = A.filter_h6(A.env_snapshot())
        A.write_json(audit_dir / "03_post_policy.json", {
            "stage": "post_policy",
            "scope": "H6",
            "config": post_apply,
            "config_hash": A.config_hash(post_apply),
            "env_hash": os.environ.get("GLIA_FSCCL61_CONFIG_HASH", ""),
        })
        errs = A.compare_configs(expected_cfg, post_apply)
        if errs:
            raise RuntimeError(f"apply_policy61 changed frozen fields: {errs}")
        if A.config_hash(post_apply) != h6_base_hash:
            raise RuntimeError("post-policy hash != profile base hash")
        if not is_tcr:
            A.assert_task_proj_disabled("post_policy")
    else:
        A.write_json(audit_dir / "03_post_policy.json", {
            "stage": "post_policy",
            "scope": "B0",
            "policy": "not_applicable",
            "config": dict(run_cfg),
            "config_hash": run_config_hash,
        })

    # Choose and import the approach implementation.
    if is_h6:
        if args.protocol == "P3":
            import approach.bicyc_h6_phase20 as appr_mod
        else:
            import approach.bicyc_lebt_apg as appr_mod
    else:
        import approach.bicyc as appr_mod
    Appr = appr_mod.Appr
    runtime: dict[str, Any] = {
        "appr": None,
        "pre_train_process_calls": 0,
        "task_proj_branch_true": False,
        "task_proj_calls": 0,
        "operator_calls": 0,
        "operator_task_p_uses": 0,
        "apg_route_calls": {},
        "apg_route_active_calls": {},
        "training_read_written": False,
    }

    def _h6_attrs(obj: Any) -> dict[str, Any]:
        scales = list(getattr(obj, "lebt_lambda_task_scales", []))
        return {
            "lebt_start_task": int(getattr(obj, "lebt_start_task", -1)),
            "apg_start_task": int(getattr(obj, "apg_start_task", -1)),
            "apg_blend": float(getattr(obj, "apg_blend", -1)),
            "apg_old_proj": float(getattr(obj, "apg_old_proj", -1)),
            "apg_old_mix": float(getattr(obj, "apg_old_mix", -1)),
            "apg_mode": str(getattr(obj, "apg_mode", "")),
            "fusion_arm": str(getattr(obj, "fusion_arm", "")),
            "apg_beta": float(getattr(obj, "apg_beta", -1)),
            "apg_refresh": int(getattr(obj, "apg_refresh", -1)),
            "apg_top_k_override": int(getattr(obj, "apg_top_k_override", -1)),
            "apg_free_gain": float(getattr(obj, "apg_free_gain", -1)),
            "apg_horizon_tasks": float(getattr(obj, "apg_horizon_tasks", -1)),
            "lebt_lambda_task_scales": [float(x) for x in scales],
            "task_proj": float(getattr(obj, "task_proj", -1)),
            "task_k": int(getattr(obj, "task_k", -1)),
            "task_temp": float(getattr(obj, "task_temp", -1)),
            "task_mix": float(getattr(obj, "task_mix", -1)),
            "task_proj_base": float(getattr(obj, "task_proj_base", -1)),
            "h6_early_apg_start_task": int(getattr(obj, "h6_early_apg_start_task", "") or -1),
            "h6_teacher_ema_enabled": bool(getattr(obj, "h6_teacher_ema_enabled", False)),
            "h6_teacher_ema_records": list(getattr(obj, "_h6_teacher_ema_records", [])),
            "h6_teacher_alignment_records": list(getattr(obj, "_h6_teacher_alignment_records", [])),
            "h6_teacher_separate": (getattr(obj, "kd_teacher", None) is not None
                                    and getattr(obj, "kd_teacher", None) is not getattr(obj, "old_model", None)),
            "h6_teacher_num_tasks": int(getattr(obj, "h6_teacher_num_tasks", -1)),
            "h6_teacher_ema_decay": float(getattr(obj, "h6_teacher_ema_decay", -1)),
            "h6_early_kd_schedule": str(getattr(obj, "h6_early_kd_schedule", "off")),
            "h6_early_kd_target": float(getattr(obj, "h6_early_kd_target", -1)),
            "h6_early_kd_applied": bool(getattr(obj, "_h6_early_kd_applied", False)),
            "h6_early_kd_records": list(getattr(obj, "_h6_early_kd_records", [])),
            "h6_retention_schedule": str(getattr(obj, "h6_retention_schedule", "off")),
            "h6_retention_applied": bool(getattr(obj, "_h6_retention_schedule_applied", False)),
            "h6_retention_records": list(getattr(obj, "_h6_retention_schedule_records", [])),
            "h6_projection_budget_schedule": str(getattr(obj, "h6_projection_budget_schedule", "off")),
            "h6_projection_budget_reference_ratio": float(getattr(obj, "h6_projection_budget_reference_ratio", -1)),
            "h6_projection_budget_base_rank": int(getattr(obj, "_h6_projection_budget_base_rank", -1)),
            "h6_projection_budget_base_strength": float(getattr(obj, "_h6_projection_budget_base_strength", -1)),
            "h6_projection_budget_records": list(getattr(obj, "_h6_projection_budget_records", [])),
            "apg_old_k": int(getattr(obj, "apg_old_k", -1)),
            "lambda_bi": float(getattr(obj, "lambda_bi", -1)),
            "lamb": float(getattr(obj, "lamb", -1)),
            "lebt_mode": bool(getattr(obj, "lebt_mode", False)),
            "S": int(getattr(obj, "S", -1)),
        }

    orig_init = Appr.__init__

    def audited_init(self, *a, **kw):
        runtime["pre_policy_env"] = A.filter_h6(A.env_snapshot())
        orig_init(self, *a, **kw)
        runtime["appr"] = self
        runtime["post_policy_env"] = A.filter_h6(A.env_snapshot())
        if is_h6:
            post = runtime["post_policy_env"]
            errs = A.compare_configs(expected_cfg, post)
            if errs:
                raise RuntimeError(f"Appr constructor policy changed frozen fields: {errs}")
            if os.environ.get("GLIA_FSCCL61_CONFIG_HASH", "") != h6_base_hash:
                raise RuntimeError("Appr constructor config hash != profile base hash")
            attrs = _h6_attrs(self)
            expected_attrs = {
                "lebt_start_task": int(expected_cfg["GLIA_LEBT_START_TASK"]),
                "apg_start_task": 1 if is_eapg else int(expected_cfg["GLIA_APG_START_TASK"]),
                "apg_blend": float(expected_cfg["GLIA_APG_BLEND"]),
                "apg_old_proj": float(expected_cfg["GLIA_APG_OLD_PROJ"]),
                "task_proj": 1.0 if is_tcr else 0.0,
                "lambda_bi": float(expected_cfg["GLIA_LAMBDA_BI"]),
                "lamb": 1.0,
                "S": 64,
                "h6_teacher_ema_enabled": bool(is_tema1b),
            }
            if is_tema1b:
                expected_attrs.update({
                    "h6_teacher_num_tasks": num_tasks,
                    "h6_teacher_ema_decay": math.exp(-1.0 / float(max(1, num_tasks - 2))) if num_tasks > 2 else 0.0,
                })
            if is_eapg:
                expected_attrs.update({
                    "h6_early_apg_start_task": 1,
                    "h6_early_kd_schedule": "off",
                    "h6_retention_schedule": "off",
                    "h6_projection_budget_schedule": "off",
                    "apg_old_k": int(expected_cfg["GLIA_APG_OLD_K"]),
                    "apg_old_mix": float(expected_cfg["GLIA_APG_OLD_MIX"]),
                    "apg_mode": "plastic",
                    "fusion_arm": "lebt_apg_transport_aware",
                    "apg_beta": 1.0,
                    "apg_refresh": int(expected_cfg["GLIA_APG_REFRESH"]),
                    "apg_top_k_override": int(expected_cfg["GLIA_APG_TOPK"]),
                    "apg_free_gain": float(expected_cfg["GLIA_APG_FREE_GAIN"]),
                    "apg_horizon_tasks": 1.0,
                })
            if is_tcr:
                expected_attrs.update({
                    "task_k": int(candidate_env["GLIA_APG_TASK_K"]),
                    "task_temp": float(candidate_env["GLIA_APG_TASK_TEMP"]),
                    "task_mix": float(candidate_env["GLIA_APG_TASK_MIX"]),
                    "task_proj_base": float(candidate_env["GLIA_APG_TASK_BASE"]),
                })
            if is_ras:
                expected_attrs.update({
                    "h6_retention_schedule": candidate_env["GLIA_H6_RETENTION_SCHEDULE"],
                })
            if is_ewk:
                expected_attrs.update({
                    "h6_early_kd_schedule": candidate_env["GLIA_H6_EARLY_KD_SCHEDULE"],
                    "h6_early_kd_target": float(candidate_env["GLIA_H6_EARLY_KD_TARGET"]),
                    "h6_early_kd_applied": True,
                    "lebt_lambda_task_scales": [
                        float(x) for x in h6_profile["GLIA_LEBT_LAMBDA_TASK_SCALES"].split(",")
                    ],
                    "h6_retention_schedule": "off",
                    "h6_projection_budget_schedule": "off",
                })
            if is_rpb:
                expected_attrs.update({
                    "h6_projection_budget_schedule": candidate_env["GLIA_APG_OLD_BUDGET_SCHEDULE"],
                    "h6_projection_budget_reference_ratio": float(candidate_env["GLIA_APG_OLD_BUDGET_REFERENCE_RATIO"]),
                    "h6_projection_budget_base_rank": int(expected_cfg["GLIA_APG_OLD_K"]),
                    "h6_projection_budget_base_strength": float(expected_cfg["GLIA_APG_OLD_PROJ"]),
                    "apg_old_k": int(expected_cfg["GLIA_APG_OLD_K"]),
                    "h6_retention_schedule": "off",
                    "h6_retention_applied": False,
                })
            for key, want in expected_attrs.items():
                got = attrs[key]
                if isinstance(want, float):
                    if abs(float(got) - want) > 1e-9:
                        raise RuntimeError(f"actual {key}={got} != {want}")
                elif got != want:
                    raise RuntimeError(f"actual {key}={got} != {want}")
            if len(attrs["lebt_lambda_task_scales"]) != num_tasks:
                raise RuntimeError("actual scale count != num_tasks")
            runtime["attrs"] = attrs
            A.write_json(audit_dir / "03_post_policy.json", {
                "stage": "post_policy_after_appr_init",
                "scope": "H6",
                "config": post,
                "config_hash": A.config_hash(post),
                "env_hash": os.environ.get("GLIA_FSCCL61_CONFIG_HASH", ""),
                "actual_attrs": attrs,
                "profile": h6_name,
                "base_config_hash": h6_base_hash,
            })
        else:
            attrs = {
                "lamb": float(getattr(self, "lamb", -1)),
                "lambda_bi": float(getattr(self, "lambda_bi", -1)),
                "S": int(getattr(self, "S", -1)),
            }
            runtime["attrs"] = attrs
            if abs(attrs["lamb"] - 5.0) > 1e-9 or abs(attrs["lambda_bi"] - 5.0) > 1e-9:
                raise RuntimeError(f"B0 attrs mismatch: {attrs}")

    Appr.__init__ = audited_init

    if is_eapg and hasattr(Appr, "_route_features"):
        orig_route_features = Appr._route_features

        def audited_route_features(self, features, t, P_np):
            result = orig_route_features(self, features, t, P_np)
            task = int(t)
            if task >= 0:
                key = str(task)
                runtime["apg_route_calls"][key] = runtime["apg_route_calls"].get(key, 0) + 1
                if result and result[0] is not features:
                    runtime["apg_route_active_calls"][key] = (
                        runtime["apg_route_active_calls"].get(key, 0) + 1
                    )
            return result

        Appr._route_features = audited_route_features

    if is_h6 and hasattr(Appr, "pre_train_process"):
        orig_pre = Appr.pre_train_process

        def audited_pre(self, t, trn_loader, *a, **kw):
            runtime["pre_train_process_calls"] += 1
            tp = float(getattr(self, "task_proj", -1))
            if tp > 0.0:
                runtime["task_proj_branch_true"] = True
            if is_tcr and abs(tp - 1.0) > 1e-9:
                raise RuntimeError(f"H6-TCR task_proj={tp} != 1.0")
            if not is_tcr and tp > 0.0:
                raise RuntimeError(f"baseline H6 task-risk projection unexpectedly active: {tp}")
            result = orig_pre(self, t, trn_loader, *a, **kw)
            if is_tcr and int(t) >= 2 and getattr(self, "_task_p", None) is None:
                raise RuntimeError(f"H6-TCR failed to build task projector at task {t}")
            if is_ewk:
                records = list(getattr(self, "_h6_early_kd_records", []))
                scales = [float(x) for x in getattr(self, "lebt_lambda_task_scales", [])]
                base_scales = [float(x) for x in h6_profile["GLIA_LEBT_LAMBDA_TASK_SCALES"].split(",")]
                target = float(candidate_env["GLIA_H6_EARLY_KD_TARGET"])
                base_lambda = float(self.lambda_bi)
                start = int(self.lebt_start_task)
                if len(records) != num_tasks or len(scales) != num_tasks:
                    raise RuntimeError("H6-EWK schedule length does not match task count")
                for j, rec in enumerate(records):
                    active = 1 <= j < start
                    multiplier = target / base_lambda if active else 1.0
                    want = base_scales[j] * multiplier
                    actual_want = want if j <= int(t) else base_scales[j]
                    if int(rec.get("task", -1)) != j or bool(rec.get("active")) != active:
                        raise RuntimeError(f"H6-EWK record identity mismatch at task {j}")
                    if abs(float(rec.get("final_scale", -1)) - want) > 1e-9:
                        raise RuntimeError(f"H6-EWK frozen schedule mismatch at task {j}")
                    if abs(scales[j] - actual_want) > 1e-9:
                        raise RuntimeError(f"H6-EWK applied/future scale mismatch at task {j}")
                    if abs(float(rec.get("effective_lambda_bi", -1)) - base_lambda * want) > 1e-8:
                        raise RuntimeError(f"H6-EWK effective lambda_bi mismatch at task {j}")
                current = dict(records[int(t)])
                if abs(float(current.get("runtime_scale", -1)) - scales[int(t)]) > 1e-9:
                    raise RuntimeError(f"H6-EWK current task scale was not installed at task {t}")
                runtime["early_kd_schedule"] = records[: int(t) + 1]
            if is_ras:
                if not bool(getattr(self, "_h6_retention_schedule_applied", False)): 
                    raise RuntimeError("H6-RAS did not apply its task-ratio retention schedule")
                records = list(getattr(self, "_h6_retention_schedule_records", []))
                scales = list(getattr(self, "lebt_lambda_task_scales", []))
                base_scales = [float(x) for x in h6_profile["GLIA_LEBT_LAMBDA_TASK_SCALES"].split(",")]
                if len(records) != int(t) + 1 or len(scales) != num_tasks:
                    raise RuntimeError(
                        f"H6-RAS schedule prefix mismatch at task {t}: records={len(records)}, scales={len(scales)}"
                    )
                for j, rec in enumerate(records):
                    if int(rec["task"]) != j or abs(float(scales[j]) - float(rec["final_scale"])) > 1e-9:
                        raise RuntimeError(f"H6-RAS scale record mismatch at task {j}")
                for j in range(int(t) + 1, num_tasks):
                    if abs(float(scales[j]) - base_scales[j]) > 1e-9:
                        raise RuntimeError(f"H6-RAS modified future task scale {j} before its task boundary")
                runtime["retention_schedule"] = {
                    "records": records,
                    "scales": [float(x) for x in scales],
                }
            if is_rpb:
                records = list(getattr(self, "_h6_projection_budget_records", []))
                if len(records) != int(t) + 1:
                    raise RuntimeError(
                        f"H6-RPB schedule prefix mismatch at task {t}: records={len(records)}"
                    )
                rec = records[-1]
                if int(rec.get("task", -1)) != int(t):
                    raise RuntimeError("H6-RPB schedule task index mismatch")
                prefix = [int(x) for x in list(self.task_offset)]
                incoming = len(set(int(x) for x in trn_loader.dataset.labels))
                if len(prefix) != int(t) + 1 or int(rec["old_classes"]) != int(prefix[-1]):
                    raise RuntimeError(f"H6-RPB schedule old-class boundary mismatch at task {t}")
                old_means = getattr(self, "means", None)
                if old_means is None or int(old_means.shape[0]) != int(prefix[-1]):
                    raise RuntimeError(f"H6-RPB stored old means do not match task_offset at task {t}")
                if int(rec["incoming_classes"]) != incoming:
                    raise RuntimeError(f"H6-RPB incoming class count mismatch at task {t}")
                budget_builder = getattr(appr_mod, "build_h6_projection_budget", None)
                if budget_builder is None:
                    from approach.bicyc_lebt_apg import build_h6_projection_budget as budget_builder
                expected_rank, expected_strength, expected = budget_builder(
                    int(prefix[-1]), incoming,
                    reference_ratio=float(candidate_env["GLIA_APG_OLD_BUDGET_REFERENCE_RATIO"]),
                    base_rank=int(expected_cfg["GLIA_APG_OLD_K"]),
                    base_strength=float(expected_cfg["GLIA_APG_OLD_PROJ"]),
                    feature_dim=int(getattr(self, "S", 64)),
                )
                active = int(t) >= int(self.apg_start_task)
                rank_want = expected_rank if active else int(expected_cfg["GLIA_APG_OLD_K"])
                strength_want = expected_strength if active else float(expected_cfg["GLIA_APG_OLD_PROJ"])
                if bool(rec.get("apg_active")) != active:
                    raise RuntimeError(f"H6-RPB active flag mismatch at task {t}")
                if int(rec.get("scheduled_rank", -1)) != rank_want:
                    raise RuntimeError(f"H6-RPB recorded rank mismatch at task {t}")
                if abs(float(rec.get("scheduled_strength", -1)) - strength_want) > 1e-9:
                    raise RuntimeError(f"H6-RPB recorded strength mismatch at task {t}")
                if int(getattr(self, "apg_old_k", -1)) != rank_want:
                    raise RuntimeError(f"H6-RPB runtime rank mismatch at task {t}")
                if abs(float(getattr(self, "apg_old_proj", -1)) - strength_want) > 1e-9:
                    raise RuntimeError(f"H6-RPB runtime strength mismatch at task {t}")
                if active:
                    if abs(float(rec["scheduled_trace_budget"]) - 8.0) > 1e-8:
                        raise RuntimeError(f"H6-RPB trace budget changed at task {t}")
                    if abs(float(rec["effective_trace_budget"]) - 8.0) > 1e-8:
                        raise RuntimeError(f"H6-RPB realized trace budget changed at task {t}")
                    if int(rec["basis_rank"]) != rank_want:
                        raise RuntimeError(f"H6-RPB actual basis rank mismatch at task {t}")
                runtime["projection_budget_schedule"] = list(records)
                runtime["projection_budget_last"] = dict(rec)
            return result

        Appr.pre_train_process = audited_pre

    if is_h6 and hasattr(Appr, "_build_task_conditioned_basis"):
        orig_basis = Appr._build_task_conditioned_basis

        def guarded_basis(self, *a, **kw):
            runtime["task_proj_calls"] += 1
            if not is_tcr:
                raise RuntimeError("baseline H6 task-risk projection builder was invoked; STOP")
            result = orig_basis(self, *a, **kw)
            task = int(a[0]) if a else int(kw.get("t", -1))
            A.append_jsonl(audit_dir / "task_projection_diagnostics.jsonl", {
                "task": task,
                "task_proj": float(getattr(self, "task_proj", -1)),
                "records": list(getattr(self, "_task_records", [])),
                "lambdas": list(getattr(self, "_task_lambda", [])),
                "risks": list(getattr(self, "_task_risk", [])),
            })
            return result

        Appr._build_task_conditioned_basis = guarded_basis

    if is_h6 and hasattr(Appr, "_current_operator"):
        orig_operator = Appr._current_operator

        def guarded_operator(self, *a, **kw):
            runtime["operator_calls"] += 1
            tp = float(getattr(self, "task_proj", 0.0))
            if is_tcr:
                if abs(tp - 1.0) > 1e-9:
                    raise RuntimeError(f"H6-TCR task_proj changed at runtime: {tp}")
                if getattr(self, "_task_p", None) is not None:
                    runtime["operator_task_p_uses"] += 1
            else:
                if tp != 0.0:
                    raise RuntimeError("task_proj changed at runtime")
                if getattr(self, "_task_p", None) is not None:
                    runtime["operator_task_p_uses"] += 1
                    raise RuntimeError("task projection operator present despite task_proj=0")
            return orig_operator(self, *a, **kw)

        Appr._current_operator = guarded_operator

    orig_train = Appr.train

    def audited_train(self, t, trn_loader, val_loader, *a, **kw):
        pre = A.audit_task_state(
            self, t, trn_loader,
            expected_classes=task_order[t],
            num_tasks=num_tasks,
            classes_per_task=classes_per_task,
            expect_class_ca=(is_h6),
        )
        if pre["errors"]:
            A.append_jsonl(audit_dir / "task_index_audit.jsonl", pre)
            raise RuntimeError(f"task {t} pre audit failed: {pre['errors']}")
        if not runtime["training_read_written"]:
            runtime["training_read_written"] = True
            actual = _h6_attrs(self) if is_h6 else {
                "lamb": float(getattr(self, "lamb", -1)),
                "lambda_bi": float(getattr(self, "lambda_bi", -1)),
                "S": int(getattr(self, "S", -1)),
            }
            train_cfg = A.filter_h6(A.env_snapshot()) if is_h6 else dict(run_cfg)
            A.write_json(audit_dir / "04_training_read.json", {
                "stage": "training_read",
                "scope": "H6" if is_h6 else "B0",
                "config": train_cfg,
                "actual_attrs": actual,
                "task": int(t),
            })
            if is_h6:
                errs = A.compare_configs(expected_cfg, train_cfg)
                if errs:
                    raise RuntimeError(f"training-read env differs from profile: {errs}")
            # Loader identity from the actual dataset object.
            transform = repr(getattr(trn_loader.dataset, "transform", None))
            loader_audit = {
                "transform_repr": transform,
                "has_random_crop": "RandomCrop" in transform,
                "has_random_horizontal_flip": "RandomHorizontalFlip" in transform,
                "has_trivial_augment_wide": "TrivialAugmentWide" in transform,
                "has_normalize": "Normalize" in transform,
                "identity": "official_loader_v1",
            }
            A.write_json(audit_dir / "loader_audit.json", loader_audit)
            if not all((loader_audit["has_random_crop"], loader_audit["has_random_horizontal_flip"],
                        loader_audit["has_trivial_augment_wide"], loader_audit["has_normalize"])):
                raise RuntimeError(f"loader identity mismatch: {loader_audit}")

        result = orig_train(self, t, trn_loader, val_loader, *a, **kw)
        post = A.audit_task_post(
            self, t, num_tasks=num_tasks, classes_per_task=classes_per_task)
        A.append_jsonl(audit_dir / "task_index_audit.jsonl", pre)
        A.append_jsonl(audit_dir / "task_index_audit.jsonl", post)
        if post["errors"]:
            raise RuntimeError(f"task {t} post audit failed: {post['errors']}")
        return result

    Appr.train = audited_train

    # Run the official loop.
    run_name = f"FSCCL76_{args.protocol}_{args.method}_T{num_tasks}_s{args.seed}"
    if args.method == "B0":
        argv = b0_argv(
            n_epochs=args.nepochs, seed=args.seed, run_name=run_name, run_dir=run_dir,
            num_tasks=num_tasks, classes_per_task=classes_per_task,
        )
    else:
        argv = h6_argv(n_epochs=args.nepochs, seed=args.seed, run_name=run_name,
                       run_dir=run_dir, protocol=args.protocol, diag_dir=diag_dir)
    A.write_json(run_dir / "train_argv.json", {"argv": argv, "cwd": str(SRC)})
    print("[FSCCL76] training", " ".join(argv), flush=True)

    try:
        os.chdir(SRC)
        import main_incremental
        main_incremental.main(argv)

        acc_tag = find_acc_tag(run_dir)
        metrics = A.matrix_metrics(__import__("numpy").loadtxt(acc_tag), scale=100.0)
        if metrics["T"] != num_tasks:
            raise RuntimeError(f"acc_tag T={metrics['T']} != num_tasks={num_tasks}")
        # Ensure every task was audited exactly twice (pre/post).
        task_jsonl = audit_dir / "task_index_audit.jsonl"
        records = [json.loads(x) for x in task_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()]
        if len(records) != 2 * num_tasks:
            raise RuntimeError(f"task audit count {len(records)} != {2 * num_tasks}")
        for t in range(num_tasks):
            got = [r for r in records if r["task"] == t]
            if {r["event"] for r in got} != {"task_pre", "task_post"}:
                raise RuntimeError(f"task {t} missing pre/post audit")

        if is_eapg:
            obj = runtime["appr"]
            expected_tasks = list(range(1, num_tasks))
            active_counts = {
                int(k): int(v) for k, v in runtime["apg_route_active_calls"].items()
            }
            observed_tasks = sorted(k for k, v in active_counts.items() if v > 0)
            if int(getattr(obj, "apg_start_task", -1)) != 1:
                raise RuntimeError("H6-EAPG runtime APG start task is not 1")
            if observed_tasks != expected_tasks:
                raise RuntimeError(
                    f"H6-EAPG active APG routing tasks {observed_tasks} != {expected_tasks}"
                )
            if int(runtime["apg_route_active_calls"].get("0", 0)) != 0:
                raise RuntimeError("H6-EAPG unexpectedly routed task 0")
            if any(int(runtime["apg_route_calls"].get(str(t), 0)) <= 0
                   for t in expected_tasks):
                raise RuntimeError("H6-EAPG missing per-task APG route calls")
            runtime["early_apg_runtime"] = {
                "base_apg_start_task": int(expected_cfg["GLIA_APG_START_TASK"]),
                "effective_apg_start_task": int(obj.apg_start_task),
                "active_tasks": observed_tasks,
                "route_calls": dict(runtime["apg_route_calls"]),
                "active_route_calls": dict(runtime["apg_route_active_calls"]),
                "plastic_channel_only": True,
                "passed": True,
            }
            A.write_json(audit_dir / "early_apg_runtime.json", runtime["early_apg_runtime"])

        if is_tema1b:
            obj = runtime["appr"]
            records = list(getattr(obj, "_h6_teacher_ema_records", []))
            alignments = list(getattr(obj, "_h6_teacher_alignment_records", []))
            expected_tasks = list(range(1, num_tasks))
            observed_tasks = [int(r.get("task", -1)) for r in records]
            observed_alignment_tasks = [int(r.get("task", -1)) for r in alignments]
            decay = float(getattr(obj, "h6_teacher_ema_decay", -1.0))
            if observed_tasks != expected_tasks or observed_alignment_tasks != expected_tasks:
                raise RuntimeError(
                    f"H6-TEMA1B teacher/alignment task records mismatch: "
                    f"{observed_tasks} / {observed_alignment_tasks}"
                )
            if not records or records[0].get("update") != "initialize_from_task0":
                raise RuntimeError("H6-TEMA1B did not initialize from task 0")
            if not records[0].get("old_model_preserved") or not records[0].get("teacher_separate_object"):
                raise RuntimeError("H6-TEMA1B task-0 teacher is not separate from old_model")
            for rec in records:
                expected_task0_weight = (
                    1.0 if int(rec["task"]) == 1
                    else float(decay ** (int(rec["task"]) - 1))
                )
                if abs(float(rec.get("task0_weight", -1)) - expected_task0_weight) > 1e-10:
                    raise RuntimeError(f"H6-TEMA1B task-0 weight record mismatch: {rec}")
            for rec in records[1:]:
                if (rec.get("update") != "ema_update"
                        or abs(float(rec.get("decay", -1)) - decay) > 1e-12
                        or not rec.get("old_model_preserved")
                        or not rec.get("teacher_separate_object")):
                    raise RuntimeError(f"H6-TEMA1B update record mismatch: {rec}")
            for rec in alignments:
                if (not rec.get("old_model_preserved")
                        or not math.isfinite(float(rec.get("relative_rmse", float("nan"))))
                        or not math.isfinite(float(rec.get("scale", float("nan"))))
                        or float(rec.get("scale", 0.0)) <= 0
                        or int(rec.get("samples", 0)) > 1024
                        or not math.isfinite(float(rec.get("orthogonality_error", float("nan"))))
                        or float(rec.get("orthogonality_error", float("inf"))) > 1e-4):
                    raise RuntimeError(f"H6-TEMA1B alignment audit invalid: {rec}")
            if not alignments[0].get("identity"):
                raise RuntimeError("H6-TEMA1B task-1 alignment must be identity")
            if any(int(r.get("samples", 0)) < 2 for r in alignments[1:]):
                raise RuntimeError("H6-TEMA1B missing unlabeled calibration samples")
            final_task0_weight = float(decay ** max(0, num_tasks - 2))
            expected_weight = math.exp(-1.0) if num_tasks > 2 else 1.0
            if abs(final_task0_weight - expected_weight) > 1e-10:
                raise RuntimeError("H6-TEMA1B task-0 retention horizon is not normalized")
            if getattr(obj, "kd_teacher", None) is None or obj.kd_teacher is obj.old_model:
                raise RuntimeError("H6-TEMA1B final kd_teacher is missing or aliases old_model")
            if obj.kd_teacher.training or any(p.requires_grad for p in obj.kd_teacher.parameters()):
                raise RuntimeError("H6-TEMA1B kd_teacher must remain eval and frozen")
            runtime["teacher_ema_runtime"] = {
                "num_tasks": num_tasks,
                "decay": decay,
                "records": records,
                "alignment_records": alignments,
                "final_task0_weight": final_task0_weight,
                "expected_final_task0_weight": expected_weight,
                "old_model_reserved_for_prototype_transport": True,
                "kd_teacher_used_only_for_kd_feature_path": True,
                "updated_once_per_incremental_task": True,
                "passed": True,
            }
            A.write_json(audit_dir / "teacher_ema_runtime.json", runtime["teacher_ema_runtime"])

        if is_ewk:
            obj = runtime["appr"]
            schedule_path = appr_policy_dir / "h6_early_kd_schedule.json"
            if not schedule_path.is_file():
                raise RuntimeError("H6-EWK final early KD schedule file is missing")
            file_schedule = A.load_json(schedule_path)
            records = list(getattr(obj, "_h6_early_kd_records", []))
            if not bool(file_schedule.get("complete")):
                raise RuntimeError("H6-EWK schedule file is not marked complete")
            if len(records) != num_tasks or len(file_schedule.get("records", [])) != num_tasks:
                raise RuntimeError("H6-EWK did not record exactly one schedule per task")
            if file_schedule.get("records") != records:
                raise RuntimeError("H6-EWK schedule file differs from live runtime records")
            scales = [float(x) for x in getattr(obj, "lebt_lambda_task_scales", [])]
            if len(scales) != num_tasks:
                raise RuntimeError("H6-EWK final scale count differs from num_tasks")
            for j, rec in enumerate(records):
                if abs(scales[j] - float(rec["final_scale"])) > 1e-9:
                    raise RuntimeError(f"H6-EWK final task scale mismatch at task {j}")
                active = 1 <= j < int(obj.lebt_start_task)
                if bool(rec["active"]) != active:
                    raise RuntimeError(f"H6-EWK active window mismatch at task {j}")
                if active and abs(float(rec["effective_lambda_bi"]) - 5.0 * float(rec["base_scale"])) > 1e-8:
                    raise RuntimeError(f"H6-EWK early effective lambda_bi mismatch at task {j}")
            runtime["early_kd_runtime"] = {
                "path": str(schedule_path),
                "complete": True,
                "num_records": len(records),
                "records": records,
                "active_tasks": [int(r["task"]) for r in records if bool(r["active"])],
                "target_lambda_bi": 5.0,
                "passed": True,
            }
            A.write_json(audit_dir / "early_kd_runtime.json", runtime["early_kd_runtime"])

        if is_rpb:
            obj = runtime["appr"]
            schedule_path = appr_policy_dir / "h6_projection_budget_schedule.json"
            if not schedule_path.is_file():
                raise RuntimeError("H6-RPB final projection budget schedule file is missing")
            file_schedule = A.load_json(schedule_path)
            records = list(getattr(obj, "_h6_projection_budget_records", []))
            if len(records) != num_tasks or len(runtime.get("projection_budget_schedule", [])) != num_tasks:
                raise RuntimeError("H6-RPB did not record exactly one projection schedule per task")
            if not bool(file_schedule.get("complete")):
                raise RuntimeError("H6-RPB schedule file is not marked complete")
            if file_schedule.get("records") != records:
                raise RuntimeError("H6-RPB schedule file differs from live runtime records")
            active_records = [r for r in records if bool(r.get("apg_active"))]
            if not active_records:
                raise RuntimeError("H6-RPB has no active APG projection records")
            for rec in active_records:
                if abs(float(rec["scheduled_trace_budget"]) - 8.0) > 1e-8:
                    raise RuntimeError("H6-RPB scheduled trace budget is not conserved")
                if abs(float(rec["effective_trace_budget"]) - 8.0) > 1e-8:
                    raise RuntimeError("H6-RPB realized trace budget is not conserved")
                if abs(float(rec["trace_budget_realized_error"])) > 1e-8:
                    raise RuntimeError("H6-RPB realized trace budget error is nonzero")
            if len({int(r["task"]) for r in records}) != num_tasks:
                raise RuntimeError("H6-RPB task schedule contains duplicate task indices")
            runtime["projection_budget_runtime"] = {
                "path": str(schedule_path),
                "complete": True,
                "num_records": len(records),
                "records": records,
                "active_tasks": [int(r["task"]) for r in active_records],
                "trace_budget": 8.0,
                "passed": True,
            }
            A.write_json(audit_dir / "projection_budget_runtime.json",
                         runtime["projection_budget_runtime"])

        task_proj_value = float(getattr(runtime["appr"], "task_proj", -1))
        runtime["task_proj_runtime"] = {
            "task_proj": task_proj_value,
            "pre_train_process_calls": runtime["pre_train_process_calls"],
            "task_proj_branch_true": runtime["task_proj_branch_true"],
            "task_proj_calls": runtime["task_proj_calls"],
            "operator_calls": runtime["operator_calls"],
            "operator_task_p_uses": runtime["operator_task_p_uses"],
            "candidate_profile": candidate_profile_name,
            "candidate_profile_sha256": candidate_profile_sha256,
            "passed": bool(
                abs(task_proj_value - (1.0 if is_tcr else 0.0)) <= 1e-9
                and (runtime["task_proj_branch_true"] if is_tcr else not runtime["task_proj_branch_true"])
                and (runtime["task_proj_calls"] == num_tasks if is_tcr else runtime["task_proj_calls"] == 0)
                and (runtime["operator_task_p_uses"] > 0 if is_tcr else runtime["operator_task_p_uses"] == 0)
            ),
        }
        A.write_json(audit_dir / "task_proj_runtime.json", runtime["task_proj_runtime"])
        if is_h6 and not runtime["task_proj_runtime"]["passed"]:
            raise RuntimeError(f"task_proj runtime audit failed: {runtime['task_proj_runtime']}")

        # Final five-stage consistency.
        post_policy = A.load_json(audit_dir / "03_post_policy.json")["config"] if is_h6 else dict(run_cfg)
        final_cfg = A.filter_h6(A.env_snapshot()) if is_h6 else dict(run_cfg)
        final_hash = A.config_hash(final_cfg)
        final_checks = {
            "scope": "H6" if is_h6 else "B0",
            "base_config_hash": base_config_hash,
            "run_config_hash": run_config_hash,
            "final_config_hash": final_hash,
            "expected_final_hash": h6_base_hash if is_h6 else run_config_hash,
            "passed": True,
            "candidate_env": {k: os.environ.get(k, "") for k in candidate_env} if is_h6_candidate else {},
        }
        if is_h6:
            errs = A.compare_configs(expected_cfg, final_cfg)
            if errs:
                final_checks["passed"] = False
                final_checks["errors"] = errs
            if final_hash != h6_base_hash:
                final_checks["passed"] = False
                final_checks.setdefault("errors", []).append(
                    f"final hash {final_hash} != {h6_base_hash}")
        if is_h6_candidate:
            expected_candidate_env = dict(candidate_env)
            actual_candidate_env = {k: os.environ.get(k, "") for k in expected_candidate_env}
            if actual_candidate_env != expected_candidate_env:
                final_checks["passed"] = False
                final_checks.setdefault("errors", []).append(
                    f"H6 candidate environment changed: {actual_candidate_env}")
        A.write_json(audit_dir / "05_final_config.json", {
            "stage": "final_config",
            "config": final_cfg,
            "final_config_hash": final_hash,
            "checks": final_checks,
        })
        if not final_checks["passed"]:
            raise RuntimeError(f"five-stage config audit failed: {final_checks}")

        summary = {
            "protocol": args.protocol,
            "method": args.method,
            "h6_profile": h6_name if is_h6 else "",
            "candidate_profile": candidate_profile_name,
            "candidate_profile_path": candidate_profile_path,
            "candidate_profile_sha256": candidate_profile_sha256,
            "seed": int(args.seed),
            "nepochs": int(args.nepochs),
            "stage": args.stage,
            "T": metrics["T"],
            "num_tasks": num_tasks,
            "classes_per_task": classes_per_task,
            "A_last": metrics["A_last"],
            "A_inc": metrics["A_inc"],
            "F_last": metrics["F_last"],
            "F_old": metrics["F_old"],
            "F9": metrics.get("F9"),
            "F10": metrics.get("F10"),
            "F19": metrics.get("F19"),
            "F20": metrics.get("F20"),
            "forget_task": metrics["forget_task"],
            "mean_final": metrics["mean_final"],
            "mean_diag": metrics["mean_diag"],
            "matrix": metrics["matrix"],
            "acc_tag": str(acc_tag),
            "acc_tag_sha256": A.sha256_file(acc_tag),
            "base_config_hash": base_config_hash,
            "run_config_hash": run_config_hash,
            "final_config_hash": final_hash,
            "class_order_csv_sha256": pinfo["flat_order_csv_sha256"],
            "task_proj_runtime": runtime.get("task_proj_runtime", {}),
            "retention_schedule": runtime.get("retention_schedule", {}),
            "retention_schedule_path": str(appr_policy_dir / "h6_retention_schedule.json") if is_ras else "",
            "early_apg_runtime": runtime.get("early_apg_runtime", {}),
            "early_kd_schedule": runtime.get("early_kd_schedule", []),
            "early_kd_runtime": runtime.get("early_kd_runtime", {}),
            "early_kd_schedule_path": str(appr_policy_dir / "h6_early_kd_schedule.json") if is_ewk else "",
            "projection_budget_schedule": runtime.get("projection_budget_schedule", []),
            "projection_budget_runtime": runtime.get("projection_budget_runtime", {}),
            "projection_budget_schedule_path": str(appr_policy_dir / "h6_projection_budget_schedule.json") if is_rpb else "",
            "teacher_ema_runtime": runtime.get("teacher_ema_runtime", {}),
            "candidate_env": dict(candidate_env) if is_h6_candidate else {},
            "actual_attrs": runtime.get("attrs", {}),
            "runtime_identity": str(run_dir / "run_identity.json"),
        }
        A.write_json(run_dir / "summary.json", summary)

        completed = dict(started)
        completed.update({
            "status": "COMPLETED",
            "completed_utc": A.utc_now(),
            "summary": str(run_dir / "summary.json"),
            "summary_sha256": A.sha256_file(run_dir / "summary.json"),
            "acc_tag": str(acc_tag),
            "acc_tag_sha256": summary["acc_tag_sha256"],
            "final_config_hash": final_hash,
        })
        write_run_record(str(run_dir), completed)
        print("[FSCCL76_RUNNER]", json.dumps({
            "run_id": run_dir.name,
            "protocol": args.protocol,
            "method": args.method,
            "seed": args.seed,
            "A_last": metrics["A_last"],
            "A_inc": metrics["A_inc"],
            "F_last": metrics["F_last"],
            "F_old": metrics["F_old"],
            "task_proj": runtime.get("task_proj_runtime", {}).get("passed"),
        }, ensure_ascii=False), flush=True)
        return 0
    except BaseException as exc:
        _write_failure(run_dir, exc, started)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
