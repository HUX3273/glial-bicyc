"""LEBT spectral routing core — extracted verbatim from code_v1 (m_gslam.py).

REFACTOR NOTE (2026-11-25):
  This file is a MECHANICAL EXTRACTION of LEBTSpectralTransport + LEBTController
  (code_v1 m_gslam.py lines 2137-2859). The algorithm is unchanged line-for-line.
  Only the module boundary and imports were adjusted.
  Verified equivalent by scripts/verify_refactor_equivalence.py.

Terminology (fixed, use these names everywhere):
  P_A / P_D   : spectral masks for the A (old->new) and D (new->old) directions
  M_A / M_D   : diagonal mask values in the old basis, shape (S,)
  U_old       : eigenbasis of the old-feature second-moment (S x S)
  CONS        : persistent 64x64 symmetric confirmation operator (R1)
  PRIME       : slow eligibility operator (R1)
  r_j         : per-domain injection mass = total_readout - inherited_readout
"""
from __future__ import annotations
import copy
import hashlib
import math
import os

import numpy as np
import torch
import torch.nn.functional as F

from .glial_mask import build_from_env as _build_glial
from .pgq_state import safe_cholesky_pgq


# =============================================================================
# C039 — Trace-Normalized QMC Slow-State Covariance (TNSC)
# -----------------------------------------------------------------------------
# Routed adaptation transports the stored class Gaussians (means/covs/covs_raw)
# through the actual deployed map A_g, while the persistent LEBT slow operator
# C_slow stayed in the pre-transport frame until the next build() blended it
# with the new-frame within-class scatter.  C039 pushes C_slow through the same
# full-support QMC map A_g over every old class, renormalizes the transported
# operator to unit trace (orientation transport without scalar dose), and
# blends it with the normalized post-transport raw scatter via the existing tau.
# Default-off; the H6-AR config enables the flag.
# =============================================================================
C039_TRACE_EPS = 1e-12
C039_PSD_ATOL = 2e-5
C039_ASYM_ATOL = 1e-6
C039_TRACE_ATOL = 2e-5


def c039_enabled(appr) -> bool:
    if os.environ.get("GLIA_H6_VARIANT", "legacy").strip() != "H6-AR":
        return False
    hooks = getattr(appr, "_h6_hooks", None)
    cfg = getattr(hooks, "cfg", None)
    return bool(cfg is not None and getattr(cfg, "use_qmc_slow_operator_transport", False))


def c039_sym(M):
    return 0.5 * (M + M.transpose(-1, -2))


def c039_trace_normalize(M, eps=C039_TRACE_EPS):
    """Return (M / tr(M), tr(M)) for a detached float32 operator; never mutates M."""
    M = c039_sym(M.detach().float())
    trace = torch.diagonal(M, dim1=-2, dim2=-1).sum()
    if not bool(torch.isfinite(trace)):
        raise FloatingPointError("C039 non-finite operator trace")
    if float(trace) <= eps:
        raise RuntimeError("C039 cannot normalize a zero/near-zero operator")
    out = M / trace
    if not bool(torch.isfinite(out).all()):
        raise FloatingPointError("C039 non-finite normalized operator")
    return out, float(trace)


def c039_scalar_stats(C, T, Tn, after, stats):
    """Add the trace/shape/PSD scalar diagnostics of one commit to ``stats``."""
    Cn, _ = c039_trace_normalize(C)
    stats["c039_tnsc_shape_change_rel"] = float(
        torch.linalg.matrix_norm(Tn - Cn, ord="fro")
        / torch.linalg.matrix_norm(Cn, ord="fro").clamp_min(C039_TRACE_EPS))
    stats["c039_tnsc_frame_correction_rel"] = float(
        torch.linalg.matrix_norm(T - C, ord="fro")
        / torch.linalg.matrix_norm(C, ord="fro").clamp_min(C039_TRACE_EPS))
    stats["c039_tnsc_trace_before"] = float(torch.diagonal(C).sum())
    stats["c039_tnsc_trace_transport_raw"] = float(torch.diagonal(T).sum())
    stats["c039_tnsc_trace_transport_normalized"] = float(torch.diagonal(Tn).sum())
    stats["c039_tnsc_trace_after"] = float(torch.diagonal(after).sum())
    stats["c039_tnsc_psd_min_eig"] = float(torch.linalg.eigvalsh(c039_sym(after)).min())
    stats["c039_tnsc_asymmetry"] = float((after - after.t()).abs().max())
    return stats


@torch.no_grad()
def c039_qmc_covariance_pushforward(A_g, old_means, old_covs, quadrature_state, device):
    """Return T = mean_c Cov(A_g(mu_c + Z L_c^T)) and compact diagnostics.

    ``A_g`` is the actual deployed routed LEBTSpectralTransport (already eval).
    ``old_means`` is [C,S], ``old_covs`` is [C,S,S] pre-adaptation stored
    Gaussian covariances, ``quadrature_state`` is the registered QMC-GC state
    owning the fixed design Z.  The mean displacement is intentionally absent:
    C_slow is an energy/covariance operator, not a distribution mean.
    """
    if A_g is None or old_means is None or old_covs is None or quadrature_state is None:
        raise RuntimeError("C039 requires A_g, old_means, old_covs and quadrature_state")
    if old_covs.ndim != 3 or old_covs.shape[-1] != old_covs.shape[-2]:
        raise ValueError("C039 old_covs must be [C,S,S]")
    if old_means.ndim != 2:
        raise ValueError("C039 old_means must be [C,S]")
    n_classes, dim = int(old_covs.shape[0]), int(old_covs.shape[-1])
    if int(old_means.shape[0]) != n_classes or int(old_means.shape[1]) != dim:
        raise ValueError("C039 old_means/old_covs shape mismatch")
    if n_classes < 1 or dim < 1:
        raise ValueError("C039 requires at least one class and positive feature dimension")
    if not bool(torch.isfinite(old_covs).all()):
        raise FloatingPointError("C039 non-finite old covariance")
    if not bool(torch.isfinite(old_means).all()):
        raise FloatingPointError("C039 non-finite old mean")
    if hasattr(A_g, "training") and bool(A_g.training):
        A_g.eval()
    Z = quadrature_state._Z_on(device).detach().float()
    if Z.ndim != 2 or int(Z.shape[0]) <= 1 or int(Z.shape[1]) != dim:
        raise ValueError("C039 QMC design must be [N>1,S]")
    if not bool(torch.isfinite(Z).all()):
        raise FloatingPointError("C039 non-finite QMC design")
    n_points = int(Z.shape[0])
    total = torch.zeros((dim, dim), dtype=torch.float32, device=device)
    jitter_count = 0
    fallback_count = 0
    jitter_max = 0.0
    for c in range(n_classes):
        mu_c = old_means[c].detach().to(device=device, dtype=torch.float32)
        Sigma_c = c039_sym(old_covs[c].detach().to(device=device, dtype=torch.float32))
        L_c, jitter, fallback = safe_cholesky_pgq(Sigma_c)
        jitter_count += int(float(jitter) > 0.0)
        fallback_count += int(bool(fallback))
        jitter_max = max(jitter_max, float(jitter))
        X_c = mu_c.unsqueeze(0) + Z @ L_c.t()          # [N,S]
        Y_c = A_g(X_c)                                 # actual routed map, no Jacobian
        if tuple(Y_c.shape) != (n_points, dim):
            raise RuntimeError("C039 mapped cloud shape mismatch")
        if not bool(torch.isfinite(Y_c).all()):
            raise FloatingPointError("C039 non-finite mapped cloud")
        centered_Y = Y_c - Y_c.mean(dim=0, keepdim=True)
        T_c = (centered_Y.t() @ centered_Y) / float(n_points - 1)
        total += c039_sym(T_c)
    T = c039_sym(total / float(n_classes))
    if not bool(torch.isfinite(T).all()):
        raise FloatingPointError("C039 non-finite transported operator")
    stats = {
        "c039_tnsc_n_classes": n_classes,
        "c039_tnsc_qmc_points": n_points,
        "c039_tnsc_jitter_count": int(jitter_count),
        "c039_tnsc_fallback_count": int(fallback_count),
        "c039_tnsc_jitter_max": float(jitter_max),
    }
    return T.detach(), stats


@torch.no_grad()
def c039_commit_slow_operator(controller, old_means, old_covs, A_g):
    """Transport an existing C_slow exactly once at an active boundary."""
    appr = controller.appr
    if not c039_enabled(appr):
        return None
    if old_means is None or old_covs is None or A_g is None:
        raise RuntimeError("C039 active boundary lacks old state or routed map")
    if int(old_means.shape[0]) != int(old_covs.shape[0]):
        raise ValueError("C039 old mean/covariance class count mismatch")
    n_old = int(old_covs.shape[0])
    pgq = getattr(appr, "_pgq", None)
    if pgq is None or pgq.mode != "qmc_gaussian_closure":
        raise RuntimeError("C039 requires the registered QMC-GC state")
    if controller.C_slow is None:
        # Pre-onset is intentionally parent-identical. This is a skip, not init.
        return {
            "c039_tnsc_applied": 0,
            "c039_tnsc_skip_reason": "missing_previous_slow_operator",
            "c039_tnsc_commit_count": int(controller._c039_tnsc_commit_count),
            "c039_tnsc_n_classes": n_old,
            "c039_tnsc_qmc_points": int(pgq.N),
            "c039_tnsc_diag_complete": True,
        }
    if appr.covs_raw is None or int(appr.covs_raw.shape[0]) < n_old:
        raise RuntimeError("C039 post-adapt raw covariance state is missing")

    C = c039_sym(controller.C_slow.detach().float())
    T, stats = c039_qmc_covariance_pushforward(
        A_g, old_means, old_covs, pgq, C.device)
    Tn, raw_trace_T = c039_trace_normalize(T)

    # Post-adapt unshrunk raw covariance in the new feature frame.
    Sig = appr.covs_raw[:n_old].detach().to(device=C.device, dtype=torch.float32).mean(dim=0)
    Sig = c039_sym(Sig)
    Sn, raw_trace_Sig = c039_trace_normalize(Sig)
    tau = float(controller.tau)
    after = c039_sym(tau * Tn + (1.0 - tau) * Sn)

    stats = c039_scalar_stats(C, T, Tn, after, stats)
    stats["c039_tnsc_trace_current_raw"] = float(raw_trace_Sig)
    stats["c039_tnsc_trace_after_error"] = abs(stats["c039_tnsc_trace_after"] - 1.0)
    if not bool(torch.isfinite(after).all()):
        raise FloatingPointError("C039 non-finite updated C_slow")
    if stats["c039_tnsc_psd_min_eig"] < -C039_PSD_ATOL:
        raise RuntimeError("C039 final C_slow violates PSD tolerance")
    if stats["c039_tnsc_asymmetry"] > C039_ASYM_ATOL:
        raise RuntimeError("C039 final C_slow is not symmetric")
    if stats["c039_tnsc_trace_after_error"] > C039_TRACE_ATOL:
        raise RuntimeError("C039 final C_slow is not trace normalized")

    # Only this persistent state is modified. Do not touch means/covs/covs_raw,
    # model/adapter parameters, P_A/P_D, optimizers or class-hop counters.
    controller.C_slow = after.detach()
    controller._c039_tnsc_commit_count += 1
    stats.update({
        "c039_tnsc_applied": 1,
        "c039_tnsc_skip_reason": None,
        "c039_tnsc_commit_count": int(controller._c039_tnsc_commit_count),
        "c039_tnsc_diag_complete": True,
    })
    controller._c039_tnsc_last_record = dict(stats)

    # The build record for this task is already present. Merge for glial_diag;
    # do not append a duplicate basis record.
    for rec in reversed(controller.records):
        if int(rec.get("task", -1)) == int(getattr(controller, "_r1_task", -1)):
            rec.update(stats)
            break
    return dict(stats)


C039_REQUIRED_DIAG_KEYS = (
    "c039_tnsc_applied", "c039_tnsc_commit_count",
    "c039_tnsc_n_classes", "c039_tnsc_qmc_points",
    "c039_tnsc_trace_before", "c039_tnsc_trace_transport_raw",
    "c039_tnsc_trace_transport_normalized", "c039_tnsc_trace_after",
    "c039_tnsc_shape_change_rel", "c039_tnsc_frame_correction_rel",
    "c039_tnsc_psd_min_eig", "c039_tnsc_asymmetry",
    "c039_tnsc_jitter_count", "c039_tnsc_fallback_count",
    "c039_tnsc_diag_complete",
)
C039_OPTIONAL_DIAG_KEYS = (
    "c039_tnsc_skip_reason", "c039_tnsc_jitter_max",
    "c039_tnsc_trace_current_raw", "c039_tnsc_trace_after_error",
)


# =============================================================================
# ECAF — Engram-Conditioned Astrocytic Fisher Capture (Brain 2026-11-26)
# -----------------------------------------------------------------------------
# The mechanism changes WHAT the glial controller protects, not how hard it pushes:
#
#   layer 1  fisher_discriminative_basis  -> the object called "old memory" is the
#            between-class discriminative subspace, not the intra-class covariance
#            energy (a high-variance direction can carry zero class information).
#   layer 2  class-conditional reactivation r_c  -> the identity that is re-touched
#            is a CLASS (engram), read off the stored Gaussian statistics; no images.
#   layer 3  eligibility e_c + event nu_b + capture a_c -> protection only grows
#            when local re-touch and a learning event coincide.
#   layer 4  capture_operator  -> the capture becomes a PSD-bounded increment of the
#            D router, spent only in the transport space the base mask left closed.
#   layer 5  engram topology loss -> the A router may move the old prototypes, but not
#            arbitrarily distort the between-class geometry it is supposed to keep.
#
# All four functions below are pure (no state, no RNG) so they can be tested without
# a training loop; scripts/test_ecaf_ops.py asserts the invariants quoted in the docs.
# =============================================================================

@torch.no_grad()
def fisher_discriminative_basis(means, covs, reg_rel=1e-2, cover=0.9, kmax=32,
                                jitter=1e-6, max_tries=5):
    """Regularised Fisher operator of the stored old-class Gaussians.

        S_w = mean_c Cov_c                 (intra-class scatter, uniform pi_c)
        S_b = mean_c (mu_c - mu_bar)(..)^T (inter-class scatter)
        R   = (S_w + lambda I)^-1/2 ;  F = R S_b R ;  F = V diag(eig) V^T

    Implemented through the Cholesky factor A = S_w + lambda I = L L^T, so no explicit
    inverse square root is formed:

        L^-1 S_b L^-T = (1/C) Y Y^T ,  Y = L^-1 (mu_c - mu_bar)^T
        v_k = L^-T w_k                 (A-orthonormal Fisher directions)

    `lambda` is RELATIVE to the feature scale, lambda = reg_rel * tr(S_w)/S, because an
    absolute constant is meaningless across feature norms / budgets.

    Returns a dict with
        U_F : (S, K) orthonormal basis of the leading discriminative subspace
        eig : (S,)   Fisher eigenvalues, descending
        p   : (S,)   eig / sum(eig)          (discriminative energy share)
        K   : int    leading count by cumulative share `cover` (not the covariance K90)
        L   : (S,S)  Cholesky factor of S_w + lambda I (reused by the capture vectors)
        mubar : (S,)
        vhat  : (C,S) unit class Fisher vectors R (mu_c - mu_bar), rows
        reg   : float lambda actually used
    """
    mu = means.detach().float()
    C, S = mu.shape
    if C < 2:
        return None
    Sw = covs.detach().float().mean(0)
    Sw = 0.5 * (Sw + Sw.t())
    tr = torch.diagonal(Sw).sum().clamp_min(1e-12)
    reg = float(reg_rel) * float(tr) / S
    I = torch.eye(S, device=mu.device, dtype=mu.dtype)
    A = Sw + (reg + float(jitter)) * I
    A = 0.5 * (A + A.t())
    L = None
    for i in range(max_tries):
        try:
            L = torch.linalg.cholesky(A + (10.0 ** i) * float(jitter) * I)
            break
        except Exception:
            L = None
    if L is None:                                    # pragma: no cover (degenerate)
        return None
    mubar = mu.mean(0)
    Mc = mu - mubar.unsqueeze(0)                     # (C,S)
    Y = torch.linalg.solve_triangular(L, Mc.t(), upper=False)      # L^-1 Mc^T (S,C)
    M = (Y @ Y.t()) / float(C)
    M = 0.5 * (M + M.t())
    ev, W = torch.linalg.eigh(M)
    ev = ev.flip(0).clamp_min(0.0)
    W = W.flip(1)
    tot = ev.sum().clamp_min(1e-12)
    p = ev / tot
    cum = torch.cumsum(p, 0)
    K = int((cum < float(cover)).sum().item()) + 1
    K = max(1, min(K, int(kmax), S))
    V = torch.linalg.solve_triangular(L.t(), W, upper=True)        # L^-T W (S,S)
    # SVD instead of QR: V's column norms can span orders of magnitude when A is
    # ill-conditioned, and we only need the subspace, not a triangular factor.
    U_F = torch.linalg.svd(V[:, :K], full_matrices=False)[0]
    Vc = Y.t()                                       # rows = R (mu_c - mu_bar)
    vhat = torch.nn.functional.normalize(Vc, p=2, dim=1)
    return {"U_F": U_F.detach(), "eig": ev.detach(), "p": p.detach(), "K": int(K),
            "L": L.detach(), "mubar": mubar.detach(), "vhat": vhat.detach(),
            "reg": float(reg)}


@torch.no_grad()
def discriminative_share(U_old, U_F, p, K):
    """Project the Fisher energy onto the modes of `U_old` (share, sums to 1).

    s_j = sum_k p_k (u_F,k . u_old,j)^2.  Both bases are orthonormal, so
    sum_j s_j = sum_k p_k over the retained k, hence a proper energy profile that the
    existing `_consolidation` soft threshold can consume unchanged.  This is the
    minimal substitution: same code path, same 0..1 scale, different object.
    """
    w = p[:K]
    w = w / w.sum().clamp_min(1e-12)
    A = U_old.t() @ U_F[:, :K]                       # (S_old, K)
    s = (A * A) @ w
    return s / s.sum().clamp_min(1e-12)


@torch.no_grad()
def fisher_d_operator(U_F, S, floor_D):
    """Base D router in the DISCRIMINATIVE coordinates (Brain §2.1).

        P_D^0 = floor_D * I + (1 - floor_D) * U_F U_F^T

    Full residual transport inside the old classes' discriminative subspace, floor
    everywhere else. This cannot be written as a diagonal mask in the covariance
    eigenbasis: a K-dim subspace projected on S covariance modes is spread over all
    of them (measured on the real task-1 state: top-8 modes carry 0.19 of the share,
    and the 90%-cover point lands at 43/64 modes -- i.e. the "per-mode profile" would
    have protected two thirds of the space and meant nothing). The operator is
    therefore kept as a genuine S x S PSD matrix; `M_D` survives only as the
    diagnostic diagonal in the covariance basis.
    """
    I = torch.eye(S, device=U_F.device, dtype=U_F.dtype)
    P = float(floor_D) * I + (1.0 - float(floor_D)) * (U_F @ U_F.t())
    return 0.5 * (P + P.t())


@torch.no_grad()
def half_complement(P0):
    """B = (I - P0)^{1/2} for a symmetric P0 with 0 <= P0 <= I (one eigendecomposition).

    Used once per task so the per-batch capture update is a single congruence
    P_eff = P0 + eta B G B instead of an eigh per training step.
    """
    ev, U = torch.linalg.eigh(0.5 * (P0 + P0.t()))
    s = torch.sqrt((1.0 - ev).clamp_min(0.0))
    B = (U * s) @ U.t()
    return 0.5 * (B + B.t())


@torch.no_grad()
def capture_operator(P0, B, G, eta):
    """PSD-bounded D-router increment (Brain §2.4).

        P_eff = P0 + eta (I - P0)^1/2 G (I - P0)^1/2 ,   0 <= eta <= 1

    With G <= I,  x^T P_eff x <= sum_j lam_j y_j^2 + eta sum_j (1-lam_j) y_j^2 <= ||x||^2,
    so 0 <= P0 <= P_eff <= I for every eta in [0,1]: no negative transport eigenvalue,
    no breach of the upper bound, capture can only use transport space the base mask
    left closed, and G = 0 returns P0 exactly.

    Returns (P_eff, increment_matrix).
    """
    inc = (B @ G @ B)
    inc = 0.5 * (inc + inc.t())
    P = P0 + float(eta) * inc
    P = 0.5 * (P + P.t())
    return P, inc


