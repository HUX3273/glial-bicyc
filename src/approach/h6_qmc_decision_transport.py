"""Decision-sufficient adapter training for the QMC-GC H6 variant.

The QMC-GC state write transports Gaussian support through A_g and re-fits
class means/covariances, but the adapter is otherwise fitted only by pointwise
feature MSE on CURRENT-task pairs.  This module adds one H6-internal objective
that directly trains the same A_g map against the official normalized
Mahalanobis readout:

  (1) relative old-score preservation on independent QMC support queries;
  (2) old-vs-current separation, ranking old Gaussian queries above current
      task features in the old-class score-energy.

No old images, labels, task ids, task positions, future data, or persistent
feature replay are used.  Old support points are generated from the stored
class Gaussians and discarded in the same step.  Gradients flow through A_g,
the transported support moments, covariance shrinkage/normalization, and the
precision solve; teacher statistics and current backbone features are detached.

The two pieces form one decision-geometry objective.  Its gradient is dosed at
25% of the existing adapter-objective gradient norm, so the new term cannot
silently dominate because its scalar units differ from feature MSE.
"""
from __future__ import annotations

import hashlib
from typing import Iterable

import torch
import torch.nn.functional as F

from .pgq_state import safe_cholesky_pgq


N_CLASS_PER_STEP = 8
N_STATS = 256
N_QUERY = 32
DECISION_GRAD_FRACTION = 0.25


def _official_scores(features: torch.Tensor, means: torch.Tensor,
                     precision: torch.Tensor, normalize: bool) -> torch.Tensor:
    """Higher-is-better scores, exactly matching bicyc.Appr.eval geometry."""
    x = features.float()
    mu = means.float()
    if normalize:
        x = F.normalize(x, p=2, dim=-1)
        mu = F.normalize(mu, p=2, dim=-1)
    delta = x.unsqueeze(1) - mu.unsqueeze(0)
    # One precision matrix per class; keep the operation differentiable.
    q_delta = torch.einsum("csd,qcd->qcs", precision.float(), delta)
    dist = (delta * q_delta).sum(dim=-1)
    return -dist


def _classifier_precision(appr, cov_state: torch.Tensor) -> torch.Tensor:
    """Differentiable mirror of BiCyc's state shrink + classifier shrink/norm.

    This deliberately reproduces the two distinct covariance operations:
    state-write shrinkage (self.shrink), then eval-time shrinkage (3.0), then
    norm_cov iff is_normalization.  It does not call the base @no_grad helpers.
    """
    cov = 0.5 * (cov_state.float() + cov_state.float().transpose(-1, -2))
    dim = int(cov.shape[-1])
    eye = torch.eye(dim, device=cov.device, dtype=cov.dtype).unsqueeze(0)

    # Same first shrink as adapt_distributions: shrink_cov(cov_raw, self.shrink).
    alpha = float(getattr(appr, "shrink", 0.0))
    diag_mean = torch.diagonal(cov, dim1=-2, dim2=-1).mean(dim=-1)
    cov = cov + alpha * diag_mean[:, None, None] * eye + 1e-8 * eye

    if str(getattr(appr, "adaptation_strategy", "full")) == "diag":
        cov = torch.diag_embed(torch.diagonal(cov, dim1=-2, dim2=-1))

    # Same eval-time sequence as train_loop: symmetrize(shrink_cov(cov, 3)).
    cov = 0.5 * (cov + cov.transpose(-1, -2))
    diag_mean = torch.diagonal(cov, dim1=-2, dim2=-1).mean(dim=-1)
    cov = cov + 3.0 * diag_mean[:, None, None] * eye + 1e-8 * eye
    cov = 0.5 * (cov + cov.transpose(-1, -2))

    if bool(getattr(appr, "is_normalization", True)):
        diag = torch.diagonal(cov, dim1=-2, dim2=-1)
        std = torch.sqrt(diag + 1e-12)
        cov = cov / (std.unsqueeze(-1) * std.unsqueeze(-2) + 1e-12)

    precision = torch.linalg.inv(cov)
    if not bool(torch.isfinite(precision).all().item()):
        raise RuntimeError("QMC decision transport produced non-finite classifier precision")
    return precision


