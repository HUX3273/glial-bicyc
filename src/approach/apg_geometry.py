"""Astrocytic Plasticity Geometry (APG) for BiCyC-R1.

This module is deliberately dependency-light: NumPy owns the 64-D geometry
state, PyTorch owns the gradient-routing primitive.  It is a *new* file; no
official BiCyC file imports it unless the ``bicyc_apg`` approach is selected.

Design notes that matter for reproducibility
--------------------------------------------
1. The R059 implementation was developed on 12-D toy streams with 60--500
   optimizer steps per task.  Its ``rho=0.999`` therefore had a horizon of
   ~1000 steps, i.e. several tasks.  BiCyC-CIFAR100-10x10 has 5,000 samples per
   task; with batch 256 and drop_last=True that is 19 updates/epoch, so 570
   updates for a 30-epoch task and 3,800 for a 200-epoch task.  Copying
   ``rho=0.999`` literally would turn K into a short-window filter.
   ``calibrate_time_constant`` replaces the raw per-step decay with a horizon
   measured in *whole tasks* and rescales ``alpha`` so that the R059
   steady-state gain ``alpha/(1-rho)=500`` is preserved.  This is a time-unit
   conversion, not a hyper-parameter search.
2. ``top_k=8`` was 8/12 of the R059 representation.  For a 64-D BiCyC feature
   we preserve that spectral coverage (2/3), giving ``top_k=43``.  The
   ``free_gain * (I - U U^T)`` term is a positive gain on the complement of
   the top-k activity subspace: it keeps the low-covariance ("free") directions
   plastic instead of shrinking every direction equally.
3. ``GradientPrecondition`` is an identity in forward and applies ``P.T`` only
   to the gradient of the 64-D feature tensor.  It never touches classifier,
   adapter, or distiller parameters, and it runs inside ``backward`` before the
   official gradient clipping.
"""

from typing import Dict, Optional, Tuple

import math
import os

import numpy as np
import torch


# ---------------------------------------------------------------------------
# Reference values from R059
# ---------------------------------------------------------------------------

R059_DIM = 12
R059_TOP_K = 8
R059_RHO = 0.999
R059_ALPHA = 0.5
R059_BETA = 10.0
R059_REFRESH = 10
R059_FREE_GAIN = 0.5


def sigmoid(x: np.ndarray) -> np.ndarray:
    """Numerically stable logistic function."""
    return 1.0 / (1.0 + np.exp(-np.clip(x, -60.0, 60.0)))


def resolve_top_k(dim: int, ref_dim: int = R059_DIM, ref_top_k: int = R059_TOP_K) -> int:
    """Preserve the R059 spectral-coverage ratio when the dimension changes."""
    if dim <= 0:
        raise ValueError(f"dim must be positive, got {dim}")
    if ref_dim <= 0 or ref_top_k <= 0:
        raise ValueError("reference dimension and top_k must be positive")
    k = int(round(float(dim) * float(ref_top_k) / float(ref_dim)))
    return max(1, min(int(dim), k))


def calibrate_time_constant(
    batches_per_task: int,
    horizon_tasks: float = 1.0,
    rho_ref: float = R059_RHO,
    alpha_ref: float = R059_ALPHA,
) -> Tuple[float, float]:
    """Return ``(rho, alpha)`` for a task-length-aware APG horizon.

    ``rho = exp(-1 / H)`` with ``H = horizon_tasks * batches_per_task``.
    ``alpha`` is then chosen so that the steady-state gain
    ``alpha / (1 - rho)`` equals the R059 gain ``alpha_ref / (1 - rho_ref)``.
    This keeps ``beta * K`` at the same dimensionless working point as R059
    while changing only the memory horizon.
    """
    if batches_per_task <= 0:
        raise ValueError(f"batches_per_task must be positive, got {batches_per_task}")
    if horizon_tasks <= 0:
        raise ValueError(f"horizon_tasks must be positive, got {horizon_tasks}")
    if not (0.0 < rho_ref < 1.0):
        raise ValueError(f"rho_ref must be in (0,1), got {rho_ref}")

    horizon_batches = max(1.0, float(batches_per_task) * float(horizon_tasks))
    rho = float(np.exp(-1.0 / horizon_batches))
    # Avoid exactly 1.0 in float64 for absurdly long horizons.
    rho = min(rho, 1.0 - 1e-12)
    alpha = float(alpha_ref) * (1.0 - rho) / (1.0 - float(rho_ref))
    return rho, alpha


