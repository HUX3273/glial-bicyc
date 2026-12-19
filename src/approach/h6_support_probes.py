# -*- coding: utf-8 -*-
"""R353-ASP: A-adapter support-pair augmentation with current-data old-class probes.

Default-off. When GLIA_H6_A_SUPPORT_PROBES != "on", enabled() is False and no
code path allocates, computes, or touches RNG.

Design (per R353 taskbook):
  * clean-view current-task training images only (dataset.images);
  * per old class, top-m=32 nearest images in old-model feature space;
  * 3 targeted input-gradient steps (step 25/255) towards the old-class mean;
  * previous-model NCM acceptance (argmin over old-class means == target c);
  * valid class = >= 8 accepted distinct probes among its 32 attempts;
  * class-balanced probe sampling; rho_t = 32*C_v / (N_t + 32*C_v);
  * paired features (u = f^-(N(x)), v = f^+(N(x))) fed to existing A MSE.
"""
from __future__ import annotations

import json
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_A_SUPPORT_PROBES"
ENV_GEOM = "GLIA_H6_ASP_GEOMETRY"
ENV_DIAG = "GLIA_H6_ASP_DIAG_PATH"
GEOM_EUCLIDEAN = "euclidean"
GEOM_MAHALANOBIS = "mahalanobis"

M_PROBES = 32
N_STEPS = 3
STEP = 25.0 / 255.0
MIN_ACCEPT = 8
EPS = 1e-8
CIFAR_MEAN = (0.5071, 0.4867, 0.4408)
CIFAR_STD = (0.2675, 0.2565, 0.2761)


def enabled() -> bool:
    return str(os.environ.get(ENV_FLAG, "off") or "off").strip().lower() == "on"


def geometry() -> str:
    g = str(os.environ.get(ENV_GEOM, GEOM_EUCLIDEAN) or GEOM_EUCLIDEAN).strip().lower()
    if g not in (GEOM_EUCLIDEAN, GEOM_MAHALANOBIS):
        raise RuntimeError(f"invalid {ENV_GEOM}={g!r}")
    return g


def _feat_norm(z, is_normalization):
    """Official readout coordinate map nu(z): L2-normalize if enabled."""
    if is_normalization:
        return F.normalize(z, p=2, dim=-1)
    return z


def _maha_dist2(z, mu, prec, is_normalization):
    """Official per-class squared Mahalanobis distances (N, C).

    d_c^2(z) = (nu(z) - nu(mu_c))^T P_c (nu(z) - nu(mu_c)), P_c = prec[c].
    Matches Appr.eval() exactly when is_normalization matches.
    """
    nz = _feat_norm(z, is_normalization)
    nmu = _feat_norm(mu, is_normalization)
    N, S = nz.shape
    C = nmu.shape[0]
    out = torch.empty((N, C), device=z.device, dtype=z.dtype)
    for c in range(C):
        diff = nz - nmu[c].unsqueeze(0)                    # (N, S)
        # diff @ P_c then row-wise dot
        q = diff @ prec[c]                                  # (N, S)
        out[:, c] = (q * diff).sum(dim=1)
    return out


def _maha_dist2_batch(z, mu, prec, is_normalization):
    """Batched Mahalanobis distances for a small query set z (B, S) -> (B, C)."""
    nz = _feat_norm(z, is_normalization)
    nmu = _feat_norm(mu, is_normalization)
    diff = nz.unsqueeze(1) - nmu.unsqueeze(0)              # (B, C, S)
    q = torch.einsum("bcs,csd->bcd", diff, prec)           # (B, C, S)
    return (q * diff).sum(dim=-1)                          # (B, C)


def _ncm_predict_maha(u, mu, prec, is_normalization):
    return _maha_dist2_batch(u, mu, prec, is_normalization).argmin(dim=1)


def _targeted_steps_maha(x, mu_c, P_c, old_model, device, steps=N_STEPS,
                         is_normalization=True):
    """Targeted input-gradient steps minimizing 0.5 * d_c^2(f^-(N(x)))."""
    x = x.detach().requires_grad_(True)
    mu_c = mu_c.view(1, -1)
    nmu = _feat_norm(mu_c, is_normalization)
    for _ in range(steps):
        nx = _normalize(x, device)
        feat = old_model(nx)
        nf = _feat_norm(feat, is_normalization)
        diff = nf - nmu
        q = diff @ P_c
        per_img = 0.5 * (q * diff).sum(dim=1)
        grad = torch.autograd.grad(per_img.sum(), x)[0]
        gn = grad.flatten(1).norm(dim=1).view(-1, 1, 1, 1).clamp_min(EPS)
        x = (x - STEP * grad / gn).clamp(0.0, 1.0).detach().requires_grad_(True)
    return x.detach()


