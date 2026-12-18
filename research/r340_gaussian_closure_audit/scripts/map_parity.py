#!/usr/bin/env python3
"""R340 Phase 1: exact A_g wrapper reconstruction parity against archived R330 probes.

For every task-boundary bundle (k>=1) we rebuild A_g from the saved task-local
transport adapter and router P_A (routed H6 t>=5) or unwrapped adapter (B0 and
pre-onset H6), and recompute the exact R330 fixed-probe diagnostics on the saved
probe_old tensors:
  transport_support_error_mean = MSE(A_g(old_model(x)), model(x))
  gaussian_mean_err_norm_mean / gaussian_cov_err_fro_mean (R330 probe definition)
Where the archived probe JSON contains these fields (H6 tasks >=5), we compare
numerically (expect exact 0.0 difference on CPU). For B0 and H6 tasks <5 the
archived probe omitted the transport block (code path); we record that and keep
the recomputed values (used later as R330-definition diagnostics).
"""
from __future__ import annotations

import concurrent.futures
import json
import multiprocessing as mp
import os
import sys

import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402

if L.REPO_R330 not in sys.path:
    sys.path.insert(0, os.path.join(L.REPO_R330, "src"))
from approach.models.resnet18 import resnet18  # noqa: E402


def build_backbone():
    for is224 in (False, True):
        try:
            return resnet18(64, is_224=is224)
        except TypeError:
            continue
    raise RuntimeError("resnet18 constructor mismatch")


def load_state(model, state):
    model.load_state_dict(state, strict=True)
    return model.eval()