# ---------------------------------------------------------------------------
# Event capture
# ---------------------------------------------------------------------------

class EventCapture:
    """Fast eligibility x slow event gate -> per-dimension capture q.

    This is the R059 update rule verbatim.  ``reset_fast`` is used at a task
    boundary: ``e`` and ``h_prev`` are coordinate-local and must not be carried
    across a possible representation change; the slow ``c`` integral is kept,
    matching the BT-APG R1 protocol ("K persistent, fast state reset").
    """

    def __init__(
        self,
        dim: int,
        lam_e: float = 0.9,
        lam_c: float = 0.99,
        kappa: float = 30.0,
        tau: float = 0.3,
    ):
        self.dim = int(dim)
        self.e = np.zeros(self.dim, dtype=np.float64)
        self.c = np.zeros(self.dim, dtype=np.float64)
        self.lam_e = float(lam_e)
        self.lam_c = float(lam_c)
        self.kappa = float(kappa)
        self.tau = float(tau)
        self.h_prev: Optional[np.ndarray] = None

    def reset_fast(self) -> None:
        """Reset fast eligibility and the previous activity vector; keep c."""
        self.e = np.zeros(self.dim, dtype=np.float64)
        self.h_prev = None

    def update(self, h_batch: np.ndarray) -> np.ndarray:
        h_batch = np.asarray(h_batch, dtype=np.float64)
        if h_batch.ndim != 2 or h_batch.shape[1] != self.dim:
            raise ValueError(f"h_batch must be [B,{self.dim}], got {h_batch.shape}")
        if not np.isfinite(h_batch).all():
            raise FloatingPointError("EventCapture received non-finite features")

        h = np.abs(h_batch).mean(axis=0)
        if self.h_prev is None:
            self.h_prev = h.copy()

        self.e = self.lam_e * self.e + (1.0 - self.lam_e) * h * self.h_prev
        self.c = self.lam_c * self.c + (h - self.h_prev) ** 2
        self.h_prev = h.copy()

        x = np.clip(self.kappa * (self.c - self.tau), -60.0, 60.0)
        gate = 1.0 / (1.0 + np.exp(-x))
        q = gate * self.e
        if not np.isfinite(q).all():
            raise FloatingPointError("EventCapture produced non-finite q")
        return q


# ---------------------------------------------------------------------------
# APG operator
# ---------------------------------------------------------------------------