def _to_clean_tensor(images, indices, device):
    """Deterministic clean-view tensor (B,3,32,32) in [0,1], no augmentation."""
    idx = list(indices)
    if isinstance(images, torch.Tensor):
        arr = images[idx].detach().cpu().float()
        if arr.max() > 1.5:
            arr = arr / 255.0
        x = arr.permute(0, 3, 1, 2).contiguous() if arr.ndim == 4 and arr.shape[-1] == 3 else arr
        return x.to(device)
    if isinstance(images, np.ndarray):
        arr = np.asarray(images[idx])
        x = torch.from_numpy(np.ascontiguousarray(arr)).permute(0, 3, 1, 2).float() / 255.0
        return x.to(device)
    # list of paths
    from PIL import Image
    buf = []
    for i in idx:
        im = Image.open(images[i]).convert("RGB")
        buf.append(np.asarray(im))
    arr = np.stack(buf, 0)
    x = torch.from_numpy(np.ascontiguousarray(arr)).permute(0, 3, 1, 2).float() / 255.0
    return x.to(device)


def _normalize(x, device):
    mean = torch.tensor(CIFAR_MEAN, device=device, dtype=x.dtype).view(1, 3, 1, 1)
    std = torch.tensor(CIFAR_STD, device=device, dtype=x.dtype).view(1, 3, 1, 1)
    return (x - mean) / std


def _stable_topk(dist, m):
    """Indices of the m smallest values with stable index tie-break."""
    d = dist.detach().cpu().numpy()
    order = np.lexsort((np.arange(d.shape[0]), d))
    return order[:m].tolist()


def _ncm_predict(u, mu):
    """Nearest-class-mean prediction using previous-model features and old means."""
    mu_norm2 = (mu * mu).sum(dim=1)
    d = (u * u).sum(dim=1, keepdim=True) + mu_norm2.unsqueeze(0) - 2.0 * (u @ mu.t())
    return d.argmin(dim=1)


def _targeted_steps(x, mu_c, old_model, device, steps=N_STEPS):
    """Run `steps` targeted input-gradient steps from x (B,3,32,32) in [0,1]."""
    x = x.detach().requires_grad_(True)
    for _ in range(steps):
        nx = _normalize(x, device)
        feat = old_model(nx)
        per_img = 0.5 * ((feat - mu_c) ** 2).sum(dim=1)
        grad = torch.autograd.grad(per_img.sum(), x)[0]
        gn = grad.flatten(1).norm(dim=1).view(-1, 1, 1, 1).clamp_min(EPS)
        x = (x - STEP * grad / gn).clamp(0.0, 1.0).detach().requires_grad_(True)
    return x.detach()


class ProbeSupport:
    """Class-balanced probe pool for one task boundary."""

    def __init__(self, u_flat, v_flat, counts, rho, telemetry):
        self.u_flat = u_flat          # (P, S)
        self.v_flat = v_flat          # (P, S)
        self.counts = counts          # (C_v,)
        self.offsets = torch.cumsum(counts, 0) - counts
        self.rho = float(rho)
        self.telemetry = telemetry
        self.cv = int(counts.shape[0])

    def sample(self, batch_size, generator):
        # valid classes uniform, probes within class uniform with replacement
        cls = torch.randint(0, self.cv, (batch_size,), generator=generator)
        r = torch.rand(batch_size, generator=generator)
        cnt = self.counts[cls]
        j = (r * cnt.float()).long().clamp_max(cnt - 1)
        flat = self.offsets[cls] + j
        return self.u_flat[flat], self.v_flat[flat]


