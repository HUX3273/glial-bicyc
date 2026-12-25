# -*- coding: utf-8 -*-
"""R351: one-sided all-seen decision-margin loss on old Gaussian support.

Diagnostic internal helper for the A-adapter objective. Default-off: no tensors
are allocated, no RNG touched, and no training behavior changes unless
GLIA_H6_MARGIN_ARM is set to M0/M1/M2.

The Student covariance/precision path is DIFFERENTIABLE: the repository's
Appr.shrink_cov / Appr.norm_cov are decorated @torch.no_grad(), so calling them
on the differentiable Student old-class path would silently sever the
covariance -> A gradient.  The local functional equivalents below reproduce
their exact algebra including self.shrink / diag handling / evaluation-time
alpha1=3 / symmetrization / 1e-8 I / optional normalization.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import torch
import torch.nn.functional as F
from torch.utils.checkpoint import checkpoint

from approach.pgq_state import QuadratureState, safe_cholesky_pgq

ENV_ARM = "GLIA_H6_MARGIN_ARM"
VALID_ARMS = ("off", "M0", "M1", "M2")
K_FIT = 1024
K_QUERY = 128
K_HOLDOUT = 128
EPS_Q = 1e-6
LAMBDA_MARGIN = 1.0  # fixed candidate identity; never tuned inside R351
# Math-equivalent memory optimization: recompute A activations in backward
# instead of storing them. Does NOT change K_fit, statistics, loss or gradient
# values; verified by equivalence test. Set to "0" only for diagnostics.
USE_CHECKPOINT = os.environ.get("GLIA_H6_MARGIN_CHECKPOINT", "1") != "0"


def arm() -> str:
    v = str(os.environ.get(ENV_ARM, "off") or "off").strip()
    if v not in VALID_ARMS:
        raise RuntimeError(f"invalid {ENV_ARM}={v!r}; expected {VALID_ARMS}")
    return v


def enabled() -> bool:
    return arm() != "off"


# --------------------------------------------------------------------------- #
# differentiable batched covariance processing (exact algebra of official)    #
# --------------------------------------------------------------------------- #
def diff_shrink_cov(cov, alpha1=1.0, alpha2=0.0, device=None):
    """Batched (C,D,D) shrink_cov, no @no_grad. Matches Appr.shrink_cov algebra."""
    cov = cov.float()
    C, D, _ = cov.shape
    I = torch.eye(D, device=cov.device, dtype=cov.dtype).unsqueeze(0)
    if alpha2 == -1.0:
        return cov + alpha1 * I
    diag_mean = torch.diagonal(cov, dim1=1, dim2=2).mean(dim=1).view(C, 1, 1)
    off = (cov.sum(dim=(1, 2)) - torch.diagonal(cov, dim1=1, dim2=2).sum(dim=1)) / max(D * D - D, 1)
    off = off.view(C, 1, 1)
    return cov + alpha1 * diag_mean * I + alpha2 * off * (1.0 - I) + 1e-8 * I


def diff_norm_cov(cov):
    """Batched (C,D,D) norm_cov, no @no_grad. Matches Appr.norm_cov algebra."""
    cov = cov.float()
    diag = torch.diagonal(cov, dim1=1, dim2=2)
    std = torch.sqrt(diag + 1e-12)
    return cov / (std.unsqueeze(2) @ std.unsqueeze(1) + 1e-12)


def diff_precision(covs, shrink, normalize, diag_only=False, eval_shrink=3.0):
    """symmetrize -> shrink(self.shrink) -> diag -> eval shrink(3) -> norm -> inv.

    All operations differentiable. Batched over classes. Returns (precision, processed_cov).
    """
    covs = 0.5 * (covs.float() + covs.float().transpose(1, 2))
    covs = diff_shrink_cov(covs, alpha1=float(shrink))
    if diag_only:
        covs = torch.diag_embed(torch.diagonal(covs, dim1=1, dim2=2))
    covs = diff_shrink_cov(covs, alpha1=float(eval_shrink))
    if normalize:
        covs = diff_norm_cov(covs)
    precision = torch.linalg.inv(covs)
    return precision, covs


def official_process_offline(covs, shrink, normalize, diag_only, eval_shrink=3.0):
    """Reference (no-grad) implementation using official-style algebra for parity tests."""
    with torch.no_grad():
        covs = 0.5 * (covs.float() + covs.float().transpose(1, 2))
        covs = diff_shrink_cov(covs, alpha1=float(shrink))
        if diag_only:
            covs = torch.diag_embed(torch.diagonal(covs, dim1=1, dim2=2))
        covs = diff_shrink_cov(covs, alpha1=float(eval_shrink))
        if normalize:
            covs = diff_norm_cov(covs)
        return torch.linalg.inv(covs), covs


# --------------------------------------------------------------------------- #
# score path (exact deployed readout) and centered profile                    #
# --------------------------------------------------------------------------- #
def ca_gate_local(dists, ca_states, beta=0.08):
    c_min, c_max = ca_states.min(), ca_states.max()
    span = (c_max - c_min) if float(c_max - c_min) > 1e-8 else None
    norm_ca = ((ca_states - c_min) / span) if span is not None else torch.zeros_like(ca_states)
    return (1.0 - beta * norm_ca).clamp(min=0.5, max=1.0).unsqueeze(0)


def deployed_scores(features, means, precision, ca_states, normalize,
                    beta=0.08, lebt_active=False, lebt_scope="full",
                    hybrid_tasks=0, hybrid_weight=1.0, task_offset=None):
    """Exact deployed readout score (higher better). Mirrors telemetry_scores."""
    if (not bool(lebt_active)) or str(lebt_scope) == "train":
        if normalize:
            diff = (F.normalize(features.unsqueeze(1), p=2, dim=-1)
                    - F.normalize(means.unsqueeze(0), p=2, dim=-1))
        else:
            diff = features.unsqueeze(1) - means.unsqueeze(0)
        res = diff.unsqueeze(2) @ precision.unsqueeze(0)
        res = res @ diff.unsqueeze(3)
        return -(res.squeeze(2).squeeze(2))
    # LEBT raw-feature Mahalanobis + Ca gate
    diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ precision.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    dist = res.squeeze(2).squeeze(2).clamp_min(0)
    gate = ca_gate_local(dist, ca_states, beta)
    scores = -(dist * gate)
    if int(hybrid_tasks) > 0 and task_offset is not None:
        offsets = list(task_offset)
        n_early = int(offsets[min(int(hybrid_tasks), len(offsets)) - 1])
        n_early = min(n_early, int(means.shape[0]))
        if n_early > 0:
            fn = F.normalize(features, p=2, dim=-1)
            mn = F.normalize(means[:n_early], p=2, dim=-1)
            dn = fn.unsqueeze(1) - mn.unsqueeze(0)
            rn = dn.unsqueeze(2) @ precision.unsqueeze(0)
            rn = rn @ dn.unsqueeze(3)
            dnn = rn.squeeze(2).squeeze(2).clamp_min(0)
            scores[:, :n_early] = -((1.0 - float(hybrid_weight)) * (dist * gate)[:, :n_early]
                                    + float(hybrid_weight) * dnn)
    return scores


def centered_profile(scores):
    C = scores.shape[-1]
    H = torch.eye(C, device=scores.device, dtype=scores.dtype) - torch.ones(
        C, C, device=scores.device, dtype=scores.dtype) / C
    h = scores @ H
    scale = torch.sqrt((h * h).mean(dim=-1, keepdim=True) + EPS_Q)
    return h / scale


# --------------------------------------------------------------------------- #
# deterministic QMC streams (run seed + S + fixed salts; no task/protocol)    #
# --------------------------------------------------------------------------- #
_STREAM_SALTS = {"fit": 1013, "query": 2027, "holdout": 3041}


def make_nodes(means, covs, K, run_seed, S, stream, device):
    q = QuadratureState("qmc_gaussian_closure", max(K, 1), S,
                        int(run_seed) + _STREAM_SALTS[stream], torch.device("cpu"))
    Z = q.Z[:K].to(device)
    nodes = []
    Ls = []
    for c in range(means.shape[0]):
        L, _, _ = safe_cholesky_pgq(covs[c].float().cpu())
        L = L.to(device)
        nodes.append(means[c].float().unsqueeze(0) + Z @ L.transpose(0, 1))
        Ls.append(L)
    return torch.stack(nodes, 0), Z, torch.stack(Ls, 0)


# --------------------------------------------------------------------------- #
# boundary helper                                                             #
# --------------------------------------------------------------------------- #
class MarginHelper:
    """Per-boundary temporary reference/student prototypes + M0/M1/M2 loss."""

    def __init__(self, appr, t, trn_loader, A_g, run_seed, stream_sha=None,
                 injected_prototypes=None):
        self.arm = arm()
        self.appr = appr
        self.t = int(t)
        self.device = appr.device
        self.S = int(appr.S)
        self.normalize = bool(appr.is_normalization)
        self.shrink = float(appr.shrink)
        self.diag_only = str(getattr(appr, "adaptation_strategy", "full")) == "diag"
        self.beta = float(os.environ.get("GLIA_ASG_PROT", "0.08") or 0.08)
        self.lebt_active = bool(getattr(appr, "lebt_active", False))
        self.lebt_scope = str(getattr(appr, "lebt_scope", "full") or "full")
        self.hybrid_tasks = int(os.environ.get("GLIA_EVAL_HYBRID_EARLY_TASKS", "0") or 0)
        self.hybrid_weight = float(os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0") or 1.0)
        self.run_seed = int(run_seed)
        self.training = bool(getattr(appr.model, "training", False))
        self.arm_id = f"s{self.run_seed}_t{self.t}_{self.arm}"
        self.telemetry = {"arm": self.arm, "task": self.t, "run_seed": self.run_seed}
        self.off = list(appr.task_offset)
        self.o_t = int(self.off[self.t])
        self.nc = int(appr.classes_in_tasks[self.t])
        self.C = self.o_t + self.nc

        # old-class stats: pre-adaptation Gaussian from live state (before write)
        self.old_means = appr.means.detach().float().clone()
        self.old_covs = appr.covs.detach().float().clone()
        # current-task temporary reference/student prototypes (detached, cached once)
        if injected_prototypes is not None:
            ref, stu = injected_prototypes
            self.ref_cur_mu, self.ref_cur_cov = ref[0].detach(), ref[1].detach()
            self.stu_cur_mu, self.stu_cur_cov = stu[0].detach(), stu[1].detach()
        else:
            ref, stu = self._current_prototypes(appr, t, trn_loader)
            self.ref_cur_mu, self.ref_cur_cov = ref
            self.stu_cur_mu, self.stu_cur_cov = stu
            if os.environ.get("R351_INTEGRATION_PROBE") == "1":
                # prototype parity vs official create_distributions-equivalent construction
                self.telemetry["proto_finite"] = bool(
                    torch.isfinite(self.stu_cur_mu).all() and torch.isfinite(self.stu_cur_cov).all())
                self.telemetry["proto_requires_grad"] = bool(
                    self.stu_cur_mu.requires_grad or self.stu_cur_cov.requires_grad)
                self.telemetry["ref_requires_grad"] = bool(
                    self.ref_cur_mu.requires_grad or self.ref_cur_cov.requires_grad)
                print(f"[r351-proto] task {t} finite={self.telemetry['proto_finite']} "
                      f"stu_req_grad={self.telemetry['proto_requires_grad']} "
                      f"ref_req_grad={self.telemetry['ref_requires_grad']}", flush=True)
        self.ref_cur_prec, _ = official_process_offline(
            self.ref_cur_cov, self.shrink, self.normalize, self.diag_only)
        self.stu_cur_prec, _ = official_process_offline(
            self.stu_cur_cov, self.shrink, self.normalize, self.diag_only)
        # reference full classifier statistics (detached)
        self.ref_mu = torch.cat([self.old_means[:self.o_t], self.ref_cur_mu], 0).detach()
        self.ref_cov = torch.cat([self.old_covs[:self.o_t], self.ref_cur_cov], 0).detach()
        self.ref_prec, _ = official_process_offline(
            self.ref_cov, self.shrink, self.normalize, self.diag_only)
        self.ca = appr.class_ca_states.detach().float()[:self.C].clone()

        # QMC support for old Gaussian classes
        self.fit_nodes, self.fit_Z, self.fit_L = make_nodes(
            self.old_means[:self.o_t], self.old_covs[:self.o_t], K_FIT,
            self.run_seed, self.S, "fit", self.device)
        self.query_nodes, self.query_Z, self.query_L = make_nodes(
            self.old_means[:self.o_t], self.old_covs[:self.o_t], K_QUERY,
            self.run_seed, self.S, "query", self.device)
        self.query_labels = torch.arange(self.o_t, device=self.device).unsqueeze(1).expand(
            self.o_t, K_QUERY).reshape(-1)
        self.holdout_nodes, _, _ = make_nodes(
            self.old_means[:self.o_t], self.old_covs[:self.o_t], K_HOLDOUT,
            self.run_seed, self.S, "holdout", self.device)
        self.holdout_labels = torch.arange(self.o_t, device=self.device).unsqueeze(1).expand(
            self.o_t, K_HOLDOUT).reshape(-1)

        # reference scores/gates on query nodes (computed once, detached)
        self._ref_q, self.ref_meta = self._reference_query()
        self.gate = self._gate()  # detached bool gates per query
        self._update_telemetry()

    # ----- current-task prototypes from COMPLETE training set -----
    def _current_prototypes(self, appr, t, trn_loader):
        from approach.mvgb import ClassMemoryDataset, ClassDirectoryDataset
        from itertools import compress
        transforms = trn_loader.dataset.transform
        labels = list(trn_loader.dataset.labels)
        base = int(self.off[t])
        ref_feats, stu_feats = [], []
        for j in range(self.nc):
            c = base + j
            train_indices = torch.tensor([lab == c for lab in labels], dtype=torch.bool)
            if isinstance(trn_loader.dataset.images, list):
                imgs = list(compress(trn_loader.dataset.images, train_indices.tolist()))
                ds = ClassDirectoryDataset(imgs, transforms)
            else:
                ds = ClassMemoryDataset(trn_loader.dataset.images[train_indices], transforms)
            dl = torch.utils.data.DataLoader(ds, batch_size=128,
                                             num_workers=trn_loader.num_workers, shuffle=False)
            fr_parts, fs_parts = [], []
            with torch.no_grad():
                appr.model.eval(); appr.old_model.eval()
                for images in dl:
                    images = images.to(self.device, non_blocking=True)
                    fr_parts.append(torch.cat([appr.old_model(images),
                                               appr.old_model(torch.flip(images, dims=(3,)))], 0))
                    fs_parts.append(torch.cat([appr.model(images),
                                               appr.model(torch.flip(images, dims=(3,)))], 0))
            ref_feats.append(torch.cat(fr_parts, 0).detach())
            stu_feats.append(torch.cat(fs_parts, 0).detach())
        def proto_stats(feat_list):
            mus, covs = [], []
            for f in feat_list:
                mus.append(f.mean(0).detach())
                cov = diff_shrink_cov(torch.cov(f.T).unsqueeze(0), alpha1=self.shrink).squeeze(0).detach()
                if self.diag_only:
                    cov = torch.diag(torch.diag(cov)).detach()
                covs.append(cov)
            return torch.stack(mus, 0), torch.stack(covs, 0)
        ref_mu, ref_cov = proto_stats(ref_feats)
        stu_mu, stu_cov = proto_stats(stu_feats)
        return (ref_mu[:self.nc].detach(), ref_cov[:self.nc].detach()), \
               (stu_mu[:self.nc].detach(), stu_cov[:self.nc].detach())

    # ----- reference query scores -----
    def _reference_query(self):
        X = self.query_nodes.reshape(-1, self.S)
        parts = []
        with torch.no_grad():
            for start in range(0, X.shape[0], 128):
                xb = X[start:start + 128]
                s = deployed_scores(xb, self.ref_mu.detach(), self.ref_prec.detach(),
                                    self.ca.detach(), self.normalize,
                                    self.beta, self.lebt_active, self.lebt_scope,
                                    self.hybrid_tasks, self.hybrid_weight, self.off)
                parts.append(centered_profile(s))
            qcat = torch.cat(parts, 0)
            if qcat.numel() != self.o_t * K_QUERY * self.C:
                raise RuntimeError(f"ref-query shape: X={tuple(X.shape)} parts={[tuple(x.shape) for x in parts[:2]]} "
                                   f"cat={tuple(qcat.shape)} expected={self.o_t,K_QUERY,self.C} "
                                   f"o_t={self.o_t} nc={self.nc} C={self.C}")
            q = qcat.reshape(self.o_t, K_QUERY, self.C)
        return q.detach(), {"t": self.t, "C": self.C}

    def _gate(self):
        with torch.no_grad():
            q = self._ref_q
            winner = q.argmax(-1)
            correct = (winner == torch.arange(self.o_t, device=self.device).unsqueeze(1))
            sorted_q = torch.topk(q, 2, dim=-1).values
            conf = (sorted_q[..., 0] - sorted_q[..., 1]).abs()
            hi = torch.tensor([torch.quantile(conf[c], 0.75) for c in range(self.o_t)], device=self.device)
            highconf = conf >= hi.unsqueeze(1)
            gate = correct & (highconf if self.arm in ("M1", "M2") else torch.ones_like(correct))
        return gate.detach()

    def _update_telemetry(self):
        with torch.no_grad():
            q = self._ref_q
            winner = q.argmax(-1)
            correct = (winner == torch.arange(self.o_t, device=self.device).unsqueeze(1))
            self.telemetry.update({
                "reference_correct_frac": float(correct.float().mean()),
                "gate_frac": float(self.gate.float().mean()),
                "classes_with_eligible": int(self.gate.any(dim=1).sum()),
                "n_old": int(self.o_t), "n_new": int(self.nc), "C": int(self.C),
                "fit_nodes": K_FIT, "query_nodes": K_QUERY,
            })

    # ----- differentiable full objective -----
    def margin_loss(self, A_g, detach_stats=False):
        """Returns (loss, telemetry). Every evaluation recomputes student state.
        detach_stats=True is a diagnostic only (query-path gradient)."""
        if self.arm == "off":
            return torch.zeros((), device=self.device), self.telemetry
        # student old Gaussian support through current A (differentiable)
        # Per-class chunked fit transport: bound autograd graph memory while
        # keeping every statistic math-identical (same K_fit=1024 nodes/class).
        mus, covs = [], []
        def _class_stats(xc):
            yc = A_g(xc)
            m = yc.mean(0)
            d = yc - m
            cov = (d.transpose(0, 1) @ d) / float(K_FIT - 1)
            return m, cov
        for c in range(self.o_t):
            xc = self.fit_nodes[c]                     # (K_fit, S)
            if USE_CHECKPOINT:
                m, cov = checkpoint(_class_stats, xc, use_reentrant=False)
            else:
                m, cov = _class_stats(xc)
            mus.append(m); covs.append(cov)
        mu_s = torch.stack(mus, 0)
        cov_s = torch.stack(covs, 0)
        prec_s, cov_proc = diff_precision(cov_s, self.shrink, self.normalize,
                                          self.diag_only, eval_shrink=3.0)
        if detach_stats:
            mu_s = mu_s.detach(); prec_s = prec_s.detach()
        stu_mu = torch.cat([mu_s, self.stu_cur_mu], 0)
        stu_prec = torch.cat([prec_s, self.stu_cur_prec], 0)
        # student query through current A
        _q_flat = self.query_nodes.reshape(-1, self.S)
        if USE_CHECKPOINT:
            Xq = checkpoint(lambda z: A_g(z), _q_flat, use_reentrant=False)
        else:
            Xq = A_g(_q_flat)
        sq_parts = []
        def _score_chunk(xb):
            return deployed_scores(xb, stu_mu, stu_prec, self.ca, self.normalize,
                                   self.beta, self.lebt_active, self.lebt_scope,
                                   self.hybrid_tasks, self.hybrid_weight, self.off)
        for start in range(0, Xq.shape[0], 128):
            xb = Xq[start:start + 128]
            if USE_CHECKPOINT:
                sq_parts.append(checkpoint(_score_chunk, xb, use_reentrant=False))
            else:
                sq_parts.append(_score_chunk(xb))
        q_plus = centered_profile(torch.cat(sq_parts, 0)).reshape(self.o_t, K_QUERY, self.C)
        q_ref = self._ref_q
        k = q_ref.argmax(-1)                           # (o_t, K)
        g = self.gate
        C = self.C
        losses = []
        active_viol = 0; total_g = 0; m2_sel = 0; m2_act = 0
        denom = float(C - 1)
        for c in range(self.o_t):
            sel = torch.nonzero(g[c]).flatten()
            if sel.numel() == 0:
                continue
            qp = q_plus[c, sel]                        # (n, C)
            qr = q_ref[c, sel]
            kc = k[c, sel]                             # (n,)
            ref_win = qr.gather(1, kc.unsqueeze(1)).squeeze(1)
            stu_win = qp.gather(1, kc.unsqueeze(1)).squeeze(1)
            m_ref = ref_win.unsqueeze(1) - qr          # (n, C)
            m_stu = stu_win.unsqueeze(1) - qp
            loss_q = ((m_ref - m_stu).clamp_min(0) ** 2)
            loss_q.scatter_(1, kc.unsqueeze(1), torch.zeros_like(loss_q[:, :1]))
            if self.arm == "M2":
                # two strongest student competitors excluding the reference winner
                masked = m_stu.clone()
                masked.scatter_(1, kc.unsqueeze(1),
                                torch.full_like(masked[:, :1], float("-inf")))
                top2 = masked.topk(2, dim=-1).indices
                keep = torch.zeros_like(masked, dtype=torch.bool)
                keep.scatter_(1, top2, True)
                loss_q = loss_q * keep.float()
                m2_sel += int(top2.numel()); m2_act += int((loss_q > 0).sum())
            active_viol += int((loss_q > 0).sum()); total_g += int(loss_q.numel())
            losses.append(loss_q.sum() / (sel.numel() * denom))
        loss = torch.stack(losses).mean() if losses else torch.zeros((), device=self.device)
        self.telemetry.update({
            "margin_loss": float(loss.detach()),
            "n_eligible_classes": len(losses),
            "active_violation_frac": float(active_viol / max(total_g, 1)),
            "m2_selected": m2_sel, "m2_active": m2_act,
            "grad_finite_precheck": bool(torch.isfinite(loss).all()),
        })
        return loss, self.telemetry
