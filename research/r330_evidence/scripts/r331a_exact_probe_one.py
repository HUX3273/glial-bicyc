#!/usr/bin/env python3
"""R331-A exact backbone-gradient reprobe from one frozen R330 run.

Zero-update, analysis-only. Reconstructs the ACTUAL legacy LEBT feature-gradient
contract: L_old2new target is detached; cycle terms have no direct z_new
gradient; pair-preserve old-space term DOES contribute; lambda_bi_eff is
reconstructed from saved runtime flags. Original R330 scripts are untouched.

Usage:
  r331a_exact_probe_one.py RUN_ROOT PROTO ARM SEED OUT_DIR
"""
import hashlib
import json
import os
import sys
import traceback

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

REPO = "/data/hxz/fsccl74_h6_autoresearch/repo_r330_v3"
sys.path.insert(0, os.path.join(REPO, "src"))

from approach.criterions.ce import CE  # noqa: E402
from approach.h6_invariant_ops import mahalanobis_predictive_fisher_matrix  # noqa: E402
from approach.models.resnet18 import resnet18  # noqa: E402


def sha_tensor(t):
    return hashlib.sha256(t.detach().cpu().contiguous().numpy().tobytes()).hexdigest()


def state_hashes(models):
    out = {}
    for name, m in models.items():
        for k, v in m.state_dict().items():
            if torch.is_tensor(v):
                out[f"{name}.{k}"] = sha_tensor(v)
            else:
                out[f"{name}.{k}"] = hashlib.sha256(str(v).encode()).hexdigest()
    return out


def build_mlp(S=64, multiplier=32):
    return nn.Sequential(nn.Linear(S, multiplier * S), nn.GELU(), nn.Linear(multiplier * S, S))


def build_backbone(S=64):
    return resnet18(S, is_224=False)


def load_state(model, state):
    model.load_state_dict(state, strict=True)
    model.eval()
    for p in model.parameters():
        p.requires_grad_(False)
    for b in model.buffers():
        b.requires_grad_(False)
    return model


def pairwise_geom(Z_ref, Z_hat, metric="cos"):
    """Verbatim requirement from bicyc.py::_pairwise_geom_loss, B<=128 here."""
    if Z_ref.shape[0] > 128:
        raise RuntimeError("probe batch >128; historical random subset not recoverable")
    if metric == "cos":
        ref = F.normalize(Z_ref, dim=1) @ F.normalize(Z_ref, dim=1).t()
        hat = F.normalize(Z_hat, dim=1) @ F.normalize(Z_hat, dim=1).t()
        return F.mse_loss(hat, ref)
    ref = torch.cdist(Z_ref, Z_ref, p=2)
    hat = torch.cdist(Z_hat, Z_hat, p=2)
    return F.mse_loss(hat, ref)


def ac_raw(Z, beta):
    """Exact inherited loss_ac raw scalar (no alpha)."""
    from approach.bicyc import loss_ac
    val, _ = loss_ac(Z, beta)
    return val


def ac_jitter(Z, beta):
    cov = torch.cov(Z.t())
    L = torch.linalg.cholesky(cov + 1e-3 * torch.eye(cov.shape[0]))
    return -torch.clamp(torch.diag(L), max=beta).mean()


def grad(fn, Z):
    Zg = Z.detach().clone().requires_grad_(True)
    val = fn(Zg)
    g = torch.autograd.grad(val, Zg, retain_graph=False)[0].detach()
    return val.detach(), g