def build_probe_support(appr, t, trn_loader, old_means, device,
                        m=M_PROBES, steps=N_STEPS, min_accept=MIN_ACCEPT,
                        run_seed=0, geom=None):
    """Generate class-balanced probe support once per boundary.

    Returns ProbeSupport, or None if there are no old classes.
    Raises RuntimeError("PROBE_SUPPORT_EMPTY") if old classes exist but no
    class has a valid probe.
    """
    dataset = trn_loader.dataset
    images = dataset.images
    N_t = len(images)
    C_old = int(old_means.shape[0])
    if C_old <= 0:
        return None

    old_model = appr.old_model
    new_model = appr.model
    S = int(appr.S)
    geom = geometry() if geom is None else geom
    is_norm = bool(getattr(appr, "is_normalization", True))
    prec = None
    if geom == GEOM_MAHALANOBIS:
        prec = getattr(appr, "covs_inverted", None)
        if prec is None or int(prec.shape[0]) != C_old:
            raise RuntimeError(
                f"RAPG requires old-class covs_inverted of shape ({C_old},S,S), "
                f"got {None if prec is None else tuple(prec.shape)}")
        prec = prec.detach().to(device).float()

    # ---- preserve encoder state / modes / requires_grad -------------------
    modes = (old_model.training, new_model.training)
    req_old = [p.requires_grad for p in old_model.parameters()]
    req_new = [p.requires_grad for p in new_model.parameters()]
    old_model.eval()
    new_model.eval()
    for p in old_model.parameters():
        p.requires_grad_(False)
    for p in new_model.parameters():
        p.requires_grad_(False)

    t0 = time.time()
    try:
        # 1) clean-view old-model features for all current-task images
        z_old = torch.empty((N_t, S), device=device)
        with torch.no_grad():
            for start in range(0, N_t, 256):
                end = min(start + 256, N_t)
                idx = list(range(start, end))
                x = _to_clean_tensor(images, idx, device)
                nx = _normalize(x, device)
                z_old[start:end] = old_model(nx)

        mu = old_means.to(device).float()  # (C_old, S)
        if geom == GEOM_MAHALANOBIS:
            # selection distance: official Mahalanobis d_c^2 for all images
            dist_mat = _maha_dist2(z_old, mu, prec, is_norm)     # (N_t, C_old)
        else:
            mu_norm2 = (mu * mu).sum(dim=1)
            z_norm2 = (z_old * z_old).sum(dim=1)

        probes_u, probes_v, accepted_counts, valid_classes = [], [], [], []
        total_attempts = 0
        total_accepted = 0

        for c in range(C_old):
            # squared distances of all current images to mu_c
            if geom == GEOM_MAHALANOBIS:
                dist = dist_mat[:, c]
            else:
                dist = z_norm2 + mu_norm2[c] - 2.0 * (z_old @ mu[c])
            sel = _stable_topk(dist, m)
            total_attempts += len(sel)

            # 2) targeted input-gradient steps (3 iterations)
            x = _to_clean_tensor(images, sel, device).detach()
            mu_c = mu[c].view(1, S)
            if geom == GEOM_MAHALANOBIS:
                x = _targeted_steps_maha(x, mu_c, prec[c], old_model, device,
                                         steps=steps, is_normalization=is_norm)
            else:
                x = _targeted_steps(x, mu_c, old_model, device, steps=steps)

            with torch.no_grad():
                nx = _normalize(x, device)
                u = old_model(nx)                                  # (b, S)
                # 3) NCM acceptance using previous model + stored old means
                if geom == GEOM_MAHALANOBIS:
                    pred = _ncm_predict_maha(u, mu, prec, is_norm)
                else:
                    pred = _ncm_predict(u, mu)
                acc = (pred == c)
                n_acc = int(acc.sum().item())
                accepted_counts.append(n_acc)
                total_accepted += n_acc
                if n_acc >= min_accept:
                    v = new_model(nx)[acc]
                    probes_u.append(u[acc].detach())
                    probes_v.append(v.detach())
                    valid_classes.append(c)

        if not valid_classes:
            raise RuntimeError("PROBE_SUPPORT_EMPTY")

        u_flat = torch.cat(probes_u, 0).detach()
        v_flat = torch.cat(probes_v, 0).detach()
        counts = torch.tensor([int(p.shape[0]) for p in probes_u], dtype=torch.long)
        C_v = len(valid_classes)
        M_t = m * C_v
        rho = M_t / float(N_t + M_t)

        telemetry = {
            "task": int(t), "N_t": int(N_t), "C_old": int(C_old),
            "C_valid": int(C_v), "attempts": int(total_attempts),
            "accepted": int(total_accepted), "accepted_per_class": accepted_counts,
            "rho": float(rho), "gen_sec": round(time.time() - t0, 2),
            "geometry": geom,
        }
        _emit_diag(telemetry)
        print(f"[r353-asp] task {t} geom={geom} C_old={C_old} C_valid={C_v} "
              f"acc={total_accepted}/{total_attempts} rho={rho:.4f} "
              f"gen_sec={telemetry['gen_sec']}", flush=True)
        return ProbeSupport(u_flat, v_flat, counts, rho, telemetry)
    finally:
        # ---- restore encoder modes and requires_grad ----------------------
        for p, r in zip(old_model.parameters(), req_old):
            p.requires_grad_(r)
        for p, r in zip(new_model.parameters(), req_new):
            p.requires_grad_(r)
        old_model.train(modes[0])
        new_model.train(modes[1])


def _emit_diag(rec):
    path = os.environ.get(ENV_DIAG, "")
    if not path:
        return
    try:
        d = os.path.dirname(os.path.abspath(path))
        if d:
            os.makedirs(d, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    except Exception:
        pass


def make_generator(run_seed, t):
    g = torch.Generator()
    g.manual_seed(int(run_seed) * 100003 + int(t) * 7919 + 17)
    return g
