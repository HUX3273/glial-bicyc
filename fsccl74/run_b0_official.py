#!/usr/bin/env python3
"""Protocol-matched Official BiCyc B0 launcher (the only acceptance baseline).

This does not modify official code.  It launches the pinned upstream checkout
with an explicit protocol (task count / classes per task) and seed, records a
full identity manifest, and recomputes A_last / A_inc / F_last from the raw
acc_tag matrix with this branch's canonical evaluator.

Protocol identity guarantee: P0 (10x10) and P3 (20x5) are slices of the SAME
canonical CIFAR-100 class order in the official dataset_config, so the class
order actually used is hashed and compared against the pre-registered flat
order before training starts.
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
OFFICIAL = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/code/official")
OFF_SRC = OFFICIAL / "src"
DATA = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100")
ENV_LIB = "/home/hxz/miniconda3/envs/jittor_env/lib"
UPSTREAM_COMMIT = "73c9717621cfdb9d47d2a07b74809b1c2156a046"
DATA_MD5 = {
    "cifar-100-python/train": "16019d7e3df5f24257cddd939b257f8d",
    "cifar-100-python/test": "f0ef6b0ae62326f3e7ffdfab6717acfc",
}
PROTOCOLS = {
    "P0": {"num_tasks": 10, "nc_first_task": 10,
           "desc": "CIFAR-100 T=10, 10 classes/task (B0-Inc10)"},
    "P3": {"num_tasks": 20, "nc_first_task": 5,
           "desc": "CIFAR-100 T=20, 5 classes/task (B0-Inc5), canonical order"},
    # P4 withdrawn (never pre-registered); see run_h6_reset.py for the note.
}
# Pre-registered flat class order hash (from the P3 protocol manifest).
P3_FLAT_ORDER_SHA256 = "88fdb256f51cc112808cfccd27366a30619edd365cab0a582a93801dcddbd6e4"


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_text(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, separators=(",", ":")).encode()).hexdigest()


def md5(path: pathlib.Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_repo() -> dict:
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=OFFICIAL, text=True).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=OFFICIAL, text=True).strip()
    if commit != UPSTREAM_COMMIT:
        raise RuntimeError(f"official commit mismatch: {commit} != {UPSTREAM_COMMIT}")
    if dirty:
        raise RuntimeError(f"official worktree is dirty:\n{dirty}")
    return {"commit": commit, "dirty": False}


def check_data() -> dict:
    out = {}
    for rel, expected in DATA_MD5.items():
        p = DATA / rel
        if not p.is_file():
            raise RuntimeError(f"missing data file: {p}")
        actual = md5(p)
        if actual != expected:
            raise RuntimeError(f"data md5 mismatch {p}: {actual} != {expected}")
        out[rel] = {"path": str(p), "md5": actual}
    return out


def class_order_slice(k: int, nc: int) -> dict:
    """Read the official class order and slice it the way the official loader does."""
    code = (
        "import json,sys;"
        f"sys.path.insert(0,{str(OFF_SRC)!r});"
        "from datasets.dataset_config import dataset_config as d;"
        "print(json.dumps(d['cifar100_icarl']['class_order']))"
    )
    raw = subprocess.check_output([sys.executable, "-c", code], text=True)
    order = json.loads(raw)
    if len(order) != 100:
        raise RuntimeError(f"official class order has {len(order)} entries")
    return {"full_order": order,
            "full_order_sha256": sha256_text(order),
            "task_order": [order[i * nc:(i + 1) * nc] for i in range(k)]}


def find_acc_tag(run_dir: pathlib.Path) -> pathlib.Path:
    hits = sorted(run_dir.rglob("acc_tag-*.txt"), key=lambda p: p.stat().st_mtime)
    if not hits:
        raise FileNotFoundError(f"no acc_tag-*.txt under {run_dir}")
    return hits[-1]


def write_json(path: pathlib.Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--gpu", type=int, required=True)
    ap.add_argument("--nepochs", type=int, default=10)
    ap.add_argument("--protocol", default="P0", choices=sorted(PROTOCOLS))
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--tag", default="b0_official")
    ap.add_argument("--arm", default="Official-B0", choices=["Official-B0", "B0-H6WEIGHT"],
                    help="Official baseline or weight-matched bicyc-only control.")
    args = ap.parse_args()

    repo = check_repo()
    data = check_data()
    proto = PROTOCOLS[args.protocol]
    k = int(proto["num_tasks"])
    nc = int(proto["nc_first_task"])
    co = class_order_slice(k, nc)
    flat = [c for t in co["task_order"] for c in t]
    slice_identity = {"flat_order_sha256": sha256_text(flat),
                      "n_tasks": k, "nc_first_task": nc}
    if args.protocol == "P3" and slice_identity["flat_order_sha256"] != P3_FLAT_ORDER_SHA256:
        raise RuntimeError(
            "P3 class order does not match the pre-registered manifest: "
            f"{slice_identity['flat_order_sha256']} != {P3_FLAT_ORDER_SHA256}")

    run_root = pathlib.Path(args.run_root).resolve()
    run_id = f"{args.arm}-{args.protocol}_s{args.seed}_{repo['commit'][:12]}_{args.tag}"
    weight_control = args.arm == "B0-H6WEIGHT"
    lamb = 1.0 if weight_control else 5.0
    run_dir = run_root / run_id
    if run_dir.exists():
        raise RuntimeError(f"run dir already exists, refusing to overwrite: {run_dir}")
    run_dir.mkdir(parents=True)

    identity = {
        "created_utc": utc(),
        "run_id": run_id,
        "arm": args.arm,
        "lebt_apg_enabled": False,
        "protocol": args.protocol,
        "protocol_desc": proto["desc"],
        "num_tasks": k,
        "nc_first_task": nc,
        "class_counts": [nc] * k,
        "seed": int(args.seed),
        "nepochs": int(args.nepochs),
        "tals_dump_dir": str(os.environ.get("GLIA_TALS_DUMP_DIR", "") or "") or None,
        "official_repo": repo,
        "official_src": str(OFF_SRC),
        "data": data,
        "class_order": slice_identity,
        "hyperparameters": {"lamb": lamb, "lambda_bi": 2.95 if weight_control else 5.0, "lambda_cycle": 2.0,
                            "lambda_pair": 0.05, "batch_size": 256, "S": 64,
                            "classifier": "bayes", "distillation": "projected_bi",
                            "lr": 0.1, "weight_decay": 5e-4, "lr_backbone": 0.01,
                            "lr_adapter": 0.01, "momentum": 0.9, "clipping": 1.0},
    }
    write_json(run_dir / "b0_identity.json", identity)

    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    os.environ["PYTHONHASHSEED"] = str(args.seed)
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["MKL_NUM_THREADS"] = "4"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    old_ld = os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["LD_LIBRARY_PATH"] = ENV_LIB + ((":" + old_ld) if old_ld else "")
    # R330: preserve ONLY the opt-in recorder path; every other GLIA_* key is
    # still removed so the official B0 configuration stays bit-identical.
    _tals_dump = str(os.environ.get("GLIA_TALS_DUMP_DIR", "") or "")
    for key in list(os.environ):
        if key.startswith("GLIA_") and key != "GLIA_TALS_DUMP_DIR":
            del os.environ[key]
    if _tals_dump:
        os.environ["GLIA_TALS_DUMP_DIR"] = _tals_dump
        identity["tals_dump_dir"] = _tals_dump

    sys.path.insert(0, str(OFF_SRC))
    sys.path.insert(0, str(SRC))
    os.chdir(OFF_SRC)
    from datasets.dataset_config import dataset_config

    dataset_config["cifar100_icarl"]["path"] = str(DATA)

    run_name = f"{args.arm}_{args.protocol}_{args.nepochs}ep_s{args.seed}"
    argv = [
        "--gpu", "0",
        "--approach", "bicyc",
        "--datasets", "cifar100_icarl",
        "--num-tasks", str(k),
        "--nc-first-task", str(nc),
        "--nepochs", str(args.nepochs),
        "--batch-size", "256",
        "--criterion", "ce",
        "--classifier", "bayes",
        "--S", "64",
        "--lamb", str(lamb),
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
        "--lambda-bi", "2.95" if weight_control else "5",
        "--lambda-cycle", "2.0",
        "--pair-preserve",
        "--lambda-pair", "0.05",
        "--num-workers", "4",
        "--log", "disk",
        "--seed", str(args.seed),
        "--exp-name", run_name,
        "--results-path", str(run_dir),
    ]
    write_json(run_dir / "argv.json", {"argv": argv, "cwd": str(OFF_SRC)})

    import main_incremental

    main_incremental.main(argv)

    acc_tag = find_acc_tag(run_dir)
    import numpy as np
    from official_metrics import compute_official_metrics

    matrix = np.loadtxt(acc_tag) * 100.0
    if matrix.shape != (k, k):
        raise ValueError(f"expected {k}x{k} acc_tag, got {matrix.shape}")
    met = compute_official_metrics(matrix, [nc] * k)
    summary = {
        "metric_definition_version": met["metric_definition_version"],
        "arm": args.arm,
        "lebt_apg_enabled": False,
        "protocol": args.protocol,
        "num_tasks": k,
        "nc_first_task": nc,
        "stage": f"{args.nepochs}ep",
        "seed": int(args.seed),
        "A_last": met["A_last"],
        "A_inc": met["A_inc"],
        "F_last": met["F_last"],
        "per_task_forgetting": met["per_task_forgetting"],
        "per_stage_weighted_accuracy": met["per_stage_weighted_accuracy"],
        "mean_final": met["per_task_final_accuracy"],
        "matrix": met["accuracy_matrix"],
        "acc_tag": str(acc_tag),
        "acc_tag_sha256": hashlib.sha256(acc_tag.read_bytes()).hexdigest(),
        "b0_identity": str(run_dir / "b0_identity.json"),
    }
    write_json(run_dir / "b0_summary.json", summary)
    print("[B0_OFFICIAL_DONE]", json.dumps(
        {"protocol": args.protocol, "seed": args.seed, "A_last": met["A_last"],
         "A_inc": met["A_inc"], "F_last": met["F_last"],
         "acc_tag_sha256": summary["acc_tag_sha256"]}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