def capture_gram(vhat, a):
    """G = sum_c a_c vhat_c vhat_c^T normalised to G <= I (max eigenvalue <= 1)."""
    if vhat is None or a is None or a.numel() == 0:
        return None
    a = a.clamp(0.0, 1.0)
    G = (vhat * a.unsqueeze(1)).t() @ vhat
    G = 0.5 * (G + G.t())
    lam = float(torch.linalg.eigvalsh(G).max())
    if lam > 1.0:
        G = G / lam
    return G


# ---------------------------------------------------------------------------
# ECAF-R: old-class posterior as the object the D router preserves
# ---------------------------------------------------------------------------

@torch.no_grad()
def gauss_stats(means, covs, jitter_rel=1e-4):
    """Batched Gaussian sufficient statistics for the old-class posterior.

        log pi_c(z) = -0.5 d_c^2(z) - 0.5 log|Sigma_c| + log(1/C)

    Returns dict(mu, prec, logdet, logpi, chol).  `chol` is the Cholesky factor used
    for exemplar-free sampling; `prec` for the Mahalanobis term.  One relative jitter
    (1e-4 * mean diag) keeps both well conditioned without changing the scale.
    """
    mu = means.detach().float()
    C, S = mu.shape
    cov = covs.detach().float().clone()
    cov = 0.5 * (cov + cov.transpose(1, 2))
    d = torch.diagonal(cov, dim1=1, dim2=2).mean().clamp_min(1e-8)
    eye = torch.eye(S, device=cov.device, dtype=cov.dtype)
    # Jitter LADDER: transported covariances can be rank deficient (an adapter that
    # collapses directions), and a fixed 1e-4*mean(diag) is then not enough -- this
    # killed one round-5 arm at task 8 with "leading minor of order 53 is not
    # positive-definite".  Escalate until Cholesky succeeds.
    jit = float(jitter_rel) * float(d) + 1e-8
    chol = None
    for _ in range(8):
        try:
            chol = torch.linalg.cholesky(cov + jit * eye)
            break
        except Exception:
            jit *= 10.0
            chol = None
    if chol is None:
        raise RuntimeError("gauss_stats: covariance not PD even after jitter ladder")
    cov = cov + jit * eye
    logdet = 2.0 * torch.log(torch.diagonal(chol, dim1=1, dim2=2)).sum(-1)
    return {"mu": mu, "prec": torch.cholesky_inverse(chol), "logdet": logdet,
            "logpi": torch.full((C,), -float(np.log(C)), device=mu.device),
            "chol": chol, "cov": cov}


def posterior_logits(z, st, tau=1.0):
    """(B,C) tempered log posterior of each row of z under the stored Gaussians.

        log pi_c(z) = [ -0.5 d_c^2(z) - 0.5 log|Sigma_c| + log(1/C) ] / tau

    WHY tau: the un-tempered posterior is SATURATED on 64-d features. Measured on the
    real statistics: logits span [-6046, +47] and a 0.5 sigma perturbation of a sample
    leaves |p - q| = 0 in float32, so KL = 0 and dKL/dz = 0 exactly -- the relational
    loss would never produce a gradient.  With tau = S = 64 the posterior is expressed
    in the same units as the reactivation gate q_i (exp(-d^2/2S)), which keeps the
    ordering (argmax) and the relative structure while leaving a usable gradient.
    """
    diff = z.unsqueeze(1) - st["mu"].unsqueeze(0)                     # (B,C,S)
    tmp = torch.einsum("bcs,cst->bct", diff, st["prec"])
    d2 = (tmp * diff).sum(-1).clamp_min(0.0)                          # (B,C)
    logits = (-0.5 * d2 - 0.5 * st["logdet"] + st["logpi"]) / float(tau)
    return logits, d2


@torch.no_grad()
def psd_sqrt(cov):
    """Batched symmetric PSD square root: U diag(sqrt(max(eig,0))) U^T."""
    S = 0.5 * (cov + cov.transpose(-1, -2))
    ev, U = torch.linalg.eigh(S)
    ev = ev.clamp_min(0.0)
    return (U * ev.sqrt().unsqueeze(-2)) @ U.transpose(-1, -2)


def gaussian_w2_sq(mu_a, cov_a, mu_b, cov_b, jitter=1e-6):
    """Batched squared 2-Wasserstein distance between Gaussians.

        W2^2 = ||mu_a - mu_b||^2 + tr(A + B - 2 (A^{1/2} B A^{1/2})^{1/2})

    `cov_b` is the FIXED target (old-class covariance), `cov_a` carries the gradient.
    Both are jittered and symmetrised before any square root, and the eigenvalues are
    clipped at 0 -- sample covariances from a few hundred points are routinely
    rank-deficient, and a naive sqrt then returns NaN.
    """
    dmu = ((mu_a - mu_b) ** 2).sum(-1)
    S = mu_a.shape[-1]
    eye = torch.eye(S, device=cov_a.device, dtype=cov_a.dtype)
    j = float(jitter) * torch.diagonal(cov_b, dim1=-2, dim2=-1).mean().clamp_min(1e-8)
    A = cov_a + j * eye
    B = cov_b + j * eye
    A_half = psd_sqrt(A)
    M = A_half @ B @ A_half
    ev, _ = torch.linalg.eigh(0.5 * (M + M.transpose(-1, -2)))
    tr_sqrt = ev.clamp_min(0.0).sqrt().sum(-1)
    tr_a = torch.diagonal(A, dim1=-2, dim2=-1).sum(-1)
    tr_b = torch.diagonal(B, dim1=-2, dim2=-1).sum(-1)
    return dmu + tr_a + tr_b - 2.0 * tr_sqrt


def pairwise_mahalanobis_relation(mu, cov, jitter=1e-6, row_chunk=16):
    """(C,C) symmetric matrix of the expected Mahalanobis discrimination margin.

    For z ~ N(mu_c, Sigma_c), E[delta_d(z)] = tr(Sigma_d^-1 Sigma_c)
                                            + (mu_c-mu_d)^T Sigma_d^-1 (mu_c-mu_d)
    and E[delta_c(z)] = S, so the one-way margin is that minus S.  Symmetrising:

        J_cd = 0.5 * [ tr(Sd^-1 Sc) + tr(Sc^-1 Sd)
                       + d^T (Sc^-1 + Sd^-1) d - 2S ],   d = mu_c - mu_d

    Properties that matter here:
      * J_cc = 0 exactly, J >= 0 for any two Gaussians (both terms are >= their minima);
      * it contains BOTH the mean gap and the scale/shape mismatch, because the
        Mahalanobis readout uses both;
      * **it is invariant to a common invertible affine map of all classes**
        (z -> Wz+b with every Sigma -> W Sigma W^T), which is exactly the freedom the
        W2 objective of round 6 refused to grant.
    """
    C, S = mu.shape
    eye = torch.eye(S, device=cov.device, dtype=cov.dtype)
    dg = torch.diagonal(cov, dim1=-2, dim2=-1).mean(-1).clamp_min(1e-8)
    cov = 0.5 * (cov + cov.transpose(-1, -2)) + (float(jitter) * dg).view(-1, 1, 1) * eye
    prec = torch.linalg.inv(cov)                                   # (C,S,S)
    # chunk over c so the (C,C,S,S) intermediate never materialises (C=90 would be 130MB)
    tr_pq = torch.empty(C, C, device=cov.device, dtype=cov.dtype)
    for i in range(0, C, max(1, int(row_chunk))):
        j = min(C, i + int(row_chunk))
        blk = torch.einsum("cij,dji->cd", prec[i:j], cov)          # tr(P_d S_c)
        tr_pq[i:j] = blk
    diff = mu.unsqueeze(1) - mu.unsqueeze(0)                       # (C,C,S)
    quad = torch.zeros(C, C, device=cov.device, dtype=cov.dtype)
    for i in range(0, C, max(1, int(row_chunk))):
        j = min(C, i + int(row_chunk))
        # P_c + P_d for the chunked rows only, otherwise the operand is the full
        # (C,C,S,S) block and einsum cannot broadcast against the row slice.
        quad[i:j] = torch.einsum("cdi,cdij,cdj->cd", diff[i:j],
                                 prec[i:j].unsqueeze(1) + prec.unsqueeze(0), diff[i:j])
    J = 0.5 * (tr_pq + tr_pq.t() + quad - 2.0 * S)
    J = 0.5 * (J + J.t())
    J.fill_diagonal_(0.0)
    return J.clamp_min(0.0)


def shrink_covs(cov, alpha1=1.0, alpha2=0.0):
    """Batched copy of BiCyC's `shrink_cov` -- the readout uses the shrunk covariance,
    so any quantity meant to describe the readout must use it too."""
    S = cov.shape[-1]
    eye = torch.eye(S, device=cov.device, dtype=cov.dtype)
    diag_mean = torch.diagonal(cov, dim1=-2, dim2=-1).mean(-1).view(-1, 1, 1)
    out = cov + alpha1 * diag_mean * eye
    if alpha2:
        mask = eye == 0.0
        out = out + alpha2 * cov[:, mask].mean(-1).view(-1, 1, 1) * (1.0 - eye)
    return out + 1e-8 * eye


def relational_kl(z_ref, z_map, st, S, klmax=50.0, tau=1.0):
    """Reactivation-weighted posterior KL  sum_i q_i KL[sg(pi(z_ref_i)) || pi(z_map_i)].

        q_i = exp(-min_c d_c^2(z_ref_i) / (2S))

    q_i is the "is this sample re-touching an old engram at all" gate: samples far from
    every old class contribute ~nothing, so the D router is no longer forced to pull
    them back to old coordinates.  z_ref is detached by construction (it is the
    teacher), z_map carries the gradient.  The per-sample KL is clamped only as a
    numerical guard (random D at task start can make it enormous); the clamp
    fraction is logged.

    Returns (loss, stats dict).
    """
    logit_p, d2_p = posterior_logits(z_ref.detach(), st, tau)
    logit_q, _ = posterior_logits(z_map, st, tau)
    logp = torch.log_softmax(logit_p, 1)
    logq = torch.log_softmax(logit_q, 1)
    kl = (logp.exp() * (logp - logq)).sum(1)                          # (B,)
    q = torch.exp(-0.5 * d2_p.min(1).values / float(S))               # (B,)
    clamped = (kl > float(klmax)).float().mean() if kl.numel() else kl.new_zeros(())
    kl = kl.clamp(max=float(klmax))
    denom = q.sum().clamp_min(1e-6)
    loss = (q * kl).sum() / denom
    return loss, {"kl": float(loss.detach()), "q": float(q.mean()),
                  "clamped": float(clamped), "n": int(kl.numel())}


# ---------------------------------------------------------------------------
# C020: decision-space transport.  The old-class posteriors are the OFFICIAL
# readout's own: argmin_c (z - mu_c)^T P_c (z - mu_c) after optional L2
# normalisation of z and mu_c (bicyc.Appr.eval).  Scores are tempered by an
# auto-temperature so the KL is dimensionless and has a usable gradient; the
# log-det term is deliberately omitted: the readout never uses it, so adding
# it would change the ordering the posterior is meant to preserve.
# ---------------------------------------------------------------------------

def readout_posterior_scores(z, mu, prec, normalize=False, tau=1.0):
    """(B,C) tempered readout scores  -0.5 * d_c^2(z) / tau  and the distances.

    Class loop instead of a (B,C,S,S) einsum: C is up to 90 at task 9 and the
    training batch is 256, so the dense temporary would be ~0.4 GB per call.
    d_c^2(z) = (z - mu_c)^T P_c (z - mu_c) is exactly the official readout's
    Mahalanobis score (after the same optional L2 normalisation of z and mu_c).
    """
    if normalize:
        z = F.normalize(z, dim=-1)
        mu = F.normalize(mu, dim=-1)
    cols = []
    for c in range(int(mu.shape[0])):
        dc = z - mu[c].unsqueeze(0)
        cols.append((dc @ prec[c] * dc).sum(-1))
    d2 = torch.stack(cols, 1).clamp_min(0.0)
    return -0.5 * d2 / float(tau), d2


def dose_matched_kl(kl_mean, mse_ref, state, beta=0.99, cap=1e4):
    """C021: express a posterior KL in the running loss units of the coordinate MSE.

    `state` carries the two detached EMAs ("kl", "mse") and is updated in place.
    Returns (kl_mean * scale, scale) where scale = mse_ema / max(kl_ema, 1e-8),
    clamped to [0, cap].  The scale depends only on running loss magnitudes of
    the two objectives: no task index, no protocol field, no gradient, no data.
    """
    k = float(kl_mean)
    m = float(mse_ref)
    ka = state.get("kl")
    ma = state.get("mse")
    state["kl"] = k if ka is None else beta * float(ka) + (1.0 - beta) * k
    state["mse"] = m if ma is None else beta * float(ma) + (1.0 - beta) * m
    scale = state["mse"] / max(state["kl"], 1e-8)
    if scale != scale:                                   # NaN guard
        scale = 1.0
    scale = min(max(scale, 0.0), float(cap))
    return kl_mean * scale, scale


class LEBTSpectralTransport(torch.nn.Module):
    """Residual spectral router around an official BiCyc MLP.

    y = x + P (mlp(x) - x) with P = U diag(M) U^T (symmetric PSD buffer).
    Parameters are exactly the official MLP's; the leaflet spectral mask only
    decides WHERE the residual transport is allowed to act.
    """
    def __init__(self, net, P):
        super().__init__()
        self.net = net
        self.register_buffer("P", P.detach().float(), persistent=False)

    def forward(self, x):
        return x + (self.net(x) - x) @ self.P


