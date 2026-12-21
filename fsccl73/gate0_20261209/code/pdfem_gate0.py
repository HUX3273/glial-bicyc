"""FSCCL-73 Gate 0: build offline functional update-event records.

This is an offline replay of existing Stage A-2 checkpoints.  It never trains,
never mutates a checkpoint, and never stores images, gradients, or old-task
samples in an event memory.  Event records contain only a 64-D functional state
key, a 64-D functional response key, and signed old/new outcome labels.

Readout caveat
--------------
At a Stage A-2 checkpoint `task{j}_epoch{k}`, the checkpoint-native `means`
contain only classes seen through task j-1; they never contain task j's own
classes.  This script therefore reconstructs the current task's 10-class
closed-set Mahalanobis readout from the current task TRAIN split, following the
official `create_distributions` recipe (original + horizontal flip, torch.cov,
shrink_cov(...,3), norm_cov, inverse).  Validation is used only for evaluation.
The checkpoint-native readout is used unchanged for all old tasks.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

# Paths fixed for this Gate 0 run.
OUT_ROOT = Path("/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl73_pdfem_gate0_20261209")
REPO = Path("/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl73")
FSCCL72_CODE = Path("/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl72_fspb_counterfactual_20261209/code")
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(FSCCL72_CODE))
sys.path.insert(0, str(OUT_ROOT / "code"))

import lccfm_core as base  # noqa: E402

# Pre-registered constants (fixed before any label was inspected).
INTERVALS = ((5, 10), (10, 20), (20, 50), (50, 100), (100, 200))
EPOCHS = (5, 10, 20, 50, 100, 200)
TASKS = tuple(range(1, 10))
BOOTSTRAP_B = 1000
BOOTSTRAP_LEVEL = 0.95
EPS_ACTION_NORM = 1e-8
CURRENT_SHRINK = 3.0
CURRENT_SHRINK_OFFDIAG = 0.0
SEEDS = (0, 1, 2)


def sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ckpt_path(seed: int, task: int, epoch: int) -> Path:
    return Path(base.CKPT_ROOT) / ("s%d" % seed) / "checkpoints" / ("task%02d_epoch%03d.pt" % (task, epoch))


@torch.no_grad()
def features_for(model, x, device, batch=128):
    out = []
    for i in range(0, len(x), batch):
        out.append(model(x[i:i + batch].to(device, non_blocking=True)).detach().float().cpu())
    return torch.cat(out, 0)


def shrink_cov(cov: torch.Tensor, alpha1: float = CURRENT_SHRINK,
               alpha2: float = CURRENT_SHRINK_OFFDIAG) -> torch.Tensor:
    """Official BiCyc shrink_cov, with the official inverse-path alpha1=3."""
    diag_mean = torch.mean(torch.diagonal(cov))
    eye = torch.eye(cov.shape[0], dtype=cov.dtype)
    mask = eye == 0.0
    off = torch.mean(cov[mask]) if bool(mask.any()) else torch.tensor(0.0, dtype=cov.dtype)
    return cov + alpha1 * diag_mean * eye + alpha2 * off * (1 - eye) + 1e-8 * eye


def norm_cov(cov: torch.Tensor) -> torch.Tensor:
    diag = torch.diagonal(cov)
    std = torch.sqrt(diag + 1e-12)
    return cov / (std.unsqueeze(1) @ std.unsqueeze(0) + 1e-12)


def build_current_readout(trn_j, model, device, task: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Official create_distributions recipe on the current task train split.

    Returns normalized class means and inverse covariances, both 10x64 / 10x64x64.
    """
    means = []
    invs = []
    labels = trn_j["y"].long()
    for c in range(10):
        idx = torch.nonzero(labels == 10 * task + c, as_tuple=False).flatten()
        if idx.numel() == 0:
            raise RuntimeError("empty current-task class %d in task %d" % (c, task))
        x = trn_j["x"][idx]
        f = features_for(model, x, device)
        ff = features_for(model, torch.flip(x, dims=(3,)), device)
        z = torch.cat([f, ff], 0).float()
        mu = z.mean(0)
        cov_raw = torch.cov(z.T)
        cov = shrink_cov(cov_raw)
        cov = norm_cov(cov)
        means.append(mu)
        invs.append(torch.linalg.inv(0.5 * (cov + cov.T)))
    return torch.stack(means, 0), torch.stack(invs, 0)


