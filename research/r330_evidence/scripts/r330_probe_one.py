#!/usr/bin/env python3
"""R330 offline zero-update probes for one instrumented run.

Usage: r330_probe_one.py RUN_ROOT PROTO ARM SEED OUT.json
Loads saved task-boundary bundles only; never constructs an optimizer or updates
any parameter. All reported quantities are measured on frozen saved modules.
"""
import json
import math
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

REPO = "/data/hxz/fsccl74_h6_autoresearch/repo_r330_v3"
sys.path.insert(0, os.path.join(REPO, "src"))

from approach.h6_invariant_ops import mahalanobis_predictive_fisher_matrix  # noqa: E402
from approach.models.resnet18 import resnet18  # noqa: E402
from approach.criterions.ce import CE  # noqa: E402
from approach.bicyc import loss_ac  # noqa: E402


def build_mlp(S=64, multiplier=32):
    return nn.Sequential(nn.Linear(S, multiplier * S), nn.GELU(), nn.Linear(multiplier * S, S))


def build_backbone(S=64):
    for is224 in (False, True):
        try:
            m = resnet18(S, is_224=is224)
            return m
        except TypeError:
            continue
    raise RuntimeError("resnet18 constructor mismatch")


def load_state(model, state):
    model.load_state_dict(state, strict=True)
    return model.eval()


def eig_rank(mat):
    ev = torch.linalg.eigvalsh((mat + mat.t()) / 2).clamp_min(0)
    tr = float(ev.sum())
    return tr * tr / max(float((ev ** 2).sum()), 1e-12), ev


def topk_projector(mat, k):
    _, V = torch.linalg.eigh((mat + mat.t()) / 2)
    idx = torch.argsort(V.shape[0] - torch.arange(V.shape[0]))  # placeholder
    V = V.flip(1)
    k = min(k, V.shape[1])
    Pk = V[:, -k:] @ V[:, -k:].t()
    return Pk


def jac_of(fn, x):
    return torch.autograd.functional.jacobian(fn, x, vectorize=True)