class LEBTController(torch.nn.Module):
    def __init__(self, appr, S=64, k_act=8, n_collect=512, tau=0.5,
                 floor_A=0.15, floor_D=0.15, bridge_D=0.55,
                 ca_width=0.7, ov_width=1.0,
                 shared=False, shuffle=False, seed=1993,
                 laa_arm="off", laa_recruit_k=16, laa_topm=16,
                 laa_ce_rel=0.25, laa_ce_hold=3, laa_ce_close=0.5, laa_ewma=0.98,
                 laa_warmup=20, laa_prime_decay_b=0.9996, laa_cons_decay_b=0.9988,
                 laa_event_cap=50, laa_b3_seed=1993):
        super().__init__()
        self.appr = appr
        self.S = int(S); self.k_act = int(k_act); self.n_collect = int(n_collect)
        self.tau = float(tau)
        self.floor_A = float(floor_A); self.floor_D = float(floor_D); self.bridge_D = float(bridge_D)
        self.ca_width = float(ca_width); self.ov_width = float(ov_width)
        self.shared = bool(shared); self.shuffle = bool(shuffle); self.seed = int(seed)
        self.device = appr.device
        self.C_slow = None          # (S,S) slow Ca trace as an ambient operator
        # C039 trace-normalized QMC slow-state transport (detached diagnostics only)
        self._c039_tnsc_last_record = None
        self._c039_tnsc_commit_count = 0
        self.U_old = None; self.U_new = None
        self.ca = None; self.ov = None; self.core = None; self.bridge = None
        self.ca_new = None; self.ov_new = None
        self.M_A = None; self.M_D = None; self.W_cyc = None; self.W_cyc_new = None
        self.P_A = None; self.P_D = None
        # glial_step bookkeeping (Brain 2026-11-26): zero modulation must be a true
        # no-op, and every non-zero step must rebuild BOTH routers in their own bases.
        self.glial_writes = 0
        self.glial_skips = 0
        self.glial_dM_D_max = 0.0
        self.glial_coord_err = 0.0
        self.version = 0
        self.records = []
        self.cyc_new = None; self.cyc_old = None
        self.transport_drift = None
        self.freeze = {}
        self._wrap_cache = {}
        # BRAIN-007.1 LAA state (train-only; B0 keeps masks on the slow-Ca path and
        # only shadow-logs the detectors).
        self.laa_arm = str(laa_arm) if str(laa_arm) in ("off", "b1", "b2", "b3", "b4") else "off"
        self.laa_recruit_k = int(laa_recruit_k); self.laa_topm = int(laa_topm)
        self.laa_ce_rel = float(laa_ce_rel); self.laa_ce_hold = int(laa_ce_hold)
        self.laa_ce_close = float(laa_ce_close); self.laa_ewma = float(laa_ewma)
        self.laa_warmup = int(laa_warmup)
        self.laa_prime_decay_b = float(laa_prime_decay_b)
        self.laa_cons_decay_b = float(laa_cons_decay_b)
        self.laa_event_cap = int(laa_event_cap); self.laa_b3_seed = int(laa_b3_seed)
        self.laa_codes = []      # historical codes: {"task", "vecs": (S,m), "strengths": (m,)}
        self.PRIME = None        # (S,S) priming / eligibility operator (per-batch EMA)
        self.CONS = None         # (S,S) reactivation-confirmed consolidation operator
        # ---- ASTRO-MEM spectral glial control (A: eligibility-capture, C: ensembles) ----
        self.glial = _build_glial(self.S, self.device) if hasattr(self, "S") else None
        self.laa_records = []
        self.events = []         # every detected CE event (all arms, shadow too)
        self.events_task = []
        self._match_vec = None   # (S,) per-mode best prior-code match (fixed per task)
        self._match_tasks = []
        self._laa_task = None; self._laa_batch_idx = 0
        self._milestones = []; self._ewma = None; self._warmup = 0
        self._ev_open = False; self._ev_hold = 0; self._ev_open_b = None; self._ev_mag = 0.0
        self._phase_flags = {}   # B3: (task, lr_phase) -> [flags]
        self._b3_gen = None
        self._gate1_task = 0; self._react_sum = 0.0; self._react_n = 0
        self.series = {}         # off arm only: per-task per-batch detector series
        self.m_hist = []         # per-batch event gate series (0/1), all arms
        self.react_hist = []     # per-batch mean local reactivation series, all arms
        # ---- BRAIN-008 R1: event-conditioned eligibility-and-capture (frozen) ----
        # Arms: off = pure P3 (B0, choice C3); m/mneg/s/r/e = R1 §3.3 (frozen).
        # CONS is a full 64x64 operator: frozen in-task (R3), closed-form settlement
        # at task end, read at the next build by diagonal projection (no K90).
        self.r1_arm = str(os.environ.get("GLIA_LEBT_R1", "off"))
        if self.r1_arm not in ("off", "m", "mneg", "s", "r", "e"):
            self.r1_arm = "off"
        # R1 §5.1 (30ep) / R2 §6.2 (200ep) frozen schedules; selected in build()
        # from appr.nepochs. Default here is the 30ep schedule.
        self.r1_schedule = (95, 190, 285, 380, 475, 550)
        self.r1_dc = 0.9988
        self.r1_K = 10
        self.r1_N = 32
        self.r1_prime_decay_b = 0.9996
        self.r1_base_seed = int(os.environ.get("GLIA_R1_SEED", "1993"))
        self.r1_prime = None            # (S,S) full eligibility operator (per-batch EMA)
        self.r1_cons = None             # (S,S) full consolidation operator (frozen in-task)
        self.r1_prime_event1 = None     # task-1 event-1 snapshot (creation source)
        self.r1_carry = None            # settlement carry terms [(w, operator), ...]
        self.r1_carry_meta = None       # matching metadata for the build log
        self.r1_cons_start_prev = None  # CONS at the start of the previous task
        self.r1_events_task = []
        self.r1_events_all = []
        self.r1_settlements = []
        self.r1_build_logs = []
        self.r1_audit_fail = None
        self._r1_task = None
        self._r1_batch_idx = 0
        self._r1_probe_gen = None
        self._r1_milestones = (171, 342, 513)   # LR-phase labels only (30ep; R2 §6.2)
        # BRAIN-007.3 shadow instrumentation (record-only; GLIA_LEBT_SHADOW=1).
        # Signals: r_c = current-to-old class affinity; rho_c = transport scale
        # ratio; delta_c = transport displacement geometry. No mechanism effect.
        self.shadow_enabled = os.environ.get("GLIA_LEBT_SHADOW", "0") == "1"
        self.shadow = {"enabled": self.shadow_enabled, "uref_md5": None, "tasks": []}
        # ---- ECAF (Brain 2026-11-26): engam-conditioned astrocytic Fisher capture ----
        # Master switch defaults to OFF so every historical run stays reproducible by
        # construction. The three sub-switches are the component-ablation arms.
        self.ecaf = os.environ.get("GLIA_ECAF", "0") == "1"
        try:
            _fis = int(os.environ.get("GLIA_ECAF_FISHER", "1"))
        except ValueError:
            _fis = 1 if os.environ.get("GLIA_ECAF_FISHER", "1") not in ("", "0") else 0
        # 0 = off, 1 = Fisher subspace operator, 2 = dose-matched variance control
        self.ecaf_fisher_mode = (_fis if self.ecaf else 0)
        self.ecaf_fisher = self.ecaf and self.ecaf_fisher_mode > 0
        self.ecaf_capture = self.ecaf and os.environ.get("GLIA_ECAF_CAPTURE", "1") == "1"
        self.ecaf_engram = self.ecaf and os.environ.get("GLIA_ECAF_ENGRAM", "1") == "1"
        self.ecaf_reg = float(os.environ.get("GLIA_ECAF_REG", "1e-2"))
        self.ecaf_cover = float(os.environ.get("GLIA_ECAF_COVER", "0.9"))
        self.ecaf_kmax = int(os.environ.get("GLIA_ECAF_KMAX", "32"))
        self.ecaf_eta = float(os.environ.get("GLIA_ECAF_ETA", "0.75"))
        self.ecaf_rho_e = float(os.environ.get("GLIA_ECAF_RHO_E", "0.9"))
        self.ecaf_rho_a = float(os.environ.get("GLIA_ECAF_RHO_A", "0.99"))
        # Integration gain of the slow capture state. Default = 1 - rho_a turns the
        # update into a bounded EMA (a_c in [0,1]); alpha > 1 makes a_c an unbounded
        # accumulator whose *relative* profile is what the operator uses (normalised to
        # max 1). The bounded EMA cannot integrate a ~50-batch event window at
        # tau_a = 1/(1-rho_a) = 100 batches, so the two settings answer different
        # questions and both are shipped.
        self.ecaf_alpha = float(os.environ.get("GLIA_ECAF_ALPHA",
                                               "%.6f" % (1.0 - self.ecaf_rho_a)))
        self.ecaf_tau = float(os.environ.get("GLIA_ECAF_TAU", "0.2"))
        self.ecaf_leng = float(os.environ.get("GLIA_ECAF_LENG", "1.0"))
        self.ecaf_kappa = float(os.environ.get("GLIA_ECAF_KAPPA", "2.0"))
        self.fisher = None            # dict from fisher_discriminative_basis()
        self.disc_share = None        # (S,) Fisher share in the U_old basis
        self.P_D_base = None          # (S,S) build-time D router (capture's floor)
        self.P_D_half = None          # (S,S) (I - P_D_base)^{1/2}, cached per task
        self.ecaf_elig = None         # (C,) fast eligibility trace e_c
        self.ecaf_cap = None          # (C,) slow capture state a_c, always in [0,1]
        self.ecaf_cap_raw = None      # (C,) unnormalised accumulator when alpha > 1
        self.ecaf_react = None        # (C,) instantaneous r_c of the last batch
        self._ecaf_task = None
        self._ecaf_b = 0
        self._ecaf_ce_base = None
        self._ecaf_mu = None; self._ecaf_prec = None; self._ecaf_logdet = None
        self._ecaf_vhat = None
        self._ecaf_logs = []          # per-task ECAF records (JSON-able)
        self._ecaf_nu = []            # per-batch surprise, capped list
        self._ecaf_trace = []         # (base_trace, eff_trace, open_mass) per batch
        self._ecaf_leng_last = None
        self._ecaf_leng_sum = 0.0; self._ecaf_leng_n = 0
        self._ecaf_write_n = 0; self._ecaf_skip_n = 0
        # ---- ECAF-R (Brain 2026-11-26, round 5): relational engram capture ----------
        # The D router stops trying to reproduce the OLD FEATURE COORDINATES and starts
        # preserving the OLD CLASS POSTERIOR; the capture state stops opening the D
        # router and instead decides which old classes the A path is trained on.
        self.ecafr = os.environ.get("GLIA_ECAFR", "0") == "1"
        self.ecafr_drel = self.ecafr and os.environ.get("GLIA_ECAFR_DREL", "1") == "1"
        self.ecafr_crel = self.ecafr and os.environ.get("GLIA_ECAFR_CREL", "1") == "1"
        self.ecafr_aeng = self.ecafr and os.environ.get("GLIA_ECAFR_AENG", "1") == "1"
        # Additive form: keep the coordinate MSE as the alignment anchor and ADD the
        # relational term with its own weight, instead of replacing the anchor.
        # (Measured: the replacement leaves the D path 25x weaker in loss magnitude.)
        self.ecafr_dadd = self.ecafr and os.environ.get("GLIA_ECAFR_DADD", "0") == "1"
        self.ecafr_relw = float(os.environ.get("GLIA_ECAFR_RELW", "1.0"))
        # ---- ECAF-R2 (Brain 2026-11-26 第三轮): captured distributional homeostasis ----
        # A path stops chasing class identity (-log pi_c) and starts preserving the OLD
        # CLASS CONDITIONAL DISTRIBUTION (mean + covariance, Bures/W2) plus the
        # between-class layout.  D keeps the coordinate anchor and adds the relation.
        self.ecafr2 = os.environ.get("GLIA_ECAFR2", "0") == "1"
        # the coordinate fix is required by BOTH rounds (Fisher S_w/S_b, and the
        # distribution target below lives in the same frame as the prototypes)
        # Brain ruling (round 7, §7D): covs_raw must ALWAYS describe the current feature
        # frame, so this transport sync is no longer gated on an experiment switch.
        self.ecafr_fixcov = True
        self.ecafr2_dmode = os.environ.get("GLIA_ECAFR2_DMODE", "add")   # add|mse|kl
        self.ecafr2_dist = self.ecafr2 and os.environ.get("GLIA_ECAFR2_DIST", "1") == "1"
        self.ecafr2_between = self.ecafr2 and os.environ.get("GLIA_ECAFR2_BETWEEN", "1") == "1"
        self.ecafr2_leng = float(os.environ.get("GLIA_ECAFR2_LENG", "0.5"))
        self.ecafr2_lbetween = float(os.environ.get("GLIA_ECAFR2_LBETWEEN", "0.5"))
        # 128 samples/class: the W2 estimate has a sampling floor ~sqrt(2/n) relative
        # (measured 0.19 at n=96, S=64). The floor is a constant offset, but its
        # gradient noise is not, so 128 is the default and the floor is logged.
        # ---- ECAF-R3 (Brain 2026-11-26 第四轮): captured readout-geometry ----------
        # A path stops carrying any distribution/covariance target and instead keeps the
        # PAIRWISE Mahalanobis relation of the old classes at the value it had when the
        # pair first entered long-term memory. Capture is upgraded from a class scalar to
        # a class-PAIR matrix: only pairs that were co-reactivated during a learning event
        # get extra protection.
        self.ecafr3 = os.environ.get("GLIA_ECAFR3", "0") == "1"
        self.ecafr3_pair = self.ecafr3 and os.environ.get("GLIA_ECAFR3_PAIR", "1") == "1"
        self.ecafr3_cap = self.ecafr3 and os.environ.get("GLIA_ECAFR3_CAP", "1") == "1"
        self.ecafr3_dadd = self.ecafr3 and os.environ.get("GLIA_ECAFR3_DADD", "1") == "1"
        self.ecafr3_edge = float(os.environ.get("GLIA_ECAFR3_LEDGE", "0.5"))
        # 512 samples/class: at S=64 the sample-covariance bias is still present but it is
        # now MATCHED between J^A and J*, so what remains is variance (|dlog| ~ 0.15).
        self.ecafr3_nsamp = int(os.environ.get("GLIA_ECAFR3_NSAMP", "512"))
        # Cost knob, not a mechanism knob: one relation evaluation costs ~25 ms of kernel
        # launch overhead regardless of csub/nsamp (measured), so it is applied every
        # `every` batches rather than every batch (~2.5 min/task saved at every=4).
        self.ecafr3_every = max(1, int(os.environ.get("GLIA_ECAFR3_EVERY", "4")))
        # must equal NSAMP: J* and J^A have to be estimated with the same sample size or
        # their sampling biases differ and "shrink the covariance" becomes attractive
        self.ecafr3_refsamp = int(os.environ.get("GLIA_ECAFR3_REFSAMP", "512"))
        self.ecafr3_csub = int(os.environ.get("GLIA_ECAFR3_CSUB", "32"))
        self.ecafr3_kappa = float(os.environ.get("GLIA_ECAFR3_KAPPA",
                                                os.environ.get("GLIA_ECAFR_KAPPA", "2.0")))
        self.ecafr3_rho_e = float(os.environ.get("GLIA_ECAFR3_RHO_E", "0.9"))
        self.ecafr3_rho_a = float(os.environ.get("GLIA_ECAFR3_RHO_A", "0.99"))
        self.ecafr3_alpha = float(os.environ.get("GLIA_ECAFR3_ALPHA", "0"))
        self._ecafr3_logs = []
        self._ecafr3_probe = {}
        self.ecafr2_nsamp = int(os.environ.get("GLIA_ECAFR2_NSAMP", "128"))
        self.ecafr2_csub = int(os.environ.get("GLIA_ECAFR2_CSUB", "32"))
        self._ecafr2_logs = []
        self._ecafr2_probe = {"dist": [], "between": [], "w2_mean": [], "cov_ratio": [],
                              "jac_open": [], "jac_closed": []}
        self.ecafr_leng = float(os.environ.get("GLIA_ECAFR_LENG", "0.5"))
        self.ecafr_kappa = float(os.environ.get("GLIA_ECAFR_KAPPA", "2.0"))
        self.ecafr_nsamp = int(os.environ.get("GLIA_ECAFR_NSAMP", "4"))
        self.ecafr_klmax = float(os.environ.get("GLIA_ECAFR_KLMAX", "50.0"))
        # 0 -> auto-calibrated per task (median cross-class spread of the logits).
        # The un-tempered posterior is saturated (see posterior_logits), so a fixed
        # small tau leaves KL == 0 and dKL/dz == 0; one auto value per task keeps the
        # posterior soft without adding a swept knob.
        self.ecafr_tau = float(os.environ.get("GLIA_ECAFR_TAU", "0"))
        self._ecafr_tau_eff = float(self.S)
        # R3 long-term memory: scalar relation per class PAIR, plus the pair capture.
        # Neither is reset per task -- the whole point is that a pair's relation is
        # recorded once, when that pair first enters long-term memory, and then defended.
        self.J_ref = None             # (Cmax,Cmax) reference log-free relation J*
        self.J_valid = None           # (Cmax,Cmax) bool: this pair has a reference
        self.pair_capture = None      # (Cmax,Cmax) A_cd, persistent
        self.pair_elig = None         # (Cmax,Cmax) E_cd, reset every task
        self._ecafr3_shrink = 0.0     # mirror of BiCyC's --shrink (readout uses it)
        self.ecafr_seed = int(os.environ.get("GLIA_ECAFR_SEED", "1993"))
        self._ecafr_stats = {}        # per-task Gaussian stats of the OLD prototypes
        self._ecafr_gen = None        # dedicated generator (never the global RNG)
        self._ecafr_logs = []
        self._ecafr_kl = []           # per-batch (mean KL, mean q, clamp frac)
        self._ecafr_eng = []          # per-batch engram loss (A path)
        self._ecafr_leng_last = None
        self._ecafr_kl_clamped = 0
        self._ecafr_b = 0
        # loss-scale probe: the PLAIN MSE is always computed alongside the relational
        # term so the two objectives can be compared in the same units. Without this
        # the only way to know the balance is to guess (round-5 failure mode).
        self._ecafr_probe = {"mse_D": [], "kl_D": [], "mse_A": [], "leng": [], "mse_old2new": [],
                             "gnorm_mse": [], "gnorm_eng": [], "gnorm_kl": [], "gnorm_mseD": [],
                             "transport_sep": [], "kl_add": [], "mse_add": [],
                             "x_sep_all": [], "x_hit_old": [], "x_proto_shift": [],
                             "g_pair": [], "g_dist": []}
        self._ecafr_probe_done = set()

    # ------------------------------------------------------------------ state
    @torch.no_grad()
    def _collect(self, appr, trn_loader):
        zs = []
        appr.model.eval()
        for images, _ in trn_loader:
            zs.append(appr.model(images.to(self.device)).detach().float())
            if sum(z.shape[0] for z in zs) >= self.n_collect:
                break
        return torch.cat(zs, 0)

    @staticmethod
    @torch.no_grad()
    def _hypergraph_basis(Z, k):
        """Co-recruitment hypergraph Laplacian eigenbasis, energy-ranked.

        One hyperedge per sample = its k most active (centred |z|) units, weighted
        by activity. L = I - D^-1/2 (H^T H) D^-1/2; columns are then sorted by
        projected variance so mode 0 is the dominant co-recruitment pattern.
        """
        Zc = Z - Z.mean(0, keepdim=True)
        a = Zc.abs()
        idx = a.topk(min(k, a.shape[1]), dim=1).indices
        H = torch.zeros_like(a)
        H.scatter_(1, idx, torch.gather(a, 1, idx))
        A = H.t() @ H / H.shape[0]
        d = A.sum(1).clamp_min(1e-8)
        dinv = d.rsqrt()
        L = torch.eye(A.shape[0], device=A.device) - dinv[:, None] * A * dinv[None, :]
        evals, U = torch.linalg.eigh(L)
        e = (Zc @ U).var(0)
        order = torch.argsort(e, descending=True)
        e = e[order]
        return U[:, order].detach(), (e / e.sum().clamp_min(1e-8)).detach()

    @staticmethod
    @torch.no_grad()
    def _consolidation(v, cover=0.9, width=0.7):
        """Consolidation per spectral mode from the slow-Ca energy profile v.

        Threshold = energy level at which the cumulative energy of the sorted
        profile first reaches `cover` (the 90%-energy subspace of old memory);
        soft transition on the log-energy axis so the top subspace -> 1 (Core /
        Bridge) and the long tail -> 0 (Plastic). Returns (ca, K90)."""
        s, _ = torch.sort(v, descending=True)
        cum = torch.cumsum(s, 0)
        K = int((cum < cover).sum().item()) + 1
        K = max(1, min(K, v.numel() - 1))
        thr = s[K - 1].clamp_min(1e-10)
        ca = torch.sigmoid((torch.log(v.clamp_min(1e-12)) - torch.log(thr)) / width)
        return ca, K

    @staticmethod
    @torch.no_grad()
    def _overlap(e_cur, e_ref, width=1.0):
        """Overlap of NEW-task activity with OLD memory on a mode.

        Compares the new task's energy share on the mode with the old memory's
        share (slow-Ca energy) on the same mode: share >= old share -> re-used
        (Bridge, -> 1); clearly below -> not re-used (Core, -> 0). Soft on the
        log-ratio axis."""
        return torch.sigmoid((torch.log(e_cur.clamp_min(1e-12)) - torch.log(e_ref.clamp_min(1e-12))) / width)

    def _match_codes(self, U_old, recruit):
        """Reactivation by IDENTITY match: current old-basis mode k vs stored historical
        LAA code vectors (|cos| * code strength). Returns (react (S,), matched task ids)."""
        if not self.laa_codes:
            return torch.zeros_like(recruit), []
        V = torch.cat([c["vecs"] for c in self.laa_codes], dim=1)         # (S, Nc)
        CS = torch.cat([c["strengths"] for c in self.laa_codes])          # (Nc,)
        task_of = torch.cat([torch.full((c["vecs"].shape[1],), c["task"], dtype=torch.long,
                                         device=recruit.device) for c in self.laa_codes])
        C = (U_old.t() @ V).abs()                                          # (S, Nc)
        best = C.argmax(1)
        rows = torch.arange(self.S, device=recruit.device)
        match = (C[rows, best] * CS[best]).clamp(0.0, 1.0)
        react = recruit * match
        return react, task_of[best].tolist()

    @torch.no_grad()
    def build(self, t, appr, trn_loader):
        """Rebuild leaflet-domain state and directional masks (train data only)."""
        if (self.glial is not None and self.glial.C is not None
                and getattr(self.glial, "h_ema", None) is not None
                and getattr(self, "U_new", None) is not None):
            self.glial.C.form(self.U_new, self.glial.h_ema.unsqueeze(0))
            self.glial.h_ema = None
        n_old = int(appr.means.shape[0])
        # R54/R76 instrumentation: how much old knowledge the mechanism is asked
        # to protect at this task. Recorded because the protected class count
        # differs 2x between P0 (50) and P3 (25) at the same absolute onset index.
        self.n_old = int(n_old)
        if t == 0 or n_old == 0 or appr.covs_raw is None or appr.covs_raw.shape[0] < n_old:
            return False
        # --- old-space structure from stored engrams (exemplar-free) ---
        Sig = appr.covs_raw[:n_old].mean(0)
        Sig = 0.5 * (Sig + Sig.t())
        Sig_n = Sig / torch.diagonal(Sig).clamp_min(1e-8).sum()
        lam, U_old = torch.linalg.eigh(Sig_n)
        lam = lam.flip(0).clamp_min(0); U_old = U_old.flip(1)             # energy-ranked
        e_old = lam / lam.sum().clamp_min(1e-8)
        # CYCLE-03 / C002+C003: discriminative spectral routing (Brain directive §3.1).
        # The Brain spec named `bicyc_lebt.py:772 _distill_routed`, but the real
        # old-space basis is BUILT here at build():747; `_distill_routed` only consumes
        # ctl.U_old/P_A/P_D.  Wiring at the source is what makes the structural
        # operator actually enter every downstream mask.  Legacy: `_h6_hooks.router`
        # is None (all spectral switches off), so this whole block is skipped and the
        # verbatim eigh(Sig_n) path above is bit-identical to the frozen tree.
        _hooks = getattr(appr, "_h6_hooks", None)
        _disc = None
        _basis_src = "covariance"
        _basis_geometry = "raw_feature_covariance"
        if _hooks is not None and getattr(_hooks, "router", None) is not None:
            try:
                _cfg = _hooks.cfg
                _centres = appr.means[:n_old].detach().float()
                if _cfg.spectral_basis_mode == "class_centered_sb":
                    # C002: one stored old-class centre per label -> between-class scatter.
                    _labels = torch.arange(n_old, device=_centres.device)
                    _disc = _hooks.discriminative_old_basis(_centres, labels=_labels)
                elif _cfg.spectral_basis_mode == "efm_grad":
                    # C003 is a class-centre offset proxy, not classifier-output EFM:
                    # build() has means but no empirical old-logit gradient samples.
                    _grad = _centres - _centres.mean(0, keepdim=True)
                    _disc = _hooks.discriminative_old_basis(_centres, grad_z=_grad)
                elif _cfg.spectral_basis_mode == "whitened_centers_fisher":
                    # C007: within-class-whitened Fisher geometry of the stored old
                    # engrams.  The covariance statistics are already stored, so no
                    # classifier output or future information enters the basis.
                    _covs = appr.covs_raw[:n_old].detach().float()
                    _disc = _hooks.discriminative_old_basis(_centres, covs=_covs)
                    _basis_geometry = "whitened_centers_fisher"
                elif _cfg.spectral_basis_mode == "mahalanobis_predictive_fisher":
                    # C016: sensitivity of the exact BiCyc Mahalanobis readout.
                    # Its precision matrices are already regularized for eval; use them
                    # directly so the probe matches the current readout geometry.
                    if getattr(appr, "classifier", "bayes") != "bayes":
                        raise RuntimeError("C016 requires the official Bayes/Mahalanobis readout")
                    _is_normalized = bool(getattr(appr, "is_normalization", False))
                    _precision = getattr(appr, "covs_inverted", None)
                    if _precision is None or int(_precision.shape[0]) < n_old:
                        raise RuntimeError("C016 requires the current official covs_inverted for all old classes")
                    _disc = _hooks.mahalanobis_predictive_fisher_old_basis(
                        _centres, _precision[:n_old].detach().float(),
                        normalize_features=_is_normalized
                    )
                    _basis_geometry = (
                        "l2_normalized_mahalanobis" if _is_normalized
                        else "unnormalized_mahalanobis"
                    )
            except Exception as _h6e:              # diagnostics must never break legacy candidates
                _disc = None
                print(f"[h6-router] build task {t} skipped: {_h6e!r}", flush=True)
                if (_cfg.spectral_basis_mode in ("mahalanobis_predictive_fisher", "whitened_centers_fisher")
                        or os.environ.get("GLIA_H6_VARIANT", "").strip() in ("QMC-GC-C003", "H6-AR")):
                    raise RuntimeError(
                        f"{os.environ.get('GLIA_H6_VARIANT', 'candidate')} discriminative basis failed closed"
                    ) from _h6e
        if _disc is None and os.environ.get("GLIA_H6_VARIANT", "").strip() in ("QMC-GC-C003", "H6-AR"):
            raise RuntimeError(
                f"{os.environ.get('GLIA_H6_VARIANT')} requires the C003 class-centre routing basis; refusing covariance fallback")
        if _disc is not None:
            U_old, e_old = _disc[0], _disc[1]
            _basis_src = _cfg.spectral_basis_mode
        # R76: persist the old-space spectrum so a readiness statistic can be
        # tested from logs instead of requiring a new instrumented run.
        self._e_old = e_old.detach().clone()
        self._old_sig_trace = float(torch.diagonal(Sig).sum())
        # C24 instrumentation: the scale-free reliability of the old-class Gaussian
        # model, i.e. between-class scatter over within-class scatter
        #        SNR = tr(S_b) / mean_i tr(Sigma_i)
        # where S_b is the scatter of the n_old class means.  Every quantity in the
        # onset rules tested so far (task index, class count, total trace, per-class
        # trace) failed to separate a harmful early onset in P0 from a harmless one in
        # P3; SNR is the quantity a Gaussian transport actually needs to be reliable,
        # so it is logged before any rule uses it.  Write-only: no branch reads it.
        self._old_snr = None
        self._old_between_trace = None
        try:
            if n_old >= 2:
                M = appr.means[:n_old].detach().float()
                Mc = M - M.mean(0, keepdim=True)
                between = float((Mc.t() @ Mc).diagonal().sum() / float(n_old))
                within = max(float(torch.diagonal(Sig).sum()), 1e-12)
                self._old_between_trace = between
                self._old_snr = between / within
        except Exception:                     # diagnostics must never break a run
            self._old_snr = None
        # --- ECAF layer 1: discriminative structure of the old engrams -----------------
        # The Fisher operator answers "which directions separate the old CLASSES",
        # which is the object classification actually needs; the covariance energy
        # above answers "where does the old feature cloud fluctuate", which can be
        # large and useless at the same time (Brain §1.1).
        self.fisher = None; self.disc_share = None
        if self.ecaf and n_old >= 2:
            try:
                self.fisher = fisher_discriminative_basis(
                    appr.means[:n_old], appr.covs_raw[:n_old],
                    reg_rel=self.ecaf_reg, cover=self.ecaf_cover, kmax=self.ecaf_kmax)
            except Exception as exc:                       # never break a run on this
                print("[ecaf] fisher basis failed:", repr(exc), flush=True)
                self.fisher = None
            if self.fisher is not None:
                self.disc_share = discriminative_share(
                    U_old, self.fisher["U_F"], self.fisher["p"], self.fisher["K"])
        # --- slow Ca trace (ambient operator, basis independent) ---
        self.C_slow = Sig_n if self.C_slow is None else self.tau * self.C_slow + (1.0 - self.tau) * Sig_n
        # --- new-space structure from current-task TRAIN activity ---
        Z = self._collect(appr, trn_loader)
        U_new, _ = self._hypergraph_basis(Z, self.k_act)
        Zc = Z - Z.mean(0, keepdim=True)
        # Per-basis profiles: old-knowledge energy (slow Ca) and new-task energy.
        v_old = torch.diagonal(U_old.t() @ self.C_slow @ U_old).clamp_min(0)
        v_new = torch.diagonal(U_new.t() @ self.C_slow @ U_new).clamp_min(0)
        e_cur_old = (Zc @ U_old).var(0); e_cur_old = e_cur_old / e_cur_old.sum().clamp_min(1e-8)
        e_cur_new = (Zc @ U_new).var(0); e_cur_new = e_cur_new / e_cur_new.sum().clamp_min(1e-8)
        # --- BRAIN-008 R1: task chaining + frozen-schedule event bookkeeping ---
        self._r1_task = int(t); self._r1_batch_idx = 0
        self.r1_events_task = []
        self.r1_probe_gen = torch.Generator()
        bpe = max(1, int(len(trn_loader.dataset)) // max(1, int(trn_loader.batch_size)))
        # R1 §5.1 / R2 §6.2: frozen event schedules selected by training budget.
        # 30ep: {95,190,285,380,475,550}; 200ep: {633,1267,1900,2533,3167,3667}.
        _ep = int(self.appr.nepochs)
        self.r1_schedule = ((633, 1267, 1900, 2533, 3167, 3667) if _ep >= 200
                            else (95, 190, 285, 380, 475, 550))
        self.r1_B = int(_ep * bpe)                  # 570 @30ep, 3800 @200ep
        self._r1_milestones = tuple(int(round(f * _ep)) * bpe for f in (0.3, 0.6, 0.9))
        # ---- ca read (R1 §4.4 frozen): old-space read source replaced by CONS ----
        d_old_raw = None
        if self.r1_arm != "off" and self.r1_cons is not None:
            d_old_raw = torch.diagonal(U_old.t() @ self.r1_cons @ U_old)   # unnormalized read (R3 §5.3)
            d_old = d_old_raw.clamp_min(0)
            mo = float(d_old.max())
            if mo > 1e-8:
                ca_old = d_old / mo
                self.r1_fallback = "none"
            else:
                ca_old = torch.zeros_like(d_old)
                self.r1_fallback = "degenerate"
            K_old = int((ca_old > 0.5).sum())
            ca_src = "r1_cons_direct"
            ca_new, K_new = self._consolidation(v_new / v_new.sum().clamp_min(1e-8), width=self.ca_width)
        else:
            self.r1_fallback = "cons_absent" if self.r1_arm != "off" else "off_b0_pure_p3"
            ca_old, K_old = self._consolidation(v_old / v_old.sum().clamp_min(1e-8), width=self.ca_width)
            ca_new, K_new = self._consolidation(v_new / v_new.sum().clamp_min(1e-8), width=self.ca_width)
            ca_src = "slow_ca"
        # ECAF layer 1b: which old modes count as "old memory structure".
        #   mode 1 (fisher):     the D router is built in the Fisher basis below; the
        #                        per-mode profile is kept for diagnostics only.
        #   mode 2 (sham):       DOSE-MATCHED control -- protect the top-K_F modes by
        #                        VARIANCE instead of by discrimination, same K_F, same
        #                        floor, same trace. If mode 1 == mode 2 then the gain
        #                        was dose, not discriminative structure.
        # `ca_energy` (covariance/slow-Ca energy) stays the definition used by the
        # old-space CYCLE weights, so the ECAF ablation changes exactly one object:
        # the D router.
        ca_energy = ca_old.clone()
        K_disc = None
        if self.ecaf_fisher_mode == 1 and self.fisher is not None:
            ca_old, K_old = self._consolidation(self.disc_share, width=self.ca_width)
            ca_src = "ecaf_fisher_subspace"
        elif self.ecaf_fisher_mode == 2 and self.fisher is not None:
            K_disc = int(self.fisher["K"])
            ca_old = (torch.arange(self.S, device=ca_old.device) < K_disc).float()
            K_old = K_disc
            ca_src = "ecaf_sham_topK_variance"
        # dual-component read log (R3 §5.3): inherited vs injected decomposition
        self.r1_build_logs.append({"task": int(t), "fallback": self.r1_fallback, "ca_src": ca_src,
                                   "ca_old_total": [round(float(x), 6) for x in ca_old]})
        if self.r1_arm != "off" and self.r1_carry is not None and d_old_raw is not None:
            last = self.r1_build_logs[-1]
            # R3 §5.3: r_j = unnormalized read - inherited term. Both are
            # diagonal projections of PSD operators => r_j >= 0 (injection mass).
            # Earlier draft used the NORMALIZED ca_old for `tot`, which made
            # r_j spuriously negative. Fixed here.
            diag_terms = [torch.diagonal(U_old.t() @ M0 @ U_old) for (w, M0) in self.r1_carry]
            inh = diag_terms[0]
            tot = d_old_raw
            rj = tot - inh
            rj = rj.clamp_min(0.0)   # guard float64 rounding of PSD decomposition
            order = torch.argsort(rj, descending=True)
            conf_ids = order[:16].tolist(); unconf = order[16:].tolist()
            last.update({"inherited": [round(float(x), 6) for x in inh],
                         "r_j": [round(float(x), 6) for x in rj],
                         "confirmed_ids_by_rj": conf_ids,
                         "r_j_confirmed_mean": round(float(rj[conf_ids].mean()), 6),
                         "r_j_unconfirmed_mean": round(float(rj[unconf].mean()), 6),
                         "total_confirmed_mean": round(float(tot[conf_ids].mean()), 6),
                         "total_unconfirmed_mean": round(float(tot[unconf].mean()), 6),
                         "per_event_contribution": [
                             {"event_id": md["event_id"],
                              "r_j": [round(float(x), 6) for x in dg]}
                             for dg, md in zip(diag_terms[1:], self.r1_carry_meta[1:])
                             if md.get("kind") == "injection"]})
        ov_old = self._overlap(e_cur_old, e_old, width=self.ov_width)
        ov_new = self._overlap(e_cur_new, v_new / v_new.sum().clamp_min(1e-8), width=self.ov_width)
        align = ((U_old.t() @ U_new).abs().max(1).values).mean()        # diagnostic only
        if self.shuffle:
            g = torch.Generator().manual_seed(self.seed)
            ca_old, ov_old = ca_old[torch.randperm(self.S, generator=g).to(ca_old.device)], ov_old[torch.randperm(self.S, generator=g).to(ca_old.device)]
            ca_new, ov_new = ca_new[torch.randperm(self.S, generator=g).to(ca_new.device)], ov_new[torch.randperm(self.S, generator=g).to(ca_new.device)]
        # OLD-space (D: new -> old): Core = consolidated & unused by the new task,
        # Bridge = consolidated & re-used; Plastic = not consolidated.
        core = ca_old * (1.0 - ov_old); bridge = ca_old * ov_old
        # NEW-space (A: old -> new): transport what old memory occupies in the new basis.
        core_n = ca_new * (1.0 - ov_new); bridge_n = ca_new * ov_new
        M_A = self.floor_A + (1.0 - self.floor_A) * ca_new
        # ECAF forces an INDEPENDENT D router: with shared=1 M_D := M_A, which would
        # silently discard the Fisher operator (and, as Brain §1.2 notes, an index-wise
        # copy across two different bases is not a statement about identity at all).
        use_shared = self.shared and not (self.ecaf and self.ecaf_fisher_mode > 0)
        if self.ecaf_fisher_mode == 1 and self.fisher is not None:
            P_D_new = fisher_d_operator(self.fisher["U_F"], self.S, self.floor_D)
            M_D = torch.diagonal(U_old.t() @ P_D_new @ U_old)      # diagnostic only
            mask_src = "fisher_subspace"
        else:
            M_D = M_A.clone() if use_shared else self.floor_D + (1.0 - self.floor_D) * core + self.bridge_D * bridge
            P_D_new = (U_old * M_D) @ U_old.t()
            mask_src = "shared_M_A" if use_shared else "cov_modes"
        W_old = ca_energy.clone(); W_new = ca_new.clone()
        W_old = W_old / W_old.mean() if float(W_old.mean()) > 1e-6 else torch.ones_like(W_old)
        W_new = W_new / W_new.mean() if float(W_new.mean()) > 1e-6 else torch.ones_like(W_new)
        self.U_old, self.U_new = U_old.detach(), U_new.detach()
        self.ca, self.ov = ca_old.detach(), ov_old.detach()
        self.ca_energy = ca_energy.detach()
        self.ca_new, self.ov_new = ca_new.detach(), ov_new.detach()
        self.core, self.bridge = core.detach(), bridge.detach()
        self.M_A, self.M_D = M_A.detach(), M_D.detach()
        self.W_cyc, self.W_cyc_new = W_old.detach(), W_new.detach()
        self.P_A = ((U_new * M_A) @ U_new.t()).detach()
        self.P_D = P_D_new.detach()
        # ---- CYCLE-09 (C018): readout-metric transport ----------------------
        # Single-factor candidate: the D-direction distillation error is weighted
        # by the trace-normalised predictive-Fisher metric of the exact official
        # Bayes readout.  Built from the same stored sufficient statistics as the
        # readout itself (old means + covs_inverted); no images, task index or
        # protocol information enters.  Fail-closed when requested but unavailable.
        _c018_cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None
        _c018_requested = os.environ.get("GLIA_H6_VARIANT", "legacy").strip() == "C018"
        _c018_on = bool(_c018_cfg is not None
                        and getattr(_c018_cfg, "use_readout_metric_transport", False))
        if _c018_requested and not _c018_on:
            raise RuntimeError("C018 was requested but use_readout_metric_transport is inactive")
        self._transport_metric = None
        _tm_active = False
        _tm_fisher_lmax = None
        _tm_fisher_trace = None
        _tm_metric_trace = None
        _tm_metric_cond = None
        if _c018_on:
            if getattr(appr, "classifier", "bayes") != "bayes":
                raise RuntimeError("C018 requires the official Bayes/Mahalanobis readout")
            _tm_precision = getattr(appr, "covs_inverted", None)
            if _tm_precision is None or int(_tm_precision.shape[0]) < n_old:
                raise RuntimeError("C018 requires the current official covs_inverted for all old classes")
            try:
                from .h6_invariant_ops import (
                    mahalanobis_predictive_fisher_matrix,
                    readout_metric_from_fisher,
                )
                _tm_is_norm = bool(getattr(appr, "is_normalization", False))
                _tm_fisher = mahalanobis_predictive_fisher_matrix(
                    appr.means[:n_old].detach().float(),
                    _tm_precision[:n_old].detach().float(),
                    normalize_features=_tm_is_norm,
                )
                _tm_metric, _tm_stats = readout_metric_from_fisher(_tm_fisher, dim=self.S)
            except Exception as _tm_exc:
                raise RuntimeError("C018 readout-metric construction failed closed") from _tm_exc
            self._transport_metric = _tm_metric.detach().to(
                device=appr.means.device, dtype=torch.float32)
            _tm_active = True
            _tm_fisher_lmax = float(_tm_stats["fisher_lmax"])
            _tm_fisher_trace = float(_tm_stats["fisher_trace"])
            _tm_metric_trace = float(_tm_stats["metric_trace"])
            _tm_metric_cond = float(_tm_stats["metric_cond"])
        # ---- CYCLE-11 (C020): decision-space transport ---------------------
        # Single-factor candidate: L_new2old no longer regresses D(z_new) onto
        # the old COORDINATES; it matches the old-class posterior of the exact
        # official readout.  Built from the same stored sufficient statistics the
        # readout itself evaluates with (means + covs_inverted, and the same
        # optional L2 normalisation); no images, task index or protocol enters.
        # Fail-closed when requested but unavailable.
        _c020_cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None
        _c020_requested = os.environ.get("GLIA_H6_VARIANT", "legacy").strip() in ("C020", "C021")
        _c020_on = bool(_c020_cfg is not None
                        and getattr(_c020_cfg, "use_posterior_transport", False))
        if _c020_requested and not _c020_on:
            raise RuntimeError("C020/C021 was requested but use_posterior_transport is inactive")
        self._posterior_transport = None
        _ps_tau = None
        if _c020_on:
            if getattr(appr, "classifier", "bayes") != "bayes":
                raise RuntimeError("C020 requires the official Bayes/Mahalanobis readout")
            _ps_prec = getattr(appr, "covs_inverted", None)
            if _ps_prec is None or int(_ps_prec.shape[0]) < n_old:
                raise RuntimeError("C020 requires the current official covs_inverted for all old classes")
            _ps_mu = appr.means[:n_old].detach().float()
            _ps_p = _ps_prec[:n_old].detach().float()
            _ps_norm = bool(getattr(appr, "is_normalization", False))
            try:
                if int(_ps_mu.shape[0]) >= 2:
                    _lg, _ = readout_posterior_scores(_ps_mu, _ps_mu, _ps_p, _ps_norm, 1.0)
                    _ps_tau = float(_lg.std(dim=1).median().clamp_min(1e-6))
                else:
                    _ps_tau = 1.0
            except Exception as _ps_exc:
                raise RuntimeError("C020 auto-temperature failed closed") from _ps_exc
            if not (_ps_tau == _ps_tau and _ps_tau > 0.0):
                raise RuntimeError(f"C020 auto-temperature is not finite/positive: {_ps_tau!r}")
            self._posterior_transport = {
                "mu": _ps_mu, "prec": _ps_p, "normalize": _ps_norm,
                "tau": float(_ps_tau), "klmax": 50.0, "n_old": int(n_old),
                "dose_matched": bool(getattr(_c020_cfg, "posterior_transport_dose_matched", False)),
            }
        # ---- CYCLE-11c (C022): angular (readout-space) D anchor -----------
        # Single-factor candidate: L_new2old is measured on L2-normalised
        # features, i.e. in the geometry the official Bayes readout actually
        # consumes.  No statistics, no task/protocol information: this block
        # only records that the candidate is live for the audit trail.
        _c022_cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None
        _c022_requested = os.environ.get("GLIA_H6_VARIANT", "legacy").strip() in ("C022", "C023")
        _c022_on = bool(_c022_cfg is not None
                        and getattr(_c022_cfg, "use_angular_transport_target", False))
        if _c022_requested and not _c022_on:
            raise RuntimeError("C022/C023 was requested but use_angular_transport_target is inactive")
        self._angular_transport = _c022_on
        self._angular_dose_matched = bool(_c022_on
                                          and getattr(_c022_cfg, "angular_transport_dose_matched", False))
        # ECAF: freeze the build-time D router as the capture floor, then (re)create
        # the class-level glial state for THIS task. Capture is per-engram, so the
        # state must be sized to the old classes only and start from zero.
        self.P_D_base = self.P_D.clone()
        if self.ecaf:
            self.P_D_half = half_complement(self.P_D_base)
        if self.ecaf or self.ecafr or self.ecafr2 or self.ecafr3:
            self._ecaf_task_init(appr, n_old, t)
        self.version += 1
        self._wrap_cache = {}
        self.records.append({
            "task": int(t), "n_old": n_old, "n_samples": int(Z.shape[0]),
            "K90_old": int(K_old), "K90_new": int(K_new),
            "ca_old_mean": float(ca_old.mean()), "ca_new_mean": float(ca_new.mean()),
            "n_core": int(((ca_old > 0.5) & (ov_old < 0.5)).sum()),
            "n_bridge": int(((ca_old > 0.5) & (ov_old >= 0.5)).sum()),
            "n_plastic": int((ca_old <= 0.5).sum()),
            "ov_old_mean": float(ov_old.mean()), "ov_new_mean": float(ov_new.mean()),
            "mass_core": float(core.mean()), "mass_bridge": float(bridge.mean()), "mass_plastic": float((1 - ca_old).mean()),
            "M_A_mean": float(M_A.mean()), "M_D_mean": float(M_D.mean()),
            "M_A_minus_D_absmean": float((M_A - M_D).abs().mean()),
            "rank_M_A": float(M_A.sum() ** 2 / (M_A * M_A).sum().clamp_min(1e-12)),
            "rank_M_D": float(M_D.sum() ** 2 / (M_D * M_D).sum().clamp_min(1e-12)),
            "align_best_abs_cos_mean": float(align),
            "e_old_top5": [float(x) for x in e_old[:5]],
            "old_basis_src": _basis_src,
            "old_basis_geometry": _basis_geometry,
            "old_basis_rank": int((e_old > 0).sum().item()),
            "old_basis_entropy": float(
                -(e_old.clamp_min(1e-12) * e_old.clamp_min(1e-12).log()).sum()
            ),
            "tau": self.tau, "shared": self.shared, "shuffle": self.shuffle,
            "shared_effective": bool(use_shared),
            "mask_src": mask_src,
            "P_D_trace": float(torch.diagonal(self.P_D).sum()),
            "ecaf_fisher_K": (int(self.fisher["K"]) if self.fisher is not None else None),
            "ecaf_K_disc_modes": K_disc,
            "ecaf_eig_share_top5": ([round(float(x), 6) for x in self.fisher["p"][:5]]
                                    if self.fisher is not None else None),
            "laa_arm": self.laa_arm, "r1_arm": self.r1_arm, "ca_src": ca_src,
            "r1_fallback": self.r1_fallback,
            "c018_readout_metric": bool(_tm_active),
            "c018_fisher_lmax": _tm_fisher_lmax,
            "c018_fisher_trace": _tm_fisher_trace,
            "c018_metric_trace": _tm_metric_trace,
            "c018_metric_cond": _tm_metric_cond,
            "c020_posterior_active": bool(self._posterior_transport is not None),
            "c020_posterior_tau": _ps_tau,
            "c020_posterior_n_old": (int(self._posterior_transport["n_old"])
                                     if self._posterior_transport is not None else None),
            "c022_angular_target": bool(_c022_on),
            "c023_angular_dose_matched": bool(self._angular_dose_matched),
            "confirmed_frac": float((ca_old > 0.5).float().mean()),
        })
        return True

    # ---------------------------------------------------------- BRAIN-007.1
    def _lr_phase(self, b):
        return sum(1 for m in self._milestones if b >= m)

    @torch.no_grad()
    def _event_step(self, ce, b):
        """Fixed-rule event detector on the new-task CE (frozen before experiments).

        baseline: EWMA(laa_ewma) reset at each LR milestone and at task start;
        warmup:   no events for laa_warmup batches after a reset;
        open:     |ce - baseline| > laa_ce_rel*|baseline| for laa_ce_hold consecutive
                  batches; stays open while |dev| > laa_ce_rel*laa_ce_close*|baseline|
                  and at most laa_event_cap batches; records time/magnitude/duration/
                  LR phase. Returns (gate 0/1, dev)."""
        if self._ewma is None or b == 0 or b in self._milestones:
            self._ewma = ce
            self._warmup = 0
            self._ev_open = False
            self._ev_hold = 0
        self._ewma = self.laa_ewma * self._ewma + (1.0 - self.laa_ewma) * ce
        dev = (ce - self._ewma) / max(abs(self._ewma), 1e-8)
        thr = self.laa_ce_rel * max(abs(self._ewma), 1e-8)
        gate = 0
        if self._warmup < self.laa_warmup:
            self._warmup += 1
        elif not self._ev_open:
            if abs(ce - self._ewma) > thr:
                self._ev_hold += 1
                if self._ev_hold >= self.laa_ce_hold:
                    self._ev_open = True
                    self._ev_open_b = b
                    self._ev_mag = dev
                    gate = 1
            else:
                self._ev_hold = 0
        else:
            if abs(ce - self._ewma) > thr * self.laa_ce_close and (b - self._ev_open_b) < self.laa_event_cap:
                gate = 1
            else:
                self.events.append({"task": int(self._laa_task), "batch": int(self._ev_open_b),
                                    "lr_phase": self._lr_phase(self._ev_open_b),
                                    "magnitude": round(float(self._ev_mag), 5),
                                    "duration": int(b - self._ev_open_b)})
                self.events_task.append(self.events[-1])
                self._ev_open = False
                self._ev_hold = 0
        return gate, dev

    def _b3_gate(self, flag, phase):
        """Shuffled-time control: the gate applied at this batch is an event flag drawn
        from the same (task, LR-phase) buffer (seeded private generator), so the flag
        marginal within each phase is preserved while the temporal pairing with the
        current batch's reactivation is broken."""
        buf = self._phase_flags.setdefault((int(self._laa_task), int(phase)), [])
        if len(buf) == 0:
            g = 0.0
        else:
            j = int(torch.randint(len(buf), (1,), generator=self._b3_gen).item())
            g = float(buf[j])
        buf.append(float(flag))
        return g

    # ---------------------------------------------------------- BRAIN-008 R1
    @torch.no_grad()
    def _laa_batch(self, t, base_loss, z_old):
        """Per-batch dispatch. R1 arms: PRIME observation update + frozen-schedule
        events (R3 semantics: CONS frozen in-task, closed-form settlement at task
        end). off (B0, choice C3): pure P3 -- no PRIME/CONS/probe/shadow state.
        Legacy GLIA_LEBT_LAA arms are frozen (archived); their paths are retained
        below unchanged for provenance but no longer receive task chaining."""
        if self.r1_arm != "off":
            if t != 0 and self.U_old is not None and self._r1_task == int(t):
                self._r1_batch(t, z_old)
            return
        if self.laa_arm == "off":
            return                      # BRAIN-008 R1 B0 (C3): pure P3, no side-band state
        if t == 0 or self.U_old is None or self._laa_task != int(t) or self._match_vec is None:
            return
        b = self._laa_batch_idx
        self._laa_batch_idx += 1
        Zo = F.normalize(z_old.detach().float(), p=2, dim=1)
        e_b = (Zo @ self.U_old).var(0)
        e_b = e_b / e_b.sum().clamp_min(1e-12)
        recruit = torch.zeros(self.S, device=e_b.device)
        recruit[e_b.topk(min(self.laa_recruit_k, self.S)).indices] = 1.0
        react = recruit * self._match_vec
        pp = (self.U_old * recruit) @ self.U_old.t()
        d = self.laa_prime_decay_b
        self.PRIME = pp if self.PRIME is None else d * self.PRIME + (1.0 - d) * pp
        ce = float(base_loss.detach())
        phase = self._lr_phase(b)
        gate_ev, dev = self._event_step(ce, b)
        if self.laa_arm == "b2":
            gate = float(gate_ev)
        elif self.laa_arm == "b3":
            gate = self._b3_gate(float(gate_ev), phase)
        elif self.laa_arm == "b4":
            gate = 1.0
        else:
            gate = 0.0
        cp = (self.U_old * (gate * react)) @ self.U_old.t()
        if self.CONS is None:
            self.CONS = self.PRIME.clone()
        else:
            dc = self.laa_cons_decay_b
            self.CONS = dc * self.CONS + (1.0 - dc) * cp
        self.m_hist.append(int(gate_ev))
        rm = float(react.mean())
        self.react_hist.append(rm)
        if gate_ev == 1:
            self._gate1_task += 1
        self._react_sum += rm; self._react_n += 1
        if self.laa_arm == "off":
            self.series.setdefault(int(t), []).append(
                [b, round(ce, 5), round(float(self._ewma), 5), round(float(dev), 5),
                 int(gate_ev), round(rm, 5), int((react > 0.5).sum()), phase])

    def _r1_lr_phase(self, b):
        return sum(1 for m in self._r1_milestones if b >= m)

    def _r1_audit_hash(self):
        """sha256 over every reachable state that an event must NOT change
        (R1 §6.2). r1_prime IS included deliberately: events must not write
        PRIME, so a pre/post equality is exactly the axiom-2 audit. r1_cons is
        excluded because the task-end settlement (not the event) owns it.
        Model/adapter/means/covs live on `appr` (this controller holds a ref),
        not on the controller itself -- earlier drafts read self.model etc.
        which are never assigned and would raise AttributeError at every event.
        Optimizer state lives in train_backbone's local scope and is
        structurally untouched by a no_grad feature-space event (documented
        limitation in the review report)."""
        h = hashlib.sha256()
        appr = self.appr
        _sd = lambda obj: list(obj.state_dict().values()) if obj is not None else []
        srcs = [("model", _sd(getattr(appr, "model", None))),
                ("adapter_module", _sd(getattr(self, "adapter_module", None))),
                ("distiller_module", _sd(getattr(self, "distiller_module", None))),
                ("class_ca_states", [getattr(appr, "class_ca_states", None)]),
                ("means", [getattr(appr, "means", None)]),
                ("covs", [getattr(appr, "covs", None)]),
                ("covs_raw", [getattr(appr, "covs_raw", None)]),
                ("C_slow", [self.C_slow]),
                ("U_old", [self.U_old]), ("U_new", [self.U_new]),
                ("M_A", [self.M_A]), ("M_D", [self.M_D]),
                ("P_A", [self.P_A]), ("P_D", [self.P_D]),
                ("W_cyc", [self.W_cyc]), ("W_cyc_new", [self.W_cyc_new]),
                ("r1_prime", [self.r1_prime])]
        for _, tens in srcs:
            for x in tens:
                if x is not None:
                    h.update(x.detach().cpu().float().contiguous().numpy().tobytes())
        return h.hexdigest()

    @torch.no_grad()
    def _r1_batch(self, t, z_old):
        b = self._r1_batch_idx
        self._r1_batch_idx += 1
        # 1. PRIME observation update (R1 §3.1.1; identical in every arm; events never
        #    touch PRIME -- axiom 2, audited by state hashes + pre/post eligibility).
        Zo = F.normalize(z_old.detach().float(), p=2, dim=1)
        e_b = (Zo @ self.U_old).var(0)
        e_b = e_b / e_b.sum().clamp_min(1e-12)
        recruit = torch.zeros(self.S, device=e_b.device)
        recruit[e_b.topk(min(16, self.S)).indices] = 1.0
        pp = (self.U_old * recruit) @ self.U_old.t()
        d = self.r1_prime_decay_b
        self.r1_prime = pp if self.r1_prime is None else d * self.r1_prime + (1.0 - d) * pp
        # 2. CONS frozen during the task (R3 full-matrix semantics; the per-batch decay
        #    is folded analytically into the task-end closed-form settlement).
        # 3. frozen-schedule event trigger {95,190,285,380,475,550}
        if b in self.r1_schedule:
            self._r1_event(t, b)

    @torch.no_grad()
    def _r1_event(self, t, b):
        k_idx = self.r1_schedule.index(b)
        event_id = int(t) * 6 + k_idx
        h_pre = self._r1_audit_hash()
        rng_pre = hashlib.sha256(self.r1_probe_gen.get_state().numpy().tobytes()).hexdigest()[:16]
        # a. eligibility snapshot BEFORE the probe (axiom 2; PRIME untouched by events)
        e_pre = torch.diagonal(self.U_old.t() @ self.r1_prime @ self.U_old).clamp_min(0)
        # b. seeded probe: K=10 old classes, N=32 pseudo-features each (private RNG;
        #    pure feature-space math -- no network forward, no global RNG)
        seed_bytes = hashlib.sha256(f"r1|{self.r1_base_seed}|{t}|{event_id}".encode()).digest()
        self.r1_probe_gen.manual_seed(int.from_bytes(seed_bytes[:8], "little"))
        n_old = int(self.appr.means.shape[0])
        cls_ids = torch.randperm(n_old, generator=self.r1_probe_gen)[:self.r1_K].tolist()
        xs = []
        for c in cls_ids:
            Lc = self.appr._safe_mvn(self.appr.means[c], self.appr.covs[c]).scale_tril
            eps = torch.randn(self.r1_N, self.S, generator=self.r1_probe_gen).to(self.device)
            xs.append(self.appr.means[c] + eps @ Lc.t())
        X = torch.cat(xs, 0)                                        # (K*N, 64)
        # c. domain reactivation profile (raw simplex; centered variant = diagnostic)
        g_raw = ((X @ self.U_old) ** 2).sum(0) / float((X ** 2).sum())
        g_cen = (((X - X.mean(0, keepdim=True)) @ self.U_old) ** 2).sum(0)   # (64,) domain profile
        g_cen = (g_cen / g_cen.sum().clamp_min(1e-12)).detach()
        # counterfactual M-rule set (diagnostic for non-M arms; R1 §4.2)
        e_norm = e_pre / e_pre.max().clamp_min(1e-8)
        cf_m = torch.topk(e_norm * (g_raw / g_raw.sum().clamp_min(1e-12)), 16).indices.tolist()
        h_post = self._r1_audit_hash()
        if h_pre != h_post and self.r1_audit_fail is None:
            self.r1_audit_fail = f"event {event_id}: unauthorized state change"
        # R3 §1.2: alpha_k = 1 - dc^(b_k - b_{k-1}), b_0 := 0. Task-1 event-1 is
        # the CONS creation (no injection); alpha is still recorded for audit.
        prev_b = 0 if k_idx == 0 else int(self.r1_schedule[k_idx - 1])
        alpha_k = 1.0 - self.r1_dc ** (int(b) - prev_b)
        # R2 §3.2: eligibility raw/norm + mass (max,sum) — maturity diagnostics.
        e_raw = e_pre.detach().clone()
        e_norm_rec = e_norm if float(e_raw.max()) > 1e-8 else torch.zeros_like(e_raw)
        g_norm = g_raw / g_raw.sum().clamp_min(1e-12)
        rec = {"event_id": event_id, "task_id": int(t), "batch_index": int(b),
               "k_idx": int(k_idx), "arm": self.r1_arm,
               "lr_phase": self._r1_lr_phase(b),
               "alpha_k": round(float(alpha_k), 12),
               "prev_batch": int(prev_b),
               "probe_class_ids": cls_ids,
               "probe_rng_state_hash": rng_pre,
               "eligibility_pre_event": [round(float(x), 6) for x in e_norm_rec],
               "eligibility_pre_event_raw": [round(float(x), 6) for x in e_raw],
               "eligibility_pre_event_norm": [round(float(x), 6) for x in e_norm_rec],
               "eligibility_mass": [round(float(e_raw.max()), 8), round(float(e_raw.sum()), 8)],
               "fallback_eligibility": bool(float(e_raw.max()) <= 1e-8),
               "eligibility_post_event": [round(float(x), 6) for x in torch.diagonal(self.U_old.t() @ self.r1_prime @ self.U_old).clamp_min(0)],
               "reactivation_by_domain": [round(float(x), 6) for x in g_raw],
               "reactivation_by_domain_norm": [round(float(x), 6) for x in g_norm],
               "reactivation_centered": [round(float(x), 6) for x in g_cen],
               "counterfactual_m_set": cf_m,
               "state_hash_unchanged": h_pre == h_post}
        self.r1_events_task.append(rec)
        self.r1_events_all.append(rec)
        if t == 1 and k_idx == 0:
            # R3 §2 I2: CONS creation = full-operator copy of PRIME_event1 (no injection)
            self.r1_prime_event1 = self.r1_prime.clone()
            self.r1_cons = self.r1_prime.clone()

    def _r1_m_k(self, arm, evs, i):
        """Fate-allocation vector m_k for task event i (R1 §3.3, frozen rules; the S
        arm uses the frozen cyclic shift i -> i+3 mod 6 over the six recorded
        eligibility snapshots; ties broken by ascending mode index)."""
        import numpy as _np
        S = self.S
        e = evs[i]
        g = _np.asarray(e["reactivation_by_domain"], float)
        gn = g / max(float(g.sum()), 1e-12)
        if arm == "r":
            return (16.0 / S) * _np.ones(S)
        if arm == "e":
            return 16.0 * gn
        ep = _np.asarray(e["eligibility_pre_event"], float)
        epn = ep / max(float(ep.max()), 1e-12) if float(ep.max()) > 1e-8 else _np.zeros(S)
        if arm == "m":
            score = epn * gn
        elif arm == "mneg":
            score = gn
        elif arm == "s":
            esh = _np.asarray(evs[(i + 3) % len(evs)]["eligibility_pre_event"], float)
            eshn = esh / max(float(esh.max()), 1e-12) if float(esh.max()) > 1e-8 else _np.zeros(S)
            score = eshn * gn
        else:
            return _np.zeros(S)
        m = _np.zeros(S)
        order = _np.argsort(-score, kind="stable")[:16]      # ties -> ascending index
        m[order] = 1.0
        return m

    def _r1_settle(self, t):
        """Task-end closed-form settlement (R3 §1.2; equivalence guarded by the R3
        script). Stores the carry terms for the next build's dual-component log."""
        import numpy as _np
        B = self._r1_batch_idx
        dc = self.r1_dc
        U = self.U_old
        evs = list(self.r1_events_task)
        cons_start = self.r1_cons
        carry, meta = [], []
        if t == 1:
            w0 = dc ** (B - evs[0]["batch_index"])
            carry.append((float(w0), self.r1_prime_event1))
            meta.append({"event_id": evs[0]["event_id"], "w": round(float(w0), 12),
                         "kind": "prime_creation", "m_k": None})
            inj = evs[1:]
        else:
            carry.append((dc ** B, cons_start))
            meta.append({"kind": "inheritance", "w": round(float(dc ** B), 12), "m_k": None})
            inj = evs
        for e in inj:
            m_np = self._r1_m_k(self.r1_arm, evs, e["k_idx"])
            m = torch.tensor(m_np, device=U.device, dtype=U.dtype)
            alpha = float(e["alpha_k"])
            w = (dc ** (B - e["batch_index"])) * alpha
            carry.append((float(w), (U * m) @ U.t()))
            # R2 §4.2 injection-shape diagnostics (Δ = alpha * U diag(m) U^T;
            # U orthonormal => ||Δ||_F = alpha*||m||_2, effective rank = (Σm)^2/Σm^2,
            # spectral entropy H(p), p = m/Σm; per-domain distribution = alpha*m).
            tr = float(m_np.sum())
            fro = alpha * float(_np.linalg.norm(m_np))
            eff_rank = (tr * tr / float((m_np ** 2).sum())) if float((m_np ** 2).sum()) > 0 else 0.0
            p = m_np / tr if tr > 0 else _np.zeros_like(m_np)
            h = float(-(p[p > 0] * _np.log(p[p > 0])).sum())
            meta.append({"event_id": e["event_id"], "w": round(float(w), 12),
                         "kind": "injection", "alpha_k": round(alpha, 12),
                         "m_k": [round(float(x), 6) for x in m_np],
                         "trace_injection": round(alpha * tr, 8),
                         "fro_norm": round(fro, 8),
                         "effective_rank": round(float(eff_rank), 6),
                         "spectral_entropy": round(h, 8),
                         "domain_distribution": [round(alpha * float(x), 8) for x in m_np]})
        CONS_end = None
        for w, M0 in carry:
            CONS_end = w * M0 if CONS_end is None else CONS_end + w * M0
        self.r1_cons_start_prev = cons_start
        self.r1_carry = carry
        self.r1_carry_meta = meta
        self.r1_cons = CONS_end.detach()
        self.r1_settlements.append({"task": int(t), "B": int(B), "n_injections": len(inj),
                                    "trace_end": round(float(torch.diagonal(CONS_end).sum()), 5),
                                    "trace_start": round(float(torch.diagonal(cons_start).sum()), 5) if cons_start is not None else None,
                                    "creation_only": t == 1, "audit_fail": self.r1_audit_fail})
        self.r1_events_task = []
        self._r1_batch_idx = 0

    # ------------------------------------------------------------- ECAF (Brain)
    @torch.no_grad()
    def _ecaf_task_init(self, appr, n_old, t):
        """Per-task class-level glial state (layers 2-3) and its read-out constants.

        Everything here is derived from the stored Gaussian engrams
        (`appr.means`, `appr.covs`) -- no old images, no new parameters, and no
        growth of the optimizer state.
        """
        C = int(n_old)
        mu = appr.means[:C].detach().float()
        cov = appr.covs[:C].detach().float().clone()
        d = torch.diagonal(cov, dim1=1, dim2=2).mean().clamp_min(1e-8)
        eye = torch.eye(self.S, device=cov.device, dtype=cov.dtype)
        cov = cov + (1e-4 * float(d) + 1e-8) * eye
        self._ecaf_task = int(t)
        self._ecaf_b = 0
        self._ecaf_ce_base = None
        self._ecaf_mu = mu
        self._ecaf_prec = torch.linalg.inv(cov)
        self._ecaf_logdet = torch.linalg.slogdet(cov).logabsdet
        self._ecaf_logpi = torch.full((C,), -float(np.log(C)), device=mu.device)
        if self.fisher is not None and self.fisher["vhat"].shape[0] == C:
            self._ecaf_vhat = self.fisher["vhat"]
            self._ecaf_vhat_src = "fisher"
        else:
            self._ecaf_vhat = torch.nn.functional.normalize(
                mu - mu.mean(0, keepdim=True), p=2, dim=1)
            self._ecaf_vhat_src = "centred_mean"
        self.ecaf_elig = torch.zeros(C, device=mu.device)
        self.ecaf_cap = torch.zeros(C, device=mu.device)
        self.ecaf_cap_raw = torch.zeros(C, device=mu.device)
        self.ecaf_react = torch.zeros(C, device=mu.device)
        self._ecaf_nu = []
        self._ecaf_trace = []
        self._ecaf_leng_sum = 0.0; self._ecaf_leng_n = 0; self._ecaf_leng_last = None
        self._ecaf_write_n = 0; self._ecaf_skip_n = 0
        if self.ecafr or self.ecafr2 or self.ecafr3:
            try:
                self._ecafr_stats = gauss_stats(mu, cov)
            except Exception as exc:                       # never break a run on this
                print("[ecafr] gaussian stats failed:", repr(exc), flush=True)
                self._ecafr_stats = {}
            self._ecafr_gen = torch.Generator(device=str(mu.device))
            self._ecafr_gen.manual_seed(int(self.ecafr_seed) + int(t))
            self._ecafr_b = 0
            if self.ecafr3:
                self._ecafr3_task_init(C)
            # auto temperature: median over classes of the cross-class logit spread at
            # the class centres.  Scale free (works at 10^4 and at 10^2 margins alike).
            try:
                lg_c, _ = posterior_logits(mu, self._ecafr_stats, 1.0)
                self._ecafr_tau_eff = float(lg_c.std(dim=1).median().clamp_min(1e-6))
            except Exception:
                self._ecafr_tau_eff = float(self.S)

    @torch.no_grad()
    def ecaf_batch(self, t, base_loss, z_old):
        """ECAF layers 2-4 for one training batch (train-only, no_grad, state only).

        layer 2  r_c  = mean_i q_i p(c|z_i)      class-conditional re-touch of the
                                                 old engram, from the stored Gaussians
        layer 3  e_c <- rho_e e_c + (1-rho_e) r_c                fast eligibility
                 nu_b = clip((ce - EWMA(ce))/tau, 0, 1)          learning event proxy
                 a_c <- rho_a a_c + (1-rho_a) nu_b e_c           event-conditioned capture
        layer 4  P_D <- P0 + eta (I-P0)^1/2 G (I-P0)^1/2         PSD-bounded opening

        Three-factor coincidence: re-touch without an event gives no capture (nu=0),
        an event without re-touch gives no engram-specific capture (e_c=0).
        """
        if not ((self.ecaf and self.ecaf_capture) or self.ecafr or self.ecafr2 or self.ecafr3):
            return
        if t == 0 or self.U_old is None or self.M_D is None or self.ecaf_elig is None:
            return
        if self._ecaf_task != int(t):
            return
        b = self._ecaf_b
        self._ecaf_b += 1
        z = z_old.detach().float()
        step = max(1, int(z.shape[0]) // 128)          # bound cost, keep determinism
        if step > 1:
            z = z[::step]
        diff = z.unsqueeze(1) - self._ecaf_mu.unsqueeze(0)
        tmp = torch.einsum("bcs,cst->bct", diff, self._ecaf_prec)
        d2 = (tmp * diff).sum(-1).clamp_min(0.0)       # (B,C) squared Mahalanobis
        logits = -0.5 * d2 - 0.5 * self._ecaf_logdet + self._ecaf_logpi
        post = torch.softmax(logits, dim=1)
        q = torch.exp(-0.5 * d2.min(1).values / float(self.S))
        r = (q.unsqueeze(1) * post).mean(0)            # (C,)
        self.ecaf_react = r
        self.ecaf_elig = self.ecaf_rho_e * self.ecaf_elig + (1.0 - self.ecaf_rho_e) * r
        ce = float(base_loss.detach())
        if self._ecaf_ce_base is None:
            self._ecaf_ce_base = ce
        nu = (ce - self._ecaf_ce_base) / max(self.ecaf_tau, 1e-6)
        nu = float(min(1.0, max(0.0, nu)))
        self._ecaf_ce_base = 0.98 * self._ecaf_ce_base + 0.02 * ce
        self._ecaf_nu.append(round(nu, 5))
        raw = self.ecaf_rho_a * self.ecaf_cap_raw + self.ecaf_alpha * nu * self.ecaf_elig
        raw = raw.clamp_min(0.0)
        self.ecaf_cap_raw = raw
        m = float(raw.max())
        # Bounded EMA (alpha = 1-rho_a) keeps a_c <= 1 and this is the identity.
        # Unbounded accumulation (alpha > 1) is normalised here, so every consumer of
        # `ecaf_cap` (G, engram weights, audit) still sees a 0..1 capture profile.
        self.ecaf_cap = raw / m if m > 1.0 else raw
        # ECAF-R moves the capture out of the D router entirely: it now only weights
        # which old classes the A path is trained on (see ecafr_weight()).
        # pair-level eligibility and capture (R3): two classes must be co-reactivated
        # in the same batch for their RELATION to accumulate eligibility, and the pair
        # is captured only when that eligibility coincides with a learning event.
        if self.ecafr3:
            self._ecafr3_pair_step(nu)
        # Capture moves out of the D router for R2 and R3. This condition used to test
        # `not self.ecafr` only, so an arm with ECAFR2=1 (and ECAF=0) still wrote P_D --
        # a real bug, quantified in ECAFR3_RESULTS §2.
        capture_to_D = self.ecaf and not (self.ecafr or self.ecafr2 or self.ecafr3)
        if capture_to_D:
            self._ecaf_write_PD()

    @torch.no_grad()
    def _ecaf_write_PD(self):
        """Rebuild P_D in place from the frozen base and the current capture state."""
        a = self.ecaf_cap
        if a is None or float(a.max()) <= 1e-8:
            self._ecaf_skip_n += 1
            return
        G = capture_gram(self._ecaf_vhat, a)
        if G is None or self.P_D_half is None:
            return
        P_eff, _ = capture_operator(self.P_D_base, self.P_D_half, G, self.ecaf_eta)
        self.P_D.copy_(P_eff)
        self._ecaf_write_n += 1
        self._ecaf_trace.append([round(float(self.P_D_base.diagonal().sum()), 6),
                                 round(float(P_eff.diagonal().sum()), 6)])

    def ecaf_engram_loss(self, A_g):
        """ECAF layer 5: capture-weighted between-class angular geometry.

            L_engram = sum_{c<d} w_cd (cos<new>_cd - cos<old>_cd)^2 / sum w_cd
            w_cd     = 1 + kappa (a_c + a_d)

        The adapter may move the whole old structure (no identity constraint); what it
        may NOT do is distort which classes are close to which, least of all for the
        engrams the glia has captured.  Returns None when the arm is off.
        """
        if not (self.ecaf and self.ecaf_engram):
            return None
        if self.ecaf_cap is None or self.ecaf_cap.numel() < 3:
            return None
        C = int(self.ecaf_cap.numel())
        mu = self.appr.means[:C].detach().float()
        if mu.shape[0] < 3:
            return None
        mc = mu - mu.mean(0, keepdim=True)
        mt = A_g(mu)
        mt = mt - mt.mean(0, keepdim=True)
        Go = torch.nn.functional.normalize(mc, p=2, dim=1)
        Gn = torch.nn.functional.normalize(mt, p=2, dim=1)
        Go = Go @ Go.t(); Gn = Gn @ Gn.t()
        a = self.ecaf_cap.clamp(0.0, 1.0)
        W = 1.0 + self.ecaf_kappa * (a.unsqueeze(1) + a.unsqueeze(0))
        iu = torch.triu_indices(C, C, offset=1, device=mu.device)
        w = W[iu[0], iu[1]]
        d = (Gn - Go)[iu[0], iu[1]] ** 2
        loss = (w * d).sum() / w.sum().clamp_min(1e-8)
        self._ecaf_leng_last = float(loss.detach())
        self._ecaf_leng_sum += self._ecaf_leng_last
        self._ecaf_leng_n += 1
        return loss

    @torch.no_grad()
    def ecaf_diag(self, t):
        """One JSON-able record per task: did the three layers actually act?"""
        rec = {"task": int(t), "ecaf": bool(self.ecaf),
               "switches": {"fisher": bool(self.ecaf_fisher),
                            "capture": bool(self.ecaf_capture),
                            "engram": bool(self.ecaf_engram)},
               "params": {"eta": self.ecaf_eta, "reg": self.ecaf_reg,
                          "cover": self.ecaf_cover, "rho_e": self.ecaf_rho_e,
                          "rho_a": self.ecaf_rho_a, "tau": self.ecaf_tau,
                          "leng": self.ecaf_leng, "kappa": self.ecaf_kappa,
                          "kmax": self.ecaf_kmax}}
        if not self.ecaf:
            return rec
        if self.fisher is not None:
            f = self.fisher
            rec["fisher"] = {"K": int(f["K"]), "reg": round(float(f["reg"]), 8),
                             "eig_top8": [float(x) for x in f["eig"][:8]],
                             "share_top8": [round(float(x), 6) for x in f["p"][:8]],
                             "K90_cov_energy": (int(self.records[-1]["K90_old"])
                                                if self.records else None)}
        if self.disc_share is not None:
            top = torch.topk(self.disc_share, min(8, self.S))
            rec["disc_share"] = {"sum": round(float(self.disc_share.sum()), 6),
                                 "top5": [[int(i), round(float(v), 6)] for i, v in
                                          zip(top.indices.tolist()[:5], top.values.tolist()[:5])],
                                 "top8_mass": round(float(top.values.sum()), 6),
                                 "uniform_mass_8": round(8.0 / self.S, 6)}
            # Fidelity of the PER-MODE PROXY (kept because it is the reason the mask
            # is not built per-mode): fraction of each Fisher direction covered by the
            # ca>0.5 mode set. On the real task-1 state this is ~0.84 over 43/64 modes,
            # i.e. the proxy would have protected two thirds of the space -- a mode
            # profile cannot express a K-dim subspace.
            if self.ca is not None and self.fisher is not None and self.U_old is not None:
                A2 = (self.U_old.t() @ self.fisher["U_F"][:, :self.fisher["K"]]) ** 2
                prot = (self.ca > 0.5).float()
                cov_k = (A2 * prot.unsqueeze(1)).sum(0)
                rec["fisher"]["proxy_cover"] = {
                    "mean": round(float(cov_k.mean()), 4),
                    "min": round(float(cov_k.min()), 4),
                    "n_modes_protected": int(prot.sum())}
        if self.M_D is not None:
            rec["mask"] = {"M_D_diag_sum": round(float(self.M_D.sum()), 6),
                           "M_D_diag_mean": round(float(self.M_D.mean()), 6),
                           "mask_src": (self.records[-1].get("mask_src")
                                        if self.records else None),
                           "ca_src": (self.records[-1]["ca_src"] if self.records else None)}
            if self.ca is not None:
                rec["mask"]["ca_mean"] = round(float(self.ca.mean()), 6)
                rec["mask"]["n_ca_gt_half"] = int((self.ca > 0.5).sum())
            if getattr(self, "ca_energy", None) is not None:
                rec["mask"]["ca_energy_mean"] = round(float(self.ca_energy.mean()), 6)
                rec["mask"]["n_ca_energy_gt_half"] = int((self.ca_energy > 0.5).sum())
        if self.P_D_base is not None:
            ev0 = torch.linalg.eigvalsh(0.5 * (self.P_D_base + self.P_D_base.t()))
            rec["P_D_base"] = {"trace": round(float(self.P_D_base.diagonal().sum()), 6),
                               "eig_min": round(float(ev0.min()), 8),
                               "eig_max": round(float(ev0.max()), 8),
                               "n_eig_gt_half": int((ev0 > 0.5).sum())}
        if self.P_D is not None:
            ev = torch.linalg.eigvalsh(0.5 * (self.P_D + self.P_D.t()))
            rec["P_D_now"] = {"trace": round(float(self.P_D.diagonal().sum()), 6),
                              "eig_min": round(float(ev.min()), 8),
                              "eig_max": round(float(ev.max()), 8)}
            if self.P_D_base is not None:
                rec["P_D_gain"] = round(float(self.P_D.diagonal().sum()
                                             - self.P_D_base.diagonal().sum()), 6)
        if self.ecaf_cap is not None:
            a = self.ecaf_cap
            top = torch.topk(a, min(5, a.numel()))
            rec["capture"] = {"mean": round(float(a.mean()), 6),
                              "max": round(float(a.max()), 6),
                              "n_gt_half": int((a > 0.5).sum()),
                              "top5": [[int(i), round(float(v), 5)] for i, v in
                                       zip(top.indices.tolist(), top.values.tolist())],
                              "writes": int(self._ecaf_write_n),
                              "skips": int(self._ecaf_skip_n),
                              "vhat_src": getattr(self, "_ecaf_vhat_src", None)}
        if self.ecaf_elig is not None:
            rec["eligibility"] = {"mean": round(float(self.ecaf_elig.mean()), 6),
                                  "max": round(float(self.ecaf_elig.max()), 6)}
        if self._ecaf_nu:
            nu = np.asarray(self._ecaf_nu, dtype=float)
            rec["surprise"] = {"n": int(nu.size), "mean": round(float(nu.mean()), 5),
                               "frac_gt_half": round(float((nu > 0.5).mean()), 4)}
        if self.ecaf_react is not None:
            rec["react"] = {"mean": round(float(self.ecaf_react.mean()), 6),
                            "max": round(float(self.ecaf_react.max()), 6)}
        if self._ecaf_leng_n:
            rec["engram"] = {"last": round(float(self._ecaf_leng_last or 0.0), 6),
                             "mean": round(float(self._ecaf_leng_sum / self._ecaf_leng_n), 6),
                             "n": int(self._ecaf_leng_n)}
        if self._ecaf_trace:
            tr = self._ecaf_trace
            rec["operator_trace"] = {"n": len(tr), "first": tr[0], "last": tr[-1],
                                     "base": tr[0][0]}
        self._ecaf_logs.append(rec)
        return rec

    # ------------------------------------------------------------- ECAF-R (round 5)
    def ecafr_tau_eff(self):
        """Effective temperature: explicit env value, else the per-task auto value."""
        return float(self.ecafr_tau or self._ecafr_tau_eff or self.S)

    def ecafr_weight(self):
        """Capture -> per-class training weight for the A path.

            w_c = 1 + kappa * a_c / (max_j a_j + eps)

        Scale free (the most captured class gets 1+kappa, the rest interpolate down to
        1), so the *shape* of the capture profile decides the training support, not its
        absolute magnitude — which is what made round 4's gain invisible.
        """
        if not self.ecafr or self.ecaf_cap is None:
            return None
        a = self.ecaf_cap.clamp_min(0.0)
        if a.numel() < 2 or float(a.max()) <= 1e-12:
            return torch.ones_like(a)
        return 1.0 + self.ecafr_kappa * a / (a.max() + 1e-12)

    def probe(self, key, value):
        """Record one loss magnitude (float) for the scale audit.

        The dict is created lazily for unknown keys: a probe whose key was never
        pre-registered used to be dropped silently (round 7: `r3_edge` never appeared
        in the diag even though the loss was computed every batch).
        """
        if not hasattr(self, "_ecafr_probe") or self._ecafr_probe is None:
            self._ecafr_probe = {}
        lst = self._ecafr_probe.setdefault(key, [])
        if value is not None:
            lst.append(float(value))

    def ecafr_probe_once(self, tag):
        """True exactly once per task for each probe tag (gradient-scale audit)."""
        if not (self.ecafr or self.ecafr2 or self.ecafr3):   # R2/R3 arms need it too
            return False
        done = getattr(self, "_ecafr_probe_done", None)
        if done is None:
            done = set(); self._ecafr_probe_done = done
        if tag in done:
            return False
        done.add(tag)
        return True

    def record_relational(self, tag, stat):
        """Accumulate one relational-loss statistic (called from bicyc_lebt)."""
        rec = dict(stat); rec["tag"] = tag; rec["batch"] = int(getattr(self, "_ecafr_b", 0))
        if tag == "D":
            self._ecafr_kl.append(rec)
        else:
            self._ecafr_eng.append(rec)
        if stat.get("clamped", 0.0) > 0.0:
            self._ecafr_kl_clamped += 1

    def posterior_transport_loss(self, z_ref, z_map):
        """C020: KL( old-class readout posterior of z_old || of D(z_new) ).

        z_ref is the detached teacher coordinate; z_map carries the gradient.
        The KL is an average over the batch of the per-sample KL; it is clamped
        only as a numerical guard.  Returns (loss, stats).
        """
        st = getattr(self, "_posterior_transport", None)
        if st is None:
            raise RuntimeError("C020 posterior transport requested but no statistics were built")
        s_ref, _ = readout_posterior_scores(z_ref.detach(), st["mu"], st["prec"],
                                            st["normalize"], st["tau"])
        s_map, _ = readout_posterior_scores(z_map, st["mu"], st["prec"],
                                            st["normalize"], st["tau"])
        logp = torch.log_softmax(s_ref, 1)
        logq = torch.log_softmax(s_map, 1)
        kl = (logp.exp() * (logp - logq)).sum(1)
        raw = float(kl.mean().detach())
        cut = float(st["klmax"])
        kl = kl.clamp(max=cut)
        kl_mean = kl.mean()
        stats = {"kl": float(kl_mean.detach()), "kl_raw": raw,
                 "clamped": float((kl >= cut).float().mean()),
                 "n": int(kl.numel())}
        if st.get("dose_matched"):
            # C021: restore the loss units the frozen coordinate MSE would have
            # had at the same point of training (detached running ratio; the
            # gradient direction stays exactly that of the posterior KL).
            if getattr(self, "_c021_state", None) is None:
                self._c021_state = {}
            with torch.no_grad():
                _mse_ref = F.mse_loss(z_map.detach(), z_ref.detach())
            scaled, scale = dose_matched_kl(kl_mean, _mse_ref.detach(), self._c021_state)
            stats["scale"] = float(scale)
            stats["dose"] = float(scaled.detach())
            stats["mse_ref"] = float(_mse_ref.detach())
            return scaled, stats
        return kl_mean, stats

    def angular_transport_loss(self, z_ref, z_map):
        """C022: squared Euclidean distance between L2-normalised features.

            L = E || normalize(z_map) - normalize(z_ref) ||^2
              = 2 - 2 cos(z_map, z_ref)   (in [0, 4])

        z_ref is the detached teacher coordinate.  This is the D-direction
        anchor measured in the geometry the official Bayes readout consumes
        (it L2-normalises both features and means).  Variance of the radial
        component is no longer constrained by this term.
        """
        z_ref = z_ref.detach()
        a = F.normalize(z_map, p=2.0, dim=-1, eps=1e-8)
        b = F.normalize(z_ref, p=2.0, dim=-1, eps=1e-8)
        # Per-sample squared chord distance ||a - b||^2 in [0, 4] (sum over the
        # feature dimension, mean over the batch): 2 - 2 cos(a, b).  Summing over
        # dimensions keeps the term in the same loss units as the coordinate MSE
        # it replaces (a mean over dimensions would shrink it ~S-fold and turn
        # the candidate into a near-zero dose, which is not the question asked).
        ang = ((a - b) ** 2).sum(dim=-1).mean()
        with torch.no_grad():
            mse_ref = F.mse_loss(z_map.detach(), z_ref)
        stats = {"ang_raw": float(ang.detach()), "mse_ref": float(mse_ref.detach())}
        if getattr(self, "_angular_dose_matched", False):
            # C023: express the chord loss in the running loss units of the MSE
            # it replaced (detached EMA ratio; gradient direction stays angular).
            if getattr(self, "_c023_state", None) is None:
                self._c023_state = {}
            scaled, scale = dose_matched_kl(ang, mse_ref.detach(), self._c023_state)
            stats["ang"] = float(scaled.detach())
            stats["scale"] = float(scale)
            return scaled, stats
        stats["ang"] = stats["ang_raw"]
        return ang, stats

    def ecafr_engram_loss(self, A_g, d_routed, st, w):
        """Engram-supported A training (Brain §2 mechanism 2).

            L_engram = sum_c w_c E_{z~N(mu_c,Sigma_c)} [ -log pi_c(D(A(z))) ] / sum w_c

        `z` are exemplar-free samples from the STORED Gaussians (no old images, no
        replay buffer).  `d_routed` must apply the FROZEN D router with its network
        output detached, so the gradient reaches only the adapter:
            d_routed(u) = u + (D(u).detach() - u) @ P_D
        """
        if not self.ecafr or not self.ecafr_aeng or not st or A_g is None or w is None:
            return None
        C = int(st["mu"].shape[0])
        if C < 2 or self._ecafr_gen is None:
            return None
        n = max(1, int(self.ecafr_nsamp))
        eps = torch.randn(C, n, self.S, generator=self._ecafr_gen, device=st["mu"].device)
        z = st["mu"].unsqueeze(1) + eps @ st["chol"].transpose(1, 2)   # (C,n,S)
        z = z.reshape(-1, self.S)
        y = d_routed(A_g(z))                                          # back in old space
        logits, _ = posterior_logits(y, st, self.ecafr_tau_eff())
        logp = torch.log_softmax(logits, 1)
        idx = torch.arange(C, device=z.device).repeat_interleave(n)
        nll = -logp[torch.arange(z.shape[0], device=z.device), idx].view(C, n).mean(1)
        loss = (w * nll).sum() / w.sum().clamp_min(1e-8)
        self._ecafr_leng_last = float(loss.detach())
        return loss

    # ------------------------------------------------------------- ECAF-R3 (round 7)
    def _ecafr3_alloc(self, C, Cmax=None, dev=None):
        """Allocate the pair matrices. They are indexed by GLOBAL class id, so they grow
        with the class count without ever being re-indexed."""
        Cmax = int(Cmax or getattr(self, "_ecafr3_cmax", 0) or
                   max(100, int(C)))
        self._ecafr3_cmax = Cmax
        # the pair memory can be created before any task-level state exists (e.g. the
        # first create_distributions call), so fall back instead of assuming _ecaf_mu.
        if dev is None:
            dev = (self._ecaf_mu.device if self._ecaf_mu is not None
                   else (self.J_ref.device if self.J_ref is not None
                         else torch.device("cpu")))
        if self.J_ref is None or self.J_ref.shape[0] < Cmax:
            self.J_ref = torch.zeros(Cmax, Cmax, device=dev)
            self.J_valid = torch.zeros(Cmax, Cmax, dtype=torch.bool, device=dev)
        if self.pair_capture is None or self.pair_capture.shape[0] < Cmax:
            self.pair_capture = torch.zeros(Cmax, Cmax, device=dev)

    def _ecafr3_task_init(self, C):
        """Per task: the pair ELIGIBILITY is fast and resets; the pair CAPTURE and the
        reference relation J* are long-term and must survive the task boundary."""
        self._ecafr3_alloc(C)
        self.pair_elig = torch.zeros_like(self.pair_capture)

    @torch.no_grad()
    def _ecafr3_pair_step(self, nu):
        """E_cd <- rho_e E + (1-rho_e) r_c r_d ;  A_cd <- rho_a A + alpha nu E.

        A single class being re-touched is not a relation: only CO-reactivation of two
        classes in the same batch builds eligibility for the pair, and only an event
        (nu > 0) at that moment turns eligibility into capture.
        """
        if self.ecaf_react is None or self.pair_capture is None:
            return
        C = int(self.ecaf_react.numel())
        if C < 2 or self.pair_capture.shape[0] < C:
            return
        r = self.ecaf_react.clamp_min(0.0)
        R = torch.outer(r, r)
        R.fill_diagonal_(0.0)
        E = self.ecafr3_rho_e * self.pair_elig[:C, :C] + (1.0 - self.ecafr3_rho_e) * R
        self.pair_elig[:C, :C] = E
        alpha = self.ecafr3_alpha if self.ecafr3_alpha > 0 else (1.0 - self.ecafr3_rho_a)
        A = self.ecafr3_rho_a * self.pair_capture[:C, :C] + alpha * float(nu) * E
        self.pair_capture[:C, :C] = A.clamp(0.0, 1.0)

    @torch.no_grad()
    def update_pair_reference(self, means, covs, task, task_offset):
        """Record J* for the pairs that involve a NEW class; never overwrite an old pair.

        Brain §3.2: if every task re-anchored the reference to the current model the
        system could lose a little each round and still collapse after nine; the
        reference has to be the relation at the moment the pair entered memory.
        """
        if not self.ecafr3 or not self.ecafr3_pair:
            return None
        C = int(means.shape[0])
        self._ecafr3_alloc(C, dev=means.device)     # first call happens before any
        mu = means[:C].detach().float()            # task state exists, so use the data
        cov = shrink_covs(covs[:C].detach().float(), self._ecafr3_shrink)
        # The reference is measured from SAMPLES of the stored Gaussians, exactly like the
        # loss measures A's output. Using the analytic relation here would bias J* low
        # relative to J^A: a sample covariance inflates J by +18% at (S,n)=(16,128) and
        # +121% at (64,128), which would make "shrink the covariance" the cheapest way to
        # reduce the loss. Matching the estimator removes that bias (E[L|A=id] -> 0).
        n = max(64, int(self.ecafr3_refsamp))
        g = torch.Generator(device=mu.device)
        g.manual_seed(int(self.ecafr_seed) + 7919 * int(task))
        chol = torch.linalg.cholesky(cov)
        eps = torch.randn(C, n, mu.shape[1], generator=g, device=mu.device)
        zs = mu.unsqueeze(1) + eps @ chol.transpose(1, 2)
        mu_s = zs.mean(1)
        zc = zs - mu_s.unsqueeze(1)
        cov_s = shrink_covs((zc.transpose(1, 2) @ zc) / float(n - 1), self._ecafr3_shrink)
        J = pairwise_mahalanobis_relation(mu_s, cov_s)
        off = int(task_offset)
        new = torch.zeros(C, dtype=torch.bool, device=J.device)
        new[off:] = True
        mask = (new.unsqueeze(1) | new.unsqueeze(0)) & (~self.J_valid[:C, :C].clone())
        n_new = int(mask.sum().item())
        if n_new:
            # Whole-block update with `where` instead of chained bool indexing on a
            # non-contiguous view: `J_ref[:C,:C][mask] = ...` triggered an async CUDA
            # "illegal instruction" in the smoke run (index kernel on a strided view).
            blk = torch.where(mask, J, self.J_ref[:C, :C].clone())
            self.J_ref[:C, :C] = blk
            self.J_valid[:C, :C] = self.J_valid[:C, :C] | mask
        if os.environ.get("GLIA_ECAFR3_DEBUG") == "1":
            print("[r3-ref] C=%d off=%d n_new=%d shrink=%.3f n=%d Jmean=%.2f blocks=%s"
                  % (C, off, n_new, self._ecafr3_shrink, n, float(J.mean()),
                     [round(float(J[:max(1,C//2), max(1,C//2)].mean()), 1),
                      round(float(J[max(1,C//2):, max(1,C//2):].mean()), 1),
                      round(float(J[:max(1,C//2), max(1,C//2):].mean()), 1)]), flush=True)
        return {"task": int(task), "n_new_pairs": n_new,
                "n_valid_pairs": int(self.J_valid[:C, :C].sum().item()),
                "J_new_mean": (round(float(J[mask].mean()), 4) if n_new else None)}

    def ecafr3_capture_weight(self, C):
        """w_cd = 1 + kappa * A_cd / max(A). All pairs keep a base weight of 1, so an
        uncaptured relation is defended, just less strongly."""
        if not (self.ecafr3 and self.ecafr3_cap) or self.pair_capture is None:
            return None
        A = self.pair_capture[:C, :C]
        mx = float(A.max())
        if mx <= 1e-12:
            return torch.ones_like(A)
        return 1.0 + self.ecafr3_kappa * (A / mx)

    def ecafr3_step(self):
        """True on the batches where the relation loss is evaluated (cost control)."""
        self._ecafr3_b = getattr(self, "_ecafr3_b", 0) + 1
        return (self._ecafr3_b % self.ecafr3_every) == 0

    def ecafr3_relation_loss(self, A_g, old_means, old_covs):
        """Captured readout-geometry homeostasis (Brain §5).

            z_c ~ N(mu_c, Sigma_c)  ->  y_c = A_g(z_c)        (NO D anywhere)
            J^A = J(mu_c^A, Sigma_c^A)                        (shrunk, readout geometry)
            L_edge = sum_cd w_cd [log(1+J^A) - log(1+J*)]^2 / sum_cd w_cd

        Log space because inter-class margins differ by orders of magnitude: a plain
        squared difference would be dominated by the few large-margin pairs.
        """
        if not (self.ecafr3 and self.ecafr3_pair):
            return None
        if A_g is None or self._ecafr_gen is None or self.J_ref is None:
            return None
        C = int(old_means.shape[0])
        if C < 3 or self.J_valid[:C, :C].sum() < 2:
            return None
        m = min(C, max(3, int(self.ecafr3_csub)))
        perm = (torch.randperm(C, generator=self._ecafr_gen, device=old_means.device)[:m]
                if m < C else torch.arange(C, device=old_means.device))
        mu_c = old_means[perm].detach().float()
        cov_c = shrink_covs(old_covs[perm].detach().float(), self._ecafr3_shrink)
        chol = torch.linalg.cholesky(cov_c)
        n = max(8, int(self.ecafr3_nsamp))
        eps = torch.randn(m, n, self.S, generator=self._ecafr_gen, device=mu_c.device)
        z = mu_c.unsqueeze(1) + eps @ chol.transpose(1, 2)
        y = A_g(z.reshape(-1, self.S)).reshape(m, n, self.S)
        mu_y = y.mean(1)
        yc = y - mu_y.unsqueeze(1)
        cov_y = shrink_covs((yc.transpose(1, 2) @ yc) / float(n - 1), self._ecafr3_shrink)
        J_A = pairwise_mahalanobis_relation(mu_y, cov_y)
        J_star = self.J_ref[:C, :C][perm][:, perm]
        valid = self.J_valid[:C, :C][perm][:, perm]
        w = self.ecafr3_capture_weight(C)
        w = (w[perm][:, perm] if w is not None else torch.ones_like(J_A))
        wv = w * valid.float()
        if float(wv.sum()) <= 0:
            return None
        delta = (torch.log1p(J_A) - torch.log1p(J_star))
        loss = (wv * delta.pow(2)).sum() / wv.sum().clamp_min(1e-8)
        if os.environ.get("GLIA_ECAFR3_DEBUG") == "1":
            with torch.no_grad():
                dv = delta[valid]
                print("[r3-dbg] perm=%s Jstar_blocks=%s JA_blocks=%s" % (
                    perm.tolist()[:8],
                    [round(float(J_star[:m//2, :m//2].mean()), 1),
                     round(float(J_star[m//2:, m//2:].mean()), 1),
                     round(float(J_star[:m//2, m//2:].mean()), 1)],
                    [round(float(J_A[:m//2, :m//2].mean()), 1),
                     round(float(J_A[m//2:, m//2:].mean()), 1),
                     round(float(J_A[:m//2, m//2:].mean()), 1)]), flush=True)
                print("[r3-dbg] m=%d n=%d valid=%d J*mean=%.2f JA_mean=%.2f "
                      "dlog|mean|=%.4f max=%.4f loss=%.5f"
                      % (m, n, int(valid.sum()), float(J_star[valid].mean()),
                         float(J_A[valid].mean()), float(dv.abs().mean()),
                         float(dv.abs().max()), float(loss)), flush=True)
        self.probe("r3_edge", float(loss))
        self.probe("r3_rel_err", float((delta * valid.float()).abs().sum()
                                      / valid.float().sum().clamp_min(1e-8)))
        self.probe("r3_Jstar_mean", float(J_star[valid].mean()) if bool(valid.any()) else 0.0)
        self.probe("r3_JA_mean", float(J_A[valid].mean()) if bool(valid.any()) else 0.0)
        return loss

    @torch.no_grad()
    def ecafr3_diag(self, t):
        rec = {"task": int(t), "ecafr3": bool(self.ecafr3),
               "switches": {"pair": bool(self.ecafr3_pair), "cap": bool(self.ecafr3_cap),
                            "dadd": bool(self.ecafr3_dadd)},
               "params": {"ledge": self.ecafr3_edge, "nsamp": self.ecafr3_nsamp,
                          "csub": self.ecafr3_csub, "kappa": self.ecafr3_kappa,
                          "fixcov": bool(self.ecafr_fixcov)}}
        if self.J_valid is not None:
            rec["pairs"] = {"n_valid": int(self.J_valid.sum().item()),
                            "J_ref_mean": round(float(self.J_ref[self.J_valid].mean()), 4)
                            if bool(self.J_valid.any()) else None}
        if self.pair_capture is not None and self._ecaf_mu is not None:
            C = int(self._ecaf_mu.shape[0])
            A = self.pair_capture[:C, :C]
            rec["pair_capture"] = {"max": round(float(A.max()), 6),
                                   "mean": round(float(A.mean()), 6),
                                   "n_gt_0.1": int((A > 0.1).sum().item())}
        pr = getattr(self, "_ecafr_probe", {}) or {}
        if any(pr.values()):
            rec["audit"] = {k: {"n": len(v), "last": round(float(v[-1]), 6)}
                            for k, v in pr.items() if v and k.startswith("r3_")}
        self._ecafr3_logs.append(rec)
        return rec

    # ------------------------------------------------------------- ECAF-R2 (round 6)
    def ecafr2_capture_weight(self):
        """w_c = 1 + a_c  (bounded in [1,2]; Brain §4 task C).

        Bounded on purpose: a captured engram gets at most 2x the distribution-keeping
        weight, and an uncaptured one is never left unmaintained.
        """
        if not (self.ecafr2 and self.ecaf_cap is not None):
            return None
        return 1.0 + self.ecaf_cap.clamp(0.0, 1.0)

    def probe2(self, key, value):
        lst = self._ecafr2_probe.get(key)
        if lst is not None and value is not None:
            lst.append(float(value))

    def ecafr2_distribution_loss(self, A_g, d_routed, st, w):
        """Captured distributional homeostasis (Brain §3.2-3.3).

            y_c = D(A(z)),  z ~ N(mu_c, Sigma_c)          (exemplar free)
            L_dist  = sum_c w_c [ W2^2(mu_c^y, Sigma_c^y ; mu_c, Sigma_c) / tr(Sigma_c) ]
            L_between = || S_b^y - S_b ||_F^2 / || S_b ||_F^2

        The class identity NLL only asks "is the argmax still c"; this asks whether the
        whole conditional distribution survived the round trip.
        """
        if not (self.ecafr2 and self.ecafr2_dist) or not st or A_g is None:
            return None
        C = int(st["mu"].shape[0])
        if C < 3 or self._ecafr_gen is None:
            return None
        m = min(C, max(3, int(self.ecafr2_csub)))
        if m < C:
            perm = torch.randperm(C, generator=self._ecafr_gen, device=st["mu"].device)[:m]
        else:
            perm = torch.arange(C, device=st["mu"].device)
        mu_c = st["mu"][perm]
        cov_c = st["cov"][perm]
        chol_c = st["chol"][perm]
        n = max(8, int(self.ecafr2_nsamp))
        eps = torch.randn(m, n, self.S, generator=self._ecafr_gen, device=mu_c.device)
        z = mu_c.unsqueeze(1) + eps @ chol_c.transpose(1, 2)
        y = d_routed(A_g(z.reshape(-1, self.S))).reshape(m, n, self.S)
        mu_y = y.mean(1)
        yc = y - mu_y.unsqueeze(1)
        cov_y = (yc.transpose(1, 2) @ yc) / float(n - 1)
        w2 = gaussian_w2_sq(mu_y, cov_y, mu_c, cov_c)                  # (m,)
        scale = torch.diagonal(cov_c, dim1=-2, dim2=-1).sum(-1).clamp_min(1e-6)
        l_c = (w2 / scale).clamp_min(0.0)
        ww = (w[perm] if w is not None and w.numel() == C else torch.ones(m, device=mu_c.device))
        loss = (ww * l_c).sum() / ww.sum().clamp_min(1e-8)

        between = None
        if self.ecafr2_between:
            mc = mu_y - mu_y.mean(0, keepdim=True)
            oc = mu_c - mu_c.mean(0, keepdim=True)
            sb_y = (mc.t() @ mc) / float(m)
            sb_o = (oc.t() @ oc) / float(m)
            between = (sb_y - sb_o).pow(2).sum() / (sb_o.pow(2).sum() + 1e-8)
            loss = loss + self.ecafr2_lbetween * between

        tr_ratio = (torch.diagonal(cov_y, dim1=-2, dim2=-1).sum(-1) / scale)
        self.probe2("dist", float((ww * l_c).sum() / ww.sum().clamp_min(1e-8)))
        self.probe2("w2_mean", float(w2.mean()))
        self.probe2("cov_ratio", float(tr_ratio.mean()))
        if between is not None:
            self.probe2("between", float(between))
        return loss

    @torch.no_grad()
    def ecafr2_diag(self, t):
        rec = {"task": int(t), "ecafr2": bool(self.ecafr2),
               "d_mode": self.ecafr2_dmode,
               "switches": {"dist": bool(self.ecafr2_dist),
                            "between": bool(self.ecafr2_between)},
               "params": {"leng": self.ecafr2_leng, "lbetween": self.ecafr2_lbetween,
                          "nsamp": self.ecafr2_nsamp, "csub": self.ecafr2_csub,
                          "fixcov": bool(self.ecafr_fixcov)}}
        # the transport audits are meaningful with ECAF-R2 OFF too (they are what makes
        # the baseline comparable), so they are dumped before the early return.
        if any(self._ecafr_probe.values()):
            rec["audit"] = {k: {"n": len(v), "last": round(float(v[-1]), 6)}
                            for k, v in self._ecafr_probe.items() if v}
        if not self.ecafr2:
            self._ecafr2_logs.append(rec)
            return rec
        p = self._ecafr2_probe
        if any(p.values()):
            rec["losses"] = {k: {"n": len(v), "mean": round(float(np.mean(v)), 6),
                                 "last": round(float(v[-1]), 6)}
                             for k, v in p.items() if v}
        if self.ecaf_cap is not None:
            a = self.ecaf_cap
            rec["capture"] = {"mean": round(float(a.mean()), 6),
                              "max": round(float(a.max()), 6),
                              "w_min": 1.0, "w_max": round(float(1.0 + a.max()), 4)}
        rec["P_D_trace"] = (round(float(self.P_D.diagonal().sum()), 6)
                            if self.P_D is not None else None)
        self._ecafr2_logs.append(rec)
        return rec

    @torch.no_grad()
    def ecafr_diag(self, t):
        """Per-task ECAF-R record: did the relational route and the A support act?"""
        rec = {"task": int(t), "ecafr": bool(self.ecafr),
               "switches": {"fixcov": bool(self.ecafr_fixcov), "drel": bool(self.ecafr_drel),
                            "crel": bool(self.ecafr_crel), "aeng": bool(self.ecafr_aeng)},
               "params": {"leng": self.ecafr_leng, "kappa": self.ecafr_kappa,
                          "nsamp": self.ecafr_nsamp, "klmax": self.ecafr_klmax,
                          "seed": self.ecafr_seed}}
        if not self.ecafr:
            return rec
        if self._ecafr_kl:
            kl = np.asarray([r["kl"] for r in self._ecafr_kl], float)
            q = np.asarray([r["q"] for r in self._ecafr_kl], float)
            rec["relational_D"] = {"n": int(kl.size), "kl_mean": round(float(kl.mean()), 5),
                                   "kl_last": round(float(kl[-1]), 5),
                                   "q_mean": round(float(q.mean()), 5),
                                   "batches_with_clamp": int(self._ecafr_kl_clamped)}
        if self._ecafr_eng:
            e = np.asarray([r["kl"] for r in self._ecafr_eng], float)
            rec["a_support"] = {"n": int(e.size), "eng_mean": round(float(e.mean()), 5),
                                "eng_last": round(float(e[-1]), 5)}
        if self.ecaf_cap is not None:
            a = self.ecaf_cap
            top = torch.topk(a, min(5, a.numel()))
            w = self.ecafr_weight()
            rec["capture"] = {"mean": round(float(a.mean()), 6),
                              "max": round(float(a.max()), 6),
                              "top5": [[int(i), round(float(v), 5)] for i, v in
                                       zip(top.indices.tolist(), top.values.tolist())],
                              "w_mean": (round(float(w.mean()), 5) if w is not None else None),
                              "w_max": (round(float(w.max()), 5) if w is not None else None)}
        rec["P_D_trace"] = (round(float(self.P_D.diagonal().sum()), 6)
                            if self.P_D is not None else None)
        p = self._ecafr_probe
        if any(p.values()):
            rec["loss_scale"] = {
                k: {"n": len(v), "mean": round(float(np.mean(v)), 6),
                    "last": round(float(v[-1]), 6)}
                for k, v in p.items() if v}
        self._ecafr_logs.append(rec)
        return rec

    # ---------------------------------------------------------------- C039 TNSC
    @torch.no_grad()
    def c039_commit_slow_operator(self, old_means, old_covs, A_g):
        """C039: one trace-normalized QMC pushforward of C_slow per active boundary."""
        return c039_commit_slow_operator(self, old_means, old_covs, A_g)

    # ---------------------------------------------------------------- routing
    @torch.no_grad()
    def glial_diag(self, t):
        """Compact per-task audit record for the mask modulation (Brain §6).

        Reports exactly what was asked: how many spectral directions changed, the
        mean/variance/max of dM, the allocation-vs-dM relation, and the A/C state.
        """
        g = getattr(self, "glial", None)
        rec = {"task": int(t), "glial_mode": (g.mode if g is not None else "off")}
        # C016: copy the task's build-time basis provenance into the JSONL record
        # emitted by bicyc_lebt.create_distributions(). The in-memory
        # diagnostics() snapshot is not called by the frozen runner.
        basis_record = next(
            (r for r in reversed(self.records) if int(r.get("task", -1)) == int(t)),
            None,
        )
        for key in ("old_basis_src", "old_basis_geometry",
                    "old_basis_rank", "old_basis_entropy",
                    "c018_readout_metric", "c018_fisher_lmax",
                    "c018_fisher_trace", "c018_metric_trace",
                    "c018_metric_cond",
                    "c020_posterior_active", "c020_posterior_tau",
                    "c020_posterior_n_old", "c022_angular_target",
                    "c023_angular_dose_matched"):
            rec[key] = basis_record.get(key) if basis_record is not None else None
        # C039 fail-closed evidence: every eligible active boundary must have
        # serialized its trace-normalized QMC slow-operator transport record.
        if c039_enabled(self.appr):
            _c039_matching = None
            for _c039_r in reversed(self.records):
                if int(_c039_r.get("task", -1)) == int(t) and "c039_tnsc_applied" in _c039_r:
                    _c039_matching = _c039_r
                    break
            if _c039_matching is None:
                if basis_record is not None and int(basis_record.get("n_old", 0)) > 0:
                    raise RuntimeError("C039 active boundary has no serialized transport record")
            else:
                for _c039_key in C039_REQUIRED_DIAG_KEYS:
                    if _c039_key not in _c039_matching or _c039_matching[_c039_key] is None:
                        raise RuntimeError("C039 incomplete diagnostic: " + _c039_key)
                    if (_c039_key not in ("c039_tnsc_diag_complete",)
                            and not math.isfinite(float(_c039_matching[_c039_key]))):
                        raise RuntimeError("C039 non-finite diagnostic: " + _c039_key)
                for _c039_key in C039_REQUIRED_DIAG_KEYS + C039_OPTIONAL_DIAG_KEYS:
                    if _c039_key in _c039_matching:
                        rec[_c039_key] = _c039_matching[_c039_key]
        # C018 fail-closed evidence: an eligible build must have produced the
        # readout metric, with finite statistics and a trace-normalised matrix.
        _c018_req = os.environ.get("GLIA_H6_VARIANT", "legacy").strip() == "C018"
        _c018_elig = basis_record is not None and int(basis_record.get("n_old", 0) or 0) > 0
        if _c018_req and _c018_elig:
            if basis_record.get("c018_readout_metric") is not True:
                raise RuntimeError("C018 eligible build did not activate the readout-metric transport")
            for _c018_key in ("c018_fisher_lmax", "c018_fisher_trace",
                              "c018_metric_trace", "c018_metric_cond"):
                _c018_val = basis_record.get(_c018_key)
                if _c018_val is None or not math.isfinite(float(_c018_val)):
                    raise RuntimeError(f"C018 diagnostic field {_c018_key} is not finite")
            if not math.isclose(float(basis_record["c018_metric_trace"]),
                                float(self.S), rel_tol=1e-5, abs_tol=1e-4):
                raise RuntimeError("C018 readout metric is not trace-normalised")
            _c018_mtr = getattr(self, "_transport_metric", None)
            if _c018_mtr is None or tuple(_c018_mtr.shape) != (int(self.S), int(self.S)):
                raise RuntimeError("C018 transport metric tensor is missing or mis-shaped")
            rec["c018_diag_complete"] = True
        else:
            rec["c018_diag_complete"] = False
        # C020 fail-closed evidence: every eligible build must record that the
        # posterior target was live, with a finite positive auto-temperature;
        # an absent field (None) is not treated as evidence of activation.
        _c020_req = os.environ.get("GLIA_H6_VARIANT", "legacy").strip() in ("C020", "C021")
        _c020_elig = basis_record is not None and int(basis_record.get("n_old", 0) or 0) > 0
        if _c020_req and _c020_elig:
            if rec.get("c020_posterior_active") is not True:
                raise RuntimeError("C020 eligible build did not activate the posterior transport")
            _c020_tau = rec.get("c020_posterior_tau")
            if _c020_tau is None or not math.isfinite(float(_c020_tau)) or float(_c020_tau) <= 0.0:
                raise RuntimeError(f"C020 posterior auto-temperature is not finite/positive: {_c020_tau!r}")
            if int(rec.get("c020_posterior_n_old") or -1) != int(basis_record.get("n_old", 0) or 0):
                raise RuntimeError("C020 posterior statistics do not cover every old class")
            rec["c020_diag_complete"] = True
        else:
            rec["c020_diag_complete"] = False
        # C020 loss-scale probe (KL of the posterior target vs the plain coordinate
        # MSE it replaced), so the effective dose is auditable from the JSONL.
        _p020 = getattr(self, "_ecafr_probe", None) or {}
        _p020 = {k: v for k, v in _p020.items() if k.startswith("c020_") and v}
        if _p020:
            rec["c020_loss_scale"] = {
                k: {"n": len(v), "mean": round(float(np.mean(v)), 6),
                    "last": round(float(v[-1]), 6)} for k, v in _p020.items()}
        # C022 fail-closed evidence: every eligible build must record that the
        # angular D anchor was the live loss geometry.
        _c022_req = os.environ.get("GLIA_H6_VARIANT", "legacy").strip() in ("C022", "C023")
        _c022_elig = basis_record is not None and int(basis_record.get("n_old", 0) or 0) > 0
        if _c022_req and _c022_elig:
            if rec.get("c022_angular_target") is not True:
                raise RuntimeError("C022/C023 eligible build did not record the angular D anchor")
            if os.environ.get("GLIA_H6_VARIANT", "legacy").strip() == "C023" \
                    and rec.get("c023_angular_dose_matched") is not True:
                raise RuntimeError("C023 eligible build did not record the dose-matched angular anchor")
            rec["c022_diag_complete"] = True
        else:
            rec["c022_diag_complete"] = False
        _p022 = getattr(self, "_ecafr_probe", None) or {}
        _p022 = {k: v for k, v in _p022.items() if k.startswith("c022_") and v}
        if _p022:
            rec["c022_loss_scale"] = {
                k: {"n": len(v), "mean": round(float(np.mean(v)), 6),
                    "last": round(float(v[-1]), 6)} for k, v in _p022.items()}
        # routing bookkeeping (Brain 2026-11-26): proves the zero-modulation no-op and
        # the old/new basis separation of the two routers.
        rec.update({"glial_writes": int(self.glial_writes),
                    "glial_skips": int(self.glial_skips),
                    "glial_dM_D_max": round(float(self.glial_dM_D_max), 8),
                    "glial_coord_err": round(float(self.glial_coord_err), 8),
                    "shared": bool(self.shared)})
        # ---- R76: build-time geometry, so a readiness statistic is testable ----
        n_old = int(getattr(self, "n_old", 0) or 0)
        e_old = getattr(self, "_e_old", None)
        rec.update({
            "lebt_n_old": n_old,
            "lebt_rank_k": int(self.k_act),
            "lebt_rank_per_old_class": (round(float(self.k_act) / n_old, 5) if n_old > 0 else None),
            "lebt_old_sig_trace": round(float(getattr(self, "_old_sig_trace", 0.0)), 6),
            "lebt_old_energy_total": (
                round(float(self.appr._old_energy), 6)
                if getattr(self.appr, "_old_energy", None) else None),
            "lebt_old_snr_between_over_within": (
                round(float(self._old_snr), 8) if getattr(self, "_old_snr", None) else None),
            "lebt_old_between_trace": (
                round(float(self._old_between_trace), 6)
                if getattr(self, "_old_between_trace", None) else None),
            "lebt_old_sig_trace_per_class": (round(float(getattr(self, "_old_sig_trace", 0.0)) / n_old, 8)
                                             if n_old > 0 else None),
        })
        if e_old is not None:
            try:
                top = [round(float(x), 6) for x in e_old[: min(8, len(e_old))]]
                rec.update({
                    "lebt_energy_top8": top,
                    "lebt_energy_cum_top8": round(float(sum(top)), 6),
                    "lebt_energy_entropy": round(float(
                        -(e_old.clamp_min(1e-12).log() * e_old).sum()), 6),
                })
            except Exception:
                pass
        for name in ("disc_share", "core", "bridge"):
            v = getattr(self, name, None)
            try:
                if v is not None:
                    rec["lebt_%s_mean" % name] = round(float(v.mean()), 6)
            except Exception:
                pass
        if g is not None:
            rec.update(g.stats())
            if g.last_dM is not None:
                # NOTE: last_dM is the FINAL batch only. It must not overwrite the
                # accumulated dM_max/dM_mean that stats() already produced, otherwise
                # a run whose last batch happened to miss looks like it never fired
                # (this happened: c1b showed dM_n=12.15 but dM_max=0.0).
                dM = g.last_dM
                rec["dM_last_n"] = int((dM.abs() > 1e-9).sum())
                rec["dM_last_mean"] = round(float(dM.mean()), 6)
                rec["dM_last_max"] = round(float(dM.max()), 6)
            if g.last_dA is not None:
                dA = g.last_dA
                rec["dA_nonzero"] = int((dA > 1e-9).sum())
                rec["dA_max"] = round(float(dA.max()), 4)
            if g.last_dC is not None:
                rec["dC_last_batch_nz"] = int((g.last_dC > 1e-9).sum())
                rec["dC_last_batch_sum"] = round(float(g.last_dC.sum()), 4)
        if self.M_A is not None:
            rec["M_A_mean"] = round(float(self.M_A.mean()), 6)
        if self.P_A is not None:
            rec["P_A_trace"] = round(float(torch.diagonal(self.P_A).sum()), 6)
            rec["P_A_fro"] = round(float(torch.linalg.matrix_norm(self.P_A, ord="fro")), 6)
        if self.P_D is not None:
            rec["P_D_trace"] = round(float(torch.diagonal(self.P_D).sum()), 6)
            rec["P_D_fro"] = round(float(torch.linalg.matrix_norm(self.P_D, ord="fro")), 6)
        return rec

    @torch.no_grad()
    def glial_step(self, z_new):
        """Per-batch modulation of the spectral mask (A and/or C).

        M_eff = M_A + (1 - M_A) * (lambda_A * dA + lambda_C * dC)
        The buffers P_A / P_D are updated IN PLACE so that cached
        LEBTSpectralTransport instances see the change without a rebuild.

        Two invariants (Brain 2026-11-26, fixing a coordinate-system bug):

          1. ZERO MODULATION IS A TRUE NO-OP.  M + (1-M)*0 is bitwise M, so writing
             the buffers back cannot change the mask; it only injects float noise and
             -- worse -- used to run the shared branch below.  If delta == 0 we return
             before touching P_A / P_D.  The glial STATE (h_ema, A/C traces) still
             updates, because that is bookkeeping, not routing.

          2. P_A LIVES IN U_new, P_D LIVES IN U_old.  They are different coordinate
             systems even when both are 64x64.  `shared=1` means the mask VALUES are
             shared (M_D = M_A at build time), NOT that the matrices are equal.  The
             old code did `P_D.copy_(P_A)`, which silently transplanted a U_new-basis
             matrix into the U_old basis.  Now the change dM = M_eff - M_A is projected
             into the old basis, added to M_D, and P_D is rebuilt from U_old.

        With GLIA_GLIAL=off this method is never called and P_A/P_D stay bitwise equal
        to the values produced by build().
        """
        g = self.glial
        if g is None or self.U_new is None or self.M_A is None or self.P_A is None:
            return
        if z_new is None:
            return
        h = z_new @ self.U_new                      # (B, S) spectral coefficients
        g.h_ema = h.mean(0).detach() if getattr(g, "h_ema", None) is None \
            else 0.98 * g.h_ema + 0.02 * h.mean(0).detach()
        delta, dA, dC = g.delta(self.U_new, h)
        if delta is None:
            return
        # ---- invariant 1: zero modulation must not touch the routers -------------
        if not bool(torch.any(delta != 0)):
            self.glial_skips += 1
            return
        Meff = g.apply(self.M_A, delta)
        self.P_A.copy_(((self.U_new * Meff) @ self.U_new.t()).detach())
        self.glial_writes += 1
        if self.U_old is None:
            return
        # ECAF owns the D router when armed (its base operator is not diagonal in the
        # covariance basis, so `M_D + d_old` would destroy the off-diagonal structure).
        if self.ecaf:
            return
        # ---- invariant 2: the D router is rebuilt in the OLD basis ---------------
        dM = Meff - self.M_A
        # diag(U_old^T  U_new diag(dM) U_new^T  U_old)  -- the same projection the
        # shared=False branch always used; now applied to BOTH branches.
        d_old = torch.diagonal(self.U_old.t() @ (self.U_new * dM) @ self.U_new.t() @ self.U_old)
        Meff_D = (self.M_D + d_old.clamp_min(0.0)).clamp(0.0, 1.0)
        self.P_D.copy_(((self.U_old * Meff_D) @ self.U_old.t()).detach())
        self.glial_dM_D_max = float((Meff_D - self.M_D).abs().max())
        # audit: how far P_D would be from the (wrong) copied P_A, i.e. the size of
        # the bug that used to be silently applied every batch.
        self.glial_coord_err = float((self.P_D - self.P_A).abs().max())

    def wrap(self, net, which):
        """Wrap an official MLP ("D": new->old, "A": old->new) with its spectral router."""
        P = self.P_D if which == "D" else self.P_A
        if P is None:
            return net
        key = (id(net), which, self.version)
        hit = self._wrap_cache.get(key)
        if hit is not None and hit.net is net:
            return hit
        w = LEBTSpectralTransport(net, P)
        self._wrap_cache[key] = w
        return w

    @torch.no_grad()
    def log_cycle(self, r_new, r_old):
        en = ((r_new @ self.U_new) ** 2).mean(0)
        eo = ((r_old @ self.U_old) ** 2).mean(0)
        self.cyc_new = en if self.cyc_new is None else 0.98 * self.cyc_new + 0.02 * en
        self.cyc_old = eo if self.cyc_old is None else 0.98 * self.cyc_old + 0.02 * eo

    @torch.no_grad()
    def snapshot(self, tag):
        import hashlib
        h = hashlib.sha256()
        for tensor in (self.C_slow, self.U_old, self.U_new, self.ca, self.ov, self.ca_new, self.ov_new,
                       self.M_A, self.M_D, self.P_A, self.P_D, self.W_cyc, self.W_cyc_new, self.PRIME, self.CONS,
                       self.r1_prime, self.r1_cons,
                       self.appr.class_ca_states, self.appr.means, self.appr.covs):
            if tensor is not None:
                h.update(tensor.detach().cpu().float().contiguous().numpy().tobytes())
        self.freeze.setdefault(tag, []).append(h.hexdigest())

    def diagnostics(self):
        extra = {}
        if getattr(self, "glial", None) is not None:
            extra.update(self.glial.stats())
        before = self.freeze.get("eval_before", [])
        after = self.freeze.get("eval_after", [])
        freeze_ok = len(before) > 0 and len(before) == len(after) and all(a == b for a, b in zip(before, after))

        def eff_rank(M):
            if M is None:
                return None
            ev = torch.linalg.eigvalsh(M).clamp_min(0)
            return float(ev.sum() ** 2 / (ev * ev).sum().clamp_min(1e-12))

        def mask_rank(M):
            return None if M is None else float(M.sum() ** 2 / (M * M).sum().clamp_min(1e-12))
        import numpy as _np
        corr = None
        if len(self.m_hist) >= 3:
            _a = _np.asarray(self.m_hist, dtype=float)
            _b = _np.asarray(self.react_hist, dtype=float)
            if float(_a.std()) > 1e-12 and float(_b.std()) > 1e-12:
                corr = float(_np.corrcoef(_a, _b)[0, 1])
        return {
            "mode": "lebt", "shared": self.shared, "shuffle": self.shuffle,
            "laa": {"arm": self.laa_arm, "records": self.laa_records,
                     "independence_corr_gate_vs_react": corr,
                     "events": self.events,
                     "n_events": len(self.events),
                     "m_hist": [int(x) for x in self.m_hist],
                     "react_hist": [round(x, 6) for x in self.react_hist],
                     "codebook_tasks": len(self.laa_codes),
                     "codebook_vectors": int(sum(c["vecs"].shape[1] for c in self.laa_codes)),
                     "batch_series": self.series if self.laa_arm == "off" else None},
            "r1": {"arm": self.r1_arm, "events": self.r1_events_all,
                   "n_events": len(self.r1_events_all), "settlements": self.r1_settlements,
                   "build_logs": self.r1_build_logs, "audit_fail": self.r1_audit_fail},
            "glial": extra,
            "ecafr": {"enabled": bool(self.ecafr), "records": self._ecafr_logs},
            "ecafr2": {"enabled": bool(self.ecafr2), "records": self._ecafr2_logs},
            "ecafr3": {"enabled": bool(self.ecafr3), "records": self._ecafr3_logs},
            "ecaf": {"enabled": bool(self.ecaf), "switches": {
                         "fisher": bool(self.ecaf_fisher),
                         "capture": bool(self.ecaf_capture),
                         "engram": bool(self.ecaf_engram)},
                     "records": self._ecaf_logs},
            "params": {"S": self.S, "k_act": self.k_act, "n_collect": self.n_collect, "tau": self.tau,
                       "floor_A": self.floor_A, "floor_D": self.floor_D, "bridge_D": self.bridge_D,
                       "ca_width": self.ca_width, "ov_width": self.ov_width},
            "tasks": self.records,
            "rank_P_A": eff_rank(self.P_A), "rank_P_D": eff_rank(self.P_D),
            "rank_M_A": mask_rank(self.M_A), "rank_M_D": mask_rank(self.M_D),
            "cycle_residual_new_per_mode": [float(x) for x in self.cyc_new] if self.cyc_new is not None else None,
            "cycle_residual_old_per_mode": [float(x) for x in self.cyc_old] if self.cyc_old is not None else None,
            "transport_drift_per_mode": [float(x) for x in self.transport_drift] if self.transport_drift is not None else None,
            "freeze_eval_pairs": len(before), "freeze_ok": bool(freeze_ok),
            "state_updated_only_in_training": True,
            "new_trainable_parameters": 0,
        }

