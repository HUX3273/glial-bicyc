# -*- coding: utf-8 -*-
"""C111 FNIR: Functional-Nullspace Innovation Reinvestment."""
from __future__ import annotations
from typing import Dict, Tuple
import torch
import torch.nn.functional as F


def _sym(x: torch.Tensor) -> torch.Tensor:
    return 0.5 * (x + x.transpose(-1, -2))


@torch.no_grad()
def old_readout_margin_fisher(means: torch.Tensor, precisions: torch.Tensor,
                              normalize: bool = True) -> Tuple[torch.Tensor, Dict[str, float]]:
    """PSD Fisher of local old-class Mahalanobis decision-margin Jacobians."""
    mu = torch.as_tensor(means).detach().float()
    precision = torch.as_tensor(precisions, device=mu.device).detach().float()
    if mu.ndim != 2:
        raise ValueError("means must be [C,D]")
    c, d = mu.shape
    zero = torch.zeros((d, d), device=mu.device, dtype=torch.float32)
    if c < 2:
        return zero, {"fnir_old_classes": float(c), "fnir_old_trace": 0.0,
                      "fnir_old_rank": 0.0}
    if precision.shape != (c, d, d):
        raise ValueError("precisions must be [C,D,D]")
    if not (torch.isfinite(mu).all() and torch.isfinite(precision).all()):
        return zero, {"fnir_old_classes": float(c), "fnir_old_trace": 0.0,
                      "fnir_old_rank": 0.0}
    raw_norms = mu.norm(dim=1)
    if normalize and bool((raw_norms <= 1e-12).any()):
        return zero, {"fnir_old_classes": float(c), "fnir_old_trace": 0.0,
                      "fnir_old_rank": 0.0}
    norms = raw_norms.clamp_min(1e-12)
    precision = _sym(precision)
    u = F.normalize(mu, p=2, dim=1) if normalize else mu
    diff = u[:, None, :] - u[None, :, :]
    weighted = torch.einsum("cjd,jde->cje", diff, precision)
    scores = (weighted * diff).sum(dim=-1)
    scores.fill_diagonal_(float("inf"))
    competitor = scores.argmin(dim=1)
    rows = []
    for idx in range(c):
        j = int(competitor[idx].item())
        delta = u[idx] - u[j]
        grad_u = 2.0 * (precision[j] @ delta)
        if normalize:
            grad_z = (grad_u - torch.dot(grad_u, u[idx]) * u[idx]) / norms[idx]
        else:
            grad_z = grad_u
        rows.append(grad_z)
    jac = torch.stack(rows, dim=0)
    fisher = _sym(jac.transpose(0, 1) @ jac / float(c))
    eig = torch.linalg.eigvalsh(fisher).clamp_min(0.0)
    tol = max(float(eig.max().item()) * 1e-6, 1e-12)
    return fisher, {
        "fnir_old_classes": float(c),
        "fnir_old_trace": float(torch.trace(fisher).item()),
        "fnir_old_rank": float((eig > tol).sum().item()),
        "fnir_old_margin_grad_mean": float(jac.norm(dim=1).mean().item()),
    }


