"""Joint old/new decision training for H6 QMC-GC (R363/R364).

The adapter A_g is the only trainable object.  This module makes its objective
match the classifier that consumes the transported Gaussian state: a single
class-balanced Mahalanobis classifier over (i) all old classes, represented by
ephemeral QMC samples from their stored Gaussians and (ii) all current classes,
represented by exact task-end-style Gaussian statistics from current training
images.  No old images or labels are retained.

The objective replaces R362's local-subset relative-score + old/new energy
ranking surrogate.  It trains old synthetic queries and current real queries
against the same complete old+new class bank.  The adapter gradient is combined
with the original H6 adapter gradient using a base-priority conflict projection:
the added decision gradient is projected away from the base gradient whenever
they conflict, then norm-limited to 25% of the base gradient.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from itertools import compress

import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader

from approach.bicyc import ClassMemoryDataset, ClassDirectoryDataset
from .pgq_state import safe_cholesky_pgq
from .h6_qmc_decision_transport import _classifier_precision, _official_scores


N_STATS = 64
N_OLD_QUERY = 8
N_NEW_QUERY = 8
DECISION_GRAD_FRACTION = 0.25


@dataclass
class CurrentTaskSupport:
    """Current-task Gaussian bank and balanced real query support."""
    means: torch.Tensor
    covs_raw: torch.Tensor
    precision: torch.Tensor
    queries: torch.Tensor
    class_ids: torch.Tensor


def build_current_task_support(appr, trn_loader, val_loader) -> CurrentTaskSupport:
    """Reproduce official create_distributions statistics without mutating state.

    For each label present in the current training dataset, use the same
    deterministic validation transform, original + horizontal-flip features,
    covariance estimator, and class ordering as BiCyc.create_distributions.
    Only a small deterministic balanced query subset is retained for the
    adapter objective; the full class moments use every current training image.
    """
    dataset = trn_loader.dataset
    labels = torch.as_tensor(dataset.labels, dtype=torch.long).cpu()
    class_ids = torch.unique(labels, sorted=True)
    if class_ids.numel() == 0:
        raise RuntimeError("R363 joint decision transport found no current classes")

    transforms = val_loader.dataset.transform
    means, covs_raw, queries = [], [], []
    appr.model.eval()
    # DataLoader iterator construction can consume the process-global CPU RNG
    # even with shuffle=False/num_workers=0. Preserve it (and initialized CUDA
    # RNG streams) so this deterministic statistics pass is behaviorally inert.
    cpu_rng_state = torch.get_rng_state()
    cuda_rng_states = (
        torch.cuda.get_rng_state_all() if torch.cuda.is_initialized() else None
    )
    try:
        with torch.no_grad():
            for class_id in class_ids.tolist():
                mask = (labels == int(class_id)).tolist()
                if isinstance(dataset.images, list):
                    class_images = list(compress(dataset.images, mask))
                    class_dataset = ClassDirectoryDataset(class_images, transforms)
                else:
                    class_images = dataset.images[np.asarray(mask, dtype=bool)]
                    class_dataset = ClassMemoryDataset(class_images, transforms)

                loader = DataLoader(
                    class_dataset, batch_size=128,
                    num_workers=int(getattr(trn_loader, "num_workers", 0)),
                    shuffle=False,
                )
                feature_chunks = []
                for images in loader:
                    images = images.to(appr.device, non_blocking=True)
                    feature_chunks.append(appr.model(images).float())
                    feature_chunks.append(appr.model(torch.flip(images, dims=(3,))).float())
                if not feature_chunks:
                    raise RuntimeError(f"R363 found no images for current class {class_id}")
                features = torch.cat(feature_chunks, dim=0)
                if features.shape[0] < 2:
                    raise RuntimeError(f"R363 needs at least two views for class {class_id}")
                mu = features.mean(dim=0)
                cov = torch.cov(features.T)
                cov = 0.5 * (cov + cov.T)
                if str(getattr(appr, "adaptation_strategy", "full")) == "diag":
                    cov = torch.diag(torch.diagonal(cov))

                qn = min(N_NEW_QUERY, int(features.shape[0]))
                qidx = torch.linspace(
                    0, features.shape[0] - 1, steps=qn,
                    device=features.device,
                ).round().long()
                q = features.index_select(0, qidx)
                if qn < N_NEW_QUERY:
                    q = q.repeat((N_NEW_QUERY + qn - 1) // qn, 1)[:N_NEW_QUERY]
                means.append(mu)
                covs_raw.append(cov)
                queries.append(q)
    finally:
        torch.set_rng_state(cpu_rng_state)
        if cuda_rng_states is not None:
            torch.cuda.set_rng_state_all(cuda_rng_states)

    means_tensor = torch.stack(means).detach()
    covs_tensor = torch.stack(covs_raw).detach()
    with torch.no_grad():
        precision_tensor = _classifier_precision(appr, covs_tensor).detach()
    return CurrentTaskSupport(
        means=means_tensor,
        covs_raw=covs_tensor,
        precision=precision_tensor,
        queries=torch.stack(queries).detach(),
        class_ids=class_ids.to(device=appr.device, dtype=torch.long),
    )


def _map_in_chunks(adapter, x: torch.Tensor, chunk_size: int = 2048) -> torch.Tensor:
    """Bound peak activation memory while retaining gradients through A_g."""
    return torch.cat(
        [adapter(part).float() for part in x.split(chunk_size, dim=0)], dim=0
    )


def _lowrank_old_scores(appr, queries: torch.Tensor, means: torch.Tensor,
                         centered_support: torch.Tensor) -> torch.Tensor:
    """Exact regularized Mahalanobis scores via Woodbury, without D×D inverses.

    The official shrinkage makes the covariance equal to a positive diagonal
    shell plus the rank-(N-1) sample covariance.  Woodbury reduces each class
    inverse from D×D to N×N (N=64 here), while retaining gradients through the
    transported covariance and its precision.
    """
    n_cls, n_support, dim = centered_support.shape
    if n_support < 2:
        raise RuntimeError("R363 needs at least two moment-support nodes")
    cov_diag_raw = centered_support.square().sum(dim=1) / float(n_support - 1)
    diag_mean = cov_diag_raw.mean(dim=-1)
    alpha = float(getattr(appr, "shrink", 0.0))
    eps = 1e-8
    # Exact scalar shell after state-write shrinkage and official eval shrinkage.
    lam = (
        alpha * diag_mean + eps
        + 3.0 * ((1.0 + alpha) * diag_mean + eps)
        + eps
    )
    cov_diag = cov_diag_raw + lam.unsqueeze(-1)

    normalize = bool(getattr(appr, "is_normalization", True))
    x = F.normalize(queries.float(), p=2, dim=-1) if normalize else queries.float()
    mu = F.normalize(means.float(), p=2, dim=-1) if normalize else means.float()
    delta = x.unsqueeze(1) - mu.unsqueeze(0)

    if str(getattr(appr, "adaptation_strategy", "full")) == "diag":
        if normalize:
            dist = delta.square().sum(dim=-1)
        else:
            dist = (delta.square() / cov_diag.unsqueeze(0)).sum(dim=-1)
        return -dist.clamp_min(0.0)

    V = centered_support.float().transpose(1, 2) / math.sqrt(float(n_support - 1))
    eye = torch.eye(n_support, device=V.device, dtype=V.dtype).unsqueeze(0)
    gram = eye + torch.bmm(V.transpose(1, 2), V) / lam[:, None, None]
    gram_inv = torch.linalg.inv(gram)

    if normalize:
        std = torch.sqrt(cov_diag + 1e-12)
        weighted_delta = delta * std.unsqueeze(0)
    else:
        weighted_delta = delta

    base = weighted_delta.square().sum(dim=-1) / lam.unsqueeze(0)
    projected = torch.einsum("cdn,qcd->qcn", V, weighted_delta)
    correction = torch.einsum(
        "qcn,cnm,qcm->qc", projected, gram_inv, projected
    ) / lam.unsqueeze(0).square()
    dist = (base - correction).clamp_min(0.0)
    return -dist



TEMPORAL_LAMBDA = 0.995
TEMPORAL_R = 1.0


def temporal_adjusted_cross_entropy(
    logits: torch.Tensor,
    joint_targets: torch.Tensor,
    stream_targets: torch.Tensor,
    current_class_ids: torch.Tensor,
    n_old: int,
    appr,
    temperature: torch.Tensor | float = 1.0,
) -> tuple[torch.Tensor, dict]:
    """TAL-style negative-supervision calibration for the joint Gaussian bank.

    Only *real current-task labels* update temporal positive support. Synthetic
    QMC old-class queries remain positive examples in the joint CE, but do not
    reset an old class's real-data exposure age. The Q state is aligned to the
    classifier bank: stored old classes first, then sorted current class IDs.
    """
    n_classes = int(logits.shape[1])
    n_new = int(current_class_ids.numel())
    if n_classes != n_old + n_new:
        raise RuntimeError("R364 temporal state/classifier size mismatch")
    if n_classes < 2:
        raise RuntimeError("R364 temporal adjustment requires at least two classes")

    device, dtype = logits.device, logits.dtype
    lam = float(TEMPORAL_LAMBDA)
    q_max = lam / (1.0 - lam)
    q = getattr(appr, "_qjd_temporal_Q", None)
    if q is None:
        # Balanced steady state of the immediately preceding class set.
        # For r=1 and normalized negative counts, Q*/Qmax = 1/(C_old+1).
        q_old = torch.full(
            (n_old,), q_max / float(n_old + 1), device=device, dtype=dtype
        )
        q = torch.cat((q_old, torch.zeros(n_new, device=device, dtype=dtype)))
    else:
        q = q.detach().to(device=device, dtype=dtype).reshape(-1)
        if q.numel() == n_old:
            q = torch.cat((q, torch.zeros(n_new, device=device, dtype=dtype)))
        elif q.numel() != n_classes:
            raise RuntimeError(
                f"R364 temporal Q length {q.numel()} does not match old/new "
                f"class counts {n_old}+{n_new}"
            )

    q_used = q.clamp(min=0.0, max=q_max)
    w = (q_used / q_max).clamp(min=0.0, max=1.0).pow(TEMPORAL_R)
    # Closed-form TAL frequency calibration for r=1 and normalized negatives:
    # x* = 1/(C+1), hence alpha = 1/x* = C+1. At the balanced fixed point,
    # every negative logit receives unit weight and the loss is exactly CE.
    alpha = float(n_classes + 1)
    neg_weight = alpha * w

    temp = torch.as_tensor(temperature, device=device, dtype=dtype).clamp_min(1e-8)
    scaled_logits = logits / temp
    adjusted = scaled_logits + torch.log(neg_weight.clamp_min(1e-12)).unsqueeze(0)
    target_col = joint_targets.reshape(-1, 1)
    target_logits = scaled_logits.gather(1, target_col)
    adjusted = adjusted.scatter(1, target_col, target_logits)
    loss = (torch.logsumexp(adjusted, dim=1) - target_logits.squeeze(1)).mean()

    # Map the real current batch labels to the appended new-class bank. The
    # synthetic old QMC query labels are intentionally excluded from this update.
    stream_targets = stream_targets.to(device=device, dtype=torch.long).reshape(-1)
    current_class_ids = current_class_ids.to(device=device, dtype=torch.long)
    local = torch.searchsorted(current_class_ids, stream_targets)
    if bool((local >= n_new).any().item()):
        raise RuntimeError("R364 stream batch contains a label outside current classes")
    if not bool((current_class_ids.index_select(0, local) == stream_targets).all().item()):
        raise RuntimeError("R364 stream labels do not match current class support")
    bank_stream_targets = n_old + local
    counts = torch.bincount(bank_stream_targets, minlength=n_classes).to(dtype=dtype)
    positive_fraction = counts / float(max(1, bank_stream_targets.numel()))
    negative_fraction = 1.0 - positive_fraction
    q_next = lam * (
        q_used + positive_fraction
        - negative_fraction * w / float(n_classes - 1)
    )
    q_next = q_next.clamp(min=0.0, max=q_max).detach()
    appr._qjd_temporal_Q = q_next

    meta = {
        "temporal_alpha": alpha,
        "temporal_q_min": q_used.min().detach(),
        "temporal_q_max": q_used.max().detach(),
        "temporal_weight_min": neg_weight.min().detach(),
        "temporal_weight_max": neg_weight.max().detach(),
        "temporal_old_weight_mean": neg_weight[:n_old].mean().detach(),
        "temporal_new_weight_mean": neg_weight[n_old:].mean().detach(),
    }
    return loss, meta


def _qmc_cycle_loss(A_g, D_g, old_queries: torch.Tensor,
                    new_queries: torch.Tensor, cycle_state=None) -> torch.Tensor:
    """Bidirectional A/D cycle on old Gaussian and current real query support."""
    old_input = old_queries.reshape(-1, old_queries.shape[-1]).detach()
    new_input = new_queries.reshape(-1, new_queries.shape[-1]).detach()
    old_reconstruction = D_g(_map_in_chunks(A_g, old_input, chunk_size=2048))
    new_reconstruction = _map_in_chunks(A_g, D_g(new_input), chunk_size=2048)
    r_old = old_reconstruction - old_input
    r_new = new_reconstruction - new_input
    if cycle_state is not None:
        U_old, W_old, U_new, W_new = cycle_state
        l_old = (((r_old @ U_old) ** 2) * W_old).mean()
        l_new = (((r_new @ U_new) ** 2) * W_new).mean()
    else:
        # Dimensionless fallback for the pre-router path.
        l_old = F.mse_loss(r_old, torch.zeros_like(r_old))
        l_new = F.mse_loss(r_new, torch.zeros_like(r_new))
    return l_old + l_new


def _safe_old_cholesky(cov: torch.Tensor):
    """Cholesky for ephemeral old-Gaussian support with relative eigenvalue floor.

    The shared QMC helper uses an absolute 1e-6 floor; after several transported
    boundaries an old covariance can become numerically near-singular and that
    floor is too small relative to its largest eigenvalue.  This local fallback
    only affects synthetic support generation, not stored classifier statistics.
    """
    try:
        return safe_cholesky_pgq(cov)
    except RuntimeError:
        c = 0.5 * (cov.detach().float() + cov.detach().float().t())
        ev, V = torch.linalg.eigh(c)
        floor = max(1e-6, 1e-6 * float(ev.abs().max()))
        ev = ev.clamp_min(floor)
        c_spd = (V * ev) @ V.t()
        L = torch.linalg.cholesky(0.5 * (c_spd + c_spd.t()))
        return L, floor, True


def qmc_joint_decision_loss(appr, A_g, old_means: torch.Tensor,
                            old_covs: torch.Tensor,
                            current: CurrentTaskSupport,
                            pgq,
                            stream_targets: torch.Tensor | None = None,
                            D_g=None,
                            cycle_state=None) -> tuple[torch.Tensor | None, dict]:
    """Full old+new class-balanced Mahalanobis CE through the existing A_g.

    R364 can replace vanilla CE's negative terms with TAL temporal weights and
    reapply the frozen D_g/A_g cycle during the post-backbone adapter refit.

    Every old class participates in the classifier bank on every adapter step.
    Per-class QMC support estimates the transported old Gaussian moments; an
    independent QMC slice supplies old-class queries.  Current classes use the
    exact Gaussian statistics of the current task and balanced real feature
    queries.  Both query populations are scored against the same complete
    classifier with the exact normalized-Mahalanobis geometry used at eval.
    """
    n_old = int(old_means.shape[0])
    n_new = int(current.means.shape[0])
    if n_old < 2:
        return None, {"enabled": False, "reason": "fewer_than_two_old_classes"}
    if n_new < 1:
        raise RuntimeError("R363 joint decision transport requires current classes")
    if old_covs.shape != (n_old, old_means.shape[-1], old_means.shape[-1]):
        raise RuntimeError("R363 received malformed old Gaussian state")
    dim = int(old_means.shape[-1])
    if current.means.shape != (n_new, dim):
        raise RuntimeError("R363 current class means have the wrong feature dimension")
    if current.covs_raw.shape != (n_new, dim, dim):
        raise RuntimeError("R363 current class covariances have the wrong shape")
    if current.precision.shape != (n_new, dim, dim):
        raise RuntimeError("R363 current class precision bank has the wrong shape")
    if not bool(torch.isfinite(current.precision).all().item()):
        raise RuntimeError("R363 current class precision bank is non-finite")
    if current.queries.shape != (n_new, N_NEW_QUERY, dim):
        raise RuntimeError("R363 current query support has the wrong shape")
    if pgq is None or str(getattr(pgq, "mode", "")) != "qmc_gaussian_closure":
        raise RuntimeError("R363 requires qmc_gaussian_closure")
    if int(getattr(pgq, "N", 0)) < N_STATS + N_OLD_QUERY:
        raise RuntimeError("R363 QMC bank is too small for disjoint stats/query nodes")
    if int(getattr(pgq, "S", -1)) != dim:
        raise RuntimeError("R363 QMC feature dimension mismatch")

    step = int(getattr(appr, "_qjd_step", 0))
    appr._qjd_step = step + 1
    payload = f"QMC-GC-JD|{int(pgq.run_seed)}|{step}".encode("utf-8")
    seed = int.from_bytes(hashlib.sha256(payload).digest()[:8], "big") % (2**63 - 1)
    generator = torch.Generator(device="cpu")
    generator.manual_seed(seed)
    node_ids = torch.randperm(int(pgq.N), generator=generator)[:N_STATS + N_OLD_QUERY]

    device = old_means.device
    z_design = pgq._Z_on(device).index_select(
        0, node_ids.to(device=device, dtype=torch.long)
    ).float()
    mu_old = old_means.detach().float()
    cov_old = old_covs.detach().float()

    # All old classes are included; no random class-subset approximation.
    x_by_class = []
    for c in range(n_old):
        chol, _jitter, _fallback = _safe_old_cholesky(cov_old[c])
        x_by_class.append(mu_old[c].unsqueeze(0) + z_design @ chol.T)
    x_support = torch.stack(x_by_class, dim=0)
    x_query = x_support[:, N_STATS:, :]

    y_all = _map_in_chunks(
        A_g, x_support.reshape(-1, dim), chunk_size=2048
    ).reshape(n_old, N_STATS + N_OLD_QUERY, dim)
    y_stats = y_all[:, :N_STATS, :]
    y_query = y_all[:, N_STATS:, :]

    mu_old_student = y_stats.mean(dim=1)
    centered = y_stats - mu_old_student.unsqueeze(1)
    # Full old-class covariance inverse is evaluated exactly with Woodbury.
    # The regularized covariance is a scalar diagonal shell plus rank<=63 data.
    old_queries = y_query.reshape(-1, dim)
    new_queries = current.queries.reshape(-1, dim)
    queries = torch.cat((old_queries, new_queries), dim=0)
    logits_old = _lowrank_old_scores(
        appr, queries, mu_old_student, centered
    )
    logits_new = _official_scores(
        queries, current.means.detach().float(),
        current.precision.detach().float(),
        bool(getattr(appr, "is_normalization", True)),
    )
    logits = torch.cat((logits_old, logits_new), dim=1)

    old_targets = torch.arange(n_old, device=device).repeat_interleave(N_OLD_QUERY)
    new_targets = (
        n_old + torch.arange(n_new, device=device)
    ).repeat_interleave(N_NEW_QUERY)
    targets = torch.cat((old_targets, new_targets), dim=0)

    # Dimensionless temperature from the actual all-class score spread.
    temperature = logits.detach().std(dim=1, unbiased=False).median().clamp_min(1.0)
    cfg = getattr(appr, "_h6_cfg", None)
    if bool(getattr(cfg, "use_qmc_temporal_adjustment", False)):
        if stream_targets is None:
            raise RuntimeError("R364 temporal adjustment requires real current-batch labels")
        loss, temporal_meta = temporal_adjusted_cross_entropy(
            logits, targets, stream_targets, current.class_ids, n_old, appr,
            temperature=temperature,
        )
    else:
        loss = F.cross_entropy(logits / temperature, targets)
        temporal_meta = {}
    if not bool(torch.isfinite(loss).item()):
        raise RuntimeError("R363/R364 joint decision loss is non-finite")

    cycle_loss = None
    if bool(getattr(cfg, "use_qmc_adapter_cycle", False)):
        if D_g is None:
            raise RuntimeError("R364 adapter cycle requires the frozen D_g distiller")
        cycle_loss = _qmc_cycle_loss(
            A_g, D_g, x_query, current.queries, cycle_state=cycle_state
        )
        if not bool(torch.isfinite(cycle_loss).item()):
            raise RuntimeError("R364 bidirectional adapter cycle is non-finite")

    with torch.no_grad():
        predictions = logits.argmax(dim=1)
        old_acc = (predictions[:n_old * N_OLD_QUERY] == old_targets).float().mean()
        new_acc = (predictions[n_old * N_OLD_QUERY:] == new_targets).float().mean()
    meta = {
        "enabled": True,
        "step": step,
        "old_classes": n_old,
        "new_classes": n_new,
        "query_count": int(targets.numel()),
        "temperature": temperature.detach(),
        "joint_decision_loss": loss.detach(),
        "old_support_accuracy": old_acc.detach(),
        "new_support_accuracy": new_acc.detach(),
        **temporal_meta,
    }
    if cycle_loss is not None:
        meta["cycle_loss_value"] = cycle_loss.detach()
        meta["_cycle_loss_tensor"] = cycle_loss
    return loss, meta


def backward_with_conflict_projection(base_loss: torch.Tensor,
                                      decision_loss: torch.Tensor,
                                      parameters,
                                      max_fraction: float = DECISION_GRAD_FRACTION) -> dict:
    """Preserve the base-gradient descent direction while adding decision learning.

    If g_b·g_d < 0, replace g_d by its orthogonal projection to g_b's
    orthogonal complement.  Consequently g_b·g_update = ||g_b||^2: the added
    objective cannot cancel the base objective's first-order descent.  The
    projected decision gradient is then norm-limited to max_fraction*||g_b||.
    """
    params = [p for p in parameters if p.requires_grad]
    if not params:
        raise RuntimeError("R363 has no trainable adapter parameters")
    g_base = torch.autograd.grad(
        base_loss, params, retain_graph=False, allow_unused=True
    )
    g_dec = torch.autograd.grad(
        decision_loss, params, retain_graph=False, allow_unused=True
    )

    dot = torch.zeros((), device=params[0].device, dtype=torch.float32)
    base_sq = torch.zeros_like(dot)
    dec_sq = torch.zeros_like(dot)
    for gb, gd in zip(g_base, g_dec):
        if gb is not None:
            b = gb.detach().float()
            base_sq += b.square().sum()
        if gd is not None:
            d = gd.detach().float()
            dec_sq += d.square().sum()
            if gb is not None:
                dot += (b * d).sum()
    if not bool(torch.isfinite(torch.stack((dot, base_sq, dec_sq))).all().item()):
        raise RuntimeError("R363 encountered non-finite gradient geometry")

    conflict = bool((dot < 0).item()) and bool((base_sq > 1e-24).item())
    projection = dot / (base_sq + 1e-24) if conflict else torch.zeros_like(dot)
    projected_sq = torch.zeros_like(dot)
    projected = []
    for gb, gd in zip(g_base, g_dec):
        if gd is None:
            gp = None
        else:
            gp = gd.detach().float().clone()
            if conflict and gb is not None:
                gp = gp - projection * gb.detach().float()
            projected_sq += gp.square().sum()
        projected.append(gp)
    decision_norm = projected_sq.sqrt()
    base_norm = base_sq.sqrt()
    scale = torch.where(
        (decision_norm > 1e-12) & (base_norm > 1e-12),
        float(max_fraction) * base_norm / (decision_norm + 1e-12),
        torch.zeros_like(base_norm),
    )
    if not bool(torch.isfinite(scale).item()):
        raise RuntimeError("R363 decision gradient scale is non-finite")

    for p, gb, gd in zip(params, g_base, projected):
        if gb is None and gd is None:
            p.grad = None
            continue
        grad = torch.zeros_like(p)
        if gb is not None:
            grad.add_(gb)
        if gd is not None:
            grad.add_(gd.to(dtype=grad.dtype) * scale.to(dtype=grad.dtype))
        p.grad = grad

    cosine = dot / (base_sq.sqrt() * dec_sq.sqrt() + 1e-12)
    return {
        "base_grad_norm": base_norm.detach(),
        "decision_grad_norm_raw": dec_sq.sqrt().detach(),
        "decision_grad_norm_projected": decision_norm.detach(),
        "decision_gradient_fraction": torch.where(
            scale > 0, torch.full_like(scale, float(max_fraction)),
            torch.zeros_like(scale),
        ).detach(),
        "gradient_cosine_before_projection": cosine.detach(),
        "gradient_conflict_projected": conflict,
        "decision_gradient_scale": scale.detach(),
    }