class APG:
    """PSD activity-covariance state K and its feedback operator P.

    K is updated with event-gated activity covariance.  P is the R059
    operator ``(I + beta K)^(-1/2)`` plus a positive gain on the complement of
    the top-k activity subspace.
    """

    def __init__(
        self,
        dim: int,
        rho: float = R059_RHO,
        alpha: float = R059_ALPHA,
        beta: float = R059_BETA,
        refresh: int = R059_REFRESH,
        top_k: Optional[int] = None,
        free_gain: float = R059_FREE_GAIN,
    ):
        self.dim = int(dim)
        if self.dim <= 0:
            raise ValueError(f"dim must be positive, got {dim}")
        self.K = np.zeros((self.dim, self.dim), dtype=np.float64)
        self.rho = float(rho)
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.refresh = int(refresh)
        self.top_k = int(resolve_top_k(self.dim) if top_k is None else top_k)
        self.free_gain = float(free_gain)
        self.k_norm = bool(int(os.environ.get("GLIA_APG_K_NORM", "0") or 0))

        if not (0.0 <= self.rho < 1.0):
            raise ValueError(f"rho must be in [0,1), got {rho}")
        if self.alpha < 0.0:
            raise ValueError(f"alpha must be >=0, got {alpha}")
        if self.beta < 0.0:
            raise ValueError(f"beta must be >=0, got {beta}")
        if self.refresh <= 0:
            raise ValueError(f"refresh must be positive, got {refresh}")

        self._P = np.eye(self.dim, dtype=np.float64)
        self._step = 0
        self.refresh_count = 0
        # C014: optional historical-support prior for state-aware refresh.
        # None keeps the legacy refresh operator bit-identical.
        self.support_basis: Optional[np.ndarray] = None
        self.support_confidence: Optional[np.ndarray] = None
        self.support_events = 0
        self.support_free_gain_removed_last = 0.0
        self.support_free_gain_removed_total = 0.0
        self.support_trace_fraction_last = 0.0

    def set_support_prior(self, basis: Optional[np.ndarray],
                          confidence: Optional[np.ndarray]) -> None:
        """Install an optional historical-support prior (C014).

        ``basis`` is [D,K] spanning old-class discriminative directions and
        ``confidence`` is [K] in [0,1].  At each refresh the free-gain term is
        contracted by (I - Q diag(c) Q^T), removing unconstrained APG
        plasticity from well-determined historical directions while leaving
        uncertain directions free.  ``None`` restores the legacy operator.
        """
        if basis is None or confidence is None:
            self.support_basis = None
            self.support_confidence = None
            return
        q = np.asarray(basis, dtype=np.float64)
        c = np.asarray(confidence, dtype=np.float64).reshape(-1)
        if q.ndim != 2 or q.shape[0] != self.dim or q.shape[1] != c.shape[0]:
            raise ValueError(
                f"support prior shape mismatch: basis={q.shape}, confidence={c.shape}, dim={self.dim}")
        if q.shape[1] == 0:
            self.support_basis = None
            self.support_confidence = None
            return
        if not (np.isfinite(q).all() and np.isfinite(c).all()):
            raise ValueError("support prior contains non-finite values")
        # Orthonormal columns keep M = Q diag(c) Q^T PSD with eigenvalues <= 1.
        q, _ = np.linalg.qr(q)
        self.support_basis = np.ascontiguousarray(q)
        self.support_confidence = np.clip(c, 0.0, 1.0).astype(np.float64)

    def form(self, h_batch: np.ndarray, q: np.ndarray, extra: Optional[np.ndarray] = None) -> None:
        """Accumulate event-gated covariance from one batch.

        ``h_batch`` is [B,D].  ``q`` is [D].  ``extra`` is reserved for a later
        stage (old-knowledge reconstruction); BT-APG R1 does not use it.
        """
        h_batch = np.asarray(h_batch, dtype=np.float64)
        q = np.asarray(q, dtype=np.float64)
        if h_batch.ndim != 2 or h_batch.shape[1] != self.dim:
            raise ValueError(f"h_batch must be [B,{self.dim}], got {h_batch.shape}")
        if q.shape != (self.dim,):
            raise ValueError(f"q must be [{self.dim}], got {q.shape}")
        if not np.isfinite(h_batch).all() or not np.isfinite(q).all():
            raise FloatingPointError("APG received non-finite h or q")

        if extra is None:
            H = h_batch
        else:
            extra = np.asarray(extra, dtype=np.float64)
            if extra.ndim != 2 or extra.shape[1] != self.dim:
                raise ValueError(f"extra must be [B,{self.dim}], got {extra.shape}")
            H = np.concatenate([h_batch, extra], axis=0)

        Hc = H - H.mean(axis=0, keepdims=True)
        W = Hc[: h_batch.shape[0]] * np.sqrt(np.clip(q, 0.0, None))[None, :]
        if extra is not None:
            W = np.concatenate([W, Hc[h_batch.shape[0] :]], axis=0)

        self.K = self.rho * self.K + self.alpha * (W.T @ W) / float(H.shape[0])
        self.K = 0.5 * (self.K + self.K.T)
        if not np.isfinite(self.K).all():
            raise FloatingPointError("APG K became non-finite")

        self._step += 1
        if self._step % self.refresh == 0:
            self.refresh_operator()

    def refresh_operator(self) -> None:
        K = 0.5 * (self.K + self.K.T)
        if self.k_norm:
            # R1-S4: the raw accumulator is non-stationary at CIFAR scale
            # (trace ~1e6 after 30 epochs), which saturates beta and makes all
            # beta in [0.1, 3] nearly indistinguishable.  Normalize the metric
            # to unit mean eigenvalue before applying beta.
            tr = float(np.trace(K)) / float(self.dim)
            if tr > 1e-12:
                K = K / tr
        w, V = np.linalg.eigh(K)
        w = np.clip(w, 0.0, None)

        P = (V * (1.0 + self.beta * w) ** -0.5) @ V.T
        k = min(max(int(self.top_k), 0), self.dim)
        if k > 0:
            U = V[:, -k:]
            F = np.eye(self.dim) - U @ U.T
            if self.support_basis is not None and self.support_confidence is not None:
                Q = self.support_basis
                c = self.support_confidence
                M = (Q * c[None, :]) @ Q.T
                M = 0.5 * (M + M.T)
                S = np.eye(self.dim) - M
                F0 = F
                F = S @ F @ S
                trace_f0 = max(float(np.trace(F0)), 1e-12)
                removed = max(0.0, float(np.trace(F0 - F)))
                self.support_events += 1
                self.support_trace_fraction_last = removed / trace_f0
                self.support_free_gain_removed_last = float(self.free_gain) * removed
                self.support_free_gain_removed_total += self.support_free_gain_removed_last
            P = P + self.free_gain * F
        self._P = 0.5 * (P + P.T)
        self.refresh_count += 1

        if not np.isfinite(self._P).all():
            raise FloatingPointError("APG P became non-finite")

    def operator(self) -> np.ndarray:
        return self._P.copy()

    def state(self) -> np.ndarray:
        return self.K.copy()