@torch.no_grad()
def empirical_ce_fisher(logits: torch.Tensor, targets: torch.Tensor,
                        classifier_weight: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
    """Exact per-example CE feature gradients and their empirical Fisher."""
    z = logits.detach().float()
    y = targets.detach().long().reshape(-1)
    w = classifier_weight.detach().float()
    if z.ndim != 2 or w.ndim != 2 or z.shape[1] != w.shape[0]:
        raise ValueError("expected logits [B,C] and classifier_weight [C,D]")
    if y.shape[0] != z.shape[0] or w.shape[1] < 1:
        raise ValueError("targets or classifier dimensions do not match")
    if not (torch.isfinite(z).all() and torch.isfinite(w).all()):
        raise FloatingPointError("non-finite CE Fisher input")
    residual = z.softmax(dim=1)
    residual.scatter_add_(1, y[:, None], -torch.ones_like(y[:, None], dtype=residual.dtype))
    per_example = residual @ w
    fisher = _sym(per_example.transpose(0, 1) @ per_example / max(1, z.shape[0]))
    return per_example, fisher


@torch.no_grad()
def functional_innovation_reinvestment(
    routed_ce_grad: torch.Tensor, logits: torch.Tensor, targets: torch.Tensor,
    classifier_weight: torch.Tensor, apg_operator: torch.Tensor,
    old_fisher: torch.Tensor,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Bounded CE-only reinvestment of APG-suppressed functional innovations."""
    routed = routed_ce_grad.detach().float()
    device = routed.device
    b, d = routed.shape
    zero = torch.zeros_like(routed)
    stats: Dict[str, float] = {
        "fnir_active": 0.0, "fnir_old_trace": 0.0, "fnir_new_trace": 0.0,
        "fnir_max_gen_eig": 0.0, "fnir_mean_gate": 0.0,
        "fnir_lost_norm": 0.0, "fnir_corr_norm": 0.0,
        "fnir_corr_raw_cos": 0.0, "fnir_negative_sample_frac": 0.0,
        "fnir_route_match_rel": 0.0, "fnir_apg_sym_err": 0.0,
    }
    if b < 1 or d < 1:
        return zero, stats
    per_example, f_new = empirical_ce_fisher(logits, targets, classifier_weight)
    raw = per_example / float(b)
    p = torch.as_tensor(apg_operator, device=device, dtype=torch.float32)
    f_old = torch.as_tensor(old_fisher, device=device, dtype=torch.float32)
    if p.shape != (d, d) or f_old.shape != (d, d):
        raise ValueError("APG operator / old Fisher dimension mismatch")
    p_sym = _sym(p)
    sym_err = float((p - p_sym).norm().item() / p.norm().clamp_min(1e-12).item())
    stats["fnir_apg_sym_err"] = sym_err
    if sym_err > 1e-4 or not (torch.isfinite(p).all() and torch.isfinite(f_old).all()):
        return zero, stats
    expected_routed = raw @ p.transpose(0, 1)
    route_err = float((expected_routed - routed).norm().item()
                      / expected_routed.norm().clamp_min(1e-12).item())
    stats["fnir_route_match_rel"] = route_err
    if route_err > 2e-3:
        return zero, stats

    p_eval, p_vec = torch.linalg.eigh(p_sym)
    attenuation = (1.0 - p_eval).clamp_min(0.0)
    if float(attenuation.max().item()) <= 1e-8:
        return zero, stats
    attenuator = (p_vec * attenuation.unsqueeze(0)) @ p_vec.transpose(0, 1)
    lost = raw @ attenuator.transpose(0, 1)
    lost_norm = lost.norm()
    stats["fnir_lost_norm"] = float(lost_norm.item())
    if not torch.isfinite(lost_norm) or float(lost_norm.item()) <= 1e-12:
        return zero, stats

    old_trace = torch.trace(_sym(f_old)).clamp_min(0.0)
    new_trace = torch.trace(f_new).clamp_min(0.0)
    stats["fnir_old_trace"] = float(old_trace.item())
    stats["fnir_new_trace"] = float(new_trace.item())
    if float(old_trace.item()) <= 1e-12 or float(new_trace.item()) <= 1e-12:
        return zero, stats
    old_n = _sym(f_old) / old_trace
    new_n = f_new / new_trace
    eye = torch.eye(d, device=device, dtype=torch.float32)
    metric = _sym(old_n) + eye / float(d)
    r_eval, r_vec = torch.linalg.eigh(metric)
    r_eval = r_eval.clamp_min(1.0 / float(d))
    r_sqrt = (r_vec * r_eval.sqrt().unsqueeze(0)) @ r_vec.transpose(0, 1)
    r_inv_sqrt = (r_vec * r_eval.rsqrt().unsqueeze(0)) @ r_vec.transpose(0, 1)
    whitened_new = _sym(r_inv_sqrt @ new_n @ r_inv_sqrt)
    eig, q = torch.linalg.eigh(whitened_new)
    eig = eig.clamp_min(0.0)
    gate = eig / (1.0 + eig)
    spectral_gate = (q * gate.unsqueeze(0)) @ q.transpose(0, 1)
    correction = ((lost @ r_sqrt) @ spectral_gate) @ r_inv_sqrt
    # Keep the output inside APG's attenuated eigenspace; the generalized
    # metric may mix coordinates, but it must not reinject APG-amplified axes.
    correction = correction @ attenuator.transpose(0, 1)
    corr_norm = correction.norm()
    if not torch.isfinite(corr_norm) or float(corr_norm.item()) <= 1e-12:
        return zero, stats
    correction = correction * torch.clamp(lost_norm / corr_norm, max=1.0)

    raw_dot = (raw * correction).sum(dim=1)
    negative = raw_dot < 0
    correction = correction.masked_fill(negative[:, None], 0.0)
    stats["fnir_negative_sample_frac"] = float(negative.float().mean().item())
    corr_norm = correction.norm()
    if float(corr_norm.item()) <= 1e-12:
        return zero, stats
    raw_cos = float((raw * correction).sum().item()
                    / (raw.norm().item() * corr_norm.item() + 1e-12))
    stats.update({
        "fnir_corr_norm": float(corr_norm.item()),
        "fnir_corr_raw_cos": raw_cos,
        "fnir_max_gen_eig": float(eig.max().item()),
        "fnir_mean_gate": float(gate.mean().item()),
        "fnir_active": 1.0,
    })
    return correction.to(dtype=routed_ce_grad.dtype), stats