def reconstruct_lambda(flags, task):
    loss = flags["loss"]
    env = flags.get("env", {})
    lam = float(loss["lambda_bi"] or 2.95)
    mult = 1.0
    unresolved = []
    if str(env.get("GLIA_BH", "0")) == "1":
        unresolved.append("GLIA_BH enabled: runtime _bh.scale not serialized")
    scales = env.get("GLIA_LEBT_LAMBDA_TASK_SCALES", "")
    if scales:
        arr = [float(x) for x in str(scales).split(",") if x.strip()]
        mult *= (arr[task] if 0 <= task < len(arr) else 1.0)
    if str(env.get("GLIA_LEBT_FRAC_MODE", "off")) != "off" and float(env.get("GLIA_LEBT_FRAC_KAPPA", "0") or 0) > 0:
        unresolved.append("frac dose gain enabled: runtime _frac_gain not serialized")
    if str(env.get("GLIA_LEBT_FRAC_MODE", "off")) != "off" and float(env.get("GLIA_LEBT_FRAC_KAPPA", "0") or 0) == 0:
        pass  # dose_schedule returns exactly 1.0 when kappa==0
    angle_on = bool(env.get("GLIA_H6_ANGULAR_SCC", "0") == "1") or float(env.get("GLIA_H6_LAMBDA_PROTO_SEP", "0") or 0) > 0
    if angle_on:
        unresolved.append("angular-SCC branch active: legacy pair formula not applied")
    return {"lambda_base": lam, "lambda_eff": lam * mult if not unresolved else None,
            "multipliers": {"task_scale": mult, "bh_scale": "unresolved" if any("GLIA_BH" in x for x in unresolved) else 1.0,
                            "frac_gain": "unresolved" if any("frac dose" in x for x in unresolved) else 1.0},
            "unresolved": unresolved,
            "pair_branch": "angular_scc" if angle_on else "legacy_pair_preserve"}