def load_bundle(seed: int, task: int, epoch: int, trn_j, val, device) -> dict:
    path = ckpt_path(seed, task, epoch)
    ck = base.load_ckpt(str(path))
    model = base.make_model(ck).to(device).eval()
    ck_means = ck["means"].float()
    ck_inv = ck["covs_inverted"].float()
    is_norm = bool(ck.get("is_normalization", True))
    cur_means, cur_inv = build_current_readout(trn_j, model, device, task)
    # Only old tasks 0..task-1 and the current task are ever queried here.
    val_feats = {}
    for t in range(task + 1):
        val_feats[t] = features_for(model, val[t]["x"], device)
    out = {
        "path": str(path), "seed": seed, "task": task, "epoch": epoch,
        "is_norm": is_norm, "ck_means": ck_means, "ck_inv": ck_inv,
        "cur_means": cur_means, "cur_inv": cur_inv, "val_feats": val_feats,
        "bytes": os.path.getsize(path), "mtime": os.path.getmtime(path),
        "sha256": sha256(path),
    }
    # Drop the full state dict; only the model and compact readout stay resident.
    del ck
    return out


def margins_from_features_local(features, labels, means, cov, normalize=True):
    """BSV true-vs-nearest-other margin with LOCAL 0..9 labels."""
    f = features.float().cpu()
    m = means.float().cpu()
    lab = labels.long().cpu()
    if normalize:
        f = F.normalize(f, p=2, dim=-1)
        m = F.normalize(m, p=2, dim=-1)
    d = f.unsqueeze(1) - m.unsqueeze(0)
    dist = (d.unsqueeze(2) @ cov.float().cpu().unsqueeze(0) @ d.unsqueeze(3)).squeeze(2).squeeze(2)
    true_d = dist.gather(1, lab[:, None]).squeeze(1)
    other = dist.scatter(1, lab[:, None], 1e9).min(1)[0]
    return other - true_d


def old_task_margins(bundle_before, bundle_after, val, old_task: int):
    """Return per-sample before/after margins for one old task, native readout."""
    means = bundle_before["ck_means"][10 * old_task:10 * (old_task + 1)]
    inv = bundle_before["ck_inv"][10 * old_task:10 * (old_task + 1)]
    # before and after models are consecutive; each uses its own checkpoint-native
    # readout, but the same class slice and the same validation split.
    means_after = bundle_after["ck_means"][10 * old_task:10 * (old_task + 1)]
    inv_after = bundle_after["ck_inv"][10 * old_task:10 * (old_task + 1)]
    y = val[old_task]["y"].long() - 10 * old_task
    if int(y.min()) < 0 or int(y.max()) >= 10:
        raise RuntimeError("old task label mapping failed")
    before = margins_from_features_local(bundle_before["val_feats"][old_task], y, means, inv,
                                         bundle_before["is_norm"])
    after = margins_from_features_local(bundle_after["val_feats"][old_task], y, means_after, inv_after,
                                        bundle_after["is_norm"])
    return before.numpy(), after.numpy()


def current_margins(bundle_before, bundle_after, val, task: int):
    y = val[task]["y"].long() - 10 * task
    if int(y.min()) < 0 or int(y.max()) >= 10:
        raise RuntimeError("current task label mapping failed")
    before = margins_from_features_local(
        bundle_before["val_feats"][task], y, bundle_before["cur_means"], bundle_before["cur_inv"],
        bundle_before["is_norm"])
    after = margins_from_features_local(
        bundle_after["val_feats"][task], y, bundle_after["cur_means"], bundle_after["cur_inv"],
        bundle_after["is_norm"])
    return before.numpy(), after.numpy()