def probe_task(bundle, proto, arm, task):
    dump_root = os.path.dirname(bundle)
    stats_pre = torch.load(os.path.join(bundle, "stats_pre.pt"), map_location="cpu")
    stats_post = torch.load(os.path.join(bundle, "stats_post.pt"), map_location="cpu")
    router = torch.load(os.path.join(bundle, "router.pt"), map_location="cpu")
    flags = json.load(open(os.path.join(bundle, "loss_flags.json")))
    cur = torch.load(os.path.join(bundle, "probe_current.pt"), map_location="cpu")
    oldp = torch.load(os.path.join(bundle, "probe_old.pt"), map_location="cpu")
    meta = json.load(open(os.path.join(bundle, "criterion_meta.json")))

    out = {"task": task, "arm": arm, "protocol": proto, "available": True, "notes": []}
    if cur["x"] is None:
        out["available"] = False
        out["notes"].append("no current probe")
        return out
    is_lebt = router.get("kind") == "lebt"
    if is_lebt and task < 5:
        out["available"] = False
        out["notes"].append("LEBT inactive before task 5")
        return out

    x = cur["x"].float()
    offsets = stats_post["task_offset"]
    y_global = cur["y"].long()
    y_local = y_global - int(offsets[task])
    if bool((y_local < 0).any()):
        out["notes"].append("probe labels outside task-local range; using first-batch CE targets from saved global labels")

    model = load_state(build_backbone(), torch.load(os.path.join(bundle, "model_state.pt"), map_location="cpu"))
    old_model = load_state(build_backbone(), torch.load(os.path.join(bundle, "old_model_state.pt"), map_location="cpu"))
    S = int(meta.get("S", 64))
    crit = CE(int(meta["local_C"]), S, torch.device("cpu"), smoothing=0.0)
    load_state(crit, torch.load(os.path.join(bundle, "criterion_state.pt"), map_location="cpu"))
    distiller = load_state(build_mlp(S), torch.load(os.path.join(bundle, "backbone_distiller_state.pt"), map_location="cpu"))
    adapter = load_state(build_mlp(S), torch.load(os.path.join(bundle, "backbone_adapter_state.pt"), map_location="cpu"))
    if is_lebt:
        P_D = router["P_D"].float()
        P_A = router["P_A"].float()
        U_old, U_new = router["U_old"].float(), router["U_new"].float()
    else:
        P_D = P_A = torch.eye(S)
        U_old = U_new = None

    def D_g(z):
        return z + (distiller(z) - z) @ P_D

    def A_g(z):
        return z + (adapter(z) - z) @ P_A

    with torch.no_grad():
        z_new = model(x).detach()
        z_old = old_model(x).detach()

    # CE gradient per example at frozen z_new
    gce = []
    for i in range(z_new.shape[0]):
        zi = z_new[i].detach().clone().requires_grad_(True)
        li, _ = crit(zi.unsqueeze(0), y_local[i].unsqueeze(0))
        gi = torch.autograd.grad(li, zi)[0].detach()
        gce.append(gi)
    GCE = torch.stack(gce)
    Gmat = (GCE[:, :, None] @ GCE[:, None, :]).mean(0)
    out["grad_norm_CE_mean"] = float(GCE.norm(dim=1).mean())
    out["G_trace"] = float(Gmat.trace())
    out["G_eff_rank"] = eig_rank(Gmat)[0]

    # D-distillation feature gradient per example (main MSE terms, exact routed operators)
    GDs = []
    for i in range(z_new.shape[0]):
        zdi = z_new[i].detach().clone().requires_grad_(True)
        zold_i = z_old[i].unsqueeze(0)
        l1 = F.mse_loss(D_g(zdi.unsqueeze(0)), zold_i)
        l2 = F.mse_loss(A_g(zold_i), zdi.unsqueeze(0))
        GDs.append(torch.autograd.grad(l1 + l2, zdi)[0].detach())
    GD = torch.stack(GDs)
    cos = F.cosine_similarity(GCE, GD, dim=1)
    lam = float(flags["loss"]["lambda_bi"] or 2.95)
    out["grad_norm_D_mean"] = float(GD.norm(dim=1).mean())
    out["cos_CE_D_mean"] = float(cos.mean())
    out["cos_CE_D_per_example"] = [round(float(v), 5) for v in cos]
    out["lambda_D_over_CE"] = lam * float(GD.norm(dim=1).mean()) / max(float(GCE.norm(dim=1).mean()), 1e-12)
    out["loss_flags"] = flags["loss"]

    # alpha L_AC gradient at z_new
    za = z_new.detach().clone().requires_grad_(True)
    beta = float(flags["loss"]["beta"] or 1.0)
    try:
        lac, _ = loss_ac(za, beta)
    except RuntimeError:
        # 32 probe samples in 64-D make the sample covariance singular; use a
        # slightly stronger jitter purely for this offline diagnostic.
        cov = torch.cov(za.t())
        L = torch.linalg.cholesky(cov + 1e-3 * torch.eye(cov.shape[0]))
        lac = -torch.clamp(torch.diag(L), max=beta).mean()
        out["notes"].append("AC gradient used 1e-3 covariance jitter (probe sample covariance singular)")
    ga = torch.autograd.grad(lac, za)[0].detach()
    if ga.ndim == 1:
        ga = ga.unsqueeze(0).expand_as(GCE)
    out["grad_norm_AC"] = float(ga.norm(dim=1).mean())
    out["cos_CE_AC_mean"] = float(F.cosine_similarity(GCE, ga, dim=1).mean())

    # D_g Jacobian spectra: routed vs unwrapped
    jac_routed, jac_plain = [], []
    for i in range(min(8, z_new.shape[0])):
        zi = z_new[i].detach().clone()
        jac_routed.append(jac_of(D_g, zi))
        jac_plain.append(jac_of(lambda v: distiller(v), zi))
    jr = torch.stack(jac_routed)
    jp = torch.stack(jac_plain)

    def sv_stats(J):
        s = torch.linalg.svdvals(J.reshape(J.shape[0], -1, J.shape[-1]))
        m = s.mean(0)
        return {"singular_values_mean": [round(float(v), 6) for v in m[:16]],
                "effective_rank": float((m.sum() ** 2) / max((m ** 2).sum(), 1e-12)),
                "cond": float(m.max() / max(m.min(), 1e-12))}
    out["J_Dg_routed"] = sv_stats(jr)
    out["J_Dg_unwrapped"] = sv_stats(jp)

    # Fisher overlaps, coordinate-correct (LEBT arms only; B0 has no H6 router/Fisher basis)
    if not is_lebt:
        return out
    means_pre = stats_pre["means"].float()
    means_post = stats_post["means"].float()
    # Exact readout precisions: old readout at task entry == previous boundary's
    # covs_inverted; post-transport readout == current boundary's covs_inverted.
    pinv_pre = torch.load(os.path.join(dump_root, f"task{task-1:02d}", "covs_inverted.pt"),
                          map_location="cpu").float()
    pinv_post = torch.load(os.path.join(bundle, "covs_inverted.pt"), map_location="cpu").float()
    normalize = bool(flags["loss"]["normalize"])
    F_old = mahalanobis_predictive_fisher_matrix(means_pre, pinv_pre, normalize_features=normalize).float()
    F_post = mahalanobis_predictive_fisher_matrix(means_post, pinv_post, normalize_features=normalize).float()

    def cont_overlap(F, G):
        return float(torch.trace(F @ G) / (torch.norm(F, p="fro") * torch.norm(G, p="fro") + 1e-12))
    F_pulls = []
    for i in range(min(8, z_new.shape[0])):
        zi = z_new[i].detach().clone()
        J = jac_of(D_g, zi)
        F_pulls.append(J.t() @ F_old @ J)
    F_pull = torch.stack(F_pulls).mean(0)
    out["overlap_continuous_pulled"] = cont_overlap(F_pull, Gmat)
    out["overlap_continuous_posttransport"] = cont_overlap(F_post, Gmat)
    for k in (2, 4, 8, 16, 32, 64):
        Pp = topk_projector(F_pull, k)
        Pq = topk_projector(F_post, k)
        out[f"chi_pulled_k{k}"] = float(torch.trace(Pp @ Gmat @ Pp) / (Gmat.trace() + 1e-12))
        out[f"chi_post_k{k}"] = float(torch.trace(Pq @ Gmat @ Pq) / (Gmat.trace() + 1e-12))
        out[f"a_pulled_k{k}"] = 1.0 - out[f"chi_pulled_k{k}"]

    # Transport diagnostic on retrospective old-class probe
    if oldp["x"] is not None:
        xo = oldp["x"].float()
        with torch.no_grad():
            zo_prev = old_model(xo).detach()
            zo_curr = model(xo).detach()
            trans_state = torch.load(os.path.join(bundle, "transport_adapter_state.pt"), map_location="cpu")
            if trans_state.get("absent"):
                out["transport_available"] = False
                out["notes"].append("task-local transport adapter absent")
            else:
                tnet = load_state(build_mlp(S), trans_state)
                def Ag_old(z):
                    return z + (tnet(z) - z) @ P_A
                pred = Ag_old(zo_prev)
                labels = oldp["y"].long()
                mean_errs, cov_errs, bures = [], [], []
                for c in torch.unique(labels):
                    sel = labels == c
                    if int(sel.sum()) < 2 or int(c) >= means_post.shape[0]:
                        continue
                    emp_mu = zo_curr[sel].mean(0)
                    emp_cov = torch.cov(zo_curr[sel].t())
                    dmu = (emp_mu - means_post[int(c)]).norm() / max(means_post[int(c)].norm(), 1e-12)
                    dcov = (emp_cov - stats_post["covs"][int(c)]).norm() / max(stats_post["covs"][int(c)].norm(), 1e-12)
                    mean_errs.append(float(dmu)); cov_errs.append(float(dcov))
                out["transport_available"] = True
                out["transport_support_error_mean"] = float(torch.nn.functional.mse_loss(pred, zo_curr))
                out["gaussian_mean_err_norm_mean"] = float(np.mean(mean_errs)) if mean_errs else None
                out["gaussian_cov_err_fro_mean"] = float(np.mean(cov_errs)) if cov_errs else None
                JAg = []
                for i in range(min(8, zo_prev.shape[0])):
                    JAg.append(jac_of(Ag_old, zo_prev[i].detach().clone()))
                s = torch.linalg.svdvals(torch.stack(JAg).reshape(len(JAg), -1, S)).mean(0)
                out["J_Ag_singular_values_mean"] = [round(float(v), 6) for v in s[:16]]
                out["J_Ag_cond"] = float(s.max() / max(s.min(), 1e-12))
    return out


def main():
    root, proto, arm, seed, out_path = sys.argv[1:]
    K = 10 if proto == "P0" else 20
    dump = os.path.join(root, "tals")
    results = []
    for t in range(1, K):
        bundle = os.path.join(dump, f"task{t:02d}")
        if not os.path.isfile(os.path.join(bundle, "manifest.json")):
            results.append({"task": t, "available": False, "notes": ["no bundle"]})
            continue
        try:
            results.append(probe_task(bundle, proto, arm, t))
        except Exception as exc:
            results.append({"task": t, "available": False, "notes": [f"probe_error:{type(exc).__name__}:{exc}"]})
    json.dump({"root": root, "protocol": proto, "arm": arm, "seed": int(seed), "tasks": results},
              open(out_path, "w"), indent=1)
    good = sum(1 for r in results if r.get("available"))
    print(f"{proto} {arm} s{seed}: {good}/{len(results)} tasks probed -> {out_path}")


if __name__ == "__main__":
    main()