def probe_task(bundle, prev_bundle, proto, arm, task):
    meta = {"protocol": proto, "arm": arm, "task": task, "bundle": bundle}
    stats_pre = torch.load(os.path.join(bundle, "stats_pre.pt"), map_location="cpu")
    stats_post = torch.load(os.path.join(bundle, "stats_post.pt"), map_location="cpu")
    router = torch.load(os.path.join(bundle, "router.pt"), map_location="cpu")
    flags = json.load(open(os.path.join(bundle, "loss_flags.json")))
    cur = torch.load(os.path.join(bundle, "probe_current.pt"), map_location="cpu")
    cmeta = json.load(open(os.path.join(bundle, "criterion_meta.json")))
    is_lebt = router.get("kind") == "lebt"
    if cur["x"] is None or (is_lebt and task < 5):
        meta["available"] = False
        meta["reason"] = "no probe or LEBT inactive before task 5"
        return meta

    x = cur["x"].float()
    S = int(cmeta.get("S", 64))
    y_local = cur["y"].long() - int(stats_post["task_offset"][task])
    models = {
        "model": load_state(build_backbone(S), torch.load(os.path.join(bundle, "model_state.pt"), map_location="cpu")),
        "old_model": load_state(build_backbone(S), torch.load(os.path.join(bundle, "old_model_state.pt"), map_location="cpu")),
        "criterion": load_state(CE(int(cmeta["local_C"]), S, torch.device("cpu"), smoothing=0.0),
                                torch.load(os.path.join(bundle, "criterion_state.pt"), map_location="cpu")),
        "distiller": load_state(build_mlp(S), torch.load(os.path.join(bundle, "backbone_distiller_state.pt"), map_location="cpu")),
        "adapter": load_state(build_mlp(S), torch.load(os.path.join(bundle, "backbone_adapter_state.pt"), map_location="cpu")),
    }
    before = state_hashes(models)

    if is_lebt:
        P_D = router["P_D"].float()
        P_A = router["P_A"].float()
    else:
        P_D = P_A = torch.eye(S)
    distiller, adapter = models["distiller"], models["adapter"]

    def D_g(z):
        return z + (distiller(z) - z) @ P_D

    def A_g(z):
        return z + (adapter(z) - z) @ P_A

    with torch.no_grad():
        Z = models["model"](x).detach().clone()
        Z_old = models["old_model"](x).detach().clone()

    # CE, per example
    gC, lossC = [], []
    for i in range(Z.shape[0]):
        zi = Z[i].detach().clone().requires_grad_(True)
        li, _ = models["criterion"](zi.unsqueeze(0), y_local[i].unsqueeze(0))
        gi = torch.autograd.grad(li, zi)[0].detach()
        gC.append(gi); lossC.append(float(li.detach()))
    gC = torch.stack(gC)

    # D new->old, per example
    gD1, loss1 = [], []
    for i in range(Z.shape[0]):
        zi = Z[i].detach().clone().requires_grad_(True)
        li = F.mse_loss(D_g(zi.unsqueeze(0)), Z_old[i].unsqueeze(0))
        gi = torch.autograd.grad(li, zi)[0].detach()
        gD1.append(gi); loss1.append(float(li.detach()))
    gD1 = torch.stack(gD1)

    # L_old2new with REAL detached target: gradient w.r.t Z must be exactly zero
    zi = Z.detach().clone().requires_grad_(True)
    target = zi.detach()
    l2 = F.mse_loss(A_g(Z_old), target)
    if l2.requires_grad:
        g_l2 = torch.autograd.grad(l2, zi, allow_unused=True)[0]
        l2_zero = g_l2 is None or bool((g_l2 == 0).all())
    else:
        l2_zero = True

    # cycle terms with real detach semantics: no direct backbone gradient
    zi = Z.detach().clone().requires_grad_(True)
    A_D = A_g(D_g(zi).detach())
    cyc_new = F.mse_loss(A_D, zi.detach())
    if cyc_new.requires_grad:
        g_cyc_new = torch.autograd.grad(cyc_new, zi, allow_unused=True)[0]
        cyc_new_zero = g_cyc_new is None or bool((g_cyc_new == 0).all())
    else:
        cyc_new_zero = True

    # pair-preserve OLD-space term: couples samples, exact batch gradient
    pair_active = bool(flags["loss"]["pair_preserve"]) and float(flags["loss"]["lambda_pair"] or 0) > 0
    branch = reconstruct_lambda(flags, task)
    lam_pair = float(flags["loss"]["lambda_pair"] or 0)
    pair_metric = "cos"  # source default in _pairwise_geom_loss
    if pair_active and branch["pair_branch"] == "legacy_pair_preserve":
        Zg = Z.detach().clone().requires_grad_(True)
        lp = pairwise_geom(Z_old.detach(), D_g(Zg), metric=pair_metric)
        gpair = torch.autograd.grad(lp, Zg)[0].detach()
        loss_pair = float(lp.detach())
    else:
        gpair = torch.zeros_like(Z)
        loss_pair = 0.0

    # AC: raw exact and jittered fallback, both with alpha applied
    alpha = float(flags["loss"]["alpha"] or 0)
    beta = float(flags["loss"]["beta"] or 1.0)
    try:
        _, gac_raw_all = grad(lambda z: alpha * ac_raw(z, beta), Z)
        ac_raw_ok = True
    except RuntimeError:
        gac_raw_all = None
        ac_raw_ok = False
    _, gac_jit_all = grad(lambda z: alpha * ac_jitter(z, beta), Z)
    gac_used = gac_raw_all if ac_raw_ok else gac_jit_all

    lam_eff = branch["lambda_eff"] if branch["lambda_eff"] is not None else float(flags["loss"]["lambda_bi"])
    gD = lam_eff * gD1 + lam_pair * gpair
    # Batch-loss gradients scale per-example MSE by 1/B; pair term is already batch-level.
    Bsz = int(Z.shape[0])
    gD_batch = lam_eff * (gD1 / Bsz) + lam_pair * gpair
    lossC_all, gC_all = grad(lambda z: models["criterion"](z, y_local)[0], Z)
    # combined exact autograd (with pair batch coupling and AC fallback semantics)
    def total_loss(z):
        ce = models["criterion"](z, y_local)[0]
        d1 = F.mse_loss(D_g(z), Z_old)
        pair = pairwise_geom(Z_old.detach(), D_g(z), metric=pair_metric) if pair_active else 0.0
        ac = ac_raw(z, beta) if ac_raw_ok else ac_jitter(z, beta)
        return ce + lam_eff * d1 + lam_pair * pair + alpha * ac
    tot_loss, gtot = grad(total_loss, Z)
    gsum = gC_all + gD_batch + gac_used
    rel_err = float((gtot - gsum).norm() / max(gtot.norm(), 1e-12))

    meta.update({
        "available": True,
        "shapes": {"z_new": list(Z.shape), "g_C": list(gC.shape), "g_D_new2old": list(gD1.shape),
                   "g_D_pair_old": list(gpair.shape), "g_D": list(gD.shape),
                   "g_D_batch": list(gD_batch.shape), "g_AC": list(gac_used.shape),
                   "g_total": list(gtot.shape)},
        "dtype": str(Z.dtype),
        "losses": {"CE_mean": float(np.mean(lossC)), "D_new2old_mean": float(np.mean(loss1)),
                   "pair_old_batch": loss_pair, "AC_alpha": alpha, "total": float(tot_loss)},
        "coefficients": branch,
        "branch_flags": {"lebt": is_lebt, "pair_preserve": pair_active, "pair_metric": pair_metric,
                         "old2new_target_detached": True, "cycle_terms_direct_zero": True,
                         "ac_raw_ok": ac_raw_ok},
        "validation": {"old2new_grad_zero": l2_zero, "cycle_new_grad_zero": cyc_new_zero,
                       "g_total_vs_sum_relative_error": rel_err,
                       "params_buffers_hash_before": before,
                       "params_buffers_hash_after": state_hashes(models),
                       "tensor_sha256": {"z_new": sha_tensor(Z), "g_C": sha_tensor(gC),
                                         "g_D_new2old": sha_tensor(gD1), "g_D_pair_old": sha_tensor(gpair),
                                         "g_D": sha_tensor(gD), "g_AC": sha_tensor(gac_used),
                                         "g_total": sha_tensor(gtot)}},
        "euclidean_cos_C_D": float(F.cosine_similarity(gC, gD, dim=1).mean()),
        "grad_norm_C": float(gC.norm(dim=1).mean()),
        "grad_norm_D": float(gD.norm(dim=1).mean()),
        "grad_norm_pair": float(gpair.norm(dim=1).mean()),
        "grad_norm_AC": float(gac_used.norm(dim=1).mean()),
        "grad_norm_total": float(gtot.norm()),
    })
    if not ac_raw_ok:
        meta["AC_jitter_note"] = "raw cholesky failed; 1e-3 jitter used; raw gradient unavailable"

    # Fisher matrices in current coordinates (B0 uses the unwrapped D map)
    if True:
        F_post = mahalanobis_predictive_fisher_matrix(
            stats_post["means"].float(), torch.load(os.path.join(bundle, "covs_inverted.pt"), map_location="cpu").float(),
            normalize_features=bool(flags["loss"]["normalize"])).float()
        pinv_old = torch.load(os.path.join(prev_bundle, "covs_inverted.pt"), map_location="cpu").float()
        F_old = mahalanobis_predictive_fisher_matrix(
            stats_pre["means"].float(), pinv_old,
            normalize_features=bool(flags["loss"]["normalize"])).float()
        pulls = []
        for i in range(Z.shape[0]):
            zi = Z[i].detach().clone()
            J = torch.autograd.functional.jacobian(D_g, zi, vectorize=True)
            pulls.append(J.t() @ F_old @ J)
        F_pull = torch.stack(pulls).mean(0)
        meta["fisher"] = {"normalize": bool(flags["loss"]["normalize"]),
                          "F_post_psd_min_eig": float(torch.linalg.eigvalsh(F_post).min()),
                          "F_pull_psd_min_eig": float(torch.linalg.eigvalsh(F_pull).min())}
        for label, FM in (("post", F_post), ("pull", F_pull)):
            def quad(A, B):
                return float(torch.einsum("ni,ij,nj->", A, FM, B) / A.shape[0])
            QC, QD, QCD = quad(gC, gC), quad(gD, gD), quad(gC, gD)
            rho = QCD / (np.sqrt(max(QC, 0) * max(QD, 0)) + 1e-12)
            evals, evecs = torch.linalg.eigh(FM)
            evals = evals.flip(0).numpy().astype(np.float32)
            evecs = evecs.flip(1).numpy().astype(np.float32)
            proj_c = (gC.numpy() @ evecs).T
            proj_d = (gD.numpy() @ evecs).T
            mode_c = proj_c ** 2
            mode_d = proj_d ** 2
            mode_cd = proj_c * proj_d
            meta["fisher"][label] = {
                "Q_C": QC, "Q_D": QD, "Q_CD": QCD, "rho_F": float(rho),
                "Q_total_per_example": quad(gtot, gtot),
                "Q_total_batch": float(torch.einsum("ij,ij->", gtot, gtot @ FM)),
                "eigenvalues": evals.tolist(),
                "eigenvectors": evecs.tolist(),
                "mode_C_mean": mode_c.mean(1).tolist(),
                "mode_D_mean": mode_d.mean(1).tolist(),
                "mode_CD_mean": mode_cd.mean(1).tolist(),
            }
            np.save(os.path.join(OUT_DIR, f"task{task:02d}_F_{label}.npy"), FM.numpy().astype(np.float32))
    np.savez(os.path.join(OUT_DIR, f"task{task:02d}_grads.npz"),
             z_new=Z.numpy().astype(np.float32), g_C=gC.numpy().astype(np.float32),
             g_D_new2old=gD1.numpy().astype(np.float32), g_D_pair_old=gpair.numpy().astype(np.float32),
             g_D=gD.numpy().astype(np.float32), g_D_batch=gD_batch.numpy().astype(np.float32),
             g_AC=gac_used.numpy().astype(np.float32),
             g_total=gtot.numpy().astype(np.float32))
    before_after_ok = meta["validation"]["params_buffers_hash_before"] == meta["validation"]["params_buffers_hash_after"]
    meta["validation"]["params_buffers_unchanged"] = before_after_ok
    if not before_after_ok:
        raise RuntimeError("model/buffer hashes changed during probe")
    return meta