def boot_delta(before: np.ndarray, after: np.ndarray, rng: np.random.Generator):
    n = int(min(len(before), len(after)))
    idx = rng.integers(0, n, size=(BOOTSTRAP_B, n))
    delta = after[idx].mean(1) - before[idx].mean(1)
    lo, hi = np.quantile(delta, [(1 - BOOTSTRAP_LEVEL) / 2, 1 - (1 - BOOTSTRAP_LEVEL) / 2])
    return float(after.mean() - before.mean()), float(lo), float(hi)


def boot_delta_old(pairs, rng: np.random.Generator):
    """Equal-task-weight bootstrap over the per-task old-margin deltas."""
    out = np.zeros(BOOTSTRAP_B, dtype=np.float64)
    vals = []
    for before, after in pairs:
        n = int(min(len(before), len(after)))
        idx = rng.integers(0, n, size=(BOOTSTRAP_B, n))
        out += after[idx].mean(1) - before[idx].mean(1)
        vals.append(float(after.mean() - before.mean()))
    out /= float(len(pairs))
    lo, hi = np.quantile(out, [(1 - BOOTSTRAP_LEVEL) / 2, 1 - (1 - BOOTSTRAP_LEVEL) / 2])
    return float(np.mean(vals)), float(lo), float(hi)


def sign_from_ci(delta: float, lo: float, hi: float) -> int:
    if lo > 0.0:
        return 1
    if hi < 0.0:
        return -1
    return 0


