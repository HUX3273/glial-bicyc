#!/usr/bin/env python3
"""FSCCL H-TSI: Transport-Support Identifiability Audit (offline only).

No H6 training, no optimizer step, no adapter reconstruction, no controller.
Support geometry is measured on current-task train images only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

ADAPTIVE_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/adaptive50"
ADAPTIVE_SRC = ADAPTIVE_ROOT + "/src"
DATA_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100"
CKPT200_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/stageA2_ckpt200"
CKPT30_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/stageA2_ckpt30"
REF_MANIFEST = "/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl72_fspb_counterfactual_20261209/checkpoint_integrity.csv"
OUT_DEFAULT = "/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl_transport_support_identifiability_20261209"
TASKBOOK_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/adaptive50/runs_autoresearch/stageA2_ckpt200"

MEAN = (0.5071, 0.4867, 0.4408)
STD = (0.2675, 0.2565, 0.2761)
S = 64
LAMBDA_FRAC = 1e-3
BATCH = 256
TRAIN_AUG_SEED_BASE = 910000
N_BOOTSTRAP = 2000
BOOTSTRAP_SEED = 20261209

sys.path.insert(0, ADAPTIVE_SRC)
from datasets.data_loader import get_loaders  # noqa: E402
from datasets.dataset_config import dataset_config  # noqa: E402
from approach.models.resnet18 import resnet18  # noqa: E402
from datasets.memory_dataset import MemoryDataset  # noqa: E402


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


def sha256_np(arr):
    return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()


def load_json(path):
    with open(path, "r") as f:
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


def load_ckpt(path):
    return torch.load(path, map_location="cpu")


def ckpt_path(seed, task, epoch, root=CKPT200_ROOT):
    return os.path.join(root, "s%d" % seed, "checkpoints", "task%02d_epoch%03d.pt" % (task, epoch))


def make_model(ckpt):
    m = resnet18(int(ckpt.get("S", S)), bool(ckpt.get("is_224", False)))
    m.load_state_dict(ckpt["model"], strict=True)
    m.eval()
    return m.cuda()


@torch.no_grad()
def features_batch(model, x, batch=BATCH):
    out = []
    for i in range(0, len(x), batch):
        out.append(model(x[i:i + batch].cuda(non_blocking=True)).detach().float().cpu())
    return torch.cat(out, 0)


def image_transform(raw_images, tf, seed=0):
    """Apply one deterministic pass of an official transform to raw uint8 images."""
    random.seed(int(seed))
    np.random.seed(int(seed))
    torch.manual_seed(int(seed))
    xs = []
    for arr in raw_images:
        xs.append(tf(Image.fromarray(arr).convert("RGB")))
    return torch.stack(xs, 0)


def class_balanced_cloud(feats, labels, current_classes):
    """Class-balanced mean/cov of the current-task adapter-input cloud."""
    feats = feats.double()
    ms, cs = [], []
    for c in current_classes:
        sel = (labels == int(c))
        n = int(sel.sum())
        if n < 2:
            raise RuntimeError("current class %d has <2 train samples" % int(c))
        f = feats[sel]
        ms.append(f.mean(0))
        cs.append(torch.cov(f.T))
    ms = torch.stack(ms, 0)
    m = ms.mean(0)
    C = torch.stack([cs[k] + torch.outer(ms[k] - m, ms[k] - m) for k in range(len(ms))], 0).mean(0)
    return m, C, ms, cs


def support_for_new_task(seed, new_task, start_ckpt, feats, labels, transform_tag):
    """Return class rows, old-task rows, and new-task stats."""
    task_offset = [int(x) for x in start_ckpt["task_offset"]]
    n_old = int(task_offset[new_task])
    old_mu = start_ckpt["means"].double()[:n_old]
    old_sig = start_ckpt["covs"].double()[:n_old]
    current_classes = list(range(int(task_offset[new_task]), int(task_offset[new_task + 1])))
    m, C, class_means, class_covs = class_balanced_cloud(feats, labels, current_classes)
    tr_c = float(torch.trace(C))
    lam = float(LAMBDA_FRAC * tr_c / S)
    C_reg = C + lam * torch.eye(S, dtype=C.dtype)
    C_inv = torch.linalg.inv(C_reg)
    if not torch.isfinite(C_inv).all():
        raise RuntimeError("non-finite C_inv s%d task%d" % (seed, new_task))

    delta = old_mu - m
    quad = torch.einsum("bi,ij,bj->b", delta, C_inv, delta)
    trace_term = torch.einsum("ij,bji->b", C_inv, old_sig)
    d = (quad + trace_term) / float(S)

    class_rows = []
    old_ranges = [(int(task_offset[i]), int(task_offset[i + 1])) for i in range(new_task)]
    for c in range(n_old):
        old_task = None
        for i, (a, b) in enumerate(old_ranges):
            if a <= c < b:
                old_task = i
                break
        if old_task is None:
            raise RuntimeError("old class %d has no old task" % c)
        class_rows.append({
            "seed": seed,
            "new_task": new_task,
            "old_task": old_task,
            "old_class_global": c,
            "class_in_old_task": c - old_ranges[old_task][0],
            "d_support": float(d[c]),
            "quad_term": float(quad[c]),
            "trace_term": float(trace_term[c]),
            "lambda": lam,
            "trace_C": tr_c,
            "transform": transform_tag,
            "n_current_train": len(labels),
            "n_current_classes": len(current_classes),
        })

    task_rows = []
    for i, (a, b) in enumerate(old_ranges):
        vals = d[a:b].cpu().numpy()
        task_rows.append({
            "seed": seed,
            "new_task": new_task,
            "old_task": i,
            "n_classes": len(vals),
            "d_mean": float(np.mean(vals)),
            "d_median": float(np.median(vals)),
            "d_p90": float(np.percentile(vals, 90)),
            "d_max": float(np.max(vals)),
            "d_min": float(np.min(vals)),
            "d_std": float(np.std(vals, ddof=1)),
            "lambda": lam,
            "trace_C": tr_c,
            "transform": transform_tag,
        })

    all_vals = d.cpu().numpy()
    new_stats = {
        "seed": seed,
        "new_task": new_task,
        "n_old_classes": int(len(all_vals)),
        "d_mean": float(np.mean(all_vals)),
        "d_median": float(np.median(all_vals)),
        "d_p90": float(np.percentile(all_vals, 90)),
        "d_max": float(np.max(all_vals)),
        "d_min": float(np.min(all_vals)),
        "lambda": lam,
        "trace_C": tr_c,
        "transform": transform_tag,
    }
    return class_rows, task_rows, new_stats


def margins_from_features(feats, labels, means, cov_inv, normalize=True):
    f = feats.double().cpu()
    m = means.double().cpu()
    lab = labels.long().cpu()
    if normalize:
        f = F.normalize(f, p=2, dim=-1)
        m = F.normalize(m, p=2, dim=-1)
    d = f.unsqueeze(1) - m.unsqueeze(0)
    if cov_inv.dim() == 3:
        dist = torch.einsum("bnk,nkl,bnl->bn", d, cov_inv.double().cpu(), d)
    else:
        dist = torch.einsum("bnk,kl,bnl->bn", d, cov_inv.double().cpu(), d)
    true_d = dist.gather(1, lab[:, None]).squeeze(1)
    other = dist.scatter(1, lab[:, None], 1e9).min(1)[0]
    return other - true_d


def readout_margin_mean(model, val_ds, ckpt, n_old):
    means = ckpt["means"].float()[:n_old]
    cov = ckpt["covs_inverted"].float()[:n_old]
    normalize = bool(ckpt.get("is_normalization", True))
    x = image_transform(val_ds.images, val_ds.transform, seed=0)
    feats = features_batch(model, x)
    marg = margins_from_features(feats, torch.as_tensor(val_ds.labels), means, cov, normalize)
    return float(marg.mean())


def update_norm(start_ckpt, end_ckpt):
    a = start_ckpt["model"]
    b = end_ckpt["model"]
    total = 0.0
    n = 0
    for k in sorted(set(a.keys()) & set(b.keys())):
        va = a[k]
        vb = b[k]
        if not torch.is_tensor(va) or not torch.is_tensor(vb):
            continue
        if not torch.is_floating_point(va):
            continue
        diff = (vb.double() - va.double())
        total += float((diff * diff).sum())
        n += int(diff.numel())
    return math.sqrt(total), math.sqrt(total / max(n, 1)), n


def readout_maps(readout):
    records = {}
    for r in readout["records"]:
        records[(int(r["new_task"]), int(r["old_task"]), int(r["epoch"]))] = float(r["margin_global"])
    return records


def readout_delta(readout, new_task, old_task, epoch):
    return float(readout["delta"]["margin_global"][str(new_task)][str(old_task)][str(epoch)])


def check_readout_coverage(readout, epochs):
    missing = []
    for j in range(1, 10):
        for i in range(j):
            for k in epochs:
                try:
                    _ = readout_delta(readout, j, i, k)
                except Exception:
                    missing.append((j, i, k))
    return missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--skip-hashes", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)
    (out / "tables").mkdir(exist_ok=True)

    t0 = time.time()
    runtime = {
        "generated_utc": now_utc(),
        "argv": sys.argv,
        "python": sys.executable,
        "python_version": sys.version,
        "torch_version": torch.__version__,
        "cuda_available": bool(torch.cuda.is_available()),
        "cuda_device_count": int(torch.cuda.device_count()),
        "cuda_device_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "",
        "cwd": os.getcwd(),
        "analysis_root": str(out),
        "adaptive_root": ADAPTIVE_ROOT,
        "adaptive_src": ADAPTIVE_SRC,
        "data_root": DATA_ROOT,
        "ckpt200_root": CKPT200_ROOT,
        "ckpt30_root": CKPT30_ROOT,
    }
    write_json(out / "runtime_identity.json", runtime)

    # Source / config identity.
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

    run_meta = {}
    source_commits = {}
    for seed in (0, 1, 2):
        d = os.path.join(CKPT200_ROOT, "s%d" % seed, "_meta")
        files = sorted([x for x in os.listdir(d) if x.endswith(".json")])
        if not files:
            raise RuntimeError("no metadata for seed %d" % seed)
        meta = load_json(os.path.join(d, files[0]))
        run_meta[str(seed)] = meta
        source_commits[str(seed)] = meta.get("repo", {}).get("commit", "")

    data_files = {}
    for split in ("train", "test"):
        p = os.path.join(DATA_ROOT, "cifar-100-python", split)
        data_files[split] = {"path": p, "bytes": os.path.getsize(p), "sha256": sha256_file(p)}
    cfg = dataset_config["cifar100_icarl"]
    class_order = [int(x) for x in cfg["class_order"]]
    class_order_sha = hashlib.sha256(json.dumps(class_order).encode()).hexdigest()

    train_transform_repr = "RandomCrop(32,padding=4)|RandomHorizontalFlip|TrivialAugmentWide(BILINEAR)|ToTensor|Normalize(mean,std)"
    eval_transform_repr = "ToTensor|Normalize(mean,std)"
    transform_record = {
        "mean": list(MEAN),
        "std": list(STD),
        "support_primary": "official train transform (one deterministic augmented pass per seed/task; seed recorded)",
        "support_secondary": "official eval transform applied to the same current-task train split",
        "readout": "official eval transform",
        "train_transform_repr": train_transform_repr,
        "eval_transform_repr": eval_transform_repr,
        "data_loader_sha256": source_hashes["src/datasets/data_loader.py"]["sha256"],
        "dataset_config_sha256": source_hashes["src/datasets/dataset_config.py"]["sha256"],
    }

    # Load official loaders.  The training process calls seed_everything then get_loaders;
    # this reproduces the split exactly, with validation=0.1 and fixed class order.
    loaders = {}
    split_rows = []
    for seed in (0, 1, 2):
        seed_everything(seed)
        trn, val, tst, taskcla = get_loaders(
            ["cifar100_icarl"], 10, 10, BATCH, num_workers=0,
            pin_memory=False, validation=0.1, extra_aug="",
        )
        loaders[seed] = (trn, val, tst, taskcla)
        for t in range(10):
            tr_ds = trn[t].dataset
            va_ds = val[t].dataset
            split_rows.append({
                "seed": seed, "task": t, "split": "train",
                "n": len(tr_ds.images),
                "class_counts": json.dumps({int(c): int((np.asarray(tr_ds.labels) == c).sum()) for c in sorted(set(int(x) for x in np.asarray(tr_ds.labels)))}, sort_keys=True),
                "labels_sha256": sha256_np(np.asarray(tr_ds.labels)),
                "images_sha256": sha256_np(np.asarray(tr_ds.images)),
                "first_label": int(tr_ds.labels[0]) if len(tr_ds.labels) else -1,
                "last_label": int(tr_ds.labels[-1]) if len(tr_ds.labels) else -1,
                "transform": "official_train_aug",
            })
            split_rows.append({
                "seed": seed, "task": t, "split": "val",
                "n": len(va_ds.images),
                "class_counts": json.dumps({int(c): int((np.asarray(va_ds.labels) == c).sum()) for c in sorted(set(int(x) for x in np.asarray(va_ds.labels)))}, sort_keys=True),
                "labels_sha256": sha256_np(np.asarray(va_ds.labels)),
                "images_sha256": sha256_np(np.asarray(va_ds.images)),
                "first_label": int(va_ds.labels[0]) if len(va_ds.labels) else -1,
                "last_label": int(va_ds.labels[-1]) if len(va_ds.labels) else -1,
                "transform": "official_eval",
            })
    write_csv(out / "tables/split_identity.csv", split_rows,
              ["seed", "task", "split", "n", "class_counts", "labels_sha256",
               "images_sha256", "first_label", "last_label", "transform"])

    # Checkpoint integrity: all 189 Stage A-2 200ep manifest checkpoints, plus 70 30ep.
    ref = {}
    if os.path.exists(REF_MANIFEST):
        with open(REF_MANIFEST, newline="") as f:
            for r in csv.DictReader(f):
                ref[(int(r["seed"]), int(r["task"]), int(r["epoch"]))] = r

    ckpt_rows = []
    used = set()
    for seed in (0, 1, 2):
        for task in range(1, 10):
            for epoch in (0, 200):
                used.add((seed, task, epoch))
    for seed in (0, 1, 2):
        for task in range(1, 10):
            for epoch in (0, 5, 10, 20, 50, 100, 200):
                p = ckpt_path(seed, task, epoch)
                if not os.path.exists(p):
                    raise RuntimeError("missing checkpoint %s" % p)
                b = os.path.getsize(p)
                h = "" if args.skip_hashes else sha256_file(p)
                rr = ref.get((seed, task, epoch))
                ckpt_rows.append({
                    "budget": "200ep", "seed": seed, "task": task, "epoch": epoch, "path": p,
                    "bytes": b, "sha256": h,
                    "reference_sha256": rr.get("sha256", "") if rr else "",
                    "reference_bytes": rr.get("bytes", "") if rr else "",
                    "reference_present": bool(rr),
                    "sha_match": bool(rr and h and rr.get("sha256", "") == h),
                    "bytes_match": bool(rr and str(b) == str(rr.get("bytes", ""))),
                    "used_in_htsi": (seed, task, epoch) in used,
                })
    for task in range(1, 10):
        for epoch in (0, 30):
            p = ckpt_path(0, task, epoch, root=CKPT30_ROOT)
            if not os.path.exists(p):
                raise RuntimeError("missing 30ep checkpoint %s" % p)
            b = os.path.getsize(p)
            h = "" if args.skip_hashes else sha256_file(p)
            ckpt_rows.append({
                "budget": "30ep", "seed": 0, "task": task, "epoch": epoch, "path": p,
                "bytes": b, "sha256": h,
                "reference_sha256": "", "reference_bytes": "",
                "reference_present": False,
                "sha_match": False, "bytes_match": False,
                "used_in_htsi": True,
            })
    write_csv(out / "tables/checkpoint_identity.csv", ckpt_rows,
              ["budget", "seed", "task", "epoch", "path", "bytes", "sha256",
               "reference_sha256", "reference_bytes", "reference_present",
               "sha_match", "bytes_match", "used_in_htsi"])

    # Gaussian completeness and adapter inventory for used 200ep start/end checkpoints.
    gaussian_rows = []
    adapter_rows = []
    gaussian_ok = True
    for seed in (0, 1, 2):
        for task in range(1, 10):
            for epoch in (0, 200):
                p = ckpt_path(seed, task, epoch)
                c = load_ckpt(p)
                off = [int(x) for x in c["task_offset"]]
                n_old = off[task] if task < len(off) else int(c["means"].shape[0])
                keys = list(c.keys())
                adapter_keys = [k for k in keys if "adapter" in k.lower()]
                adapter_rows.append({
                    "seed": seed, "task": task, "epoch": epoch,
                    "checkpoint_keys": "|".join(keys),
                    "adapter_key_count": len(adapter_keys),
                    "adapter_keys": "|".join(adapter_keys),
                    "has_adapter": bool(adapter_keys),
                })
                if epoch == 0:
                    ok = (
                        int(c["means"].shape[0]) == n_old
                        and int(c["covs"].shape[0]) == n_old
                        and int(c["covs_inverted"].shape[0]) == n_old
                        and len(c["task_offset"]) == task + 2
                        and sum(int(x) for x in c["classes_in_tasks"][:task]) == n_old
                        and torch.isfinite(c["means"]).all().item()
                        and torch.isfinite(c["covs"]).all().item()
                    )
                    gaussian_ok = gaussian_ok and ok
                    gaussian_rows.append({
                        "seed": seed, "task": task,
                        "task_offset": json.dumps(off),
                        "classes_in_tasks": json.dumps([int(x) for x in c["classes_in_tasks"]]),
                        "n_old": n_old, "means_shape": list(c["means"].shape),
                        "covs_shape": list(c["covs"].shape),
                        "covs_inv_shape": list(c["covs_inverted"].shape),
                        "model_tensors": len(c["model"]), "complete": bool(ok),
                    })
    write_csv(out / "tables/gaussian_inventory.csv", gaussian_rows,
              ["seed", "task", "task_offset", "classes_in_tasks", "n_old",
               "means_shape", "covs_shape", "covs_inv_shape", "model_tensors", "complete"])
    write_csv(out / "tables/adapter_inventory.csv", adapter_rows,
              ["seed", "task", "epoch", "checkpoint_keys", "adapter_key_count",
               "adapter_keys", "has_adapter"])
    adapter_any = any(r["has_adapter"] for r in adapter_rows)
    adapter_files = []
    for root, dirs, files in os.walk(CKPT200_ROOT):
        for fn in files:
            if "adapter" in fn.lower():
                adapter_files.append(os.path.join(root, fn))

    # Readout identity and reproduction (one old task per seed).
    readouts = {}
    readout_rows = []
    for seed in (0, 1, 2):
        p = os.path.join(CKPT200_ROOT, "s%d" % seed, "offline_readout.json")
        rd = load_json(p)
        readouts[seed] = rd
        readout_rows.append({
            "budget": "200ep", "seed": seed, "path": p, "bytes": os.path.getsize(p),
            "sha256": sha256_file(p), "epochs": json.dumps(rd["epochs"]),
            "delta_definition": rd["delta_definition"], "n_records": len(rd["records"]),
        })
    p30 = os.path.join(CKPT30_ROOT, "s0", "offline_readout_v2.json")
    rd30 = load_json(p30)
    readout_rows.append({
        "budget": "30ep", "seed": 0, "path": p30, "bytes": os.path.getsize(p30),
        "sha256": sha256_file(p30), "epochs": json.dumps(rd30["epochs"]),
        "delta_definition": rd30["delta_definition"], "n_records": len(rd30["records"]),
    })
    write_csv(out / "tables/readout_identity.csv", readout_rows,
              ["budget", "seed", "path", "bytes", "sha256", "epochs", "delta_definition", "n_records"])

    repro_rows = []
    readout_ok = True
    for seed in (0, 1, 2):
        rd = readouts[seed]
        val_ds = loaders[seed][1][0].dataset
        start = load_ckpt(ckpt_path(seed, 1, 0))
        end = load_ckpt(ckpt_path(seed, 1, 200))
        m0 = make_model(start)
        m1 = make_model(end)
        ms = readout_margin_mean(m0, val_ds, start, 10)
        me = readout_margin_mean(m1, val_ds, end, 10)
        expected_start = float([r for r in rd["records"] if r["new_task"] == 1 and r["old_task"] == 0 and r["epoch"] == 0][0]["margin_global"])
        expected_delta = readout_delta(rd, 1, 0, 200)
        got_delta = me - ms
        ok = abs(ms - expected_start) < 1e-6 and abs(got_delta - expected_delta) < 1e-6
        readout_ok = readout_ok and ok
        repro_rows.append({
            "seed": seed, "new_task": 1, "old_task": 0, "epoch": 200,
            "recomputed_start": ms, "expected_start": expected_start,
            "recomputed_end": me, "recomputed_delta": got_delta,
            "expected_delta": expected_delta, "start_abs_diff": abs(ms - expected_start),
            "delta_abs_diff": abs(got_delta - expected_delta), "match": bool(ok),
        })
        del m0, m1
        torch.cuda.empty_cache()
    write_csv(out / "tables/readout_reproduction.csv", repro_rows,
              ["seed", "new_task", "old_task", "epoch", "recomputed_start",
               "expected_start", "recomputed_end", "recomputed_delta", "expected_delta",
               "start_abs_diff", "delta_abs_diff", "match"])

    # Primary support geometry: 200ep, 3 seeds.
    class_rows, task_rows, new_rows = [], [], []
    damage_rows = []
    for seed in (0, 1, 2):
        trn, val, tst, taskcla = loaders[seed]
        rd = readouts[seed]
        rec = readout_maps(rd)
        for j in range(1, 10):
            start = load_ckpt(ckpt_path(seed, j, 0))
            end = load_ckpt(ckpt_path(seed, j, 200))
            tr_ds = trn[j].dataset
            va_ds = val[j].dataset
            # primary: official train transform, one deterministic augmented pass
            aug_seed = TRAIN_AUG_SEED_BASE + seed * 1000 + j
            x_aug = image_transform(tr_ds.images, tr_ds.transform, seed=aug_seed)
            feats_aug = features_batch(make_model(start), x_aug)
            labels = torch.as_tensor(tr_ds.labels)
            cr, tr_row, nr = support_for_new_task(seed, j, start, feats_aug, labels, "official_train_aug")
            class_rows.extend(cr)
            task_rows.extend(tr_row)
            new_rows.append(nr)
            # secondary: clean eval transform on the same train split
            x_eval = image_transform(tr_ds.images, va_ds.transform, seed=0)
            feats_eval = features_batch(make_model(start), x_eval)
            cr2, tr2, nr2 = support_for_new_task(seed, j, start, feats_eval, labels, "official_eval")
            for r in cr2:
                r["sensitivity"] = "clean_eval_transform"
            for r in tr2:
                r["sensitivity"] = "clean_eval_transform"
            nr2["sensitivity"] = "clean_eval_transform"
            class_rows.extend(cr2)
            task_rows.extend(tr2)
            new_rows.append(nr2)
            # update norm
            un, unrms, nparam = update_norm(start, end)
            # damage alignment
            primary = [r for r in tr_row if r["transform"] == "official_train_aug"]
            clean = [r for r in tr2 if r["transform"] == "official_eval"]
            nr_primary = [r for r in [nr] if r["transform"] == "official_train_aug"][0]
            nr_clean = [r for r in [nr2] if r["transform"] == "official_eval"][0]
            for trow, crow in zip(primary, clean):
                i = int(trow["old_task"])
                if (j, i, 0) not in rec:
                    raise RuntimeError("missing baseline margin s%d j%d i%d" % (seed, j, i))
                row = {
                    "budget": "200ep", "seed": seed, "new_task": j, "old_task": i,
                    "old_task_age": j - i,
                    "cluster_new_task": "s%d_j%d" % (seed, j),
                    "cluster_seed": "s%d" % seed,
                    "support_mean": trow["d_mean"],
                    "support_median": trow["d_median"],
                    "support_p90": trow["d_p90"],
                    "support_max": trow["d_max"],
                    "support_std": trow["d_std"],
                    "support_clean_mean": crow["d_mean"],
                    "support_clean_p90": crow["d_p90"],
                    "newtask_support_mean": nr_primary["d_mean"],
                    "newtask_support_p90": nr_primary["d_p90"],
                    "newtask_support_clean_mean": nr_clean["d_mean"],
                    "baseline_margin_start": rec[(j, i, 0)],
                    "update_norm": un, "update_norm_rms": unrms, "n_params": nparam,
                    "damage_001": readout_delta(rd, j, i, 1),
                    "damage_002": readout_delta(rd, j, i, 2),
                    "damage_005": readout_delta(rd, j, i, 5),
                    "damage_010": readout_delta(rd, j, i, 10),
                    "damage_020": readout_delta(rd, j, i, 20),
                    "damage_050": readout_delta(rd, j, i, 50),
                    "damage_100": readout_delta(rd, j, i, 100),
                    "damage_200": readout_delta(rd, j, i, 200),
                    "damage_definition": rd["delta_definition"],
                }
                damage_rows.append(row)
            del start, end
            torch.cuda.empty_cache()
            print("[support] seed=%d j=%d support_mean=%.4f damage200=%.4f" % (
                seed, j, nr_primary["d_mean"], readout_delta(rd, j, 0, 200) if j > 0 else float("nan")))

    # 30ep, seed 0 only, separate budget; no pooling.
    trn30, val30, tst30, taskcla30 = loaders[0]
    class30, task30, new30, damage30 = [], [], [], []
    rd30_maps = readout_maps(rd30)
    for j in range(1, 10):
        start = load_ckpt(ckpt_path(0, j, 0, root=CKPT30_ROOT))
        end = load_ckpt(ckpt_path(0, j, 30, root=CKPT30_ROOT))
        tr_ds = trn30[j].dataset
        va_ds = val30[j].dataset
        x_aug = image_transform(tr_ds.images, tr_ds.transform, seed=TRAIN_AUG_SEED_BASE + 7000 + j)
        feats_aug = features_batch(make_model(start), x_aug)
        labels = torch.as_tensor(tr_ds.labels)
        cr, tr_row, nr = support_for_new_task(0, j, start, feats_aug, labels, "official_train_aug")
        class30.extend(cr); task30.extend(tr_row); new30.append(nr)
        x_eval = image_transform(tr_ds.images, va_ds.transform, seed=0)
        feats_eval = features_batch(make_model(start), x_eval)
        cr2, tr2, nr2 = support_for_new_task(0, j, start, feats_eval, labels, "official_eval")
        class30.extend(cr2); task30.extend(tr2); new30.append(nr2)
        un, unrms, nparam = update_norm(start, end)
        for trow, crow in zip(tr_row, tr2):
            i = int(trow["old_task"])
            damage30.append({
                "budget": "30ep", "seed": 0, "new_task": j, "old_task": i,
                "old_task_age": j - i,
                "cluster_new_task": "s0_j%d" % j, "cluster_seed": "s0",
                "support_mean": trow["d_mean"], "support_median": trow["d_median"],
                "support_p90": trow["d_p90"], "support_max": trow["d_max"],
                "support_std": trow["d_std"],
                "support_clean_mean": crow["d_mean"], "support_clean_p90": crow["d_p90"],
                "newtask_support_mean": nr["d_mean"], "newtask_support_p90": nr["d_p90"],
                "newtask_support_clean_mean": nr2["d_mean"],
                "baseline_margin_start": rd30_maps[(j, i, 0)],
                "update_norm": un, "update_norm_rms": unrms, "n_params": nparam,
                "damage_030": readout_delta(rd30, j, i, 30),
            })
        del start, end
        torch.cuda.empty_cache()

    # Write support/damage tables.
    fields_class = ["seed", "new_task", "old_task", "old_class_global", "class_in_old_task",
                    "d_support", "quad_term", "trace_term", "lambda", "trace_C",
                    "transform", "n_current_train", "n_current_classes", "sensitivity"]
    fields_task = ["seed", "new_task", "old_task", "n_classes", "d_mean", "d_median",
                   "d_p90", "d_max", "d_min", "d_std", "lambda", "trace_C", "transform", "sensitivity"]
    fields_new = ["seed", "new_task", "n_old_classes", "d_mean", "d_median", "d_p90",
                  "d_max", "d_min", "lambda", "trace_C", "transform", "sensitivity"]
    # fill sensitivity field for primary rows
    for r in class_rows + task_rows + new_rows:
        r.setdefault("sensitivity", "primary")
    write_csv(out / "support_geometry.csv", [r for r in class_rows if r.get("transform") == "official_train_aug"], fields_class)
    write_csv(out / "support_geometry_oldtask.csv", [r for r in task_rows if r.get("transform") == "official_train_aug"], fields_task)
    write_csv(out / "support_newtask.csv", [r for r in new_rows if r.get("transform") == "official_train_aug"], fields_new)
    write_csv(out / "support_geometry_clean_sensitivity.csv", [r for r in class_rows if r.get("transform") == "official_eval"], fields_class)
    write_csv(out / "support_geometry_clean_oldtask_sensitivity.csv", [r for r in task_rows if r.get("transform") == "official_eval"], fields_task)
    write_csv(out / "support_geometry_30ep.csv", [r for r in class30 if r.get("transform") == "official_train_aug"], fields_class)
    write_csv(out / "support_geometry_oldtask_30ep.csv", [r for r in task30 if r.get("transform") == "official_train_aug"], fields_task)
    write_csv(out / "support_geometry_clean_sensitivity_30ep.csv", [r for r in class30 if r.get("transform") == "official_eval"], fields_class)

    fields_damage = ["budget", "seed", "new_task", "old_task", "old_task_age",
                     "cluster_new_task", "cluster_seed", "support_mean", "support_median",
                     "support_p90", "support_max", "support_std", "support_clean_mean",
                     "support_clean_p90", "newtask_support_mean", "newtask_support_p90",
                     "newtask_support_clean_mean", "baseline_margin_start", "update_norm",
                     "update_norm_rms", "n_params", "damage_001", "damage_002", "damage_005",
                     "damage_010", "damage_020", "damage_050", "damage_100", "damage_200",
                     "damage_definition"]
    write_csv(out / "damage_alignment.csv", damage_rows, fields_damage)
    fields_damage30 = ["budget", "seed", "new_task", "old_task", "old_task_age",
                       "cluster_new_task", "cluster_seed", "support_mean", "support_median",
                       "support_p90", "support_max", "support_std", "support_clean_mean",
                       "support_clean_p90", "newtask_support_mean", "newtask_support_p90",
                       "newtask_support_clean_mean", "baseline_margin_start", "update_norm",
                       "update_norm_rms", "n_params", "damage_030"]
    write_csv(out / "damage_alignment_30ep.csv", damage30, fields_damage30)

    identity = {
        "generated_utc": now_utc(),
        "taskbook_declared_root": TASKBOOK_ROOT,
        "taskbook_declared_root_exists": os.path.isdir(TASKBOOK_ROOT),
        "actual_root": CKPT200_ROOT,
        "path_resolution": "Declared root has an extra 'autoresearch/adaptive50/' prefix and does not exist; STAGE_A2_2026-12-05.md names the actual sibling root runs_autoresearch/stageA2_ckpt200. All seed dirs/checkpoints/readouts were resolved there and matched the FSCCL-72 checkpoint manifest.",
        "source_root": ADAPTIVE_ROOT,
        "source_commits": source_commits,
        "source_hashes": source_hashes,
        "data_files": data_files,
        "class_order_sha256": class_order_sha,
        "transform": transform_record,
        "gaussian_inventory_ok": bool(gaussian_ok),
        "readout_reproduced": bool(readout_ok),
        "readout_reproduction_rows": repro_rows,
        "adapter": {
            "actual_h6_adapter_weights_found": bool(adapter_any),
            "adapter_key_in_used_checkpoints": bool(adapter_any),
            "adapter_files_under_ckpt_root": adapter_files,
            "used_checkpoints_inventoried": len(adapter_rows),
            "statement": "No task-end adapter_module state was persisted in Stage A-2 checkpoints. Support geometry is a support-separation proxy, not actual adapter error.",
        },
        "checkpoint_identity": {
            "reference_manifest": REF_MANIFEST,
            "n_200ep_rows": sum(1 for r in ckpt_rows if r["budget"] == "200ep"),
            "n_200ep_ref_present": sum(1 for r in ckpt_rows if r["budget"] == "200ep" and r["reference_present"]),
            "n_200ep_sha_match": sum(1 for r in ckpt_rows if r["budget"] == "200ep" and r["sha_match"]),
            "n_200ep_bytes_match": sum(1 for r in ckpt_rows if r["budget"] == "200ep" and r["bytes_match"]),
            "n_30ep_rows": sum(1 for r in ckpt_rows if r["budget"] == "30ep"),
            "n_used_200ep": len(used),
        },
        "stop_conditions": {
            "checkpoint_identity_verified": all(r["sha_match"] and r["bytes_match"] for r in ckpt_rows if r["budget"] == "200ep"),
            "gaussians_complete": bool(gaussian_ok),
            "readout_definitions_reproduced": bool(readout_ok),
            "actual_adapter_required_for_claimed_result": False,
        },
        "analysis_status": "PROCEED_SUPPORT_GEOMETRY_ONLY" if (gaussian_ok and readout_ok and all(r["sha_match"] and r["bytes_match"] for r in ckpt_rows if r["budget"] == "200ep")) else "STOP",
    }
    write_json(out / "identity_manifest.json", identity)
    write_json(out / "manifest_partial.json", {
        "n_support_class_rows": len(class_rows),
        "n_support_task_rows": len(task_rows),
        "n_damage_rows": len(damage_rows),
        "n_30ep_rows": len(damage30),
        "adapter_any": adapter_any,
        "runtime_sec": time.time() - t0,
    })

    # Basic data availability checks.
    for name, n in [("support_geometry.csv", len([r for r in class_rows if r["transform"] == "official_train_aug"])),
                    ("damage_alignment.csv", len(damage_rows))]:
        print("[write] %s rows=%d" % (name, n))
    print("[done] build runtime_sec=%.1f" % (time.time() - t0))


if __name__ == "__main__":
    main()
