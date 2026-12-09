#!/usr/bin/env python3
"""FSCCL-DSD Gate 0: paired old/current Gaussian decision drift extraction.

Offline historical checkpoints only. No training, optimizer step, adapter
reconstruction, controller, or old-task image forward.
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
OUT_DEFAULT = "/data/hxz/official_repro/BiCyc_official30_v1/fsccl_dsd_gate0_20261209"
HTSI_ROOT = "/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl_transport_support_identifiability_20261209"

MEAN = (0.5071, 0.4867, 0.4408)
STD = (0.2675, 0.2565, 0.2761)
S = 64
BATCH = 256
VIEW_SEED_BASE = 930000
VIEW_SEED_BASE_30 = 931000
N_VIEWS = 4
EPS = 1e-12
PRIMARY_EPOCHS = (10, 20, 50)
TARGET_EPOCH = 200

sys.path.insert(0, ADAPTIVE_SRC)
from datasets.data_loader import get_loaders  # noqa: E402
from approach.models.resnet18 import resnet18  # noqa: E402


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


def load_ckpt(path):
    return torch.load(path, map_location="cpu")


def ckpt_path(seed, task, epoch, root=CKPT200_ROOT):
    return os.path.join(root, "s%d" % seed, "checkpoints", "task%02d_epoch%03d.pt" % (task, epoch))


def readout_path(seed, budget="200ep"):
    if budget == "200ep":
        return os.path.join(CKPT200_ROOT, "s%d" % seed, "offline_readout.json")
    return os.path.join(CKPT30_ROOT, "s%d" % seed, "offline_readout_v2.json")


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
    """Apply one deterministic pass of the official train transform."""
    random.seed(int(seed))
    np.random.seed(int(seed))
    torch.manual_seed(int(seed))
    xs = []
    for arr in raw_images:
        xs.append(tf(Image.fromarray(arr).convert("RGB")))
    return torch.stack(xs, 0)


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
        diff = vb.double() - va.double()
        total += float((diff * diff).sum())
        n += int(diff.numel())
    return math.sqrt(total), math.sqrt(total / max(n, 1)), n


def readout_map(rd):
    return {
        (int(r["new_task"]), int(r["old_task"]), int(r["epoch"])): float(r["margin_global"])
        for r in rd["records"]
    }


def pair_structure(task_offset, new_task):
    n_old = int(task_offset[new_task])
    pairs = [(c, d) for c in range(n_old) for d in range(c + 1, n_old)]
    pair_c = torch.tensor([p[0] for p in pairs], dtype=torch.long)
    pair_d = torch.tensor([p[1] for p in pairs], dtype=torch.long)
    old_ranges = [(int(task_offset[i]), int(task_offset[i + 1])) for i in range(new_task)]
    task_indices = []
    for a, b in old_ranges:
        task_indices.append(np.asarray([
            k for k, (c, d) in enumerate(pairs) if (a <= c < b) or (a <= d < b)
        ], dtype=np.int64))
    return n_old, pairs, pair_c, pair_d, old_ranges, task_indices


def scores_for(feats, means, cov_inv, normalize):
    f = feats.double().cpu()
    m = means.double().cpu()
    cov = cov_inv.double().cpu()
    if normalize:
        f = F.normalize(f, p=2, dim=-1)
        m = F.normalize(m, p=2, dim=-1)
    diff = f.unsqueeze(1) - m.unsqueeze(0)
    dist = torch.einsum("bck,ckl,bcl->bc", diff, cov, diff)
    return -dist


def margin_pair(s, pair_c, pair_d):
    return s[:, pair_c] - s[:, pair_d]


def accumulate_stats(model_feats, start_means, cov_inv, pair_c, pair_d, normalize, epochs, intervals):
    """Return pair-energy and raw-drift accumulators for one batch."""
    f0 = model_feats[0].double()
    s0 = scores_for(model_feats[0], start_means, cov_inv, normalize)
    m0 = margin_pair(s0, pair_c, pair_d)
    den0 = (m0 * m0).sum(0)

    out = {"den0": den0, "raw_0": 0.0, "nraw_0": 0.0}
    margins = {0: m0}
    for e in epochs:
        fe = model_feats[e].double()
        se = scores_for(model_feats[e], start_means, cov_inv, normalize)
        me = margin_pair(se, pair_c, pair_d)
        margins[e] = me
        out["num_%d" % e] = ((me - m0) ** 2).sum(0)
        out["raw_%d" % e] = ((fe - f0) ** 2).sum(1).sum()
        if normalize:
            ne = F.normalize(fe, p=2, dim=-1)
            n0 = F.normalize(f0, p=2, dim=-1)
            out["nraw_%d" % e] = ((ne - n0) ** 2).sum(1).sum()
        else:
            out["nraw_%d" % e] = out["raw_%d" % e]

    for (a, b) in intervals:
        ma = margins[a]
        mb = margins[b]
        out["int_%d_%d_num" % (a, b)] = ((mb - ma) ** 2).sum(0)
        out["int_%d_%d_den" % (a, b)] = (ma * ma).sum(0)
        fa = model_feats[a].double()
        fb = model_feats[b].double()
        out["rawint_%d_%d" % (a, b)] = ((fb - fa) ** 2).sum(1).sum()

    out["n"] = len(f0)
    return out


def run_task(seed, new_task, root, epochs, view_base, budget, readout, loaders, out):
    """Extract all old-task DSD rows for one seed/new task."""
    trn = loaders[seed][0]
    tr_ds = trn[new_task].dataset
    raw_images = tr_ds.images
    labels = torch.as_tensor(np.asarray(tr_ds.labels))
    n_current = len(labels)
    start = load_ckpt(ckpt_path(seed, new_task, 0, root))
    n_old, pairs, pair_c, pair_d, old_ranges, task_indices = pair_structure(
        [int(x) for x in start["task_offset"]], new_task
    )
    means = start["means"].float()[:n_old]
    cov_inv = start["covs_inverted"].float()[:n_old]
    normalize = bool(start.get("is_normalization", True))
    if means.shape[0] != n_old or cov_inv.shape[0] != n_old:
        raise RuntimeError("Gaussian inventory mismatch s%d j%d: means%s cov%s n_old%d" %
                           (seed, new_task, tuple(means.shape), tuple(cov_inv.shape), n_old))

    models = {e: make_model(load_ckpt(ckpt_path(seed, new_task, e, root))) for e in (0,) + tuple(epochs)}
    end_ckpts = {e: load_ckpt(ckpt_path(seed, new_task, e, root)) for e in epochs}
    for e in epochs:
        if bool(end_ckpts[e].get("is_normalization", True)) != normalize:
            raise RuntimeError("normalization flag differs s%d j%d e%d" % (seed, new_task, e))

    update_norms = {e: update_norm(start, end_ckpts[e])[0] for e in epochs}
    update_norms_rms = {e: update_norm(start, end_ckpts[e])[1] for e in epochs}
    intervals = [(0, 10)]
    for a, b in zip(epochs[:-1], epochs[1:]):
        intervals.append((a, b))
    interval_update_norms = {
        (a, b): update_norm(start if a == 0 else end_ckpts[a], end_ckpts[b])[0]
        for a, b in intervals
    }

    # Global accumulators across views.  All sums are raw sums over x and views;
    # ratios use summed numerator/denominator, as pre-registered.
    pair_keys = ["den0"] + ["num_%d" % e for e in epochs]
    interval_num_keys = ["int_%d_%d_num" % (a, b) for a, b in intervals]
    interval_den_keys = ["int_%d_%d_den" % (a, b) for a, b in intervals]
    raw_keys = ["raw_%d" % e for e in epochs] + ["rawint_%d_%d" % (a, b) for a, b in intervals]
    nraw_keys = ["nraw_%d" % e for e in epochs]
    acc = {k: None for k in pair_keys + interval_num_keys + interval_den_keys}
    acc.update({k: 0.0 for k in raw_keys + nraw_keys})
    acc["n_drift"] = 0
    view_acc = []

    for v in range(N_VIEWS):
        view_seed = int(view_base + 10000 * seed + 100 * new_task + v)
        x = image_transform(raw_images, tr_ds.transform, seed=view_seed)
        feats = {e: features_batch(models[e], x) for e in (0,) + tuple(epochs)}
        v_acc = {k: torch.zeros(len(pairs), dtype=torch.float64) for k in pair_keys + interval_num_keys + interval_den_keys}
        v_acc.update({k: 0.0 for k in raw_keys + nraw_keys})
        v_acc["n"] = 0
        for i in range(0, n_current, BATCH):
            j = min(i + BATCH, n_current)
            batch = {e: feats[e][i:j] for e in (0,) + tuple(epochs)}
            st = accumulate_stats(batch, means, cov_inv, pair_c, pair_d, normalize, epochs, intervals)
            for k in pair_keys + interval_num_keys + interval_den_keys:
                v_acc[k] += st[k]
            for k in raw_keys + nraw_keys:
                v_acc[k] += float(st[k])
            v_acc["n"] += int(st["n"])
        view_acc.append(v_acc)
        for k in pair_keys + interval_num_keys + interval_den_keys:
            acc[k] = v_acc[k] if acc[k] is None else acc[k] + v_acc[k]
        for k in raw_keys + nraw_keys:
            acc[k] += v_acc[k]
        acc["n_drift"] += v_acc["n"]
        del x, feats
        torch.cuda.empty_cache()

    def energy_sum(vec, idx):
        return float(vec[idx].sum().item())

    rows_all = []
    rows_interval = []
    rows_targets = []
    rows_controls = []
    task_summary = []

    end_epoch = 200 if budget == "200ep" else 30
    for i, (a, b) in enumerate(old_ranges):
        idx = task_indices[i]
        pair_count = int(len(idx))
        den0 = energy_sum(acc["den0"], idx)
        nums = {e: energy_sum(acc["num_%d" % e], idx) for e in epochs}
        m0 = float(readout[(new_task, i, 0)])
        mt = float(readout[(new_task, i, end_epoch)])
        target_y = m0 - mt
        rows_targets.append({
            "budget": budget, "seed": seed, "new_task": new_task, "old_task": i,
            "old_margin_000": m0,
            "old_margin_010": float(readout[(new_task, i, 10)]),
            "old_margin_020": float(readout[(new_task, i, 20)]),
            "old_margin_050": float(readout[(new_task, i, 50)]) if 50 in epochs else float("nan"),
            "old_margin_end": mt,
            "target_y": target_y,
        })
        for e in epochs:
            rows_all.append({
                "budget": budget, "seed": seed, "new_task": new_task, "old_task": i, "epoch": e,
                "old_class_count": n_old, "pair_count": pair_count,
                "baseline_pair_score_energy": den0,
                "pairwise_margin_drift_energy": nums[e],
                "normalized_dsd": nums[e] / (den0 + EPS),
                "raw_feature_drift": acc["raw_%d" % e] / (acc["n_drift"] * S + EPS),
                "readout_feature_drift": acc["nraw_%d" % e] / (acc["n_drift"] * S + EPS),
                "old_margin_target": target_y,
                "old_margin_start": m0,
                "update_norm": update_norms[e],
                "update_norm_rms": update_norms_rms[e],
                "view_identity": "v0|v1|v2|v3",
                "view_seeds": "|".join(str(int(view_base + 10000 * seed + 100 * new_task + v)) for v in range(N_VIEWS)),
                "n_samples": acc["n_drift"],
                "n_views": N_VIEWS,
                "is_normalization": normalize,
                "eps": EPS,
            })
        for a, b in intervals:
            name = "%d_%d" % (a, b)
            num = energy_sum(acc["int_%d_%d_num" % (a, b)], idx)
            den = energy_sum(acc["int_%d_%d_den" % (a, b)], idx)
            rows_interval.append({
                "budget": budget, "seed": seed, "new_task": new_task, "old_task": i,
                "interval": name, "epoch_from": a, "epoch_to": b,
                "old_class_count": n_old, "pair_count": pair_count,
                "baseline_pair_score_energy": den,
                "pairwise_margin_drift_energy": num,
                "normalized_dsd": num / (den + EPS),
                "raw_feature_drift": acc["rawint_%d_%d" % (a, b)] / (acc["n_drift"] * S + EPS),
                "update_norm": interval_update_norms[(a, b)],
                "view_identity": "v0|v1|v2|v3",
                "n_samples": acc["n_drift"],
                "n_views": N_VIEWS,
                "is_normalization": normalize,
                "eps": EPS,
            })
        rows_controls.append({
            "budget": budget, "seed": seed, "new_task": new_task, "old_task": i,
            "new_task_index": new_task, "old_task_index": i,
            "old_margin_start": m0,
            "update_norm_10": update_norms.get(10, float("nan")),
            "update_norm_20": update_norms.get(20, float("nan")),
            "update_norm_50": update_norms.get(50, float("nan")),
            "raw_feature_drift_10": acc["raw_%d" % 10] / (acc["n_drift"] * S + EPS) if 10 in epochs else float("nan"),
            "raw_feature_drift_20": acc["raw_%d" % 20] / (acc["n_drift"] * S + EPS) if 20 in epochs else float("nan"),
            "raw_feature_drift_50": acc["raw_%d" % 50] / (acc["n_drift"] * S + EPS) if 50 in epochs else float("nan"),
            "readout_feature_drift_10": acc["nraw_%d" % 10] / (acc["n_drift"] * S + EPS) if 10 in epochs else float("nan"),
            "target_y": target_y,
        })

    # Task-level summary: all old-class pairs, not sum of old-task ratios.
    n_pairs_all = len(pairs)
    den_all = float(acc["den0"].sum().item())
    for e in epochs:
        num_all = float(acc["num_%d" % e].sum().item())
        task_summary.append({
            "budget": budget, "seed": seed, "new_task": new_task, "epoch": e,
            "old_class_count": n_old, "pair_count": n_pairs_all,
            "baseline_pair_score_energy": den_all,
            "pairwise_margin_drift_energy": num_all,
            "normalized_dsd_allpairs": num_all / (den_all + EPS),
            "mean_oldtask_dsd": float(np.mean([r["normalized_dsd"] for r in rows_all if r["epoch"] == e])),
            "raw_feature_drift": acc["raw_%d" % e] / (acc["n_drift"] * S + EPS),
            "readout_feature_drift": acc["nraw_%d" % e] / (acc["n_drift"] * S + EPS),
            "update_norm": update_norms[e],
            "old_margin_target_mean": float(np.mean([r["old_margin_target"] for r in rows_all if r["epoch"] == e])),
            "n_samples": acc["n_drift"], "n_views": N_VIEWS,
        })

    # Per-view diagnostics (same formulas, view-specific energies).
    view_rows = []
    for v, va in enumerate(view_acc):
        for i, (a, b) in enumerate(old_ranges):
            idx = task_indices[i]
            den0 = float(va["den0"][idx].sum().item())
            for e in epochs:
                num = float(va["num_%d" % e][idx].sum().item())
                view_rows.append({
                    "budget": budget, "seed": seed, "new_task": new_task, "old_task": i,
                    "epoch": e, "view": v,
                    "view_seed": int(view_base + 10000 * seed + 100 * new_task + v),
                    "pair_count": int(len(idx)),
                    "baseline_pair_score_energy": den0,
                    "pairwise_margin_drift_energy": num,
                    "normalized_dsd": num / (den0 + EPS),
                    "raw_feature_drift": va["raw_%d" % e] / (va["n"] * S + EPS),
                    "n_samples": int(va["n"]),
                })

    for e in epochs:
        print("[task] s%d j%d e%d dsd_mean=%.6f raw10=%.6f" %
              (seed, new_task, e, np.mean([r["normalized_dsd"] for r in rows_all if r["epoch"] == e]),
               acc["raw_10"] / (acc["n_drift"] * S + EPS)))
    del start, models, end_ckpts
    torch.cuda.empty_cache()
    return rows_all, rows_interval, rows_targets, rows_controls, task_summary, view_rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--smoke", action="store_true", help="only s0/new1, one epoch; writes results/smoke")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)
    (out / "results").mkdir(exist_ok=True)

    runtime = {
        "generated_utc": now_utc(),
        "argv": sys.argv,
        "python": sys.executable,
        "torch": torch.__version__,
        "cuda_available": bool(torch.cuda.is_available()),
        "device_count": int(torch.cuda.device_count()),
        "cuda_device_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "",
        "role": "current-task train only; no old-task image forward; no training",
    }
    write_json(out / "runtime_identity.json", runtime)

    # Load official loaders.  This reproduces the Stage A-2 split exactly.
    loaders = {}
    for seed in (0, 1, 2):
        seed_everything(seed)
        loaders[seed] = get_loaders(
            ["cifar100_icarl"], 10, 10, BATCH, num_workers=0,
            pin_memory=False, validation=0.1, extra_aug="",
        )

    all_rows, all_int, all_tgt, all_ctrl, all_task, all_view = [], [], [], [], [], []
    rows30, int30, tgt30, ctrl30, task30, view30 = [], [], [], [], [], []

    seeds = [0] if args.smoke else [0, 1, 2]
    tasks = [1] if args.smoke else list(range(1, 10))
    epochs = [10] if args.smoke else list(PRIMARY_EPOCHS)
    readouts = {s: readout_map(load_json(readout_path(s))) for s in (0, 1, 2)}

    for seed in seeds:
        for j in tasks:
            r = run_task(seed, j, CKPT200_ROOT, epochs, VIEW_SEED_BASE, "200ep", readouts[seed], loaders, out)
            all_rows += r[0]; all_int += r[1]; all_tgt += r[2]; all_ctrl += r[3]; all_task += r[4]; all_view += r[5]

    if not args.smoke:
        rd30 = readout_map(load_json(readout_path(0, "30ep")))
        epochs30 = [10, 20, 30]
        for j in range(1, 10):
            r = run_task(0, j, CKPT30_ROOT, epochs30, VIEW_SEED_BASE_30, "30ep", rd30, loaders, out)
            rows30 += r[0]; int30 += r[1]; tgt30 += r[2]; ctrl30 += r[3]; task30 += r[4]; view30 += r[5]

    prefix = "smoke_" if args.smoke else ""
    fields_all = ["budget", "seed", "new_task", "old_task", "epoch", "old_class_count", "pair_count",
                  "baseline_pair_score_energy", "pairwise_margin_drift_energy", "normalized_dsd",
                  "raw_feature_drift", "readout_feature_drift", "old_margin_target", "old_margin_start",
                  "update_norm", "update_norm_rms", "view_identity", "view_seeds", "n_samples",
                  "n_views", "is_normalization", "eps"]
    write_csv(out / ("results/%sDSD_ALL.csv" % prefix), all_rows, fields_all)
    write_csv(out / ("results/%sDSD_INTERVAL_SUMMARY.csv" % prefix), all_int,
              ["budget", "seed", "new_task", "old_task", "interval", "epoch_from", "epoch_to",
               "old_class_count", "pair_count", "baseline_pair_score_energy",
               "pairwise_margin_drift_energy", "normalized_dsd", "raw_feature_drift",
               "update_norm", "view_identity", "n_samples", "n_views", "is_normalization", "eps"])
    write_csv(out / ("results/%sOLD_MARGIN_TARGETS.csv" % prefix), all_tgt,
              ["budget", "seed", "new_task", "old_task", "old_margin_000", "old_margin_010",
               "old_margin_020", "old_margin_050", "old_margin_end", "target_y"])
    write_csv(out / ("results/%sCONTROL_FEATURES.csv" % prefix), all_ctrl,
              ["budget", "seed", "new_task", "old_task", "new_task_index", "old_task_index",
               "old_margin_start", "update_norm_10", "update_norm_20", "update_norm_50",
               "raw_feature_drift_10", "raw_feature_drift_20", "raw_feature_drift_50",
               "readout_feature_drift_10", "target_y"])
    write_csv(out / ("results/%sDSD_TASK_SUMMARY.csv" % prefix), all_task,
              ["budget", "seed", "new_task", "epoch", "old_class_count", "pair_count",
               "baseline_pair_score_energy", "pairwise_margin_drift_energy", "normalized_dsd_allpairs",
               "mean_oldtask_dsd", "raw_feature_drift", "readout_feature_drift", "update_norm",
               "old_margin_target_mean", "n_samples", "n_views"])
    write_csv(out / ("results/%sDSD_BY_VIEW.csv" % prefix), all_view,
              ["budget", "seed", "new_task", "old_task", "epoch", "view", "view_seed", "pair_count",
               "baseline_pair_score_energy", "pairwise_margin_drift_energy", "normalized_dsd",
               "raw_feature_drift", "n_samples"])

    if not args.smoke:
        write_csv(out / "results/DSD_ALL_30EP.csv", rows30, fields_all)
        write_csv(out / "results/DSD_INTERVAL_SUMMARY_30EP.csv", int30,
                  ["budget", "seed", "new_task", "old_task", "interval", "epoch_from", "epoch_to",
                   "old_class_count", "pair_count", "baseline_pair_score_energy",
                   "pairwise_margin_drift_energy", "normalized_dsd", "raw_feature_drift",
                   "update_norm", "view_identity", "n_samples", "n_views", "is_normalization", "eps"])
        write_csv(out / "results/OLD_MARGIN_TARGETS_30EP.csv", tgt30,
                  ["budget", "seed", "new_task", "old_task", "old_margin_000", "old_margin_010",
                   "old_margin_020", "old_margin_050", "old_margin_end", "target_y"])
        write_csv(out / "results/CONTROL_FEATURES_30EP.csv", ctrl30,
                  ["budget", "seed", "new_task", "old_task", "new_task_index", "old_task_index",
                   "old_margin_start", "update_norm_10", "update_norm_20", "update_norm_50",
                   "raw_feature_drift_10", "raw_feature_drift_20", "raw_feature_drift_50",
                   "readout_feature_drift_10", "target_y"])
        write_csv(out / "results/DSD_TASK_SUMMARY_30EP.csv", task30,
                  ["budget", "seed", "new_task", "epoch", "old_class_count", "pair_count",
                   "baseline_pair_score_energy", "pairwise_margin_drift_energy", "normalized_dsd_allpairs",
                   "mean_oldtask_dsd", "raw_feature_drift", "readout_feature_drift", "update_norm",
                   "old_margin_target_mean", "n_samples", "n_views"])
        write_csv(out / "results/DSD_BY_VIEW_30EP.csv", view30,
                  ["budget", "seed", "new_task", "old_task", "epoch", "view", "view_seed", "pair_count",
                   "baseline_pair_score_energy", "pairwise_margin_drift_energy", "normalized_dsd",
                   "raw_feature_drift", "n_samples"])
        # Integrity checks for extraction output.
        if len(all_rows) != 3 * 9 * 5 * 3:
            raise RuntimeError("DSD_ALL rows=%d expected 3*9*5*3=405" % len(all_rows))
        if len(rows30) != 1 * 9 * 5 * 3:
            raise RuntimeError("30ep rows=%d expected 135" % len(rows30))

    print("[done] rows=%d interval=%d targets=%d controls=%d task=%d view=%d 30ep=%d" %
          (len(all_rows), len(all_int), len(all_tgt), len(all_ctrl), len(all_task), len(all_view), len(rows30)))


if __name__ == "__main__":
    main()
