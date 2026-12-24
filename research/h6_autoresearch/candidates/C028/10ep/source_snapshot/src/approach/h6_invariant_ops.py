# -*- coding: utf-8 -*-
"""
src/approach/h6_invariant_ops.py
Brain Reference Implementation: Protocol-/Task-Invariant Native Mathematical Operators for H6-RESET.

设计原则：
1. 严格内生于 H6 (BiCyc + LEBT + APG) 现有张量流，不引入任何外部微调阶段、辅助解码器或样本回放缓冲；
2. 全部谱分解与协方差求逆强制在 fp32 下执行，兼容 RTX 2080 Ti AMP/fp16 训练；
3. 支持按 Candidate 配置独立开启单个组件（严格单因素归因），或正交组合多个组件。

Note (Executor): this file is transcribed verbatim from the Research Brain directive CYCLE-01-FULL-EXECUTION.
All switches default to OFF.  Nothing here is wired into the training path yet; the wiring and the
bit-identity smoke test are Stage 0 deliverables tracked separately.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F


@dataclass
class H6InvariantConfig:
    """跨协议 H6 原生机制配置（默认全 False 时严格退化为原始 FROZEN_H6_EFF 行为）。"""

    # Domain V & VI: 连续状态门控与漂移积分刷新（消除 task_id 与定长 task_scales 硬编码）
    use_continuous_gate: bool = False
    pr_ref: float = 24.0
    seen_classes_ref: float = 50.0
    gate_theta_lebt: float = 0.55
    gate_theta_apg: float = 0.65
    gate_temperature: float = 0.08

    use_drift_refresh: bool = False
    drift_refresh_threshold: float = 2.5
    min_refresh_steps: int = 20
    max_refresh_steps: int = 500

    # Domain I: 判别谱路由与 Participation Ratio 自适应秩
    spectral_basis_mode: str = "raw_svd"
    sb_within_alpha: float = 0.10
    # C007 (LEBT basis geometry): within-class-regularized Fisher geometry of the
    # stored class centres.  Relative regularization keeps the operator scale-free
    # across feature norms/budgets; `cover` selects the discriminative subspace by
    # cumulative energy instead of the raw-scatter participation ratio.
    fisher_reg_rel: float = 0.05
    fisher_cover: float = 0.90
    use_adaptive_rank: bool = False
    min_rank: int = 2
    max_rank: int = 16
    use_soft_spectral_mask: bool = False
    soft_mask_gamma: float = 2.0

    # Domain II & VI: 双向损失尺度归一化、白化近等距与算子正交稳态
    use_bi_scale_norm: bool = False
    n_classes_ref: int = 10
    bi_entropy_exp: float = 0.5
    bi_stock_exp: float = 0.5
    lambda_isometry: float = 0.0
    lambda_homeostasis: float = 0.0

    # Domain III: 协方差多跳收缩与角度结构一致性 + 旧原型边际排斥
    use_cov_shrinkage: bool = False
    cov_shrink_base: float = 0.05
    cov_shrink_hop_rate: float = 0.08
    lambda_cov_logdet: float = 0.0
    use_angular_scc: bool = False
    lambda_proto_sep: float = 0.0
    proto_sep_margin: float = 0.25

    # Domain IV: APG / Bayes 近因偏差温度校准与自适应邻域
    use_adaptive_old_k: bool = False
    old_k_ratio: float = 0.25
    old_k_min: int = 2
    old_k_max: int = 24
    use_bayes_temp_calib: bool = False
    bayes_temp_eta: float = 0.15
    use_entropy_fusion: bool = False

    # C018: measure the D-direction (new -> old) distillation error in the
    # predictive-Fisher metric of the official Bayes readout instead of the
    # Euclidean metric.  Appended last to preserve positional dataclass layout.
    use_readout_metric_transport: bool = False

    # C019: disable the APG plastic-channel feature-gradient preconditioner
    # (the routing operator P on the CE + anti-collapse gradient channel).
    # LEBT routing, transport, adapters, losses and readout stay untouched.
    disable_apg_routing: bool = False

    # C020: replace the D-direction (new -> old) coordinate-regression target
    # of the LEBT distillation with the OLD-CLASS READOUT POSTERIOR: the loss
    # is a KL divergence between the official readout's softmax over the stored
    # old-class Mahalanobis scores evaluated on z_old (teacher) and on D(z_new).
    # Decision-preserving instead of coordinate-preserving.  Uses only the
    # statistics the readout already stores; appended last for layout stability.
    use_posterior_transport: bool = False

    # C021: dose-matched posterior transport.  C020's KL is measured in nats
    # (~0.016) while the coordinate MSE it replaced is ~0.76-1.28, so at the
    # frozen lambda_bi the D-direction protection collapsed ~50x.  C021 keeps
    # the same posterior target but scales it by the running ratio of the two
    # objectives (both detached EMAs, loss units only), restoring the dose the
    # frozen MSE would have had.  Depends only on running loss magnitudes.
    posterior_transport_dose_matched: bool = False

    # C022: angular D-anchor.  The official readout consumes L2-normalised
    # features only (bicyc.eval, is_normalization path); the frozen LEBT anchor
    # L_new2old = E||D(z_new) - z_old||^2 still spends capacity on the radial
    # scale the readout discards.  C022 measures that one term in the geometry
    # the readout actually uses: E||normalize(D(z_new)) - normalize(z_old)||^2.
    use_angular_transport_target: bool = False

    # C023: dose-matched angular anchor.  C022's angular chord loss is ~1/9-1/11
    # of the coordinate MSE it replaced (probe c022_ang vs c022_mse_ref), so at
    # the frozen lambda_bi it also reduced the anchor dose.  C023 keeps the same
    # angular geometry and rescales it by the running ratio of the two objectives
    # (detached EMAs, loss units only) so geometry and dose are separated.
    angular_transport_dose_matched: bool = False

    # R341: persistent Gaussian quadrature state (PGQ) and its matched QMC-GC
    # control.  "off" keeps the frozen H6 path untouched.  "persistent" stores a
    # fixed deterministic quadrature cloud per old class and transports it
    # without re-Gaussianising; "qmc_gaussian_closure" regenerates the same
    # quadrature design from the stored Gaussian at every boundary (control).
    # Appended last to preserve positional dataclass layout.
    quadrature_state_mode: str = "off"

    # C009 (direction F, source-grounded): gate APG old-class gradient
    # suppression by the readout-relevant loss of old-class Fisher separability
    # induced by the A-map, r = tr(S_b)/(tr(S_b)+tr(S_w)),
    # loss = clip(1 - r'/r, 0, 1).  Because loss in [0,1], the exposure gain
    # g = 1/(1+c*loss) has a natural positive floor (0.5 at c=1) and does not
    # collapse on long chains the way C008's raw-displacement drift did.
    use_amap_separability_apg: bool = False
    amap_separability_scale: float = 1.0

    # C014 (repairs C013's inert dispatch): make APG refresh state-aware with
    # a per-direction historical-support confidence.  For each old-class
    # Fisher basis direction q_j, c_j = b_j/(b_j+w_j) is its stored old-class
    # separation relative to within-class spread.  Confident directions stay
    # protected in both the APG free-gain channel and P_old; uncertain
    # directions release plasticity.  Off by default -> parent path untouched.
    use_apg_support_refresh: bool = False

    # C028: after the ordinary QMC pushforward, project each old-class cloud
    # toward inverse consistency with the FROZEN routed D map.  This changes
    # only the Gaussian state closure, never adapter/backbone training.
    use_inverse_consistent_qmc: bool = False


# ==============================================================================
# 基础数值稳健工具函数（强制 fp32 防混合精度下 linalg 崩溃）
# ==============================================================================

def inverse_consistent_qmc_cloud(samples_old, samples_new, distiller,
                                 basis=None, weights=None, max_backtracks=6):
    """One accepted linearised Gauss--Newton step on an old-class QMC cloud.

    ``distiller`` is the already trained routed D map (new -> old).  With
    ``B = basis * sqrt(weights)`` as columns, the existing old-cycle residual
    is R(Y) = (D(Y)-X) B.  At Y0=A(X), let J be the Jacobian of D(Y)B and
    g=J^T R.  The linearised residual along Y0-eta*g is R-eta*h, h=J*g, so
    eta=(g^T g)/(h^T h) is its exact one-dimensional minimiser.  Nonlinear
    proposals are accepted only when the actual residual strictly decreases;
    otherwise deterministic backtracking and finally the parent cloud are
    used.  No model parameter is updated and no persistent sample is added.

    Returns ``(cloud, record)``.  The record contains real per-class residual
    and acceptance telemetry for the official PGQ/LEBT diagnostics.
    """
    x = samples_old.detach()
    y0 = samples_new.detach()
    if x.ndim != 2 or y0.ndim != 2 or x.shape != y0.shape:
        raise ValueError(f"C028 cloud shape mismatch: {tuple(x.shape)} vs {tuple(y0.shape)}")
    if not (torch.isfinite(x).all() and torch.isfinite(y0).all()):
        raise RuntimeError("C028 inverse QMC requires finite input clouds")
    if basis is None:
        B = torch.eye(x.shape[1], device=x.device, dtype=x.dtype)
    else:
        B = torch.as_tensor(basis, device=x.device, dtype=x.dtype).detach()
        if B.shape != (x.shape[1], x.shape[1]):
            raise ValueError("C028 cycle basis has incompatible shape")
        if weights is not None:
            w = torch.as_tensor(weights, device=x.device, dtype=x.dtype).detach().reshape(-1)
            if w.numel() != B.shape[1] or not torch.isfinite(w).all() or bool((w < 0).any()):
                raise ValueError("C028 cycle weights must be finite, nonnegative and S-dimensional")
            B = B * w.clamp_min(0).sqrt().unsqueeze(0)
    record = {
        "enabled": 1, "calls": 1, "accepted": 0, "rejected": 0,
        "zero_residual": 0, "backtracks": 0, "step": 0.0,
        "initial_mse": 0.0, "final_mse": 0.0,
        "relative_decrease": 0.0, "correction_rms": 0.0,
    }
    with torch.enable_grad():
        y = y0.clone().requires_grad_(True)
        mapped = distiller(y) @ B
        target = x @ B
        residual = mapped - target
        initial = residual.float().pow(2).mean()
        initial_value = float(initial.detach())
        record["initial_mse"] = initial_value
        record["final_mse"] = initial_value
        if not math.isfinite(initial_value):
            raise RuntimeError("C028 inverse QMC produced a non-finite residual")
        if initial_value <= 0.0:
            record["zero_residual"] = 1
            return y0, record
        grad = torch.autograd.grad(
            mapped, y, grad_outputs=residual, retain_graph=False, create_graph=False)[0]
        grad_sq = float(grad.detach().float().pow(2).sum())
        if not math.isfinite(grad_sq) or grad_sq <= 0.0:
            record["rejected"] = 1
            return y0, record
        # Forward-over-reverse gives h=J*g without materialising an (N*S)^2
        # Jacobian.  It is a function of the cloud only; D's parameters remain
        # fixed and receive no gradient or optimizer update.
        _, tangent = torch.autograd.functional.jvp(
            lambda q: distiller(q) @ B, (y,), (grad,), create_graph=False, strict=False)
        tangent_sq = float(tangent.detach().float().pow(2).sum())
        if not math.isfinite(tangent_sq) or tangent_sq <= 0.0:
            record["rejected"] = 1
            return y0, record
        step = grad_sq / tangent_sq
        if not math.isfinite(step) or step <= 0.0:
            record["rejected"] = 1
            return y0, record

    # The exact linearised step can overshoot a nonlinear D.  Acceptance uses
    # the true objective, not its Taylor approximation; no empirical accuracy
    # threshold or protocol/task signal enters this numerical safeguard.
    for backtracks in range(int(max_backtracks) + 1):
        proposal = (y0 - step * grad).detach()
        with torch.no_grad():
            proposal_residual = (distiller(proposal) @ B) - (x @ B)
            final = proposal_residual.float().pow(2).mean()
        final_value = float(final)
        if math.isfinite(final_value) and final_value < initial_value:
            record.update({
                "accepted": 1, "backtracks": int(backtracks), "step": float(step),
                "final_mse": final_value,
                "relative_decrease": float((initial_value - final_value) / initial_value),
                "correction_rms": float((proposal - y0).float().pow(2).mean().sqrt()),
            })
            return proposal, record
        step *= 0.5
    record["rejected"] = 1
    return y0, record


def apg_support_confidence(old_means, old_covs, basis):
    """Per-direction Fisher confidence of stored old-class support.

    ``basis`` has orthonormal columns q_j.  With stored old-class means mu_c
    and covariances Sigma_c,

        b_j = (1/C) sum_c (q_j^T (mu_c - mu_bar))^2
        w_j = (1/C) sum_c q_j^T Sigma_c q_j
        c_j = b_j / (b_j + w_j + eps) in [0, 1].

    All three inputs are co-located on the stored-statistics device before
    multiplication, because the basis arrives from NumPy while the stored
    means/covs live on the training device.  A direction with between-class
    separation large relative to historical within-class spread gets c_j near
    1 (well determined, should stay protected); a direction dominated by
    spread gets c_j near 0 (released).  Degenerate or non-finite inputs return
    an empty tensor so callers can fail closed.
    """
    with torch.no_grad():
        om = torch.as_tensor(old_means, dtype=torch.float32)
        device = om.device
        oc = torch.as_tensor(old_covs, dtype=torch.float32, device=device)
        q = torch.as_tensor(basis, dtype=torch.float32, device=device)
        if q.ndim != 2 or om.ndim != 2 or om.shape[0] == 0 or om.shape[1] != q.shape[0]:
            return torch.zeros(0, dtype=torch.float32, device=device)
        if oc.ndim != 3 or oc.shape[0] != om.shape[0] or oc.shape[1:] != (om.shape[1], om.shape[1]):
            return torch.zeros(0, dtype=torch.float32, device=device)
        if q.shape[1] == 0:
            return torch.zeros(0, dtype=torch.float32, device=device)
        if not (torch.isfinite(om).all() and torch.isfinite(oc).all() and torch.isfinite(q).all()):
            return torch.zeros(0, dtype=torch.float32, device=device)
        q = q / q.norm(dim=0, keepdim=True).clamp_min(1e-12)
        centered = om - om.mean(dim=0, keepdim=True)
        between = ((centered @ q) ** 2).mean(dim=0)
        cov_sym = 0.5 * (oc + oc.transpose(-1, -2))
        within_all = torch.einsum("sa,cst,ta->ca", q, cov_sym, q)
        within = within_all.mean(dim=0).clamp_min(0.0)
        conf = between / (between + within + 1e-8)
        conf = torch.nan_to_num(conf, nan=0.0, posinf=0.0, neginf=0.0).clamp(0.0, 1.0)
        return conf


def apg_pold_protection_weights(confidence):
    """Relative-confidence calibration for the old-class projector (C015).

    C014 used the absolute directional Fisher ratio c_j = b_j/(b_j+w_j)
    directly as the P_old multiplier.  On stored 64-D Gaussians the
    within-class spread dominates, so c_j is systematically small (observed
    means 0.15--0.19 after the early tasks in C014) even though its ordering
    across directions is informative.  Multiplying P_old by that absolute
    ratio therefore collapses the total old-direction protection budget by
    roughly fivefold.  C015 keeps the same relative ordering but rescales the
    strongest supported direction to full protection:

        w_j = c_j / max_l c_l  in [0, 1].

    This is a pure within-boundary allocation of the existing protection
    budget: no task index, protocol label, future state or held-out data
    enters.  An empty, non-finite or all-zero confidence vector returns zeros
    (callers fail closed at training boundaries).
    """
    with torch.no_grad():
        c = torch.as_tensor(confidence, dtype=torch.float32).reshape(-1)
        if c.numel() == 0 or not bool(torch.isfinite(c).all()):
            return torch.zeros(0, dtype=torch.float32, device=c.device)
        c = c.clamp(0.0, 1.0)
        c_max = c.max()
        if float(c_max) <= 1e-8:
            return torch.zeros_like(c)
        return (c / c_max).clamp(0.0, 1.0)


def amap_separability_loss(old_means, new_means, old_covs):
    """Relative loss of stored old-class Fisher separability after A-map transport.

    Uses only stored old-class sufficient statistics: between-class scatter
    tr(S_b) of the centred class means and within-class scatter tr(S_w) from
    the stored covariances.  Returns a bounded value in [0, 1]; 0 means the
    A-map preserved (or improved) old-class separability relative to spread.
    """
    with torch.no_grad():
        om = torch.as_tensor(old_means, dtype=torch.float32)
        nm = torch.as_tensor(new_means, dtype=torch.float32)
        oc = torch.as_tensor(old_covs, dtype=torch.float32)
        if om.numel() == 0 or nm.shape != om.shape or oc.shape[0] != om.shape[0]:
            return 0.0
        n_c = max(1, int(om.shape[0]))
        mc = om - om.mean(0, keepdim=True)
        mnc = nm - nm.mean(0, keepdim=True)
        sb = float((mc * mc).sum().item()) / n_c
        sbn = float((mnc * mnc).sum().item()) / n_c
        sw = float(torch.diagonal(oc, dim1=-2, dim2=-1).sum().item()) / n_c
        eps = 1e-8 * max(1.0, sb + sw)
        r_before = sb / (sb + sw + eps)
        r_after = sbn / (sbn + sw + eps)
        if r_before <= 0.0:
            return 0.0
        return float(max(0.0, min(1.0, 1.0 - r_after / r_before)))


def compute_effective_rank(features: torch.Tensor, eps: float = 1e-8) -> torch.Tensor:
    """Participation Ratio: (sum sigma^2)^2 / sum sigma^4, in [1, min(B,D)]."""
    with torch.amp.autocast("cuda", enabled=False):
        z = features.detach().float()
        z = z - z.mean(dim=0, keepdim=True)
        if z.shape[0] < 2 or z.shape[1] < 1:
            return torch.tensor(1.0, device=features.device)
        s = torch.linalg.svdvals(z)
        eigvals = s.pow(2)
        num = eigvals.sum().pow(2)
        den = eigvals.pow(2).sum().clamp_min(eps)
        return (num / den).clamp(min=1.0, max=float(min(z.shape[0], z.shape[1])))


def safe_sym_eigh(mat: torch.Tensor, eps: float = 1e-6) -> Tuple[torch.Tensor, torch.Tensor]:
    """Symmetric eigh in fp32 with a diagonal jitter; descending (eigvals, eigvecs)."""
    with torch.amp.autocast("cuda", enabled=False):
        m = 0.5 * (mat.float() + mat.float().transpose(-1, -2))
        eye = torch.eye(m.shape[-1], device=m.device, dtype=torch.float32)
        m = m + eps * eye
        evals, evecs = torch.linalg.eigh(m)
        evals = torch.flip(evals, dims=[-1]).clamp_min(eps)
        evecs = torch.flip(evecs, dims=[-1])
        return evals, evecs


@torch.no_grad()
def mahalanobis_predictive_fisher_matrix(
    means: torch.Tensor,
    precision_matrices: torch.Tensor,
    normalize_features: bool = False,
    normalize_eps: float = 1e-12,
) -> torch.Tensor:
    """Prototype-probed predictive Fisher of the exact BiCyc Mahalanobis readout.

    The official normalized readout first applies F.normalize to both query
    features and stored means, then evaluates the Mahalanobis distance with
    covs_inverted computed from norm_cov. When normalize_features is true,
    this function differentiates that exact score with respect to the raw H6
    feature vector: the L2-normalization Jacobian is applied to every score
    gradient. The resulting Fisher therefore lives in the same raw feature
    coordinates that LEBT uses for its old-space routing basis.

    Let u(z)=normalize(z), v_k=normalize(mu_k), Q_k be the exact readout
    precision, and s_k(z)=-(u(z)-v_k)^T Q_k (u(z)-v_k). Then
        grad_z s_k = J(z)^T [-2 Q_k (u(z)-v_k)],
    where J(z)=(I-u u^T)/||z|| when ||z||>eps, matching PyTorch
    F.normalize's clamped-denominator derivative. Without normalization,
    J=I and the original Mahalanobis Fisher is recovered.

    We evaluate the categorical Fisher of softmax(s) at every stored old-class
    prototype and average uniformly. This deterministic prototype quadrature
    is EFC-inspired, but is not EFC's empirical EFM: it uses only the stored
    Gaussian sufficient statistics and no images, labels, replay, task index,
    or future information. Float64 is used for the task-boundary calculation.
    """
    if means.ndim != 2:
        raise ValueError(f"means must be [classes, features], got {tuple(means.shape)}")
    if precision_matrices.ndim != 3:
        raise ValueError("precision_matrices must be [classes, features, features]")
    n_classes, dim = means.shape
    if n_classes < 2:
        raise ValueError("predictive Fisher requires at least two old classes")
    if tuple(precision_matrices.shape) != (n_classes, dim, dim):
        raise ValueError(
            "precision_matrices shape mismatch: "
            f"expected {(n_classes, dim, dim)}, got {tuple(precision_matrices.shape)}"
        )
    if not math.isfinite(float(normalize_eps)) or float(normalize_eps) <= 0.0:
        raise ValueError("normalize_eps must be finite and positive")

    mu = means.detach().to(dtype=torch.float64)
    precision = precision_matrices.detach().to(dtype=torch.float64)
    if not bool(torch.isfinite(mu).all().item()) or not bool(torch.isfinite(precision).all().item()):
        raise ValueError("non-finite means or readout precision matrices")
    precision = 0.5 * (precision + precision.transpose(-1, -2))
    if precision.device != mu.device:
        raise ValueError("means and precision_matrices must be on the same device")
    precision_eigs = torch.linalg.eigvalsh(precision)
    if not bool((precision_eigs.min() > 0.0).item()):
        raise ValueError("readout precision_matrices must be positive definite")

    # Each stored class mean is both a probe location and a normalized
    # readout prototype. This mirrors eval(): normalize(query), normalize(means).
    if normalize_features:
        radius = torch.linalg.vector_norm(mu, ord=2, dim=1, keepdim=True)
        prototypes = mu / radius.clamp_min(float(normalize_eps))
        eye = torch.eye(dim, device=mu.device, dtype=mu.dtype).unsqueeze(0)
        outer = prototypes.unsqueeze(-1) @ prototypes.unsqueeze(-2)
        jacobian_regular = (eye - outer) / radius.clamp_min(float(normalize_eps)).unsqueeze(-1)
        jacobians = torch.where(
            (radius > float(normalize_eps)).unsqueeze(-1),
            jacobian_regular,
            eye / float(normalize_eps),
        )
    else:
        prototypes = mu
        jacobians = None

    delta = prototypes[:, None, :] - prototypes[None, :, :]  # [probe, class, feature]
    q_delta = torch.einsum("kde,ake->akd", precision, delta)
    distances = (delta * q_delta).sum(dim=-1).clamp_min(0.0)
    probabilities = torch.softmax(-distances, dim=1)

    score_gradients = -2.0 * q_delta
    if jacobians is not None:
        # Chain rule: raw-feature gradient = J(probe)^T * normalized-feature gradient.
        score_gradients = torch.einsum("iab,ikb->ika", jacobians, score_gradients)
    mean_gradient = (probabilities.unsqueeze(-1) * score_gradients).sum(
        dim=1, keepdim=True
    )
    centered = score_gradients - mean_gradient
    fisher = torch.einsum(
        "ak,akd,ake->de", probabilities, centered, centered
    ) / float(n_classes)
    fisher = 0.5 * (fisher + fisher.transpose(0, 1))

    if not bool(torch.isfinite(fisher).all().item()):
        raise RuntimeError("predictive Fisher matrix contains non-finite values")
    trace = torch.diagonal(fisher).sum()
    if not bool((trace > torch.finfo(fisher.dtype).tiny).item()):
        raise RuntimeError("predictive Fisher matrix has zero numerical trace")
    return fisher


@torch.no_grad()
def readout_metric_from_fisher(
    fisher: torch.Tensor,
    dim: Optional[int] = None,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """C018: PSD, trace-normalised transport metric built from a readout Fisher.

    The Euclidean MSE penalises every feature direction alike, while the
    official BiCyc readout is a Mahalanobis (Gaussian Bayes) classifier whose
    local sensitivity to feature perturbations is the predictive Fisher F
    computed by ``mahalanobis_predictive_fisher_matrix``.  This helper turns F
    into the bounded, scale-free metric

        M = (I + F / lambda_max(F)) * D / trace(I + F / lambda_max(F))

    so that trace(M) = D (same average weight as the identity metric used by
    the plain MSE) and eigenvalues lie in (0, 2].  When F is proportional to
    the identity, M is the identity.  M is invariant to F -> cF (c > 0):
    only the shape of the readout sensitivity enters, no scale is tuned.

    Args:
        fisher: symmetric PSD [D, D] or batched [..., D, D] matrix in float64.
        dim: optional expected feature dimension; defaults to fisher.shape[-1].
    """
    if not isinstance(fisher, torch.Tensor) or fisher.ndim != 2:
        raise ValueError("fisher must be a 2-D tensor")
    if fisher.shape[0] != fisher.shape[1] or fisher.shape[0] < 2:
        raise ValueError("fisher must be a square matrix with side >= 2")
    d = int(fisher.shape[0])
    if dim is not None and int(dim) != d:
        raise ValueError(f"fisher dimension {d} does not match expected {int(dim)}")
    f = fisher.detach().to(dtype=torch.float64)
    if not bool(torch.isfinite(f).all().item()):
        raise ValueError("fisher contains non-finite values")
    f = 0.5 * (f + f.transpose(0, 1))
    eigvals, eigvecs = torch.linalg.eigh(f)
    scale = float(eigvals.abs().max().item())
    if not math.isfinite(scale) or scale <= torch.finfo(torch.float64).tiny:
        raise ValueError("fisher has zero numerical magnitude")
    if float(eigvals.min().item()) < -1e-6 * scale:
        raise ValueError("fisher is not positive semidefinite")
    eigvals = eigvals.clamp_min(0.0)
    f = (eigvecs * eigvals.unsqueeze(0)) @ eigvecs.transpose(0, 1)
    f = 0.5 * (f + f.transpose(0, 1))
    f_max = float(eigvals.max().item())
    if not math.isfinite(f_max) or f_max <= torch.finfo(torch.float64).tiny:
        raise ValueError("fisher has zero top eigenvalue")
    eye = torch.eye(d, device=f.device, dtype=torch.float64)
    m = eye + f / f_max
    trace_m = float(torch.diagonal(m).sum().item())
    if not math.isfinite(trace_m) or trace_m <= 0.0:
        raise ValueError("readout metric has invalid trace")
    m = m * (float(d) / trace_m)
    m = 0.5 * (m + m.transpose(0, 1))
    m_eigs = torch.linalg.eigvalsh(m)
    stats = {
        "fisher_lmax": f_max,
        "fisher_trace": float(torch.diagonal(f).sum().item()),
        "metric_trace": float(torch.diagonal(m).sum().item()),
        "metric_lmin": float(m_eigs.min().item()),
        "metric_lmax": float(m_eigs.max().item()),
        "metric_cond": float(
            (m_eigs.max() / m_eigs.min().clamp_min(1e-300)).item()),
    }
    if not all(math.isfinite(v) for v in stats.values()):
        raise ValueError("readout metric statistics are not finite")
    return m.float(), stats

# ==============================================================================
# Module 1: 连续状态门控与漂移积分刷新器 (Domain V & VI)
# ==============================================================================

class ContinuousProtocolGate(nn.Module):
    """Replace discrete START_TASK switches and the fixed 10-entry task_scales."""

    def __init__(self, cfg: H6InvariantConfig):
        super().__init__()
        self.cfg = cfg
        self.register_buffer("ema_pr", torch.tensor(1.0))
        self.register_buffer("initialized", torch.tensor(False))

    @torch.no_grad()
    def update_and_get_gates(self, features: torch.Tensor, num_seen_classes: int,
                             task_idx_fallback: int = 0) -> Tuple[float, float, float]:
        if not self.cfg.use_continuous_gate:
            g_lebt = 1.0 if task_idx_fallback >= 5 else 0.0
            g_apg = 1.0 if task_idx_fallback >= 6 else 0.0
            return g_lebt, g_apg, float(task_idx_fallback) / 10.0

        if num_seen_classes <= 0:
            return 0.0, 0.0, 0.0

        pr_batch = compute_effective_rank(features).item()
        if not bool(self.initialized.item()):
            self.ema_pr.fill_(pr_batch)
            self.initialized.fill_(True)
        else:
            self.ema_pr.mul_(0.95).add_(0.05 * pr_batch)

        rank_factor = math.sqrt(min(self.ema_pr.item() / max(self.cfg.pr_ref, 1.0), 1.5))
        class_factor = math.log(num_seen_classes + 1.0) / math.log(self.cfg.seen_classes_ref + 1.0)
        phi = rank_factor * class_factor

        temp = max(self.cfg.gate_temperature, 1e-4)
        g_lebt = 1.0 / (1.0 + math.exp(-(phi - self.cfg.gate_theta_lebt) / temp))
        g_apg = 1.0 / (1.0 + math.exp(-(phi - self.cfg.gate_theta_apg) / temp))
        if g_lebt < 0.02:
            g_lebt = 0.0
        if g_apg < 0.02:
            g_apg = 0.0
        return float(g_lebt), float(g_apg), float(phi)


class DriftAdaptiveRefresher:
    """AGMP-inspired replacement for the fixed REFRESH=10 operator cadence."""

    def __init__(self, cfg: H6InvariantConfig):
        self.cfg = cfg
        self.cum_drift: float = 0.0
        self.steps_since_refresh: int = 0

    @torch.no_grad()
    def step_and_check(self, z_curr: torch.Tensor, z_anchor: Optional[torch.Tensor],
                       epoch_idx: int, batch_idx: int,
                       legacy_refresh_epochs: int = 10) -> bool:
        self.steps_since_refresh += 1
        if not self.cfg.use_drift_refresh or z_anchor is None:
            return (batch_idx == 0) and (epoch_idx > 0) and (epoch_idx % legacy_refresh_epochs == 0)
        cos_sim = F.cosine_similarity(z_curr.detach().float(), z_anchor.detach().float(), dim=-1)
        batch_drift = float((1.0 - cos_sim).clamp_min(0.0).mean().item())
        self.cum_drift += batch_drift
        if self.steps_since_refresh < self.cfg.min_refresh_steps:
            return False
        if (self.cum_drift >= self.cfg.drift_refresh_threshold
                or self.steps_since_refresh >= self.cfg.max_refresh_steps):
            self.cum_drift = 0.0
            self.steps_since_refresh = 0
            return True
        return False


# ==============================================================================
# Module 2: 判别谱路由与有效秩自适应 (Domain I & II)
# ==============================================================================

class DiscriminativeSpectralRouter(nn.Module):
    """Class-centred scatter / gradient EFM bases with PR-adaptive rank and soft mask."""

    def __init__(self, cfg: H6InvariantConfig, legacy_k: int = 8, floor_a: float = 0.15,
                 floor_d: float = 0.15, bridge_d: float = 0.55):
        super().__init__()
        self.cfg = cfg
        self.legacy_k = legacy_k
        self.floor_a = floor_a
        self.floor_d = floor_d
        self.bridge_d = bridge_d

    @torch.no_grad()
    def whitened_centers_fisher_basis(self, centres: torch.Tensor, covs: torch.Tensor
                                      ) -> Tuple[torch.Tensor, torch.Tensor]:
        """C007: full D x D old-space basis from a within-class-whitened Fisher scatter.

        S_b = mean_c (mu_c-mubar)(.)^T,  S_w = mean_c Sigma_c,
        A = S_w + rho*tr(S_w)/D * I = L L^T,
        M = L^-1 S_b L^-T,  V = L^-T W(M),  U = svd(V).U.

        U is A-orthonormal and rank-preserving; the first k directions carry the
        class-separating information that raw S_b mixes with high-variance nuisance
        directions.  k is chosen by cumulative Fisher energy `cover`, bounded by the
        registered min/max rank, so the criterion is protocol-generic and scale-free.
        Failure is fail-closed: callers require a valid basis for H6-AR.
        """
        with torch.amp.autocast("cuda", enabled=False):
            mu = centres.detach().float()
            C, D = mu.shape
            if C < 2 or covs is None or int(covs.shape[0]) < C:
                raise RuntimeError("C007 Fisher basis needs >=2 class centres and their stored covariances")
            Sw = covs[:C].detach().float().mean(0)
            Sw = 0.5 * (Sw + Sw.t())
            tr = float(torch.diagonal(Sw).sum().clamp_min(1e-12).item())
            reg = float(self.cfg.fisher_reg_rel) * tr / float(D)
            I = torch.eye(D, device=mu.device, dtype=torch.float32)
            A = Sw + (reg + 1e-6) * I
            A = 0.5 * (A + A.t())
            L = None
            for i in range(5):
                try:
                    L = torch.linalg.cholesky(A + (10.0 ** i) * 1e-6 * I)
                    break
                except Exception:
                    L = None
            if L is None:
                raise RuntimeError("C007 Fisher basis: within-class scatter is not PD after regularization")
            Mc = mu - mu.mean(0, keepdim=True)
            Y = torch.linalg.solve_triangular(L, Mc.t(), upper=False)   # D x C
            M = (Y @ Y.t()) / float(C)
            ev, W = safe_sym_eigh(M, eps=1e-8)                          # descending
            V = torch.linalg.solve_triangular(L.t(), W, upper=True)     # L^-T W
            U = torch.linalg.svd(V, full_matrices=False)[0]             # full D x D
            p = ev / ev.sum().clamp_min(1e-12)
            cum = torch.cumsum(p, 0)
            k = int((cum < float(self.cfg.fisher_cover)).sum().item()) + 1
            k = max(1, min(k, int(self.cfg.max_rank), D))
            k = max(k, min(int(self.cfg.min_rank), D))
            top = ev[:k]
            rel = top / top[0].clamp_min(1e-8)
            g = float(self.cfg.soft_mask_gamma)
            tau = rel.median().clamp_min(1e-4)
            w = rel.pow(g) / (rel.pow(g) + tau.pow(g))
            energy = torch.zeros(D, device=mu.device, dtype=torch.float32)
            energy[:k] = w
            energy = energy / energy.sum().clamp_min(1e-8)
            return U.float(), energy.float()

    @torch.no_grad()
    def extract_subspace_and_weights(self, z: torch.Tensor, labels: Optional[torch.Tensor] = None,
                                     grad_z: Optional[torch.Tensor] = None
                                     ) -> Tuple[torch.Tensor, torch.Tensor, int]:
        with torch.amp.autocast("cuda", enabled=False):
            zf = z.detach().float()
            B, D = zf.shape
            z_mean = zf.mean(dim=0, keepdim=True)
            zc = zf - z_mean

            mode = self.cfg.spectral_basis_mode
            if mode == "whitened_centers_fisher":
                if covs is None:
                    raise RuntimeError("C007 requires stored old-class covariances for its Fisher basis")
                return self.whitened_centers_fisher_basis(z, covs)
            if mode == "efm_grad" and grad_z is not None:
                gf = grad_z.detach().float()
                scatter = (gf.transpose(0, 1) @ gf) / max(B, 1)
            elif mode == "class_centered_sb" and labels is not None:
                unique_classes = torch.unique(labels)
                s_b = torch.zeros((D, D), device=zf.device, dtype=torch.float32)
                s_w = torch.zeros((D, D), device=zf.device, dtype=torch.float32)
                for c in unique_classes:
                    mask = labels == c
                    n_c = int(mask.sum().item())
                    if n_c == 0:
                        continue
                    z_c = zf[mask]
                    mu_c = z_c.mean(dim=0, keepdim=True)
                    diff_b = mu_c - z_mean
                    s_b = s_b + (float(n_c) / max(B, 1)) * (diff_b.transpose(0, 1) @ diff_b)
                    diff_w = z_c - mu_c
                    s_w = s_w + (diff_w.transpose(0, 1) @ diff_w) / max(B, 1)
                scatter = s_b - self.cfg.sb_within_alpha * s_w
            else:
                scatter = (zc.transpose(0, 1) @ zc) / max(B, 1)

            evals, evecs = safe_sym_eigh(scatter, eps=1e-6)
            if self.cfg.use_adaptive_rank:
                pr = (evals.sum().pow(2) / evals.pow(2).sum().clamp_min(1e-12)).item()
                k_eff = int(max(self.cfg.min_rank, min(round(pr), self.cfg.max_rank, D)))
            else:
                k_eff = min(self.legacy_k, D)
            k_eff = max(1, min(k_eff, D))

            u_k = evecs[:, :k_eff]
            top_evals = evals[:k_eff]
            rel_spec = top_evals / top_evals[0].clamp_min(1e-8)
            if self.cfg.use_soft_spectral_mask:
                gamma = self.cfg.soft_mask_gamma
                tau_spec = rel_spec.median().clamp_min(1e-4)
                weights_k = rel_spec.pow(gamma) / (rel_spec.pow(gamma) + tau_spec.pow(gamma))
            else:
                weights_k = torch.ones(k_eff, device=zf.device, dtype=torch.float32)
            return u_k, weights_k, k_eff

    @torch.no_grad()
    def build_mahalanobis_predictive_fisher_basis(
        self, means: torch.Tensor, precision_matrices: torch.Tensor,
        normalize_features: bool = False
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """Full D x D basis ranked by sensitivity of the exact BiCyc readout."""
        with torch.amp.autocast("cuda", enabled=False):
            fisher = mahalanobis_predictive_fisher_matrix(
                means, precision_matrices, normalize_features=normalize_features
            )
            evals, evecs = torch.linalg.eigh(fisher)
            evals = torch.flip(evals, dims=[-1]).clamp_min(0.0)
            evecs = torch.flip(evecs, dims=[-1])

            total = evals.sum()
            if not bool((total > torch.finfo(evals.dtype).tiny).item()):
                raise RuntimeError("predictive Fisher spectrum has zero mass")
            if self.cfg.use_adaptive_rank:
                pr = (total.pow(2) / evals.pow(2).sum().clamp_min(
                    torch.finfo(evals.dtype).tiny)).item()
                k_eff = int(max(self.cfg.min_rank,
                                min(round(pr), self.cfg.max_rank, means.shape[1])))
            else:
                k_eff = min(self.legacy_k, means.shape[1])
            k_eff = max(1, min(k_eff, means.shape[1]))

            energy = torch.zeros(means.shape[1], device=means.device, dtype=torch.float64)
            if self.cfg.use_soft_spectral_mask:
                top = evals[:k_eff]
                rel = top / top[0].clamp_min(torch.finfo(top.dtype).tiny)
                gamma = self.cfg.soft_mask_gamma
                tau = rel.median().clamp_min(1e-4)
                weights = rel.pow(gamma) / (rel.pow(gamma) + tau.pow(gamma))
            else:
                weights = torch.ones(k_eff, device=means.device, dtype=torch.float64)
            energy[:k_eff] = weights
            energy = energy / energy.sum().clamp_min(torch.finfo(energy.dtype).tiny)
            return evecs.float(), energy.float()

    @torch.no_grad()
    def build_full_discriminative_basis(self, z: torch.Tensor,
                                        labels: Optional[torch.Tensor] = None,
                                        grad_z: Optional[torch.Tensor] = None,
                                        covs: Optional[torch.Tensor] = None
                                        ) -> Tuple[torch.Tensor, torch.Tensor]:
        """Full D x D orthonormal discriminative basis for the old-space router.

        CYCLE-03 wiring addition.  ``build()`` in lebt_controller needs a SAME-SHAPE
        replacement for the unsupervised eigenbasis (D x D, energy-ranked), not the
        truncated top-k returned by ``extract_subspace_and_weights``.  This method
        builds the discriminative scatter with the SAME mode logic (class_centered_sb
        / efm_grad / raw) but returns the complete orthonormal basis and a normalised
        energy profile, so every downstream S-dim consumer stays dimensionally intact.

        Legacy mode never calls this (facade router is None when all spectral switches
        are off), so the frozen `eigh(Sig_n)` path is bit-identical.
        """
        with torch.amp.autocast("cuda", enabled=False):
            zf = z.detach().float()
            B, D = zf.shape
            z_mean = zf.mean(dim=0, keepdim=True)
            zc = zf - z_mean
            mode = self.cfg.spectral_basis_mode
            if mode in ("efm_grad", "whitened_centers_fisher") and grad_z is not None:
                # C007 keeps the NEW-task subspace on the established C003 statistic;
                # the whitened Fisher geometry applies only to the OLD-space basis.
                gf = grad_z.detach().float()
                scatter = (gf.transpose(0, 1) @ gf) / max(B, 1)
            elif mode == "class_centered_sb" and labels is not None:
                unique_classes = torch.unique(labels)
                s_b = torch.zeros((D, D), device=zf.device, dtype=torch.float32)
                s_w = torch.zeros((D, D), device=zf.device, dtype=torch.float32)
                for c in unique_classes:
                    mask = labels == c
                    n_c = int(mask.sum().item())
                    if n_c == 0:
                        continue
                    z_c = zf[mask]
                    mu_c = z_c.mean(dim=0, keepdim=True)
                    d_b = mu_c - z_mean
                    s_b = s_b + (float(n_c) / max(B, 1)) * (d_b.transpose(0, 1) @ d_b)
                    d_w = z_c - mu_c
                    s_w = s_w + (d_w.transpose(0, 1) @ d_w) / max(B, 1)
                scatter = s_b - self.cfg.sb_within_alpha * s_w
            else:
                scatter = (zc.transpose(0, 1) @ zc) / max(B, 1)
            evals, evecs = safe_sym_eigh(scatter, eps=1e-6)
            if self.cfg.use_adaptive_rank:
                pr = (evals.sum().pow(2) / evals.pow(2).sum().clamp_min(1e-12)).item()
                k_eff = int(max(self.cfg.min_rank, min(round(pr), self.cfg.max_rank, D)))
            else:
                k_eff = min(self.legacy_k, D)
            k_eff = max(1, min(k_eff, D))
            energy = torch.zeros(D, device=zf.device, dtype=torch.float32)
            if self.cfg.use_soft_spectral_mask:
                top = evals[:k_eff]
                rel = top / top[0].clamp_min(1e-8)
                g = self.cfg.soft_mask_gamma
                tau = rel.median().clamp_min(1e-4)
                w = rel.pow(g) / (rel.pow(g) + tau.pow(g))
            else:
                w = torch.ones(k_eff, device=zf.device, dtype=torch.float32)
            energy[:k_eff] = w
            energy = energy / energy.sum().clamp_min(1e-8)
            return evecs, energy

    def build_routed_projections(self, u_old: torch.Tensor, w_old: torch.Tensor,
                                 u_new: torch.Tensor, w_new: torch.Tensor
                                 ) -> Tuple[torch.Tensor, torch.Tensor]:
        D = u_old.shape[0]
        eye = torch.eye(D, device=u_old.device, dtype=u_old.dtype)
        p_old = (u_old * w_old.unsqueeze(0)) @ u_old.transpose(0, 1)
        p_new = (u_new * w_new.unsqueeze(0)) @ u_new.transpose(0, 1)
        m_a = self.floor_a * eye + (1.0 - self.floor_a) * p_old
        p_bridge = 0.5 * (p_old + p_new)
        m_d = self.floor_d * eye + (self.bridge_d - self.floor_d) * p_bridge + (1.0 - self.bridge_d) * p_old
        return m_a, m_d


# ==============================================================================
# Module 3: 双向尺度归一化与白化近等距/算子稳态损失 (Domain II & VI)
# ==============================================================================

class BidirectionalScaleAndIsometryLoss(nn.Module):
    def __init__(self, cfg: H6InvariantConfig, base_lambda_bi: float = 2.95,
                 base_lambda_cyc: float = 2.0):
        super().__init__()
        self.cfg = cfg
        self.base_lambda_bi = base_lambda_bi
        self.base_lambda_cyc = base_lambda_cyc

    def compute_effective_lambda_bi(self, num_new_classes: int, num_old_classes: int) -> float:
        if not self.cfg.use_bi_scale_norm or num_old_classes <= 0:
            return self.base_lambda_bi
        ent_ratio = math.log(num_new_classes + 1.0) / math.log(self.cfg.n_classes_ref + 1.0)
        stock_ratio = float(num_old_classes) / float(num_old_classes + num_new_classes)
        scale = (ent_ratio ** self.cfg.bi_entropy_exp) * ((stock_ratio / 0.75) ** self.cfg.bi_stock_exp)
        return float(self.base_lambda_bi * max(0.25, min(scale, 2.5)))

    def forward(self, z_old: torch.Tensor, z_new: torch.Tensor,
                a_old_to_new: torch.Tensor, d_new_to_old: torch.Tensor,
                num_new_classes: int, num_old_classes: int,
                linear_A: Optional[nn.Linear] = None, linear_D: Optional[nn.Linear] = None
                ) -> Tuple[torch.Tensor, Dict[str, float]]:
        lam_bi = self.compute_effective_lambda_bi(num_new_classes, num_old_classes)
        loss_bi = F.mse_loss(a_old_to_new, z_new) + F.mse_loss(d_new_to_old, z_old.detach())
        if linear_A is not None and linear_D is not None:
            cyc_new = linear_A(d_new_to_old)
            cyc_old = linear_D(a_old_to_new)
            loss_cyc = F.mse_loss(cyc_new, z_new.detach()) + F.mse_loss(cyc_old, z_old.detach())
        else:
            loss_cyc = torch.tensor(0.0, device=z_new.device)
        total_loss = lam_bi * loss_bi + self.base_lambda_cyc * loss_cyc
        stats = {"eff_lambda_bi": lam_bi, "loss_bi": float(loss_bi.item()),
                 "loss_cyc": float(loss_cyc.item())}
        if self.cfg.lambda_homeostasis > 0.0 and linear_A is not None and linear_D is not None:
            w_a = linear_A.weight.float()
            w_d = linear_D.weight.float()
            eye = torch.eye(w_a.shape[0], device=w_a.device, dtype=torch.float32)
            loss_hom = (torch.mean((w_a.transpose(0, 1) @ w_a - eye).pow(2))
                        + torch.mean((w_d.transpose(0, 1) @ w_d - eye).pow(2)))
            total_loss = total_loss + self.cfg.lambda_homeostasis * loss_hom
            stats["loss_homeo"] = float(loss_hom.item())
        return total_loss, stats


# ==============================================================================
# Module 4: 协方差多跳收缩与角度结构一致性 (Domain III)
# ==============================================================================

class MahalanobisCovarianceTransportAndSCC(nn.Module):
    def __init__(self, cfg: H6InvariantConfig):
        super().__init__()
        self.cfg = cfg

    @torch.no_grad()
    def transport_and_shrink_covariances(self, old_covs: torch.Tensor,
                                         transform_matrix: torch.Tensor,
                                         hop_counts: torch.Tensor,
                                         sample_counts: torch.Tensor,
                                         min_eig: float = 1e-4) -> torch.Tensor:
        with torch.amp.autocast("cuda", enabled=False):
            covs = old_covs.float()
            A = transform_matrix.detach().float()
            C, D, _ = covs.shape
            transported = torch.einsum("ij,cjk,lk->cil", A, covs, A)
            transported = 0.5 * (transported + transported.transpose(-1, -2))
            eye = torch.eye(D, device=covs.device, dtype=torch.float32).unsqueeze(0)
            if not self.cfg.use_cov_shrinkage:
                return transported + min_eig * eye
            traces = torch.diagonal(transported, dim1=-2, dim2=-1).sum(dim=-1)
            iso_var = (traces / float(D)).clamp_min(min_eig).view(C, 1, 1)
            hops = hop_counts.float().to(covs.device)
            n_samp = sample_counts.float().to(covs.device).clamp_min(1.0)
            sample_reliability = n_samp / (n_samp + float(D))
            hop_decay = torch.exp(-self.cfg.cov_shrink_hop_rate * hops)
            beta = 1.0 - (1.0 - self.cfg.cov_shrink_base) * hop_decay * sample_reliability
            beta = beta.clamp(min=self.cfg.cov_shrink_base, max=0.85).view(C, 1, 1)
            shrunk = (1.0 - beta) * transported + beta * (iso_var * eye)
            return shrunk + min_eig * eye

    def compute_angular_scc_and_separation(self, z_old: torch.Tensor, z_new: torch.Tensor,
                                           old_means_prev: torch.Tensor,
                                           old_means_curr: torch.Tensor) -> torch.Tensor:
        if old_means_curr.numel() == 0:
            return torch.tensor(0.0, device=z_new.device)
        z_old_n = F.normalize(z_old.detach(), dim=-1)
        z_new_n = F.normalize(z_new, dim=-1)
        mu_prev_n = F.normalize(old_means_prev.detach(), dim=-1)
        mu_curr_n = F.normalize(old_means_curr.detach(), dim=-1)
        cos_prev = z_old_n @ mu_prev_n.transpose(0, 1)
        cos_curr = z_new_n @ mu_curr_n.transpose(0, 1)
        loss = (F.mse_loss(cos_curr, cos_prev) if self.cfg.use_angular_scc
                else torch.tensor(0.0, device=z_new.device))
        if self.cfg.lambda_proto_sep > 0.0:
            margin_violation = F.relu(cos_curr - self.cfg.proto_sep_margin).pow(2).mean()
            loss = loss + self.cfg.lambda_proto_sep * margin_violation
        return loss


# ==============================================================================
# Module 5: APG / Bayes 近因偏差温度校准与自适应邻域 (Domain IV)
# ==============================================================================

class CalibratedAPGBayesReadout(nn.Module):
    def __init__(self, cfg: H6InvariantConfig, legacy_old_k: int = 16, legacy_blend: float = 0.10):
        super().__init__()
        self.cfg = cfg
        self.legacy_old_k = legacy_old_k
        self.legacy_blend = legacy_blend

    def get_adaptive_old_k(self, num_old_classes: int) -> int:
        if num_old_classes <= 0:
            return 0
        if not self.cfg.use_adaptive_old_k:
            return min(self.legacy_old_k, num_old_classes)
        k_dyn = int(math.ceil(self.cfg.old_k_ratio * num_old_classes))
        return max(self.cfg.old_k_min, min(k_dyn, self.cfg.old_k_max, num_old_classes))

    @torch.no_grad()
    def compute_calibrated_bayes_logits(self, features: torch.Tensor, means: torch.Tensor,
                                        covs: torch.Tensor, hop_counts: torch.Tensor,
                                        num_old_classes: int) -> torch.Tensor:
        with torch.amp.autocast("cuda", enabled=False):
            z = features.float()
            mu = means.float()
            sigma = covs.float()
            B, D = z.shape
            C = mu.shape[0]
            if C == 0:
                return torch.full((B, 0), float("-inf"), device=z.device)
            eye = torch.eye(D, device=z.device, dtype=torch.float32).unsqueeze(0)
            sigma = 0.5 * (sigma + sigma.transpose(-1, -2)) + 1e-4 * eye
            L = torch.linalg.cholesky(sigma)
            logdet = 2.0 * torch.diagonal(L, dim1=-2, dim2=-1).log().sum(dim=-1)
            diff = z.unsqueeze(1) - mu.unsqueeze(0)
            sol = torch.linalg.solve_triangular(L.unsqueeze(0).expand(B, -1, -1, -1),
                                                diff.unsqueeze(-1), upper=False).squeeze(-1)
            mahal = sol.pow(2).sum(dim=-1)
            tau = torch.ones(C, device=z.device, dtype=torch.float32)
            if self.cfg.use_bayes_temp_calib and 0 < num_old_classes < C:
                traces = torch.diagonal(sigma, dim1=-2, dim2=-1).sum(dim=-1)
                new_mean_trace = traces[num_old_classes:].mean().clamp_min(1e-6)
                old_trace_ratio = (traces[:num_old_classes] / new_mean_trace).clamp(min=0.5, max=3.0)
                hops_old = hop_counts[:num_old_classes].float().to(z.device)
                tau[:num_old_classes] = 1.0 + self.cfg.bayes_temp_eta * torch.sqrt(hops_old) * old_trace_ratio
            tau_b = tau.unsqueeze(0)
            return -0.5 * (mahal / tau_b) - 0.5 * logdet.unsqueeze(0) - 0.5 * float(D) * tau_b.log()

    @torch.no_grad()
    def fuse_readout_logits(self, bayes_logits: torch.Tensor, raw_mahal_logits: torch.Tensor,
                            g_apg: float = 1.0) -> torch.Tensor:
        if not self.cfg.use_entropy_fusion:
            w_raw = self.legacy_blend * g_apg
        else:
            p_b = F.softmax(bayes_logits, dim=-1).clamp_min(1e-8)
            p_r = F.softmax(raw_mahal_logits, dim=-1).clamp_min(1e-8)
            ent_b = -(p_b * p_b.log()).sum(dim=-1).mean()
            ent_r = -(p_r * p_r.log()).sum(dim=-1).mean()
            delta_ent = float((ent_b - ent_r).item())
            w_raw = g_apg * (1.0 / (1.0 + math.exp(-(delta_ent - 1.5))))
            w_raw = max(0.02, min(w_raw, 0.50))
        return (1.0 - w_raw) * bayes_logits + w_raw * raw_mahal_logits


# ==============================================================================
# Module 6: 四项内部物理遥测诊断记录器 (Mechanism Telemetry Probe)
# ==============================================================================

class H6TelemetryMonitor:
    def __init__(self):
        self.records: List[Dict[str, float]] = []

    @torch.no_grad()
    def log_task_diagnostics(self, task_id: int, num_seen_classes: int,
                             features: torch.Tensor, covs: torch.Tensor,
                             logits: Optional[torch.Tensor] = None,
                             targets: Optional[torch.Tensor] = None,
                             num_old_classes: int = 0,
                             linear_A: Optional[nn.Linear] = None,
                             linear_D: Optional[nn.Linear] = None) -> Dict[str, float]:
        with torch.amp.autocast("cuda", enabled=False):
            pr = float(compute_effective_rank(features).item())
            evals, _ = safe_sym_eigh(covs.float(), eps=1e-6)
            conds = evals[:, 0] / evals[:, -1].clamp_min(1e-6)
            cov_max_cond = float(conds.max().item())
            cov_med_cond = float(conds.median().item())
            op_cond = 1.0
            if linear_A is not None and linear_D is not None:
                # CYCLE-04 Gate-2 fix: reconstruct the END-TO-END linear transport
                # operator, not just the first layer.  The real adapters are
                # nn.Sequential(Linear(S,32S), GELU, Linear(32S,S)) with multiplier=32,
                # so the old `wa.shape[-1]==wd.shape[0]` check (64==2048) always failed
                # and op_cond was a constant 1.0 placeholder.  Compose both Linear
                # weights (ignoring the elementwise GELU) into the effective SxS map
                # W = W2 @ W1, then measure kappa(W_A @ W_D), the round-trip operator.
                def _end_to_end_linear(mod):
                    weights = [m.weight.detach().float() for m in mod.modules()
                               if isinstance(m, nn.Linear)]
                    if not weights:
                        return None
                    if isinstance(mod, nn.Linear):
                        return weights[0]
                    W = weights[0]
                    for w in weights[1:]:
                        W = w @ W
                    return W
                wa = _end_to_end_linear(linear_A)
                wd = _end_to_end_linear(linear_D)
                if wa is not None and wd is not None and wa.shape[-1] == wd.shape[0]:
                    prod = wa @ wd                      # SxS round trip (A then D)
                    s = torch.linalg.svdvals(prod)
                    op_cond = float((s[0] / s[-1].clamp_min(1e-6)).item())
            recency_gap = 0.0
            if logits is not None and targets is not None and 0 < num_old_classes < logits.shape[-1]:
                old_mask = targets < num_old_classes
                if bool(old_mask.any().item()):
                    old_logits = logits[old_mask].float()
                    old_y = targets[old_mask]
                    true_scores = old_logits.gather(1, old_y.unsqueeze(1)).squeeze(1)
                    max_new_scores = old_logits[:, num_old_classes:].max(dim=-1).values
                    recency_gap = float((max_new_scores - true_scores).mean().item())
            entry = {"task_id": int(task_id), "num_seen_classes": int(num_seen_classes),
                     "feature_effective_rank": pr, "operator_ad_cond": op_cond,
                     "cov_max_cond": cov_max_cond, "cov_median_cond": cov_med_cond,
                     "recency_logit_gap": recency_gap}
            self.records.append(entry)
            return entry


# ==============================================================================
# Executor wiring facade (CYCLE-01): a single object the training path talks to.
#
# Design rule: when ``cfg is None`` (the default ``--h6-variant legacy``), NO
# submodule is constructed, NO file is written and every method returns an
# explicit "not enabled" value.  That is what makes the wired tree bit-identical
# to the pre-wiring tree: the legacy path never executes a single new operation.
#
# The Brain's snapshot assumed four different replacement points (including a
# Bayes readout inside APG).  The audited real tree puts the Bayes readout in the
# official base class and APG performs gradient routing, so the facade exposes
# the operators at the *real* call sites instead of inventing a replacement.
# ==============================================================================

class H6InvariantHooks:
    """Opt-in facade over the six native operator groups.

    ``cfg=None``  -> legacy: every hook is inert, zero allocations, zero I/O.
    ``cfg=...``   -> the selected single-factor candidate; each suboperator is
                     built lazily only if its switch is on.
    """

    def __init__(self, cfg: Optional[H6InvariantConfig] = None):
        self.cfg = cfg
        self.enabled = cfg is not None
        self.gate: Optional[ContinuousProtocolGate] = None
        self.refresher: Optional[DriftAdaptiveRefresher] = None
        self.router: Optional[DiscriminativeSpectralRouter] = None
        self.bi: Optional[BidirectionalScaleAndIsometryLoss] = None
        self.cov: Optional[MahalanobisCovarianceTransportAndSCC] = None
        self.readout: Optional[CalibratedAPGBayesReadout] = None
        self.telemetry: Optional[H6TelemetryMonitor] = None
        if not self.enabled:
            return
        if cfg.use_continuous_gate:
            self.gate = ContinuousProtocolGate(cfg)
        if cfg.use_drift_refresh:
            self.refresher = DriftAdaptiveRefresher(cfg)
        if (cfg.spectral_basis_mode != "raw_svd" or cfg.use_adaptive_rank
                or cfg.use_soft_spectral_mask):
            self.router = DiscriminativeSpectralRouter(cfg)
        if cfg.use_bi_scale_norm or cfg.lambda_homeostasis > 0.0:
            self.bi = BidirectionalScaleAndIsometryLoss(cfg)
        if (cfg.use_cov_shrinkage or cfg.lambda_cov_logdet > 0.0
                or cfg.use_angular_scc or cfg.lambda_proto_sep > 0.0):
            self.cov = MahalanobisCovarianceTransportAndSCC(cfg)
        if (cfg.use_adaptive_old_k or cfg.use_bayes_temp_calib
                or cfg.use_entropy_fusion):
            self.readout = CalibratedAPGBayesReadout(cfg)
        self.telemetry = H6TelemetryMonitor()

    # -- Domain V & VI: continuous state gate -------------------------------
    def task_gates(self, features, num_seen_classes: int, task_idx: int):
        """Return (g_lebt, g_apg, phi), or None when the gate is off."""
        if self.gate is None:
            return None
        return self.gate.update_and_get_gates(features, num_seen_classes, task_idx)

    def refresh_due(self, z_curr, z_anchor, epoch_idx: int, batch_idx: int,
                    legacy_refresh_epochs: int = 10) -> Optional[bool]:
        """None means 'use the caller's existing fixed-refresh rule'."""
        if self.refresher is None:
            return None
        return self.refresher.step_and_check(
            z_curr, z_anchor, epoch_idx, batch_idx, legacy_refresh_epochs)

    # -- Domain II: bidirectional scale / isometry --------------------------
    def effective_lambda_bi(self, num_new_classes: int,
                            num_old_classes: int) -> Optional[float]:
        if self.bi is None:
            return None
        return self.bi.compute_effective_lambda_bi(num_new_classes, num_old_classes)

    def bi_isometry_loss(self, z_old, z_new, a_old_to_new, d_new_to_old,
                         num_new_classes: int, num_old_classes: int,
                         linear_A=None, linear_D=None):
        """Return (total_loss, stats) or None.  Caller decides how to add it."""
        if self.bi is None:
            return None
        return self.bi(z_old, z_new, a_old_to_new, d_new_to_old,
                       num_new_classes, num_old_classes, linear_A, linear_D)

    # -- Domain I: discriminative spectral router ---------------------------
    def spectral_masks(self, z, labels=None, grad_z=None):
        """Return (u_k, weights_k, k_eff, M_A, M_D) or None."""
        if self.router is None:
            return None
        u_k, w_k, k_eff = self.router.extract_subspace_and_weights(z, labels, grad_z)
        u_k2, w_k2, _ = self.router.extract_subspace_and_weights(z, labels, grad_z)
        m_a, m_d = self.router.build_routed_projections(u_k, w_k, u_k2, w_k2)
        return u_k, w_k, k_eff, m_a, m_d

    def discriminative_old_basis(self, z, labels=None, grad_z=None, covs=None):
        """Return (SxS discriminative orthonormal basis, S-dim energy) or None.

        CYCLE-03 C002/C003: same-shape replacement for the unsupervised `U_old`
        built at lebt_controller.build(). Legacy (router None) -> None, so the
        caller keeps the verbatim eigh(Sig_n) path.  C007 passes stored old-class
        covariances for the whitened Fisher geometry.
        """
        if self.router is None:
            return None
        return self.router.build_full_discriminative_basis(z, labels, grad_z, covs=covs)

    def mahalanobis_predictive_fisher_old_basis(
        self, means, precision_matrices, normalize_features: bool = False
    ):
        """Return the readout-predictive Fisher basis in raw H6 feature coordinates."""
        if self.router is None:
            return None
        return self.router.build_mahalanobis_predictive_fisher_basis(
            means, precision_matrices, normalize_features=normalize_features
        )

    # -- Domain III: covariance shrinkage / angular SCC ---------------------
    def shrink_covs(self, old_covs, transform_matrix, hop_counts, sample_counts):
        if self.cov is None or not self.cfg.use_cov_shrinkage:
            return None
        return self.cov.transport_and_shrink_covariances(
            old_covs, transform_matrix, hop_counts, sample_counts)

    def angular_scc(self, z_old, z_new, old_means_prev, old_means_curr):
        if self.cov is None:
            return None
        return self.cov.compute_angular_scc_and_separation(
            z_old, z_new, old_means_prev, old_means_curr)

    # -- Domain IV: APG / Bayes calibration ---------------------------------
    def amap_apg_separability_gain(self, sep_loss: float) -> float:
        """Bounded APG old-class protection gain in [1/(1+c), 1] from separability loss."""
        if self.cfg is None or not getattr(self.cfg, "use_amap_separability_apg", False):
            return 1.0
        c = max(0.0, float(getattr(self.cfg, "amap_separability_scale", 1.0)))
        loss = max(0.0, min(1.0, float(sep_loss)))
        return 1.0 / (1.0 + c * loss)

    def adaptive_old_k(self, num_old_classes: int) -> Optional[int]:
        if self.readout is None or not self.cfg.use_adaptive_old_k:
            return None
        return self.readout.get_adaptive_old_k(num_old_classes)

    def calibrated_logits(self, features, means, covs, hop_counts, num_old_classes):
        if self.readout is None or not self.cfg.use_bayes_temp_calib:
            return None
        return self.readout.compute_calibrated_bayes_logits(
            features, means, covs, hop_counts, num_old_classes)

    def fuse_logits(self, bayes_logits, raw_mahal_logits, g_apg=1.0):
        if self.readout is None:
            return None
        return self.readout.fuse_readout_logits(bayes_logits, raw_mahal_logits, g_apg)

    # -- Module 6: telemetry ------------------------------------------------
    def log_task(self, **kwargs):
        """Append one task record in memory; returns the entry or None."""
        if self.telemetry is None:
            return None
        return self.telemetry.log_task_diagnostics(**kwargs)

    def telemetry_records(self):
        return self.telemetry.records if self.telemetry is not None else []