def main_seed(seed: int, device_name: str, limit: int | None = None):
    device = torch.device(device_name if torch.cuda.is_available() else "cpu")
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    t0 = time.time()
    trn, val, class_order = base.prepare_split(seed, need_train=True)
    print("[seed %d] data ready %.1fs" % (seed, time.time() - t0), flush=True)

    events = []
    audit = []
    used_ckpts = {}
    for task in TASKS:
        if limit and task > limit:
            break
        t_task = time.time()
        bundles = {}
        for epoch in EPOCHS:
            b = load_bundle(seed, task, epoch, trn[task], val, device)
            bundles[epoch] = b
            used_ckpts[b["path"]] = b
            print("[seed %d task %d] ckpt %d ready %.1fs" % (seed, task, epoch, time.time() - t_task), flush=True)
        for a, b in INTERVALS:
            bb, ba = bundles[a], bundles[b]
            y = val[task]["y"].long() - 10 * task
            f_before = bb["val_feats"][task]
            f_after = ba["val_feats"][task]
            z_raw = f_before.mean(0)
            a_raw = (f_after - f_before).mean(0)
            z_norm = float(torch.linalg.vector_norm(z_raw))
            a_norm = float(torch.linalg.vector_norm(a_raw))
            action_valid = a_norm > EPS_ACTION_NORM
            if action_valid:
                z_vec = F.normalize(z_raw, p=2, dim=0)
                a_vec = F.normalize(a_raw, p=2, dim=0)
            else:
                z_vec = F.normalize(z_raw, p=2, dim=0)
                a_vec = torch.zeros_like(a_raw)

            old_pairs = []
            old_task_rows = []
            old_task_deltas = []
            for old_task in range(task):
                before_m, after_m = old_task_margins(bb, ba, val, old_task)
                old_pairs.append((before_m, after_m))
                d, lo, hi = boot_delta(before_m, after_m,
                                       np.random.default_rng(seed * 100000 + task * 1000 + int(old_task) * 10 + int(a)))
                s = sign_from_ci(d, lo, hi)
                old_task_deltas.append({"old_task": old_task, "delta": d, "ci_low": lo, "ci_high": hi, "sign": s})
                old_task_rows.append({
                    "event_id": "s%d_t%d_%d_%d" % (seed, task, a, b),
                    "seed": seed, "task": task, "interval": "%d->%d" % (a, b),
                    "old_task": old_task, "before_margin": float(before_m.mean()),
                    "after_margin": float(after_m.mean()), "delta": d,
                    "ci_low": lo, "ci_high": hi, "sign": s,
                    "uncertain": int(s == 0),
                })
            d_old, lo_old, hi_old = boot_delta_old(old_pairs,
                                                   np.random.default_rng(seed * 100000 + task * 1000 + 777 + int(a)))
            s_old = sign_from_ci(d_old, lo_old, hi_old)

            c_before, c_after = current_margins(bb, ba, val, task)
            d_new, lo_new, hi_new = boot_delta(
                c_before, c_after,
                np.random.default_rng(seed * 100000 + task * 1000 + 888 + int(a)))
            s_new = sign_from_ci(d_new, lo_new, hi_new)
            valid = int(action_valid and s_old != 0 and s_new != 0)
            uncertain = int((not action_valid) or s_old == 0 or s_new == 0)
            eid = "s%d_t%d_%d_%d" % (seed, task, a, b)
            row = {
                "event_id": eid, "seed": seed, "task": task,
                "interval": "%d->%d" % (a, b), "before_epoch": a, "after_epoch": b,
                "n_old_tasks": task, "n_val_current": int(len(y)),
                "state_norm": z_norm, "action_norm": a_norm, "action_valid": int(action_valid),
                "old_delta": d_old, "old_ci_low": lo_old, "old_ci_high": hi_old, "old_sign": s_old,
                "new_delta": d_new, "new_ci_low": lo_new, "new_ci_high": hi_new, "new_sign": s_new,
                "uncertain": uncertain, "valid": valid,
                "dominated": int(s_old == -1 and s_new == -1 and valid),
                "old_task_deltas_json": json.dumps(old_task_deltas, sort_keys=True),
                "state_json": json.dumps([float(v) for v in z_vec.tolist()]),
                "action_json": json.dumps([float(v) for v in a_vec.tolist()]),
            }
            events.append(row)
            audit.extend(old_task_rows)
            print("[seed %d task %d] event %s old=%+.4f(%d) new=%+.4f(%d) valid=%d" %
                  (seed, task, eid, d_old, s_old, d_new, s_new, valid), flush=True)
        del bundles

    out_dir = OUT_ROOT / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    ev_csv = out_dir / ("events_s%d.csv" % seed)
    with open(ev_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(events[0].keys()))
        w.writeheader(); w.writerows(events)
    au_csv = out_dir / ("event_label_audit_s%d.csv" % seed)
    if audit:
        with open(au_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(audit[0].keys()))
            w.writeheader(); w.writerows(audit)
    # Compact numeric payload for the aggregator; labels remain the only labels stored.
    npz = out_dir / ("events_s%d.npz" % seed)
    np.savez_compressed(
        npz,
        event_id=np.array([e["event_id"] for e in events]),
        seed=np.array([e["seed"] for e in events], dtype=np.int16),
        task=np.array([e["task"] for e in events], dtype=np.int16),
        before_epoch=np.array([e["before_epoch"] for e in events], dtype=np.int16),
        after_epoch=np.array([e["after_epoch"] for e in events], dtype=np.int16),
        state=np.array([[float(x) for x in json.loads(e["state_json"])] for e in events], dtype=np.float32),
        action=np.array([[float(x) for x in json.loads(e["action_json"])] for e in events], dtype=np.float32),
        old_sign=np.array([e["old_sign"] for e in events], dtype=np.int8),
        new_sign=np.array([e["new_sign"] for e in events], dtype=np.int8),
        valid=np.array([e["valid"] for e in events], dtype=np.int8),
    )
    with open(out_dir / ("checkpoint_integrity_s%d.csv" % seed), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["path", "bytes", "mtime", "sha256", "seed", "task", "epoch"])
        w.writeheader()
        for b in used_ckpts.values():
            w.writerow({k: b[k] for k in w.fieldnames})
    meta = {"seed": seed, "n_events": len(events), "n_valid": int(sum(e["valid"] for e in events)),
            "n_dominated": int(sum(e["dominated"] for e in events)),
            "n_uncertain": int(sum(e["uncertain"] for e in events)),
            "seconds": time.time() - t0, "torch": torch.__version__,
            "cuda_available": torch.cuda.is_available(),
            "device": str(device), "python": sys.version.split()[0]}
    with open(out_dir / ("seed_meta_s%d.json" % seed), "w") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta, indent=2), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--limit-task", type=int, default=None,
                    help="debug only: stop after this task index")
    args = ap.parse_args()
    main_seed(args.seed, args.device, args.limit_task)


if __name__ == "__main__":
    main()

