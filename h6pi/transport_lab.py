#!/usr/bin/env python3
"""H6-PI offline transport lab (diagnostic only; never used for training).

For a snapshot run this script measures, at selected task boundaries t, how far
H6's *transported* old-class statistics are from the statistics the old classes
would have under the current backbone ("oracle" statistics, computed here from
the old classes' training split with the evaluation transform + horizontal flip,
exactly as BiCyc's ``create_distributions`` does for new classes).

It reports
  * per-class mean error  ||mu_transport - mu*|| / ||mu*||  and its Mahalanobis
    version, and covariance error  ||Sigma_transport - Sigma*||_F / ||Sigma*||_F,
    stratified by class age;
  * the effect of H6's spectral routing on transport: un-routed A_joint(mu) vs
    routed mu + (A_joint(mu) - mu) P_A, both against mu*;
  * the accuracy matrices of H6's raw readout and of the official readout when
    the transported statistics are replaced by (a) oracle means only, (b) oracle
    means and covariances  -> the head-room attributable to transport error.

Old training images are used ONLY to compute the oracle for this diagnostic;
no training, no gradient and no model state is modified.
"""
from __future__ import annotations

import argparse
import copy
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
sys.path.insert(0, str(HERE.parent))
from h6pi.readout_lab import (DATA, PROTOCOL_DIR, PROTOCOL_FILES, maha,  # noqa: E402
                              matrix_metrics, shrink_cov, sym)