# ---------------------------------------------------------------------------
# Gradient routing
# ---------------------------------------------------------------------------

class GradientPrecondition(torch.autograd.Function):
    """Identity forward; ``grad_output @ P.T`` backward.

    The optional ``probe`` dict is a diagnostic sink.  It receives the norm of
    the incoming gradient (before P) and of the returned gradient (after P),
    which lets the training loop report the two paths separately.
    """

    @staticmethod
    def forward(ctx, x, P, probe=None):  # type: ignore[override]
        ctx.save_for_backward(P)
        ctx.probe = probe
        return x.view_as(x)

    @staticmethod
    def backward(ctx, grad_output):  # type: ignore[override]
        (P,) = ctx.saved_tensors
        grad_input = grad_output @ P.T
        if ctx.probe is not None:
            ctx.probe["before"] = float(grad_output.detach().norm())
            ctx.probe["after"] = float(grad_input.detach().norm())
        return grad_input, None, None


def discriminative_basis(means: np.ndarray, rank: int) -> Optional[np.ndarray]:
    """Top-``rank`` directions of between-class scatter, as an orthonormal basis.

    The span of the class means is useless here: with S = 64 feature dimensions and up
    to 100 classes the means span the whole space by task 6, so 'leave the orthogonal
    complement free' would free nothing exactly where the cost is paid. What the old
    classes actually occupy is a low-rank discriminative subspace, so the basis is taken
    from the leading eigenvectors of the between-class scatter instead.
    """
    M = np.asarray(means, dtype=float)
    if M.ndim != 2 or M.shape[0] < 2:
        return None
    Mc = M - M.mean(0, keepdims=True)
    Sb = Mc.T @ Mc / max(1, M.shape[0] - 1)
    Sb = 0.5 * (Sb + Sb.T)
    w, V = np.linalg.eigh(Sb)
    order = np.argsort(w)[::-1]
    r = int(min(max(1, rank), V.shape[1]))
    Q = V[:, order[:r]]
    return Q


