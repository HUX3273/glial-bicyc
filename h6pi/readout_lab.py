#!/usr/bin/env python3
"""H6-PI offline readout lab (no training, no gradient, no RNG dependence).

Given a snapshot run directory written by ``h6pi_tools.snap`` (per-boundary
backbone weights + class statistics), this script re-evaluates the *same* model
states under several decision rules and reports the complete T x T task-accuracy
matrix for each.  It answers, without any further training:

  * how much of the measured forgetting is a property of the representation and
    how much is a property of the decision rule;
  * whether a scale-consistent / log-determinant-aware Gaussian decision rule
    removes the systematic old-vs-new bias of H6's primary raw readout.

Readouts (all use the stored transported statistics; x is a test feature):

  official      d^2 = (x/|x| - mu/|mu|)^T P_o (x/|x| - mu/|mu|)      [BiCyc official, is_normalization=True]
  raw           d^2 = (x - mu)^T P_o (x - mu)                        [H6 primary raw gate, Ca gate == 1]
  raw_logdet    raw + log det(P_o^-1)                               [Gaussian score without prior]
  rawcov        d^2 = (x - mu)^T P_r (x - mu), P_r = inv(shrink(cov,3))     [no correlation normalisation]
  rawcov_logdet rawcov + log det(P_r^-1)
  raw_selfnorm  raw / tr(P_o Sigma_c)                                [own-class expected distance -> 1]
  truecov_qda   d^2 = (x - mu)^T Sigma_c^-1 (x - mu) + log det Sigma_c
  official_logdet / official_selfnorm analogous to the raw versions.

``P_o`` is the exact precision tensor the training run used (``covs_inverted``).
Nothing here modifies any training artefact.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parents[1]
SRC = ROOT / "src"
DATA = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100")
PROTOCOL_DIR = ROOT / "FSCCL76" / "protocol"
PROTOCOL_FILES = {
    "P0": "P0_CANONICAL_T10.json",
    "P1": "P1_PERMUTATION_A_T10.json",
    "P2": "P2_PERMUTATION_B_T10.json",
    "P3": "P3_CANONICAL_T20.json",
}
VARIANTS = ["official", "raw", "raw_logdet", "rawcov", "rawcov_logdet", "raw_selfnorm",
            "truecov_qda", "official_logdet", "official_selfnorm"]


def shrink_cov(cov: torch.Tensor, alpha1: float = 1.0, alpha2: float = 0.0) -> torch.Tensor:
    """Official BiCyc shrinkage (src/approach/bicyc.py::shrink_cov)."""
    diag_mean = torch.mean(torch.diagonal(cov))
    eye = torch.eye(cov.shape[0], device=cov.device, dtype=cov.dtype)
    mask = eye == 0.0
    off = torch.mean(cov[mask]) if mask.any() else torch.zeros((), device=cov.device, dtype=cov.dtype)
    return cov + (alpha1 * diag_mean * eye) + (alpha2 * off * (1 - eye)) + 1e-8 * eye


def sym(cov: torch.Tensor) -> torch.Tensor:
    return 0.5 * (cov + cov.transpose(-1, -2))


def matrix_metrics(a: np.ndarray) -> dict:
    t = a.shape[0]
    diag = np.diag(a)
    final = a[-1, :]
    forg = np.array([np.max(a[: i + 1, i]) - a[-1, i] for i in range(t)])
    return {"T": int(t), "A_last": float(final.mean()), "A_inc": float(diag.mean()),
            "F_last": float(forg.mean()), "F_old": float(forg[:-1].mean()),
            "final_task": [float(x) for x in final], "diag_task": [float(x) for x in diag],
            "forget_task": [float(x) for x in forg]}


def maha(x: torch.Tensor, mu: torch.Tensor, prec: torch.Tensor) -> torch.Tensor:
    """(N,S),(C,S),(C,S,S) -> (N,C) squared Mahalanobis distances."""
    out = torch.empty(x.shape[0], mu.shape[0], device=x.device, dtype=x.dtype)
    for c in range(mu.shape[0]):
        d = x - mu[c]
        out[:, c] = ((d @ prec[c]) * d).sum(-1)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True, help="snapshot run directory (contains snap/)")
    ap.add_argument("--protocol", required=True, choices=sorted(PROTOCOL_FILES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--gpu", type=int, default=0)
    ap.add_argument("--batch-size", type=int, default=512)
    ap.add_argument("--boundaries", default="", help="comma list; default all")
    args = ap.parse_args()

    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    sys.path.insert(0, str(SRC))
    from datasets.dataset_config import dataset_config
    from datasets.data_loader import get_loaders
    from approach.models.resnet18 import resnet18

    proto = json.loads((PROTOCOL_DIR / PROTOCOL_FILES[args.protocol]).read_text(encoding="utf-8"))
    num_tasks = int(proto["num_tasks"])
    cpt = int(proto["classes_per_task"])
    dataset_config["cifar100_icarl"]["path"] = str(DATA)
    dataset_config["cifar100_icarl"]["class_order"] = [int(x) for x in proto["flat_order"]]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.backends.cudnn.benchmark = True

    _, _, tst_loaders, taskcla = get_loaders(["cifar100_icarl"], num_tasks, cpt, args.batch_size,
                                            num_workers=4, pin_memory=False, validation=0.1)
    run_dir = pathlib.Path(args.run_dir)
    snap = run_dir / "snap"
    n_snap = len(list(snap.glob("task*_model.pth")))
    if n_snap != num_tasks:
        print(f"[lab] WARNING: {n_snap} snapshots for {num_tasks} tasks", flush=True)
    boundaries = [int(x) for x in args.boundaries.split(",") if x.strip()] or list(range(min(n_snap, num_tasks)))

    # ---- cache test features per boundary (the only expensive part) ----
    feats: dict[int, tuple[torch.Tensor, torch.Tensor]] = {}
    t0 = time.time()
    for t in boundaries:
        model = resnet18(num_features=64, is_224=False)
        sd = torch.load(snap / f"task{t:02d}_model.pth", map_location="cpu")
        model.load_state_dict(sd, strict=True)
        model.to(device).eval()
        xs, ys = [], []
        with torch.no_grad():
            for u in range(t + 1):
                for images, target in tst_loaders[u]:
                    xs.append(model(images.to(device)).float().cpu())
                    ys.append(target.long())
        feats[t] = (torch.cat(xs), torch.cat(ys))
        del model
        torch.cuda.empty_cache()
        print(f"[lab] boundary {t}: {feats[t][0].shape[0]} test features ({time.time() - t0:.0f}s)", flush=True)

    results = {v: np.zeros((num_tasks, num_tasks)) for v in VARIANTS}
    diag_final = {}
    for t in boundaries:
        st = np.load(snap / f"task{t:02d}.npz")
        means = torch.from_numpy(st["means"]).float().to(device)
        covs = torch.from_numpy(st["covs"]).float().to(device)
        P_o = torch.from_numpy(st["covs_inverted"]).float().to(device)
        offset = [int(x) for x in st["task_offset"]]
        C = means.shape[0]
        x, y = feats[t]
        x = x.to(device)
        y = y.to(device)
        assert C == offset[t + 1], (C, offset)

        S = means.shape[1]
        eye = torch.eye(S, device=device)
        shrunk = torch.stack([sym(shrink_cov(covs[c], 3)) for c in range(C)])
        P_r = torch.linalg.inv(shrunk)
        d_mean = torch.diagonal(covs, dim1=1, dim2=2).mean(-1).clamp_min(1e-8)
        P_t = torch.linalg.inv(sym(covs) + (1e-6 * d_mean).view(-1, 1, 1) * eye)
        logdet_o = -torch.logdet(P_o)
        logdet_r = -torch.logdet(P_r)
        logdet_t = torch.logdet(sym(covs) + (1e-6 * d_mean).view(-1, 1, 1) * eye)
        tr_o = torch.stack([(P_o[c] * covs[c]).sum() for c in range(C)]).clamp_min(1e-12)
        tr_r = torch.stack([(P_r[c] * covs[c]).sum() for c in range(C)]).clamp_min(1e-12)

        xn = F.normalize(x, p=2, dim=-1)
        mn = F.normalize(means, p=2, dim=-1)
        d_o = maha(xn, mn, P_o)
        d_raw = maha(x, means, P_o)
        d_r = maha(x, means, P_r)
        d_t = maha(x, means, P_t)
        scores = {
            "official": d_o,
            "raw": d_raw,
            "raw_logdet": d_raw + logdet_o.unsqueeze(0),
            "rawcov": d_r,
            "rawcov_logdet": d_r + logdet_r.unsqueeze(0),
            "raw_selfnorm": d_raw / tr_o.unsqueeze(0),
            "truecov_qda": d_t + logdet_t.unsqueeze(0),
            "official_logdet": d_o + logdet_o.unsqueeze(0),
            "official_selfnorm": d_o / tr_o.unsqueeze(0),
        }
        for v in VARIANTS:
            pred = scores[v].argmin(1)
            for u in range(t + 1):
                sel = (y >= offset[u]) & (y < offset[u + 1])
                results[v][t, u] = float((pred[sel] == y[sel]).float().mean()) * 100.0
        if t == boundaries[-1]:
            # per-class diagnostics at the final boundary
            cls = []
            for c in range(C):
                sel = y == c
                if int(sel.sum()) == 0:
                    continue
                cls.append({
                    "class": c, "task": int(sum(1 for o in offset[:-1] if o <= c) - 1),
                    "n": int(sel.sum()),
                    "feat_norm": float(x[sel].norm(dim=1).mean()),
                    "mean_norm": float(means[c].norm()),
                    "own_d_raw": float(d_raw[sel, c].mean()),
                    "own_d_official": float(d_o[sel, c].mean()),
                    "tr_Po_Sigma": float(tr_o[c]), "tr_Pr_Sigma": float(tr_r[c]),
                    "cov_trace": float(torch.diagonal(covs[c]).sum()),
                    "logdet_Po": float(logdet_o[c]),
                    "acc_raw": float((scores["raw"].argmin(1)[sel] == c).float().mean()),
                    "acc_official": float((scores["official"].argmin(1)[sel] == c).float().mean()),
                })
            diag_final = {"classes": cls}
        del P_o, P_r, P_t
        torch.cuda.empty_cache()

    out = {"run_dir": str(run_dir), "protocol": args.protocol, "boundaries": boundaries,
           "variants": {v: {"matrix": results[v].tolist(), **matrix_metrics(results[v])} for v in VARIANTS},
           "final_boundary_diagnostics": diag_final}
    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    for v in VARIANTS:
        m = out["variants"][v]
        print("%-18s A_last=%6.3f A_inc=%6.3f F_last=%6.3f F_old=%6.3f" % (v, m["A_last"], m["A_inc"], m["F_last"], m["F_old"]), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
