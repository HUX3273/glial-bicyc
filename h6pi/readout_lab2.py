#!/usr/bin/env python3
"""H6-PI readout lab v2: class-wise calibration variants built only from stored statistics.

Motivation (measured with ``readout_lab.py`` on P3 H6 30ep): the *actual* squared
distance of a class's own test features to its stored prototype, divided by the
distance the stored Gaussian predicts (tr(P Sigma_c)), is ~1.9 for the oldest
classes and ~1.0 for the newest: the transported old-class Gaussians are too
narrow for the feature cloud they have to cover, and the raw readout therefore
under-predicts old classes.  These variants test calibrations that need no old
data, no task index and no test information:

  tracefix   Sigma_c <- Sigma_c * tr(Sigma_c^fresh) / tr(Sigma_c)        (class's own creation trace)
  predcov    Sigma_c <- Sigma_c + kappa * (S_c / S) * I,  S_c = sum of squared prototype
             displacements accumulated by class c across earlier transports  (kappa grid)

Each is evaluated with the raw-feature score and with the official normalised
score.  Reference rows: raw, official, and H6's actual mixed readout.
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
sys.path.insert(0, str(ROOT))
from h6pi.readout_lab import (DATA, PROTOCOL_DIR, PROTOCOL_FILES, maha, shrink_cov, sym)  # noqa: E402

KAPPAS = (0.25, 0.5, 1.0, 2.0)


def official_precision(covs: torch.Tensor) -> torch.Tensor:
    sh = torch.stack([sym(shrink_cov(covs[c], 3)) for c in range(covs.shape[0])])
    diag = torch.diagonal(sh, dim1=1, dim2=2)
    std = torch.sqrt(diag + 1e-12)
    corr = sh / (std.unsqueeze(2) @ std.unsqueeze(1) + 1e-12)
    return torch.linalg.inv(corr)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--protocol", required=True, choices=sorted(PROTOCOL_FILES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--gpu", type=int, default=0)
    ap.add_argument("--batch-size", type=int, default=512)
    ap.add_argument("--lebt-start", type=int, default=-1)
    args = ap.parse_args()
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    sys.path.insert(0, str(SRC))
    from datasets.dataset_config import dataset_config
    from datasets.data_loader import get_loaders
    from approach.models.resnet18 import resnet18

    proto = json.loads((PROTOCOL_DIR / PROTOCOL_FILES[args.protocol]).read_text(encoding="utf-8"))
    num_tasks, cpt = int(proto["num_tasks"]), int(proto["classes_per_task"])
    dataset_config["cifar100_icarl"]["path"] = str(DATA)
    dataset_config["cifar100_icarl"]["class_order"] = [int(x) for x in proto["flat_order"]]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.backends.cudnn.benchmark = True
    _, _, tst_loaders, _ = get_loaders(["cifar100_icarl"], num_tasks, cpt, args.batch_size, num_workers=4,
                                       pin_memory=False, validation=0.1)
    snap = pathlib.Path(args.run_dir) / "snap"
    n_snap = len(list(snap.glob("task*_model.pth")))
    boundaries = list(range(min(n_snap, num_tasks)))

    # ---- stored-statistics bookkeeping across boundaries ----
    fresh_trace: dict[int, float] = {}
    acc_sq_disp: dict[int, float] = {}
    disp_hist: dict[int, list] = {}
    prev_means = None
    states = {}
    for t in boundaries:
        st = np.load(snap / f"task{t:02d}.npz")
        means = st["means"].astype(np.float64)
        covs = st["covs"].astype(np.float64)
        offset = [int(x) for x in st["task_offset"]]
        for c in range(means.shape[0]):
            if c not in fresh_trace:
                fresh_trace[c] = float(np.trace(covs[c]))
        if prev_means is not None:
            for c in range(prev_means.shape[0]):
                d = means[c] - prev_means[c]
                d2 = float((d ** 2).sum())
                acc_sq_disp[c] = acc_sq_disp.get(c, 0.0) + d2
                disp_hist.setdefault(c, []).append(d)
        prev_means = means
        states[t] = (means, covs, offset, st["covs_inverted"].astype(np.float64))

    names = ["raw", "official"]
    for k in KAPPAS:
        names += [f"raw_predcov{k}", f"off_predcov{k}"]
    names += ["raw_tracefix", "off_tracefix"]
    GATES = (0.02, 0.03, 0.05, 0.08, 0.1, 0.2, 0.3, 0.5)
    QKAPPAS = (0.25, 0.5, 1.0)
    names += ["qda"]
    for k in QKAPPAS:
        names += [f"qda_predcov{k}"]
        for g in (0.05, 0.1, 0.2):
            names += [f"qda_predcov{k}_gate{g}"]
    for g in (0.05, 0.1, 0.2):
        names += [f"qda_gate{g}"]
    for g in GATES:
        names += [f"raw_gate{g}", f"off_gate{g}"]
    # divisive gate g_c = 1 / (1 + a * S_c / tr(Sigma_c)): the exact correction for an
    # additive prototype displacement under the stored Mahalanobis metric.
    for g in (0.02, 0.03, 0.05, 0.08, 0.1):
        names += [f"raw_dgate{g}"]
    # prototype-uncertainty covariance: the transported prototype is mu_c + eps_c with
    # Cov(eps_c) = alpha * Omega_c, Omega_c = sum of the observed transport
    # displacements of class c (stored statistics only).  The predictive covariance is
    # then Sigma_c + alpha * Omega_c, expressed in the same metric as the readout.
    for k in (0.02, 0.05, 0.1, 0.25, 0.5):
        names += [f"raw_unc{k}", f"raw_unc{k}_ld", f"raw_unclast{k}"]
    results = {n: np.zeros((num_tasks, num_tasks)) for n in names}
    calib_rows = []
    t0 = time.time()
    for t in boundaries:
        model = resnet18(num_features=64, is_224=False)
        model.load_state_dict(torch.load(snap / f"task{t:02d}_model.pth", map_location="cpu"), strict=True)
        model.to(device).eval()
        xs, ys = [], []
        with torch.no_grad():
            for u in range(t + 1):
                for images, target in tst_loaders[u]:
                    xs.append(model(images.to(device)).float().cpu())
                    ys.append(target.long())
        x = torch.cat(xs).to(device)
        y = torch.cat(ys).to(device)
        del model
        torch.cuda.empty_cache()

        means_np, covs_np, offset, P_o_np = states[t]
        C, S = means_np.shape
        means = torch.from_numpy(means_np).float().to(device)
        covs = torch.from_numpy(covs_np).float().to(device)
        P_o = torch.from_numpy(P_o_np).float().to(device)
        eye = torch.eye(S, device=device)
        traces = torch.diagonal(covs, dim1=1, dim2=2).sum(-1)
        fresh = torch.tensor([fresh_trace[c] for c in range(C)], device=device)
        sq = torch.tensor([acc_sq_disp.get(c, 0.0) for c in range(C)], device=device)
        for c in range(C):
            calib_rows.append({"boundary": t, "class": c, "first_task": int(sum(1 for o in offset[:-1] if o <= c) - 1),
                               "trace": float(traces[c]), "fresh_trace": float(fresh[c]),
                               "trace_ratio": float(traces[c] / max(float(fresh[c]), 1e-12)),
                               "acc_sq_disp": float(sq[c])})

        xn = F.normalize(x, p=2, dim=-1)
        mn = F.normalize(means, p=2, dim=-1)
        scores = {"raw": maha(x, means, P_o), "official": maha(xn, mn, P_o)}
        cov_tf = covs * (fresh / traces.clamp_min(1e-12)).view(-1, 1, 1)
        P_tf = official_precision(cov_tf)
        scores["raw_tracefix"] = maha(x, means, P_tf)
        scores["off_tracefix"] = maha(xn, mn, P_tf)
        for k in KAPPAS:
            cov_pc = covs + (k * sq / S).view(-1, 1, 1) * eye
            P_pc = official_precision(cov_pc)
            scores[f"raw_predcov{k}"] = maha(x, means, P_pc)
            scores[f"off_predcov{k}"] = maha(xn, mn, P_pc)
        # class-wise multiplicative gate from stored statistics only (H6 Ca-gate semantics):
        # g_c = clamp(1 - a * S_c / tr(Sigma_c), 0.5, 1).
        ratio = sq / traces.clamp_min(1e-12)
        for g in GATES:
            gate = (1.0 - g * ratio).clamp(min=0.5, max=1.0)
            scores[f"raw_gate{g}"] = scores["raw"] * gate.unsqueeze(0)
            scores[f"off_gate{g}"] = scores["official"] * gate.unsqueeze(0)
        for g in (0.02, 0.03, 0.05, 0.08, 0.1):
            dg = 1.0 / (1.0 + g * ratio)
            scores[f"raw_dgate{g}"] = scores["raw"] * dg.unsqueeze(0)
        # ---- prototype-uncertainty covariance (see module docstring) ----
        sig_corr = torch.linalg.inv(P_o)                                   # readout metric
        std = torch.sqrt(torch.diagonal(covs, dim1=1, dim2=2).clamp_min(1e-12))
        om_acc = torch.zeros_like(sig_corr)
        om_last = torch.zeros_like(sig_corr)
        for c in range(C):
            hist = disp_hist.get(c, [])
            if not hist:
                continue
            dd = torch.tensor(np.stack(hist), dtype=torch.float32, device=device) / std[c]
            om_acc[c] = dd.t() @ dd
            dl = torch.tensor(hist[-1], dtype=torch.float32, device=device) / std[c]
            om_last[c] = torch.outer(dl, dl)
        for k in (0.02, 0.05, 0.1, 0.25, 0.5):
            reg = sig_corr + k * om_acc
            d_u = maha(x, means, torch.linalg.inv(reg))
            scores[f"raw_unc{k}"] = d_u
            scores[f"raw_unc{k}_ld"] = d_u + torch.logdet(reg).unsqueeze(0)
            scores[f"raw_unclast{k}"] = maha(x, means, torch.linalg.inv(sig_corr + k * om_last))
        # proper Gaussian (QDA) score with the stored covariances, optionally with
        # predictive covariance inflation and the reliability gate.
        d_mean = torch.diagonal(covs, dim1=1, dim2=2).mean(-1).clamp_min(1e-8)
        base_reg = 0.5 * (covs + covs.transpose(1, 2)) + (1e-6 * d_mean).view(-1, 1, 1) * eye
        ratio_q = sq / traces.clamp_min(1e-12)
        def _qda(reg):
            P = torch.linalg.inv(reg)
            return maha(x, means, P) + torch.logdet(reg).unsqueeze(0)
        scores["qda"] = _qda(base_reg)
        for k in QKAPPAS:
            reg = base_reg + (k * sq / S).view(-1, 1, 1) * eye
            dq = _qda(reg)
            scores[f"qda_predcov{k}"] = dq
            for g in (0.05, 0.1, 0.2):
                gate = (1.0 - g * ratio_q).clamp(min=0.5, max=1.0)
                scores[f"qda_predcov{k}_gate{g}"] = dq * gate.unsqueeze(0)
        for g in (0.05, 0.1, 0.2):
            gate = (1.0 - g * ratio_q).clamp(min=0.5, max=1.0)
            scores[f"qda_gate{g}"] = scores["qda"] * gate.unsqueeze(0)
        for n in names:
            pred = scores[n].argmin(1)
            for u in range(t + 1):
                sel = (y >= offset[u]) & (y < offset[u + 1])
                results[n][t, u] = float((pred[sel] == y[sel]).float().mean()) * 100.0
        del x, y, xn, P_o, P_tf
        torch.cuda.empty_cache()
        print(f"[lab2] boundary {t} done ({time.time() - t0:.0f}s)", flush=True)

    out = {"run_dir": str(args.run_dir), "protocol": args.protocol, "boundaries": boundaries,
           "variants": {n: results[n].tolist() for n in names}, "calibration": calib_rows}
    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("LAB2_DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