def restrict_to_basis(P: np.ndarray, basis: Optional[np.ndarray], rank: int = 0) -> np.ndarray:
    """``I + Pi (P - I) Pi`` with Pi the projector onto ``basis`` (first ``rank`` columns)."""
    if basis is None or basis.size == 0:
        return P
    Q = np.asarray(basis, dtype=float)
    if rank and rank > 0:
        Q = Q[:, :min(int(rank), Q.shape[1])]
    Pi = Q @ Q.T
    I = np.eye(P.shape[0])
    return I + Pi @ (P - I) @ Pi


def restrict_to_span(P: np.ndarray, span: Optional[np.ndarray], cap: int = 0) -> np.ndarray:
    """Conjugate ``P`` into the subspace spanned by the old-class means.

    Returns ``I + Pi (P - I) Pi`` with ``Pi`` the orthogonal projector onto
    ``span(rows of `span`)``. Two properties follow exactly:

      * every direction orthogonal to the old-class span is mapped to itself, so the
        current task keeps those directions entirely free. This is the anisotropic
        consolidation idea of EFC applied to this operator: constrain only what the
        old classes occupy.
      * the old span is mapped into itself and the action there is the in-span part
        of the original one: for v in span, ``R v = Pi (P v)``.  Note this is NOT
        ``P v`` - the out-of-span component of the response is dropped by design,
        since keeping it would move directions the rule promises to leave alone.

    The span comes from stored class means, so no task index, task count or future
    information enters; the rank therefore grows with the observed class set.
    """
    if span is None or len(span) == 0:
        return P
    A = np.asarray(span, dtype=float).T                      # [D, n_old]
    Q, _ = np.linalg.qr(A)
    if cap and cap > 0:
        Q = Q[:, :min(cap, Q.shape[1])]
    Pi = Q @ Q.T
    I = np.eye(P.shape[0])
    return I + Pi @ (P - I) @ Pi


def route_gradient(
    x: torch.Tensor,
    P: torch.Tensor,
    probe: Optional[Dict[str, float]] = None,
) -> torch.Tensor:
    """Route the gradient of a [B,D] feature tensor through ``P``."""
    if x.ndim != 2:
        raise ValueError(f"route_gradient expects [B,D], got {tuple(x.shape)}")
    if P.shape != (x.shape[1], x.shape[1]):
        raise ValueError(f"P must be [{x.shape[1]},{x.shape[1]}], got {tuple(P.shape)}")
    return GradientPrecondition.apply(x, P.detach(), probe)


# ---------------------------------------------------------------------------
# C034: per-sample transport-conflict projection (TCP-APG)
# ---------------------------------------------------------------------------

