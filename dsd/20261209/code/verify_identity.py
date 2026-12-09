#!/usr/bin/env python3
"""FSCCL-DSD Gate 0 identity verification.

No model forward, no old-task image read, no optimizer step.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

ADAPTIVE_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/adaptive50"
ADAPTIVE_SRC = ADAPTIVE_ROOT + "/src"
DATA_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100"
CKPT200_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/stageA2_ckpt200"
CKPT30_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/stageA2_ckpt30"
REF_MANIFEST = "/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl72_fspb_counterfactual_20261209/checkpoint_integrity.csv"
HTSI_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl_transport_support_identifiability_20261209"
OUT_DEFAULT = "/data/hxz/official_repro/BiCyc_official30_v1/fsccl_dsd_gate0_20261209"
BATCH = 256

sys.path.insert(0, ADAPTIVE_SRC)
from datasets.data_loader import get_loaders  # noqa: E402
from datasets.dataset_config import dataset_config  # noqa: E402


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def seed_everything(seed=0):
    random.seed(int(seed))
    np.random.seed(int(seed))
    torch.manual_seed(int(seed))
    torch.cuda.manual_seed_all(int(seed))
    os.environ["PYTHONHASHSEED"] = str(int(seed))
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def sha256_file(path, chunk=1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def md5_file(path, chunk=1024 * 1024):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha_np(arr):
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def load_json(path):
    with open(path) as f:
        return json.load(f)


def write_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def ckpt_path(seed, task, epoch, root=CKPT200_ROOT):
    return os.path.join(root, "s%d" % seed, "checkpoints", "task%02d_epoch%03d.pt" % (task, epoch))


def readout_path(seed, budget="200ep"):
    if budget == "200ep":
        return os.path.join(CKPT200_ROOT, "s%d" % seed, "offline_readout.json")
    return os.path.join(CKPT30_ROOT, "s%d" % seed, "offline_readout_v2.json")


def readout_map(rd):
    out = {}
    for r in rd["records"]:
        out[(int(r["new_task"]), int(r["old_task"]), int(r["epoch"]))] = float(r["margin_global"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)
    (out / "results").mkdir(exist_ok=True)

    checks = {}
    errors = []
    audit_lines = []

    def log(msg):
        print(msg)
        audit_lines.append(msg)

    # Reference manifests.
    ref = {}
    with open(REF_MANIFEST, newline="") as f:
        for r in csv.DictReader(f):
            ref[(int(r["seed"]), int(r["task"]), int(r["epoch"]))] = r
    htsi = load_json(os.path.join(HTSI_ROOT, "identity_manifest.json"))

    # Source hashes and class order.
    source_files = [
        "src/approach/bicyc.py",
        "src/approach/bicyc_apg.py",
        "src/datasets/data_loader.py",
        "src/datasets/memory_dataset.py",
        "src/datasets/dataset_config.py",
        "src/approach/models/resnet18.py",
    ]
    source_hashes = {}
    for rel in source_files:
        p = os.path.join(ADAPTIVE_ROOT, rel)
        source_hashes[rel] = {"path": p, "bytes": os.path.getsize(p), "sha256": sha256_file(p)}
        expected = htsi.get("source_hashes", {}).get(rel, {}).get("sha256")
        if expected and expected != source_hashes[rel]["sha256"]:
            errors.append("source hash mismatch: %s" % rel)
    checks["source_hashes_match_htsi"] = not any("source hash mismatch" in e for e in errors)

    cfg = dataset_config["cifar100_icarl"]
    class_order = [int(x) for x in cfg["class_order"]]
    class_order_sha = hashlib.sha256(json.dumps(class_order).encode()).hexdigest()
    checks["class_order_matches_htsi"] = class_order_sha == htsi.get("class_order_sha256")

    # CIFAR files: MD5 + SHA256, compared to H-TSI SHA.
    data_files = {}
    for split in ("train", "test"):
        p = os.path.join(DATA_ROOT, "cifar-100-python", split)
        data_files[split] = {
            "path": p,
            "bytes": os.path.getsize(p),
            "md5": md5_file(p),
            "sha256": sha256_file(p),
        }
        expected = htsi.get("data_files", {}).get(split, {}).get("sha256")
        if expected and expected != data_files[split]["sha256"]:
            errors.append("data sha mismatch: %s" % split)
    checks["data_sha_match_htsi"] = all("data sha mismatch" not in e for e in errors)

    # Split identity. This only uses current-task train images for hashes, no forward.
    htsi_split = {}
    with open(os.path.join(HTSI_ROOT, "tables/split_identity.csv"), newline="") as f:
        for r in csv.DictReader(f):
            htsi_split[(int(r["seed"]), int(r["task"]), r["split"])] = r

    split_rows = []
    loaders = {}
    for seed in (0, 1, 2):
        seed_everything(seed)
        trn, val, tst, taskcla = get_loaders(
            ["cifar100_icarl"], 10, 10, BATCH, num_workers=0,
            pin_memory=False, validation=0.1, extra_aug="",
        )
        loaders[seed] = (trn, val, tst, taskcla)
        for t in range(10):
            tr_ds = trn[t].dataset
            labels = np.asarray(tr_ds.labels)
            images = np.asarray(tr_ds.images)
            n = len(labels)
            counts = {str(int(c)): int((labels == int(c)).sum()) for c in sorted(set(int(x) for x in labels))}
            labels_sha = sha_np(labels)
            images_sha = sha_np(images)
            exp = htsi_split.get((seed, t, "train"), {})
            row = {
                "seed": seed, "task": t, "n": n,
                "class_counts": json.dumps(counts, sort_keys=True),
                "labels_sha256": labels_sha, "images_sha256": images_sha,
                "first_label": int(labels[0]) if n else -1,
                "last_label": int(labels[-1]) if n else -1,
                "expected_n": int(exp["n"]) if exp else -1,
                "expected_labels_sha256": exp.get("labels_sha256", ""),
                "expected_images_sha256": exp.get("images_sha256", ""),
                "n_ok": bool(exp and n == int(exp["n"])),
                "labels_ok": bool(exp and labels_sha == exp.get("labels_sha256")),
                "images_ok": bool(exp and images_sha == exp.get("images_sha256")),
                "split_ok": bool(exp and n == int(exp["n"]) and labels_sha == exp.get("labels_sha256")
                                  and images_sha == exp.get("images_sha256")),
            }
            split_rows.append(row)
            if not row["split_ok"]:
                errors.append("split mismatch: s%d task%d n=%d" % (seed, t, n))
            if t >= 1:
                expected_labels = set(range(10 * t, 10 * t + 10))
                if set(int(x) for x in labels) != expected_labels or any(v != 450 for v in counts.values()):
                    errors.append("task label/count contract mismatch: s%d task%d" % (seed, t))
    checks["split_identity_all_ok"] = all(r["split_ok"] for r in split_rows)
    checks["task_train_contract_ok"] = not any("label/count contract" in e for e in errors)

    # Checkpoint inventory for every actual DSD checkpoint (0/10/20/50/200) and 30ep.
    ckpt_rows = []
    for seed in (0, 1, 2):
        for task in range(1, 10):
            for epoch in (0, 10, 20, 50, 200):
                p = ckpt_path(seed, task, epoch)
                if not os.path.exists(p):
                    errors.append("missing checkpoint: %s" % p)
                    continue
                sha = sha256_file(p)
                b = os.path.getsize(p)
                rr = ref.get((seed, task, epoch))
                row = {
                    "budget": "200ep", "seed": seed, "task": task, "epoch": epoch, "path": p,
                    "bytes": b, "sha256": sha,
                    "reference_sha256": rr["sha256"] if rr else "",
                    "reference_bytes": int(rr["bytes"]) if rr else -1,
                    "reference_present": bool(rr),
                    "sha_match": bool(rr and sha == rr["sha256"]),
                    "bytes_match": bool(rr and b == int(rr["bytes"])),
                    "used_in_dsd": epoch in (0, 10, 20, 50),
                }
                ckpt_rows.append(row)
                if rr is None:
                    errors.append("no reference: s%d task%d epoch%d" % (seed, task, epoch))
                elif not row["sha_match"] or not row["bytes_match"]:
                    errors.append("checkpoint mismatch: s%d task%d epoch%d" % (seed, task, epoch))
    for task in range(1, 10):
        for epoch in (0, 10, 20, 30):
            p = ckpt_path(0, task, epoch, CKPT30_ROOT)
            if not os.path.exists(p):
                errors.append("missing 30ep checkpoint: %s" % p)
                continue
            ckpt_rows.append({
                "budget": "30ep", "seed": 0, "task": task, "epoch": epoch, "path": p,
                "bytes": os.path.getsize(p), "sha256": sha256_file(p),
                "reference_sha256": "", "reference_bytes": -1,
                "reference_present": False, "sha_match": False, "bytes_match": False,
                "used_in_dsd": epoch in (0, 10, 20),
            })
    checks["all_200ep_used_checkpoints_match"] = all(
        r["sha_match"] and r["bytes_match"] for r in ckpt_rows if r["budget"] == "200ep"
    )
    checks["all_200ep_checkpoints_present"] = all(r["reference_present"] for r in ckpt_rows if r["budget"] == "200ep")

    # Readout identity and target coverage.
    readout_rows = []
    readout_maps = {}
    for seed in (0, 1, 2):
        p = readout_path(seed)
        rd = load_json(p)
        readout_maps[seed] = readout_map(rd)
        expected_sha = ""
        with open(os.path.join(HTSI_ROOT, "tables/readout_identity.csv"), newline="") as f:
            for r in csv.DictReader(f):
                if r["budget"] == "200ep" and int(r["seed"]) == seed:
                    expected_sha = r["sha256"]
        sha = sha256_file(p)
        row = {
            "budget": "200ep", "seed": seed, "path": p, "bytes": os.path.getsize(p),
            "sha256": sha, "expected_sha256": expected_sha,
            "sha_match": sha == expected_sha,
            "n_records": len(rd["records"]),
            "epochs": "|".join(str(x) for x in rd["epochs"]),
            "primary_metric": rd.get("primary_metric", ""),
            "delta_definition": rd.get("delta_definition", ""),
        }
        readout_rows.append(row)
        if sha != expected_sha:
            errors.append("readout sha mismatch: seed%d" % seed)
        if rd.get("primary_metric") != "margin_global" or rd.get("delta_definition") != "M_i(theta_jk) - M_i(theta_j0)":
            errors.append("readout definition mismatch: seed%d" % seed)
        for j in range(1, 10):
            for i in range(j):
                for e in (0, 10, 20, 50, 200):
                    if (j, i, e) not in readout_maps[seed]:
                        errors.append("missing readout cell: s%d j%d i%d e%d" % (seed, j, i, e))
    checks["readout_identity_all_ok"] = all(r["sha_match"] for r in readout_rows)
    checks["readout_cells_complete"] = not any("missing readout cell" in e for e in errors)
    checks["readout_reproduction_inherited"] = bool(htsi.get("readout_reproduced"))

    # 30ep readout.
    rd30 = load_json(readout_path(0, "30ep"))
    rd30_map = readout_map(rd30)
    checks["readout_30ep_cells_complete"] = all(
        (j, i, e) in rd30_map for j in range(1, 10) for i in range(j) for e in (0, 10, 20, 30)
    )

    # Analysis metadata identity.
    meta_rows = []
    for seed in (0, 1, 2):
        d = os.path.join(CKPT200_ROOT, "s%d" % seed, "_meta")
        files = sorted([x for x in os.listdir(d) if x.endswith(".json")])
        meta = load_json(os.path.join(d, files[0]))
        meta_rows.append({
            "seed": seed, "path": os.path.join(d, files[0]),
            "bytes": os.path.getsize(os.path.join(d, files[0])),
            "sha256": sha256_file(os.path.join(d, files[0])),
            "repo_commit": meta.get("repo", {}).get("commit", ""),
            "validation": meta.get("validation", ""),
        })
    checks["source_commit_metadata_present"] = all(r["repo_commit"] for r in meta_rows)

    status = "PROCEED" if not errors else "STOP"
    identity = {
        "generated_utc": now_utc(),
        "status": status,
        "errors": errors,
        "checks": checks,
        "data_root": DATA_ROOT,
        "data_files": data_files,
        "source_root": ADAPTIVE_ROOT,
        "source_hashes": source_hashes,
        "class_order_sha256": class_order_sha,
        "reference_manifest": REF_MANIFEST,
        "checkpoint_audit": {
            "n_200ep_rows": sum(1 for r in ckpt_rows if r["budget"] == "200ep"),
            "n_200ep_sha_match": sum(1 for r in ckpt_rows if r["budget"] == "200ep" and r["sha_match"]),
            "n_200ep_bytes_match": sum(1 for r in ckpt_rows if r["budget"] == "200ep" and r["bytes_match"]),
            "n_30ep_rows": sum(1 for r in ckpt_rows if r["budget"] == "30ep"),
            "used_200ep_epochs": [0, 10, 20, 50, 200],
            "dsd_forward_epochs": [0, 10, 20, 50],
            "rows": ckpt_rows,
        },
        "split": {
            "n_rows": len(split_rows),
            "all_ok": checks["split_identity_all_ok"],
            "rows": split_rows,
        },
        "readout": {
            "rows": readout_rows,
            "reproduction_inherited": htsi.get("readout_reproduction_rows", []),
            "readout_reproduced": bool(htsi.get("readout_reproduced")),
            "30ep_rows": {
                "n_records": len(rd30["records"]),
                "epochs": rd30.get("epochs", []),
                "primary_metric": rd30.get("primary_metric", ""),
                "delta_definition": rd30.get("delta_definition", ""),
            },
        },
        "meta": meta_rows,
        "runtime": {
            "python": sys.executable,
            "torch": torch.__version__,
            "cuda_available": bool(torch.cuda.is_available()),
            "cuda_device_count": int(torch.cuda.device_count()),
            "argv": sys.argv,
        },
    }
    write_json(out / "RUNTIME_IDENTITY.json", identity)
    write_json(out / "identity_manifest.json", {
        "status": status,
        "checks": checks,
        "errors": errors,
        "checkpoint_summary": identity["checkpoint_audit"],
        "data_files": data_files,
        "source_hashes": source_hashes,
        "readout": identity["readout"],
    })
    write_csv(out / "results/SPLIT_AUDIT.csv", split_rows,
              ["seed", "task", "n", "class_counts", "labels_sha256", "images_sha256",
               "first_label", "last_label", "expected_n", "expected_labels_sha256",
               "expected_images_sha256", "n_ok", "labels_ok", "images_ok", "split_ok"])
    write_csv(out / "results/CHECKPOINT_AUDIT.csv", ckpt_rows,
              ["budget", "seed", "task", "epoch", "path", "bytes", "sha256",
               "reference_sha256", "reference_bytes", "reference_present",
               "sha_match", "bytes_match", "used_in_dsd"])
    write_csv(out / "results/READOUT_IDENTITY.csv", readout_rows,
              ["budget", "seed", "path", "bytes", "sha256", "expected_sha256", "sha_match",
               "n_records", "epochs", "primary_metric", "delta_definition"])
    log("STATUS=%s" % status)
    log("ERRORS=%d" % len(errors))
    for e in errors[:40]:
        log("ERROR=%s" % e)
    with open(out / "logs/identity.log", "w") as f:
        f.write("\n".join(audit_lines) + "\n")
    print("[identity] status=%s errors=%d" % (status, len(errors)))
    if status != "PROCEED":
        sys.exit(2)


if __name__ == "__main__":
    main()