def process_bundle(args):
    torch.set_num_threads(max(1, 64 // int(os.environ.get('R340_WORKERS', '6'))))
    meta, k, archived = args
    task = f"task{k:02d}"
    bdir = os.path.join(meta["tals_dump_dir"], task)
    rec = {
        "run": os.path.basename(meta["run_root"]), "protocol": meta["protocol"],
        "arm": meta["arm"], "seed": meta["seed"], "task": k,
    }
    try:
        A_g, D_g, info = L.load_transport(bdir)
        if A_g is None:
            rec["ok"] = False
            rec["note"] = "transport_adapter_absent"
            return rec
        rec["routed"] = info["routed"]
        rec["wrapper"] = info["wrapper"]
        rec["router_kind"] = info["router_kind"]
        rec["router_version"] = info["router_version"]
        oldp = torch.load(os.path.join(bdir, "probe_old.pt"), map_location="cpu")
        if oldp.get("x") is None:
            rec["ok"] = False
            rec["note"] = "probe_old_x_None"
            return rec
        model = load_state(build_backbone(), torch.load(os.path.join(bdir, "model_state.pt"), map_location="cpu"))
        old_model = load_state(build_backbone(), torch.load(os.path.join(bdir, "old_model_state.pt"), map_location="cpu"))
        xo = oldp["x"].float()
        with torch.no_grad():
            # exact R330 probe convention: single full batch forward
            zo_prev = old_model(xo)
            zo_curr = model(xo)
            pred = A_g(zo_prev)
            support = float(F.mse_loss(pred, zo_curr))
        stats_post = torch.load(os.path.join(bdir, "stats_post.pt"), map_location="cpu")
        means_post = stats_post["means"].float()
        covs_post = stats_post["covs"].float()
        labels = oldp["y"].long()
        mean_errs, cov_errs = [], []
        for c in torch.unique(labels):
            sel = labels == c
            if int(sel.sum()) < 2 or int(c) >= means_post.shape[0]:
                continue
            emp_mu = zo_curr[sel].mean(0)
            emp_cov = torch.cov(zo_curr[sel].t())
            dmu = (emp_mu - means_post[int(c)]).norm() / max(means_post[int(c)].norm(), 1e-12)
            dcov = (emp_cov - covs_post[int(c)]).norm() / max(covs_post[int(c)].norm(), 1e-12)
            mean_errs.append(float(dmu))
            cov_errs.append(float(dcov))
        rec["n_probe_old"] = int(xo.shape[0])
        rec["n_classes_probe"] = len(mean_errs)
        rec["support_error"] = support
        rec["gaussian_mean_err_norm_mean"] = float(np.mean(mean_errs)) if mean_errs else None
        rec["gaussian_cov_err_fro_mean"] = float(np.mean(cov_errs)) if cov_errs else None
        rec["archived_available"] = bool(archived and archived.get("available"))
        has_arch = bool(archived and "transport_support_error_mean" in archived)
        rec["archived_has_transport"] = has_arch
        if has_arch:
            rec["archived_support_error"] = archived["transport_support_error_mean"]
            rec["archived_mean_err"] = archived.get("gaussian_mean_err_norm_mean")
            rec["archived_cov_err"] = archived.get("gaussian_cov_err_fro_mean")
            rec["diff_support"] = support - archived["transport_support_error_mean"]
            rec["diff_mean_err"] = (rec["gaussian_mean_err_norm_mean"] - archived["gaussian_mean_err_norm_mean"]
                                    if archived.get("gaussian_mean_err_norm_mean") is not None else None)
            rec["diff_cov_err"] = (rec["gaussian_cov_err_fro_mean"] - archived["gaussian_cov_err_fro_mean"]
                                   if archived.get("gaussian_cov_err_fro_mean") is not None else None)
            rec["ok"] = bool(abs(rec["diff_support"]) <= 1e-7
                             and abs(rec["diff_mean_err"] or 0.0) <= 1e-7
                             and abs(rec["diff_cov_err"] or 0.0) <= 1e-7)
        else:
            rec["archived_support_error"] = None
            rec["diff_support"] = None
            rec["ok"] = True
            rec["note"] = ("archived_probe_omitted_transport_block" if rec["archived_available"]
                           else "archived_probe_unavailable_pre_onset_lebt")
    except Exception as exc:
        rec["ok"] = False
        rec["error"] = f"{type(exc).__name__}:{exc}"
    return rec


def main():
    man = L.load_json(os.path.join(L.EVIDENCE, "MANIFEST.json"))
    jobs = []
    for r in man["runs"]:
        meta = L.run_meta(r)
        probe = L.load_json(os.path.join(L.EVIDENCE, "probes", r["probe_json"]))
        by_task = {int(t["task"]): t for t in probe["tasks"]}
        for k in range(1, meta["T"]):
            jobs.append((meta, k, by_task.get(k)))
    n_workers = int(os.environ.get("R340_WORKERS", "6"))
    torch.set_num_threads(max(1, 64 // n_workers))
    with concurrent.futures.ProcessPoolExecutor(max_workers=n_workers, mp_context=mp.get_context("spawn")) as ex:
        rows = list(ex.map(process_bundle, jobs))
    os.makedirs(os.path.join(L.OUTPUTS, "parity"), exist_ok=True)
    import csv
    keys = sorted({k for r in rows for k in r.keys()})
    with open(os.path.join(L.OUTPUTS, "parity", "map_parity.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    arch = [r for r in rows if r.get("archived_has_transport")]
    summary = {
        "n_bundles": len(rows),
        "n_ok": sum(1 for r in rows if r.get("ok")),
        "n_archived_transport_compared": len(arch),
        "n_archived_transport_exact": sum(
            1 for r in arch if abs(r.get("diff_support", 1)) <= 1e-7
            and abs(r.get("diff_mean_err") or 0.0) <= 1e-7
            and abs(r.get("diff_cov_err") or 0.0) <= 1e-7),
        "max_abs_diff_support": max([abs(r["diff_support"]) for r in arch if r.get("diff_support") is not None] or [0.0]),
        "max_abs_diff_mean_err": max([abs(r["diff_mean_err"]) for r in arch if r.get("diff_mean_err") is not None] or [0.0]),
        "max_abs_diff_cov_err": max([abs(r["diff_cov_err"]) for r in arch if r.get("diff_cov_err") is not None] or [0.0]),
        "n_routed_bundles": sum(1 for r in rows if r.get("routed")),
        "n_unwrapped_bundles": sum(1 for r in rows if r.get("routed") is False),
        "n_archived_omitted_transport": sum(1 for r in rows if r.get("note") == "archived_probe_omitted_transport_block"),
        "n_archived_unavailable_pre_onset": sum(1 for r in rows if r.get("note") == "archived_probe_unavailable_pre_onset_lebt"),
        "n_failed": sum(1 for r in rows if not r.get("ok")),
        "failed": [r for r in rows if not r.get("ok")],
        "note": ("B0 runs and H6 tasks <5 use the unwrapped official adapter (routed=false); "
                 "their archived R330 probes omitted the transport block (B0 early-return / "
                 "pre-onset LEBT skip). Their A_g wrapper is verified indirectly by the exact "
                 "one-hop QMC/state parity in the calibration step."),
    }
    L.write_json(os.path.join(L.OUTPUTS, "parity", "map_parity_summary.json"), summary)
    print(json.dumps(summary, indent=1)[:2000])


if __name__ == "__main__":
    main()
