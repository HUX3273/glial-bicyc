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

from approach import r358_diag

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

    def __init__(self, u_flat, v_flat, counts, rho, telemetry, diag_stats=None):
        self.u_flat = u_flat          # (P, S)
        self.v_flat = v_flat          # (P, S)
        self.counts = counts          # (C_v,)
        self.offsets = torch.cumsum(counts, 0) - counts
        self.rho = float(rho)
        self.telemetry = telemetry
        self.cv = int(counts.shape[0])
        # R358 pure telemetry: records draws produced by the EXISTING sampling
        # code. It never changes indices returned or the generator state.
        self.diag_stats = diag_stats

    def sample(self, batch_size, generator):
        # valid classes uniform, probes within class uniform with replacement
        cls = torch.randint(0, self.cv, (batch_size,), generator=generator)
        r = torch.rand(batch_size, generator=generator)
        cnt = self.counts[cls]
        j = (r * cnt.float()).long().clamp_max(cnt - 1)
        flat = self.offsets[cls] + j
        if self.diag_stats is not None:
            try:
                cc = np.bincount(cls.detach().cpu().numpy(), minlength=self.cv)
                self.diag_stats["class_counts"] = [
                    int(a + b) for a, b in zip(self.diag_stats["class_counts"], cc.tolist())]
                uniq, reps = np.unique(flat.detach().cpu().numpy(), return_counts=True)
                for u, n in zip(uniq.tolist(), reps.tolist()):
                    k = str(int(u))
                    self.diag_stats["probe_counts"][k] = int(
                        self.diag_stats["probe_counts"].get(k, 0)) + int(n)
                self.diag_stats["draws"] += int(batch_size)
            except Exception:
                pass
        return self.u_flat[flat], self.v_flat[flat]

    def snapshot_diag(self):
        if self.diag_stats is None:
            return {}
        return {
            "N_t": self.diag_stats.get("N_t", 0),
            "C_valid": self.cv,
            "rho": self.rho,
            "counts": self.counts.detach().cpu().tolist(),
            "class_counts": list(self.diag_stats.get("class_counts", [])),
            "probe_counts": dict(self.diag_stats.get("probe_counts", {})),
            "draws": int(self.diag_stats.get("draws", 0)),
        }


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

    # R358 pure telemetry setup (diagnostic-only, default-off).
    diag = r358_diag.enabled()
    protocol = str(os.environ.get(r358_diag.ENV_PROTOCOL, "") or "?")
    head = getattr(appr, "_r358_head", None) if diag else None
    head_mode = bool(head.training) if head is not None else None
    head_req = [p.requires_grad for p in head.parameters()] if head is not None else None
    if head is not None:
        head.eval()
        for p in head.parameters():
            p.requires_grad_(False)
    labels = getattr(dataset, "labels", None)
    task_offset = getattr(appr, "task_offset", None)
    sem_rows_all = []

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
            x_clean = _to_clean_tensor(images, sel, device).detach()
            x = x_clean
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

                if diag:
                    # R358 telemetry A: cross-model semantic consistency.
                    # Read-only; all model/head calls are no_grad + eval mode.
                    b = int(u.shape[0])
                    if geom == GEOM_MAHALANOBIS:
                        d2 = _maha_dist2_batch(u, mu, prec, is_norm)
                    else:
                        zu = F.normalize(u, p=2, dim=-1) if is_norm else u
                        zm = F.normalize(mu, p=2, dim=-1) if is_norm else mu
                        d2 = torch.cdist(zu, zm) ** 2
                    other = d2.clone()
                    other[:, c] = float("inf")
                    old_margin = other.min(dim=1).values - d2[:, c]
                    logits_x = None
                    logits_xp = None
                    if head is not None:
                        logits_x = head(new_model(_normalize(x_clean, device)))
                        logits_xp = head(new_model(_normalize(x, device)))
                    off = int(task_offset[t]) if task_offset is not None else 0
                    pert_norm = (x - x_clean).reshape(b, -1).norm(dim=1)
                    for i in range(b):
                        y_gl = int(labels[sel[i]]) if labels is not None else -1
                        y_loc = y_gl - off
                        mx = None; mxp = None; px = None; pxp = None
                        if logits_x is not None and 0 <= y_loc < logits_x.shape[1]:
                            tmp = logits_x.clone(); tmp[:, y_loc] = -float("inf")
                            mx = logits_x[:, y_loc] - tmp.max(dim=1).values
                            px = logits_x.argmax(dim=1) + off
                            tmp2 = logits_xp.clone(); tmp2[:, y_loc] = -float("inf")
                            mxp = logits_xp[:, y_loc] - tmp2.max(dim=1).values
                            pxp = logits_xp.argmax(dim=1) + off
                        sem_rows_all.append({
                            "protocol": protocol, "task_index": int(t), "old_class": int(c),
                            "current_label": y_gl, "local_label": y_loc,
                            "old_label_offset": off, "head_available": head is not None,
                            "selected": True, "accepted": bool(acc[i]),
                            "old_pred_xprime": int(pred[i]),
                            "new_pred_x": int(px[i]) if px is not None else None,
                            "new_pred_xprime": int(pxp[i]) if pxp is not None else None,
                            "old_margin": float(old_margin[i]),
                            "new_margin_x": float(mx[i]) if mx is not None else None,
                            "new_margin_xprime": float(mxp[i]) if mxp is not None else None,
                            "delta_new_margin": (float(mxp[i] - mx[i]) if mx is not None else None),
                            "perturbation_norm": float(pert_norm[i]),
                            "accepted_class_count": int(n_acc),
                            "valid_class": bool(n_acc >= min_accept),
                        })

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
        if diag:
            r358_diag.sem_records(sem_rows_all)
        print(f"[r353-asp] task {t} geom={geom} C_old={C_old} C_valid={C_v} "
              f"acc={total_accepted}/{total_attempts} rho={rho:.4f} "
              f"gen_sec={telemetry['gen_sec']}", flush=True)
        diag_stats = None
        if diag:
            diag_stats = {"N_t": int(N_t), "draws": 0,
                          "class_counts": [0] * C_v, "probe_counts": {}}
        return ProbeSupport(u_flat, v_flat, counts, rho, telemetry, diag_stats=diag_stats)
    finally:
        # ---- restore encoder modes and requires_grad ----------------------
        for p, r in zip(old_model.parameters(), req_old):
            p.requires_grad_(r)
        for p, r in zip(new_model.parameters(), req_new):
            p.requires_grad_(r)
        old_model.train(modes[0])
        new_model.train(modes[1])
        if head is not None:
            for p, r in zip(head.parameters(), head_req):
                p.requires_grad_(r)
            head.train(head_mode)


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
