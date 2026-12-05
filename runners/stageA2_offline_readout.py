#!/usr/bin/env python3
"""FSCCL Stage A-2: offline old-task functional readout.

Loads write-only training checkpoints (task j, epoch k) and measures the
official BiCyC Mahalanobis readout on validation images of every old task i < j.
No training process is involved; this is the clean R_old measurement.

Primary margin is the same global true-vs-nearest-other Mahalanobis margin as
the old Stage A diagnostic.  A task-local margin is also written for audit.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import pathlib
import random
import sys

import numpy as np
import torch


def _find_args(run_dir: pathlib.Path | None, args_json: str) -> dict:
    if args_json:
        return json.loads(pathlib.Path(args_json).read_text())
    if run_dir is None:
        raise ValueError("need --args-json or --run-dir")
    hits = sorted(glob.glob(str(run_dir / "*" / "args-*.txt")))
    if not hits:
        hits = sorted(glob.glob(str(run_dir / "args-*.txt")))
    if not hits:
        raise FileNotFoundError(f"no args-*.txt under {run_dir}")
    return json.loads(pathlib.Path(hits[-1]).read_text())


def _load_model(ckpt: dict, device: torch.device):
    from approach.models.resnet18 import resnet18
    model = resnet18(int(ckpt.get("S", 64)), bool(ckpt.get("is_224", False)))
    model.load_state_dict(ckpt["model"], strict=True)
    model.to(device).eval()
    return model


@torch.no_grad()
def _readout(model, means, covs_inv, loader, src_task, task_offset,
             normalize: bool, device: torch.device):
    feats, labels = [], []
    for images, target in loader:
        images = images.to(device, non_blocking=True)
        feats.append(model(images).detach().float().cpu())
        labels.append(target.detach().cpu())
    feats = torch.cat(feats, 0)
    labels = torch.cat(labels, 0)
    m = means.detach().float().cpu()
    ci = covs_inv.detach().float().cpu()
    if normalize:
        feats = torch.nn.functional.normalize(feats, p=2, dim=-1)
        m = torch.nn.functional.normalize(m, p=2, dim=-1)
    diff = feats.unsqueeze(1) - m.unsqueeze(0)
    res = diff.unsqueeze(2) @ ci.unsqueeze(0)
    dist = (res @ diff.unsqueeze(3)).squeeze(2).squeeze(2)

    tag_pred = dist.argmin(dim=1)
    tag_acc = float((tag_pred == labels).float().mean())

    lo = int(task_offset[int(src_task)])
    hi = int(task_offset[int(src_task) + 1])
    local = dist[:, lo:hi]
    local_labels = labels - lo
    taw_pred = local.argmin(dim=1) + lo
    taw_acc = float((taw_pred == labels).float().mean())

    true_d = dist.gather(1, labels[:, None]).squeeze(1)
    nearest_other = dist.scatter(1, labels[:, None], float("inf")).min(dim=1).values
    margin_global = float((nearest_other - true_d).mean())

    local_true = local.gather(1, local_labels[:, None]).squeeze(1)
    local_other = local.scatter(1, local_labels[:, None], float("inf")).min(dim=1).values
    margin_local = float((local_other - local_true).mean())

    return {
        "tag_acc": tag_acc,
        "taw_acc": taw_acc,
        "margin_global": margin_global,
        "margin_local": margin_local,
        "feature_centroid": [float(x) for x in feats.mean(dim=0)],
        "feature_norm_mean": float(feats.norm(dim=1).mean()),
        "n": int(labels.numel()),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt-dir", required=True)
    ap.add_argument("--run-dir", default="")
    ap.add_argument("--args-json", default="")
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--gpu", type=int, default=-1, help="-1 means CPU")
    ap.add_argument("--epochs", default="0,1,2,5,10,20,50,100,200")
    ap.add_argument("--num-workers", type=int, default=0)
    args = ap.parse_args()

    run_dir = pathlib.Path(args.run_dir).resolve() if args.run_dir else None
    ckpt_dir = pathlib.Path(args.ckpt_dir).resolve()
    data_root = pathlib.Path(args.data_root).resolve()
    out_path = pathlib.Path(args.out).resolve()
    cfg = _find_args(run_dir, args.args_json)
    seed = int(args.seed if args.seed is not None else cfg.get("seed", 0))
    epochs = sorted({int(x) for x in args.epochs.split(",") if x.strip()})

    # Match the training process: get_loaders uses Python random for the
    # 10% train/val split, and the same seed must be restored here.
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    repo = pathlib.Path(__file__).resolve().parents[1]
    src = repo / "src"
    sys.path.insert(0, str(src))
    os.chdir(src)
    from datasets.dataset_config import dataset_config
    from datasets.data_loader import get_loaders

    dataset_config["cifar100_icarl"]["path"] = str(data_root)
    num_tasks = int(cfg.get("num_tasks", 10))
    nc_first = int(cfg.get("nc_first_task", 10))
    batch_size = int(cfg.get("batch_size", 256))
    _, val_loader, _, taskcla = get_loaders(
        ["cifar100_icarl"], num_tasks, nc_first, batch_size,
        num_workers=int(args.num_workers), pin_memory=False,
        validation=0.1, extra_aug="",
    )
    print(f"[offline] tasks={len(taskcla)} val_sizes={[len(v.dataset) for v in val_loader]}", flush=True)

    if args.gpu >= 0 and torch.cuda.is_available():
        device = torch.device(f"cuda:{args.gpu}")
    else:
        device = torch.device("cpu")

    records = []
    for j in range(1, num_tasks):
        for k in epochs:
            path = ckpt_dir / f"task{j:02d}_epoch{k:03d}.pt"
            if not path.exists():
                print(f"[offline] missing {path.name}; skip", flush=True)
                continue
            ckpt = torch.load(path, map_location="cpu")
            model = _load_model(ckpt, device)
            means = ckpt["means"].to(device)
            covs_inv = ckpt["covs_inverted"]
            if covs_inv is None:
                print(f"[offline] {path.name} has no covs_inverted; skip", flush=True)
                continue
            covs_inv = covs_inv.to(device)
            task_offset = ckpt["task_offset"]
            normalize = bool(ckpt.get("is_normalization", cfg.get("normalize", True)))
            for i in range(j):
                r = _readout(model, means, covs_inv, val_loader[i], i,
                             task_offset, normalize, device)
                r.update({"new_task": int(j), "epoch": int(k), "old_task": int(i)})
                records.append(r)
            print(f"[offline] task{j:02d} epoch{k:03d} done", flush=True)
            del model
            if device.type == "cuda":
                torch.cuda.empty_cache()

    # D_{i<-j}^{(k)} = M_i(theta_{j,k}) - M_i(theta_{j,0})
    by_key = {(r["new_task"], r["epoch"], r["old_task"]): r for r in records}
    delta = {}
    for metric in ("margin_global", "margin_local", "tag_acc", "taw_acc"):
        delta[metric] = {}
        for j in range(1, num_tasks):
            d_j = {}
            for i in range(j):
                base = by_key.get((j, 0, i))
                if base is None:
                    continue
                d_i = {}
                for k in epochs:
                    cur = by_key.get((j, k, i))
                    if cur is not None:
                        d_i[str(k)] = cur[metric] - base[metric]
                if d_i:
                    d_j[str(i)] = d_i
            if d_j:
                delta[metric][str(j)] = d_j

    # Feature drift is an offline candidate state, not a training input.
    for name in ("feature_drift_rel", "feature_drift_cos"):
        delta[name] = {}
    for j in range(1, num_tasks):
        for i in range(j):
            base = by_key.get((j, 0, i))
            if base is None or "feature_centroid" not in base:
                continue
            b = np.asarray(base["feature_centroid"], dtype=float)
            bn = np.linalg.norm(b) + 1e-12
            d_i_rel, d_i_cos = {}, {}
            for k in epochs:
                cur = by_key.get((j, k, i))
                if cur is None or "feature_centroid" not in cur:
                    continue
                c = np.asarray(cur["feature_centroid"], dtype=float)
                d_i_rel[str(k)] = float(np.linalg.norm(c - b) / bn)
                d_i_cos[str(k)] = float(1.0 - np.dot(c, b) / ((np.linalg.norm(c) + 1e-12) * bn))
            if d_i_rel:
                delta["feature_drift_rel"].setdefault(str(j), {})[str(i)] = d_i_rel
                delta["feature_drift_cos"].setdefault(str(j), {})[str(i)] = d_i_cos

    out = {
        "checkpoint_dir": str(ckpt_dir),
        "run_dir": str(run_dir) if run_dir else "",
        "seed": seed,
        "epochs": epochs,
        "device": str(device),
        "primary_metric": "margin_global",
        "delta_definition": "M_i(theta_jk) - M_i(theta_j0)",
        "records": records,
        "delta": delta,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[offline] wrote {out_path} ({len(records)} records)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