def project_transport_conflict_rows(
    grad_plastic: torch.Tensor,
    grad_transport: torch.Tensor,
    eps: float = 1e-12,
) -> tuple[torch.Tensor, dict[str, float]]:
    """Row-wise minimum-norm projection of ``grad_plastic`` onto ``<q_i, t_i> >= 0``."""
    if grad_plastic.ndim != 2:
        raise ValueError("grad_plastic must be [B,D]")
    if grad_transport.shape != grad_plastic.shape:
        raise ValueError("grad_plastic and grad_transport shapes must match")
    if grad_plastic.device != grad_transport.device:
        raise ValueError("gradient devices must match")
    if grad_plastic.dtype != grad_transport.dtype:
        raise ValueError("gradient dtypes must match")
    if not math.isfinite(float(eps)) or float(eps) <= 0.0:
        raise ValueError("eps must be finite and positive")
    if not bool(torch.isfinite(grad_plastic).all()):
        raise FloatingPointError("non-finite APG-routed plastic gradient")
    if not bool(torch.isfinite(grad_transport).all()):
        raise FloatingPointError("non-finite transport gradient")

    B = int(grad_plastic.shape[0])
    if B == 0:
        return grad_plastic.clone(), {
            "c034_transport_conflict_calls": 1.0,
            "c034_transport_conflict_rows": 0.0,
            "c034_transport_conflict_active_rows": 0.0,
            "c034_transport_conflict_removed_norm": 0.0,
            "c034_transport_conflict_plastic_norm_before": 0.0,
            "c034_transport_conflict_plastic_norm_after": 0.0,
            "c034_transport_conflict_transport_norm": 0.0,
            "c034_transport_conflict_post_dot_violation": 0.0,
        }

    if grad_plastic.dtype == torch.float64:
        work_dtype = torch.float64
    else:
        work_dtype = torch.float32
    H = grad_plastic.to(dtype=work_dtype)
    T = grad_transport.to(dtype=work_dtype)

    dot = (H * T).sum(dim=1)
    transport_sq = (T * T).sum(dim=1)
    eligible = transport_sq > float(eps)
    active = eligible & (dot < 0.0)

    coefficient = torch.zeros_like(dot)
    coefficient[active] = dot[active] / transport_sq[active]
    Q = H - coefficient.unsqueeze(1) * T

    Q = torch.where(active.unsqueeze(1), Q, H)
    post_dot = (Q * T).sum(dim=1)
    negative_post = (-post_dot[eligible]).clamp_min(0.0)
    if negative_post.numel() > 0:
        post_violation = float(negative_post.max().detach())
    else:
        post_violation = 0.0

    removed = (H - Q).norm(dim=1)
    stats = {
        "c034_transport_conflict_calls": 1.0,
        "c034_transport_conflict_rows": float(B),
        "c034_transport_conflict_active_rows": float(active.sum().detach()),
        "c034_transport_conflict_removed_norm": float(removed.sum().detach()),
        "c034_transport_conflict_plastic_norm_before": float(H.norm(dim=1).sum().detach()),
        "c034_transport_conflict_plastic_norm_after": float(Q.norm(dim=1).sum().detach()),
        "c034_transport_conflict_transport_norm": float(T.norm(dim=1).sum().detach()),
        "c034_transport_conflict_post_dot_violation": post_violation,
    }
    values = list(stats.values())
    if not all(math.isfinite(float(v)) for v in values):
        raise FloatingPointError("non-finite C034 diagnostic")
    return Q.to(dtype=grad_plastic.dtype), stats


class TransportConflictPrecondition(torch.autograd.Function):
    """Dual-output identity forward; conflict-projected plastic + transport backward."""

    @staticmethod
    def forward(ctx, x, P, probe_cls=None, probe_kd=None, eps=1e-12):  # type: ignore[override]
        if x.ndim != 2:
            raise ValueError("x must be [B,D]")
        if P.ndim != 2 or P.shape != (x.shape[1], x.shape[1]):
            raise ValueError("P must be [D,D]")
        if P.device != x.device:
            raise ValueError("P and x devices must match")
        if not bool(torch.isfinite(P).all()):
            raise FloatingPointError("non-finite APG operator")
        ctx.save_for_backward(P.detach())
        ctx.probe_cls = probe_cls
        ctx.probe_kd = probe_kd
        ctx.eps = float(eps)
        return x.view_as(x), x.view_as(x)

    @staticmethod
    def backward(ctx, grad_cls, grad_kd):  # type: ignore[override]
        (P,) = ctx.saved_tensors
        if grad_cls is None and grad_kd is None:
            raise RuntimeError("C034 dual-output node received no upstream gradient")

        representative = grad_cls if grad_cls is not None else grad_kd
        if grad_cls is None:
            grad_cls = torch.zeros_like(representative)
        if grad_kd is None:
            grad_kd = torch.zeros_like(representative)
        if grad_cls.shape != grad_kd.shape:
            raise RuntimeError("C034 upstream gradient shapes differ")
        if grad_cls.device != grad_kd.device or grad_cls.device != P.device:
            raise RuntimeError("C034 upstream gradient/P devices differ")
        if grad_cls.dtype != grad_kd.dtype:
            raise RuntimeError("C034 upstream gradient dtypes differ")
        if grad_cls.shape[1] != P.shape[0]:
            raise RuntimeError("C034 feature/operator dimension mismatch")

        work_dtype = torch.float64 if grad_cls.dtype == torch.float64 else torch.float32
        G = grad_cls.to(dtype=work_dtype)
        T = grad_kd.to(dtype=work_dtype)
        P_work = P.to(dtype=work_dtype)
        H = G @ P_work.transpose(0, 1)

        Q, c034_stats = project_transport_conflict_rows(H, T, eps=ctx.eps)
        combined = Q + T

        if ctx.probe_cls is not None:
            ctx.probe_cls["before"] = float(grad_cls.detach().norm())
            ctx.probe_cls["after"] = float(Q.detach().norm())
            ctx.probe_cls.update(c034_stats)
        if ctx.probe_kd is not None:
            ctx.probe_kd["before"] = float(grad_kd.detach().norm())
            ctx.probe_kd["after"] = float(grad_kd.detach().norm())

        return combined.to(dtype=grad_cls.dtype), None, None, None, None