def build_loader(ds, transform, bs, workers):
    ds2 = copy.copy(ds)
    ds2.transform = transform
    return torch.utils.data.DataLoader(ds2, batch_size=bs, num_workers=workers, shuffle=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--protocol", required=True, choices=sorted(PROTOCOL_FILES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--gpu", type=int, default=0)
    ap.add_argument("--batch-size", type=int, default=512)
    ap.add_argument("--boundaries", default="")
    ap.add_argument("--skip-readout", action="store_true")
    args = ap.parse_args()
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    sys.path.insert(0, str(SRC))
    from datasets.dataset_config import dataset_config
    from datasets.data_loader import get_loaders
    from approach.models.resnet18 import resnet18
    from approach.bicyc import Appr as _OfficialAppr  # noqa: F401  (import check only)

    proto = json.loads((PROTOCOL_DIR / PROTOCOL_FILES[args.protocol]).read_text(encoding="utf-8"))
    num_tasks, cpt = int(proto["num_tasks"]), int(proto["classes_per_task"])
    dataset_config["cifar100_icarl"]["path"] = str(DATA)
    dataset_config["cifar100_icarl"]["class_order"] = [int(x) for x in proto["flat_order"]]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.backends.cudnn.benchmark = True
    trn_loaders, val_loaders, tst_loaders, _ = get_loaders(["cifar100_icarl"], num_tasks, cpt, args.batch_size,
                                                          num_workers=4, pin_memory=False, validation=0.1)
    run_dir = pathlib.Path(args.run_dir)
    snap = run_dir / "snap"
    n_snap = len(list(snap.glob("task*_model.pth")))
    boundaries = [int(x) for x in args.boundaries.split(",") if x.strip()] or list(range(1, min(n_snap, num_tasks)))

    def load_model(t):
        m = resnet18(num_features=64, is_224=False)
        m.load_state_dict(torch.load(snap / f"task{t:02d}_model.pth", map_location="cpu"), strict=True)
        return m.to(device).eval()

    def class_features(model, u):
        """Per-class feature lists for task u's training split (eval transform + flip)."""
        loader = build_loader(trn_loaders[u].dataset, val_loaders[u].dataset.transform, args.batch_size, 4)
        feats, labs = [], []
        with torch.no_grad():
            for images, target in loader:
                images = images.to(device)
                f1 = model(images)
                f2 = model(torch.flip(images, dims=(3,)))
                feats.append(torch.cat([f1, f2], 0).float().cpu())
                labs.append(torch.cat([target, target], 0).long())
        F_all = torch.cat(feats)
        labels = torch.cat(labs)
        return F_all, labels

    rows = []
    mats = {k: {} for k in ("raw_stored", "raw_oracle_mean", "raw_oracle_both", "off_stored", "off_oracle_mean",
                            "off_oracle_both")}
    t0 = time.time()
    for t in boundaries:
        st = np.load(snap / f"task{t:02d}.npz")
        prev = np.load(snap / f"task{t - 1:02d}.npz")
        offset = [int(x) for x in st["task_offset"]]
        n_old = offset[t]
        means = torch.from_numpy(st["means"]).float().to(device)
        covs = torch.from_numpy(st["covs"]).float().to(device)
        P_o = torch.from_numpy(st["covs_inverted"]).float().to(device)
        old_means = torch.from_numpy(prev["means"]).float().to(device)          # old-space prototypes
        model = load_model(t)
        S = means.shape[1]
        eye = torch.eye(S, device=device)

        # ---- oracle statistics of every old class under the current backbone ----
        oracle_mu = torch.zeros(n_old, S)
        oracle_cov = torch.zeros(n_old, S, S)
        for u in range(t):
            F_all, labels = class_features(model, u)
            for c in range(offset[u], offset[u + 1]):
                sel = labels == c
                fc = F_all[sel]
                oracle_mu[c] = fc.mean(0)
                oracle_cov[c] = torch.cov(fc.T)
        oracle_mu = oracle_mu.to(device)
        oracle_cov = oracle_cov.to(device)

        # ---- routing effect on transport (joint adapter A, routed vs un-routed) ----
        routed_err, unrouted_err, joint_err = [], [], []
        P_A = st["lebt_P_A"] if "lebt_P_A" in st.files else None
        adapter_file = snap / f"task{t:02d}_adapter_module.pth"
        if P_A is not None and adapter_file.exists() and n_old > 0:
            A = torch.nn.Sequential(torch.nn.Linear(S, 32 * S), torch.nn.GELU(), torch.nn.Linear(32 * S, S)).to(device)
            A.load_state_dict(torch.load(adapter_file, map_location=device), strict=True)
            A.eval()
            P = torch.from_numpy(P_A).float().to(device)
            with torch.no_grad():
                a_mu = A(old_means)
                a_mu_routed = old_means + (a_mu - old_means) @ P
            for c in range(n_old):
                den = float(oracle_mu[c].norm().clamp_min(1e-8))
                unrouted_err.append(float((a_mu[c] - oracle_mu[c]).norm()) / den)
                routed_err.append(float((a_mu_routed[c] - oracle_mu[c]).norm()) / den)
                joint_err.append(float((means[c] - oracle_mu[c]).norm()) / den)
            del A

        for c in range(n_old):
            first_task = int(sum(1 for o in offset[:-1] if o <= c) - 1)
            d_mu = means[c] - oracle_mu[c]
            d_cov = covs[c] - oracle_cov[c]
            rows.append({
                "boundary": t, "class": c, "first_task": first_task, "age": t - first_task,
                "mean_rel_err": float(d_mu.norm() / oracle_mu[c].norm().clamp_min(1e-8)),
                "mean_err_maha": float(torch.sqrt((d_mu @ torch.linalg.inv(sym(oracle_cov[c]) + 1e-6 * eye)) @ d_mu).clamp_min(0)),
                "cov_rel_err_fro": float(d_cov.norm() / oracle_cov[c].norm().clamp_min(1e-8)),
                "trace_ratio": float(torch.diagonal(covs[c]).sum() / torch.diagonal(oracle_cov[c]).sum().clamp_min(1e-8)),
                "oracle_mu_norm": float(oracle_mu[c].norm()), "transported_mu_norm": float(means[c].norm()),
                "jointA_routed_rel_err": routed_err[c] if routed_err else None,
                "jointA_unrouted_rel_err": unrouted_err[c] if unrouted_err else None,
            })
        print(f"[tlab] boundary {t}: {n_old} old classes, oracle done ({time.time() - t0:.0f}s)", flush=True)

        if not args.skip_readout:
            # ---- accuracy matrices with transported vs oracle statistics ----
            xs, ys = [], []
            with torch.no_grad():
                for u in range(t + 1):
                    for images, target in tst_loaders[u]:
                        xs.append(model(images.to(device)).float())
                        ys.append(target.long().to(device))
            x = torch.cat(xs)
            y = torch.cat(ys)
            xn = F.normalize(x, p=2, dim=-1)

            def prec(cov_tensor):
                sh = torch.stack([sym(shrink_cov(cov_tensor[c], 3)) for c in range(cov_tensor.shape[0])])
                diag = torch.diagonal(sh, dim1=1, dim2=2)
                std = torch.sqrt(diag + 1e-12)
                corr = sh / (std.unsqueeze(2) @ std.unsqueeze(1) + 1e-12)
                return torch.linalg.inv(corr)

            stats_sets = {
                "stored": (means, covs, P_o),
                "oracle_mean": (torch.cat([oracle_mu, means[n_old:]]), covs, P_o),
                "oracle_both": (torch.cat([oracle_mu, means[n_old:]]),
                                torch.cat([oracle_cov, covs[n_old:]]), None),
            }
            for name, (mu_, cov_, P_) in stats_sets.items():
                P_use = P_ if P_ is not None else prec(cov_)
                d_raw = maha(x, mu_, P_use)
                d_off = maha(xn, F.normalize(mu_, p=2, dim=-1), P_use)
                for key, d in (("raw", d_raw), ("off", d_off)):
                    pred = d.argmin(1)
                    row = [float((pred[(y >= offset[u]) & (y < offset[u + 1])] == y[(y >= offset[u]) & (y < offset[u + 1])]).float().mean()) * 100
                           for u in range(t + 1)]
                    mats[f"{key}_{name}"][t] = row
            del x, y, xn
        del model, oracle_mu, oracle_cov, P_o
        torch.cuda.empty_cache()

    out = {"run_dir": str(run_dir), "protocol": args.protocol, "boundaries": boundaries, "per_class": rows,
           "matrices": {}}
    full = all(t in mats["raw_stored"] for t in range(1, num_tasks)) and 0 in mats["raw_stored"]
    for k, d in mats.items():
        if not d:
            continue
        a = np.zeros((num_tasks, num_tasks))
        for t, row in d.items():
            a[t, : len(row)] = row
        entry = {"matrix": a.tolist()}
        if full:
            entry.update(matrix_metrics(a))
        out["matrices"][k] = entry
    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)

    # ---- console summary: error by age ----
    by_age = {}
    for r in rows:
        by_age.setdefault(r["age"], []).append(r)
    print("age  n   mean_rel_err  mean_err_maha  cov_rel_err  trace_ratio  routedA  unroutedA", flush=True)
    for age in sorted(by_age):
        g = by_age[age]
        f = lambda k: float(np.mean([x[k] for x in g if x[k] is not None])) if any(x[k] is not None for x in g) else float("nan")
        print("%3d %4d   %8.4f      %8.3f      %8.4f    %8.3f   %7.4f  %7.4f" % (
            age, len(g), f("mean_rel_err"), f("mean_err_maha"), f("cov_rel_err_fro"), f("trace_ratio"),
            f("jointA_routed_rel_err"), f("jointA_unrouted_rel_err")), flush=True)
    for k, v in out["matrices"].items():
        if "A_last" in v:
            print("%-18s A_last=%6.3f A_inc=%6.3f F_last=%6.3f" % (k, v["A_last"], v["A_inc"], v["F_last"]), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
