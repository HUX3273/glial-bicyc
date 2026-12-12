#!/usr/bin/env python3
"""H6-PI runner: one CIFAR-100 run with the FSCCL-76 protocol identity.

Protocol / class-order / data / argv identity is the FSCCL-76 one (P0 canonical
T10, P3 canonical T20; P1/P2 permutations also accepted).  On top of it this
runner adds three things the autoresearch loop needs:

  --approach <module>   run a side-effect-only snapshot subclass
                        (bicyc_pi_b0 / bicyc_pi_h6) instead of the plain approach;
  --profile  KEY=VAL... H6-only candidate overrides of the frozen H6 profile of
                        the protocol (installed through glia61.config.FROZEN_H6_EFF,
                        i.e. the same mechanism bicyc_h6_phase20 uses);
  --argv-extra [...]    extra official CLI arguments appended last (e.g. a
                        different --lambda-bi for B0).

Every run directory is reserved exclusively (never reused) and records the
commit, the full config, the effective H6 profile and the standard metrics
(A_last, A_inc, F_last, F_old; same definitions as FSCCL76/audit.py).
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
import traceback
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
PIPELINE = ROOT / "fsccl61" / "pipeline"
PROTOCOL_DIR = ROOT / "FSCCL76" / "protocol"
DATA = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100")
ENV_LIB = "/home/hxz/miniconda3/envs/jittor_env/lib"
PROTOCOL_FILES = {
    "P0": "P0_CANONICAL_T10.json",
    "P1": "P1_PERMUTATION_A_T10.json",
    "P2": "P2_PERMUTATION_B_T10.json",
    "P3": "P3_CANONICAL_T20.json",
}
# Files that must be byte-identical to the official baseline source tree.
OFFICIAL_BLOBS = {
    "src/approach/bicyc.py": "b6b82e4308066d209fd40670d145b8052a4cec49",
    "src/datasets/data_loader.py": "9e189e571028d0711ded9e7fc6a48e5f109273b1",
    "src/datasets/dataset_config.py": "93982ecf518d202f07b480012c4626b53b213ba7",
    "src/approach/models/resnet18.py": "0be05d150fca538f79a13246f970e67c6971af6c",
    "src/utils.py": "a1ce737a39d7417bf76be05928c1fb529f38ddad",
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(repo: pathlib.Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def matrix_metrics(matrix) -> dict:
    import numpy as np
    a = np.asarray(matrix, dtype=np.float64)
    if a.max() <= 1.0001:
        a = a * 100.0
    t = a.shape[0]
    diag = np.diag(a)
    final = a[-1, :]
    forget = np.array([np.max(a[: i + 1, i]) - a[-1, i] for i in range(t)])
    out = {
        "T": int(t),
        "A_last": float(np.mean(final)),
        "A_inc": float(np.mean(diag)),
        "F_last": float(np.mean(forget)),
        "F_old": float(np.mean(forget[:-1])),
        "forget_task": [float(x) for x in forget],
        "final_task": [float(x) for x in final],
        "diag_task": [float(x) for x in diag],
        "matrix": [[round(float(x), 4) for x in row] for row in a],
    }
    return out


def b0_argv(*, n_epochs, seed, run_name, run_dir, num_tasks, classes_per_task, approach):
    return [
        "--gpu", "0",
        "--approach", approach,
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


def h6_argv(*, n_epochs, seed, run_name, run_dir, num_tasks, classes_per_task, approach, diag_dir):
    return [
        "--gpu", "0",
        "--approach", approach,
        "--datasets", "cifar100_icarl",
        "--num-tasks", str(num_tasks),
        "--nc-first-task", str(classes_per_task),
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
        "--apg-stage", "AR20" if num_tasks == 20 else "AR10",
        "--apg-diag-path", str(diag_dir / f"apg_s{seed}.jsonl"),
    ]


def find_acc_tag(run_dir: pathlib.Path) -> pathlib.Path:
    hits = sorted(run_dir.rglob("acc_tag-*.txt"), key=lambda p: p.stat().st_mtime)
    if not hits:
        raise FileNotFoundError(f"no acc_tag-*.txt under {run_dir}")
    return hits[-1]


def plan_run(*, protocol, method, approach, seed, nepochs, overrides, argv_extra, snap, tag, commit,
             protocol_json=None):
    """Deterministic run identity: (run_cfg, cfg_hash, run_id).  Used by the scheduler too."""
    pinfo = protocol_json or json.loads((PROTOCOL_DIR / PROTOCOL_FILES[protocol]).read_text(encoding="utf-8"))
    num_tasks = int(pinfo["num_tasks"])
    run_cfg = {
        "protocol": protocol, "method": method, "approach": approach,
        "seed": str(seed), "num_tasks": str(num_tasks), "nepochs": str(nepochs),
        "batch_size": "256", "class_order_sha256": pinfo["flat_order_csv_sha256"],
        "h6_overrides": dict(overrides), "argv_extra": list(argv_extra), "snap": bool(snap),
    }
    cfg_hash = sha256_bytes(json.dumps(run_cfg, sort_keys=True).encode())
    run_id = "_".join([f"{protocol}_{method}_T{num_tasks}", f"s{seed}", commit[:10], cfg_hash[:10], tag])
    return run_cfg, cfg_hash, run_id


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True, choices=sorted(PROTOCOL_FILES))
    ap.add_argument("--method", required=True, choices=["B0", "H6"])
    ap.add_argument("--approach", default="", help="approach module override (default: bicyc / bicyc_lebt_apg / bicyc_h6_phase20)")
    ap.add_argument("--profile", action="append", default=[], help="H6 override KEY=VAL (repeatable)")
    ap.add_argument("--argv-extra", default="", help="JSON list appended to the official argv")
    ap.add_argument("--snap", action="store_true", help="write per-task snapshots (needs a *_pi_* approach)")
    ap.add_argument("--seed", required=True, type=int)
    ap.add_argument("--gpu", required=True, type=int)
    ap.add_argument("--nepochs", required=True, type=int)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    repo = ROOT.resolve()
    commit = git(repo, "rev-parse", "HEAD")
    dirty = bool(git(repo, "status", "--porcelain"))
    if dirty and not args.allow_dirty:
        raise RuntimeError("source tree is dirty; commit first (or pass --allow-dirty for smoke tests)")

    protocol = json.loads((PROTOCOL_DIR / PROTOCOL_FILES[args.protocol]).read_text(encoding="utf-8"))
    num_tasks = int(protocol["num_tasks"])
    classes_per_task = int(protocol["classes_per_task"])
    flat_order = [int(x) for x in protocol["flat_order"]]
    for rel, expected in OFFICIAL_BLOBS.items():
        got = git(repo, "hash-object", rel)
        if got != expected:
            raise RuntimeError(f"official blob mismatch {rel}: {got} != {expected}")

    overrides = {}
    for item in args.profile:
        k, _, v = item.partition("=")
        if not k.startswith("GLIA_") or not _:
            raise ValueError(f"bad --profile item {item!r}; expected GLIA_*=value")
        overrides[k] = v
    argv_extra = json.loads(args.argv_extra) if args.argv_extra.strip() else []

    if args.method == "H6":
        approach = args.approach or ("bicyc_h6_phase20" if args.protocol == "P3" else "bicyc_lebt_apg")
        base_name = "H6-EFF-PHASE20" if args.protocol == "P3" else "H6_eff"
    else:
        approach = args.approach or "bicyc"
        base_name = "B0"

    run_cfg, cfg_hash, run_id = plan_run(
        protocol=args.protocol, method=args.method, approach=approach, seed=args.seed,
        nepochs=args.nepochs, overrides=overrides, argv_extra=argv_extra, snap=bool(args.snap),
        tag=args.tag, commit=commit, protocol_json=protocol)
    run_root = pathlib.Path(args.run_root).resolve()
    run_root.mkdir(parents=True, exist_ok=True)
    run_dir = run_root / run_id
    if run_dir.exists():
        raise FileExistsError(f"run dir already exists, refusing to overwrite: {run_dir}")
    run_dir.mkdir()
    audit_dir = run_dir / "audit"
    diag_dir = run_dir / "diag"
    snap_dir = run_dir / "snap"
    audit_dir.mkdir()
    diag_dir.mkdir()
    record = {
        "status": "STARTED", "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "run_id": run_id, "protocol": args.protocol, "method": args.method, "approach": approach,
        "h6_profile_base": base_name, "h6_overrides": overrides, "argv_extra": argv_extra,
        "seed": int(args.seed), "gpu": int(args.gpu), "nepochs": int(args.nepochs), "tag": args.tag,
        "num_tasks": num_tasks, "classes_per_task": classes_per_task,
        "class_order_sha256": protocol["flat_order_csv_sha256"],
        "commit": commit, "dirty": dirty, "config_hash": cfg_hash, "config": run_cfg,
        "snap": bool(args.snap), "argv": sys.argv,
    }
    write_json(run_dir / "run_record.json", record)
    write_json(run_dir / "protocol.json", protocol)
    print("[h6pi] reserved", run_dir, flush=True)
    if args.dry_run:
        print("[h6pi] dry-run OK", flush=True)
        return 0

    for key in list(os.environ.keys()):
        if key.startswith("GLIA_") or key.startswith("H6PI_"):
            del os.environ[key]
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    os.environ["PYTHONHASHSEED"] = str(args.seed)
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["MKL_NUM_THREADS"] = "4"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    old_ld = os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["LD_LIBRARY_PATH"] = ENV_LIB + ((":" + old_ld) if old_ld else "")
    os.environ["GLIA_FSCCL61_RUN_DIR"] = str(audit_dir)
    os.environ["GLIA_IUSM"] = "0"
    os.environ["GLIA_APG_DIAG_PATH"] = str(diag_dir / f"apg_s{args.seed}.jsonl")
    os.environ["GLIA_DIAG_PATH"] = str(diag_dir / f"lebt_s{args.seed}.jsonl")
    if args.snap:
        if "_pi_" not in approach:
            raise RuntimeError("--snap needs a snapshot approach (bicyc_pi_b0 / bicyc_pi_h6)")
        os.environ["H6PI_SNAP_DIR"] = str(snap_dir)

    sys.path.insert(0, str(SRC))
    sys.path.insert(0, str(PIPELINE))
    from datasets.dataset_config import dataset_config
    dataset_config["cifar100_icarl"]["path"] = str(DATA)
    dataset_config["cifar100_icarl"]["class_order"] = list(flat_order)

    if args.method == "H6":
        from approach.glia61 import config as glia61_config
        if args.protocol == "P3":
            from approach.bicyc_h6_phase20 import PHASE20_PROFILE
            base = dict(PHASE20_PROFILE)
        else:
            base = {k: str(v) for k, v in glia61_config.FROZEN_H6_EFF.items()}
        merged = dict(base)
        merged.update({k: str(v) for k, v in overrides.items()})
        if len(str(merged["GLIA_LEBT_LAMBDA_TASK_SCALES"]).split(",")) != num_tasks:
            raise RuntimeError("GLIA_LEBT_LAMBDA_TASK_SCALES must have one entry per task")
        glia61_config.FROZEN_H6_EFF = dict(merged)
        os.environ["GLIA_FSCCL61_PURE_BASE"] = "1"
        os.environ["GLIA_FSCCL76_H6_PROFILE"] = base_name
        glia61_config.apply_policy61()
        record["h6_profile_effective"] = merged
        record["h6_profile_hash"] = os.environ.get("GLIA_FSCCL61_CONFIG_HASH", "")
        write_json(run_dir / "run_record.json", record)

    run_name = f"H6PI_{args.protocol}_{args.method}_T{num_tasks}_s{args.seed}"
    if args.method == "B0":
        argv = b0_argv(n_epochs=args.nepochs, seed=args.seed, run_name=run_name, run_dir=run_dir,
                       num_tasks=num_tasks, classes_per_task=classes_per_task, approach=approach)
    else:
        argv = h6_argv(n_epochs=args.nepochs, seed=args.seed, run_name=run_name, run_dir=run_dir,
                       num_tasks=num_tasks, classes_per_task=classes_per_task, approach=approach,
                       diag_dir=diag_dir)
    argv = argv + [str(x) for x in argv_extra]
    write_json(run_dir / "train_argv.json", {"argv": argv, "cwd": str(SRC)})
    print("[h6pi] training", " ".join(argv), flush=True)

    t0 = time.time()
    try:
        os.chdir(SRC)
        import main_incremental
        main_incremental.main(argv)

        acc_tag = find_acc_tag(run_dir)
        import numpy as np
        m = matrix_metrics(np.loadtxt(acc_tag))
        m["acc_tag_sha256"] = sha256_file(acc_tag)
        m["acc_tag_file"] = str(acc_tag)
        m["elapsed_hours"] = (time.time() - t0) / 3600.0
        write_json(run_dir / "summary.json", m)
        record.update({
            "status": "COMPLETED", "completed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "elapsed_hours": m["elapsed_hours"], "acc_tag_sha256": m["acc_tag_sha256"],
            "acc_tag_file": str(acc_tag), "A_last": m["A_last"], "A_inc": m["A_inc"],
            "F_last": m["F_last"], "F_old": m["F_old"],
        })
        write_json(run_dir / "run_record.json", record)
        print("[h6pi] COMPLETED A_last=%.3f A_inc=%.3f F_last=%.3f F_old=%.3f (%.2fh)"
              % (m["A_last"], m["A_inc"], m["F_last"], m["F_old"], m["elapsed_hours"]), flush=True)
        return 0
    except BaseException as exc:  # noqa: BLE001
        err = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        write_json(run_dir / "failure.json", err)
        record.update({"status": "FAILED", "failed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "error": f"{type(exc).__name__}: {exc}"[:500]})
        write_json(run_dir / "run_record.json", record)
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