def route_transport_conflict_gradient(
    x: torch.Tensor,
    P: torch.Tensor,
    probe_cls: Optional[Dict[str, float]] = None,
    probe_kd: Optional[Dict[str, float]] = None,
    eps: float = 1e-12,
) -> Tuple[torch.Tensor, torch.Tensor]:
    """Public wrapper for dual-output transport-conflict APG routing."""
    if x.ndim != 2:
        raise ValueError("route_transport_conflict_gradient expects [B,D]")
    if P.shape != (x.shape[1], x.shape[1]):
        raise ValueError("P dimension mismatch")
    return TransportConflictPrecondition.apply(x, P.detach(), probe_cls, probe_kd, float(eps))


# ---------------------------------------------------------------------------
# Control operators
# ---------------------------------------------------------------------------

def permutation_matrix(dim: int, seed: int) -> np.ndarray:
    """A fixed random permutation matrix; local RNG only."""
    rng = np.random.default_rng(int(seed))
    perm = rng.permutation(int(dim))
    return np.eye(int(dim), dtype=np.float64)[perm]


def make_shuffled_operator(P: np.ndarray, seed: int) -> np.ndarray:
    """``Q P Q^T`` with a fixed permutation Q; eigenvalues preserved."""
    P = np.asarray(P, dtype=np.float64)
    if P.ndim != 2 or P.shape[0] != P.shape[1]:
        raise ValueError(f"P must be square, got {P.shape}")
    Q = permutation_matrix(P.shape[0], seed)
    return Q @ P @ Q.T


def make_isotropic_operator(P: np.ndarray) -> np.ndarray:
    """Frobenius-norm-matched isotropic operator (dose-only control)."""
    P = np.asarray(P, dtype=np.float64)
    if P.ndim != 2 or P.shape[0] != P.shape[1]:
        raise ValueError(f"P must be square, got {P.shape}")
    scale = float(np.sqrt(np.sum(P * P) / float(P.shape[0])))
    return scale * np.eye(P.shape[0], dtype=np.float64)


# ---------------------------------------------------------------------------
# Diagnostics
# ---------------------------------------------------------------------------

def matrix_stats(M: np.ndarray, prefix: str) -> Dict[str, float]:
    M = np.asarray(M, dtype=np.float64)
    sym = 0.5 * (M + M.T)
    w = np.linalg.eigvalsh(sym)
    return {
        f"{prefix}_min_eig": float(w[0]),
        f"{prefix}_max_eig": float(w[-1]),
        f"{prefix}_trace": float(np.trace(M)),
        f"{prefix}_fro_norm": float(np.linalg.norm(M, ord="fro")),
    }


def q_stats(q: np.ndarray) -> Dict[str, float]:
    q = np.asarray(q, dtype=np.float64)
    return {
        "q_mean": float(q.mean()),
        "q_max": float(q.max()) if q.size else 0.0,
        "q_nonzero_fraction": float((q > 1e-6).mean()) if q.size else 0.0,
        "q_saturated_fraction": float((q > 0.99).mean()) if q.size else 0.0,
    }