def main():
    global OUT_DIR
    root, proto, arm, seed, OUT_DIR = sys.argv[1:]
    seed = int(seed)
    os.makedirs(OUT_DIR, exist_ok=True)
    dump = os.path.join(root, "tals")
    K = 10 if proto == "P0" else 20
    metas = []
    for t in range(1, K):
        bundle = os.path.join(dump, f"task{t:02d}")
        prev = os.path.join(dump, f"task{t-1:02d}")
        mp = os.path.join(bundle, "manifest.json")
        if not os.path.isfile(mp):
            metas.append({"task": t, "available": False, "reason": "missing manifest"})
            continue
        man = json.load(open(mp))
        if not man.get("complete"):
            metas.append({"task": t, "available": False, "reason": "bundle incomplete", "errors": man["errors"][:3]})
            continue
        try:
            m = probe_task(bundle, prev, proto, arm, t)
            m["bundle_manifest_sha256"] = hashlib.sha256(open(mp, "rb").read()).hexdigest()
        except Exception as exc:
            m = {"task": t, "available": False,
                 "reason": f"{type(exc).__name__}:{exc}",
                 "traceback": traceback.format_exc()[-1200:]}
        metas.append(m)
    json.dump({"root": root, "protocol": proto, "arm": arm, "seed": seed, "tasks": metas},
              open(os.path.join(OUT_DIR, "metadata.json"), "w"), indent=1)
    good = sum(1 for m in metas if m.get("available"))
    print(f"{proto} {arm} s{seed}: {good}/{len(metas)} tasks exact-probed -> {OUT_DIR}")


if __name__ == "__main__":
    main()