def qmc_decision_transport_loss(appr, A_g, old_means: torch.Tensor,
                                old_covs: torch.Tensor, z_new: torch.Tensor,
                                pgq) -> tuple[torch.Tensor | None, dict]:
    """Return the decision-geometry loss for one adapter minibatch.

    Eight old classes are sampled uniformly (or all if fewer exist).  For each
    class, 256 nodes subsampled from the fixed 10,000-node QMC-GC bank estimate
    the transported Gaussian and 32 disjoint bank nodes act as queries.
    Node/class selection uses a private deterministic generator keyed only by
    run seed and a monotonically increasing step counter; it never advances
    the model/data RNG.
    """
    n_old = int(old_means.shape[0])
    if n_old < 2:
        return None, {"enabled": False, "reason": "fewer_than_two_old_classes"}
    if old_means.ndim != 2 or old_covs.shape != (
            n_old, int(old_means.shape[-1]), int(old_means.shape[-1])):
        raise RuntimeError("QMC decision transport received malformed old Gaussian statistics")
    dim = int(old_means.shape[-1])
    if z_new.ndim != 2 or int(z_new.shape[-1]) != dim:
        raise RuntimeError("QMC decision transport received malformed current-task features")
    if pgq is None or str(getattr(pgq, "mode", "")) != "qmc_gaussian_closure":
        raise RuntimeError("QMC-GC decision transport requires qmc_gaussian_closure state")
    n_nodes = N_STATS + N_QUERY
    if int(getattr(pgq, "N", 0)) < n_nodes:
        raise RuntimeError(f"QMC design has fewer than {n_nodes} nodes")
    if getattr(appr, "covs_inverted", None) is None:
        raise RuntimeError("official old-class precision matrices are unavailable")
    if int(getattr(pgq, "S", -1)) != dim:
        raise RuntimeError("QMC design feature dimension does not match old Gaussian dimension")
    if tuple(appr.covs_inverted.shape) != tuple(old_covs.shape):
        raise RuntimeError("official old-class precision shape does not match stored Gaussian state")

    step = int(getattr(appr, "_qds_step", 0))
    appr._qds_step = step + 1
    payload = f"QMC-GC-DS|{int(pgq.run_seed)}|{step}".encode("utf-8")
    seed = int.from_bytes(hashlib.sha256(payload).digest()[:8], "big") % (2**63 - 1)
    generator = torch.Generator(device="cpu")
    generator.manual_seed(seed)
    class_ids = torch.randperm(n_old, generator=generator)[:min(N_CLASS_PER_STEP, n_old)]
    node_ids = torch.randperm(int(pgq.N), generator=generator)[:n_nodes]

    device = old_means.device
    class_ids = class_ids.to(device=device, dtype=torch.long)
    z_design = pgq._Z_on(device).index_select(
        0, node_ids.to(device=device, dtype=torch.long)).float()
    mu_old = old_means.detach().float().index_select(0, class_ids)
    cov_old = old_covs.detach().float().index_select(0, class_ids)
    n_cls = int(class_ids.numel())
    dim = int(mu_old.shape[-1])

    # Generate old Gaussian support without touching global RNG or retaining it.
    x_support = []
    for k in range(n_cls):
        chol, _jitter, _fallback = safe_cholesky_pgq(cov_old[k])
        x_support.append(mu_old[k].unsqueeze(0) + z_design @ chol.transpose(0, 1))
    x_support = torch.stack(x_support, dim=0)  # [M, N_STATS+N_QUERY, D]

    # Different QMC nodes estimate the class moments and serve as score queries.
    x_stats = x_support[:, :N_STATS, :]
    x_query = x_support[:, N_STATS:, :]
    y_all = A_g(torch.cat((x_stats.reshape(-1, dim),
                           x_query.reshape(-1, dim)), dim=0)).float()
    split = n_cls * N_STATS
    y_stats = y_all[:split].reshape(n_cls, N_STATS, dim)
    y_query = y_all[split:].reshape(n_cls, N_QUERY, dim)

    # Differentiable transported moments.  The final readout precision is
    # reconstructed with the same covariance operations as the official path.
    mu_student = y_stats.mean(dim=1)
    centered = y_stats - mu_student.unsqueeze(1)
    cov_student = torch.bmm(centered.transpose(1, 2), centered) / float(N_STATS - 1)
    cov_student = 0.5 * (cov_student + cov_student.transpose(1, 2))
    if str(getattr(appr, "adaptation_strategy", "full")) == "diag":
        cov_student = torch.diag_embed(
            torch.diagonal(cov_student, dim1=-2, dim2=-1))
    precision_student = _classifier_precision(appr, cov_student)

    # Teacher scores use the already-deployed old classifier state; student
    # scores use the same normalized Mahalanobis formula after A_g transport,
    # with moments estimated from the 256-node minibatch support subset.
    mu_teacher = mu_old
    precision_teacher = appr.covs_inverted.detach().float().index_select(0, class_ids)
    xq = x_query.reshape(-1, dim)
    yq = y_query.reshape(-1, dim)
    score_teacher = _official_scores(
        xq, mu_teacher, precision_teacher, bool(appr.is_normalization)).detach()
    score_student = _official_scores(
        yq, mu_student, precision_student, bool(appr.is_normalization))

    # Centering removes query-wise common score offsets.  Normalization by the
    # teacher's own score spread makes the loss invariant to global score units.
    teacher_centered = score_teacher - score_teacher.mean(dim=1, keepdim=True)
    student_centered = score_student - score_student.mean(dim=1, keepdim=True)
    teacher_scale = teacher_centered.detach().square().mean(
        dim=1, keepdim=True).sqrt().clamp_min(1.0)
    loss_relative = ((student_centered - teacher_centered) / teacher_scale).square().mean()

    # Acquisition-side complement: current-task queries should be less
    # compatible with the old Gaussian bank than old Gaussian support queries.
    # This is a pairwise old-vs-new ranking, not a task-ID or label-conditioned
    # rule.  It only updates A_g; z_new is detached from the backbone.
    old_energy = score_student.max(dim=1).values
    score_new = _official_scores(
        z_new.detach().float(), mu_student, precision_student,
        bool(appr.is_normalization))
    new_energy = score_new.max(dim=1).values
    rank_scale = score_teacher.detach().std(unbiased=False).clamp_min(1.0)
    loss_old_new = F.softplus(
        (new_energy.unsqueeze(0) - old_energy.unsqueeze(1)) / rank_scale
    ).mean()

    loss = loss_relative + loss_old_new
    if not bool(torch.isfinite(loss).item()):
        raise RuntimeError("QMC-GC decision transport loss is non-finite")
    meta = {
        "enabled": True,
        "step": step,
        "sampled_old_classes": n_cls,
        "relative_score_loss": loss_relative.detach(),
        "old_new_rank_loss": loss_old_new.detach(),
        "teacher_score_scale": rank_scale.detach(),
    }
    return loss, meta


def backward_with_decision_budget(base_loss: torch.Tensor,
                                  decision_loss: torch.Tensor,
                                  parameters: Iterable[torch.nn.Parameter]) -> dict:
    """Backpropagate base + decision gradients with a scale-free 1:0.25 dose.

    The decision gradient is rescaled to 25% of the existing adapter-objective
    gradient norm before the ordinary H6 gradient clip.  This avoids comparing
    incomparable scalar loss units and prevents a small KL/score loss from
    becoming numerically irrelevant (or an unscaled score loss dominating).
    """
    params = [p for p in parameters if p.requires_grad]
    if not params:
        raise RuntimeError("QMC-GC decision transport has no trainable adapter parameters")
    base_grads = torch.autograd.grad(
        base_loss, params, retain_graph=False, allow_unused=True)
    decision_grads = torch.autograd.grad(
        decision_loss, params, retain_graph=False, allow_unused=True)

    def _norm(grads):
        sq = torch.zeros((), device=params[0].device, dtype=torch.float32)
        for grad in grads:
            if grad is not None:
                sq = sq + grad.detach().float().square().sum()
        return torch.sqrt(sq)

    base_norm = _norm(base_grads)
    decision_norm = _norm(decision_grads)
    if not bool(torch.isfinite(torch.stack((base_norm, decision_norm))).all().item()):
        raise RuntimeError("non-finite gradient norm in QMC-GC decision transport")
    ratio = torch.where(
        (decision_norm > 1e-12) & (base_norm > 1e-12),
        DECISION_GRAD_FRACTION * base_norm / (decision_norm + 1e-12),
        torch.zeros_like(base_norm),
    )
    if not bool(torch.isfinite(ratio).all().item()):
        raise RuntimeError("non-finite decision-gradient dose")

    for parameter, g_base, g_decision in zip(params, base_grads, decision_grads):
        if g_base is None and g_decision is None:
            parameter.grad = None
            continue
        grad = torch.zeros_like(parameter)
        if g_base is not None:
            grad.add_(g_base)
        if g_decision is not None:
            grad.add_(g_decision * ratio)
        parameter.grad = grad

    return {
        "base_grad_norm": base_norm.detach(),
        "decision_grad_norm": decision_norm.detach(),
        "decision_gradient_fraction": torch.where(
            ratio > 0.0, torch.full_like(ratio, DECISION_GRAD_FRACTION),
            torch.zeros_like(ratio)).detach(),
        "decision_gradient_scale": ratio.detach(),
    }
