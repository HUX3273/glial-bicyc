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
            P = P + self.free_gain * (np.eye(self.dim) - U @ U.T)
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

def overlap_conditioned_old_subspace_gradient(
    grad: torch.Tensor,
    features: torch.Tensor,
    basis: torch.Tensor,
    weights: torch.Tensor,
    eps: float = 1e-12,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Contract CE/AC gradients only where the current batch reuses old discriminative modes.

    Let U_k be the orthonormal C003 old-class basis and w_k its soft spectral
    weights (rescaled to max 1).  The current batch's centred feature-energy
    share in that subspace is
        r = ||(Z - mean(Z)) U_k||_F^2 / ||Z - mean(Z)||_F^2.
    Under isotropic feature energy the expected share is k/D.  The parameter-
    free reuse gate removes that isotropic floor:
        rho = clip((r - k/D) / (1 - k/D), 0, 1).
    The plastic-channel backward map is
        g' = g [I - rho U_k diag(w_k) U_k^T].

    The forward map is identity.  The KD/LEBT channel is not passed through this
    operator.  Since U_k is orthonormal, 0<=w<=1 and 0<=rho<=1, every eigenvalue
    of the backward operator lies in [0,1]: it is PSD and non-expansive, with
    no gradient amplification and no tunable coefficient.
    """
    if grad.ndim != 2 or features.ndim != 2 or grad.shape != features.shape:
        raise ValueError("grad and features must have the same [B,D] shape")
    if basis.ndim != 2 or basis.shape[0] != features.shape[1]:
        raise ValueError("basis must have shape [D,K]")
    if weights.ndim != 1 or weights.shape[0] != basis.shape[1]:
        raise ValueError("weights must have shape [K]")
    if basis.shape[1] < 1 or basis.shape[1] >= basis.shape[0]:
        raise ValueError("basis rank must be in [1,D-1]")
    with torch.no_grad():
        z = features.detach().float()
        u = basis.detach().to(device=grad.device, dtype=torch.float32)
        w = weights.detach().to(device=grad.device, dtype=torch.float32)
        w = (w / w.abs().max().clamp_min(float(eps))).clamp(0.0, 1.0)
        zc = z - z.mean(dim=0, keepdim=True)
        total = zc.square().sum().clamp_min(float(eps))
        projected = zc @ u
        share = (projected.square().sum() / total).clamp(0.0, 1.0)
        k_over_d = float(basis.shape[1]) / float(basis.shape[0])
        rho = ((share - k_over_d) / max(1.0 - k_over_d, float(eps))).clamp(0.0, 1.0)
    g = grad.float()
    g_old = g @ u
    routed = g - rho * ((g_old * w.unsqueeze(0)) @ u.transpose(0, 1))
    stats = {
        "odgp_overlap_share": float(share.item()),
        "odgp_isotropic_floor": float(k_over_d),
        "odgp_protection_gate": float(rho.item()),
        "odgp_basis_rank": float(basis.shape[1]),
        "odgp_grad_norm_before": float(g.norm().item()),
        "odgp_grad_norm_after": float(routed.norm().item()),
    }
    return routed.to(dtype=grad.dtype), stats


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


# ---------------------------------------------------------------------------
# R371: signed gradient conflict protection (SGCP)
# ---------------------------------------------------------------------------

def sgcp_route_gradients(grad_plastic, grad_kd, basis, weights, stats=None):
    """Return (routed_plastic, combined, stats) for signed conflict protection."""
    basis = basis.to(device=grad_plastic.device, dtype=grad_plastic.dtype)
    weights = weights.to(device=grad_plastic.device, dtype=grad_plastic.dtype)
    w = weights / (weights.max() + 1e-12)
    w = w.clamp(min=0.0, max=1.0)
    p = grad_plastic @ basis
    q = grad_kd @ basis
    wp = w.unsqueeze(0) * p
    wq = w.unsqueeze(0) * q
    norm_p = (wp * p).sum(dim=1).clamp_min(0.0).sqrt()
    norm_q = (wq * q).sum(dim=1).clamp_min(0.0).sqrt()
    a = (wp * q).sum(dim=1)
    b = norm_p * norm_q + 1e-12
    c = (a / b).clamp(-1.0, 1.0)
    rho = (-c).clamp(0.0, 1.0)
    zero = (norm_p < 1e-12) | (norm_q < 1e-12)
    rho = rho.masked_fill(zero, 0.0)
    proj = (wp * rho.unsqueeze(1)) @ basis.t()
    routed_plastic = grad_plastic - proj
    combined = routed_plastic + grad_kd
    if stats is not None:
        valid = ~zero
        stats.update({
            "sgcp_conflict_cosine_mean": float(c[valid].mean()) if bool(valid.any()) else 0.0,
            "sgcp_conflict_fraction": float((valid & (c < 0)).float().mean()) if c.numel() else 0.0,
            "sgcp_gate_mean": float(rho[valid].mean()) if bool(valid.any()) else 0.0,
            "sgcp_basis_rank": int(basis.shape[1]),
            "sgcp_plastic_norm_before": float(grad_plastic.norm()),
            "sgcp_plastic_norm_after": float(routed_plastic.norm()),
            "sgcp_kd_norm_before": float(grad_kd.norm()),
            "sgcp_kd_norm_after": float(grad_kd.norm()),
            "sgcp_zero_norm_fraction": float(zero.float().mean()) if c.numel() else 0.0,
        })
    return routed_plastic, combined, stats


class SplitGradientConflictProtection(torch.autograd.Function):
    """Identity forward with a two-view backward that protects old modes.

    ``forward`` returns two numerically identical feature views.  ``backward``
    receives the plastic (CE/AC) gradient and the LEBT-KD gradient in the same
    call, so conflict detection never depends on hook order.  Only the plastic
    gradient's component inside the old C003 discriminative subspace is
    contracted when the weighted signed cosine with the KD gradient is negative.
    """

    @staticmethod
    def forward(ctx, features, basis, weights, stats):
        if features.ndim != 2:
            raise RuntimeError("SGCP features must be [N, S]")
        if basis.ndim != 2 or basis.shape[0] != features.shape[1]:
            raise RuntimeError("SGCP basis shape does not match feature dimension")
        k = int(basis.shape[1])
        if weights.shape != (k,):
            raise RuntimeError("SGCP weights shape does not match basis rank")
        if not torch.isfinite(basis).all() or not torch.isfinite(weights).all():
            raise RuntimeError("SGCP received non-finite basis/weights")
        if bool((weights < 0).any()):
            raise RuntimeError("SGCP weights must be non-negative")
        gram = basis.t() @ basis
        eye = torch.eye(k, device=basis.device, dtype=basis.dtype)
        if float((gram - eye).abs().max()) > 1e-3:
            raise RuntimeError("SGCP basis must be orthonormal")
        ctx.feature_shape = tuple(features.shape)
        ctx.basis = basis.detach()
        ctx.weights = weights.detach()
        ctx.stats = stats
        ctx.set_materialize_grads(False)
        return features.view_as(features), features.view_as(features)

    @staticmethod
    def backward(ctx, grad_plastic, grad_kd):
        if grad_plastic is None:
            grad_plastic = torch.zeros(ctx.feature_shape, device=ctx.basis.device, dtype=ctx.basis.dtype)
        if grad_kd is None:
            grad_kd = torch.zeros_like(grad_plastic)
        routed_plastic, combined, stats = sgcp_route_gradients(
            grad_plastic, grad_kd, ctx.basis, ctx.weights, ctx.stats)
        return combined, None, None, None


# ---------------------------------------------------------------------------
# R372: degeneracy-aware spectral-block gradient conflict protection (SBGCP)
# ---------------------------------------------------------------------------

def _sbgcp_spectral_blocks(weights: torch.Tensor):
    """Partition nearly-degenerate spectral weights into basis-invariant blocks.

    C003 eigenvectors are individually identifiable only when their spectral
    values are separated. Within a numerically degenerate eigenspace, arbitrary
    orthogonal rotations are equally valid; coordinate-wise gates there would
    depend on the eigensolver's arbitrary basis. We therefore merge weights
    whose relative gap is below sqrt(float32 machine epsilon), the natural
    resolution scale of the fp32 spectral calculation.
    """
    w = weights.detach().float()
    if w.ndim != 1 or w.numel() == 0:
        raise ValueError("SBGCP weights must be a non-empty vector")
    order = torch.argsort(w, descending=True).tolist()
    vals = [float(w[j].item()) for j in order]
    tol = float(torch.finfo(torch.float32).eps ** 0.5)
    blocks = []
    current = [order[0]]
    for pos in range(1, len(order)):
        prev_v, cur_v = vals[pos - 1], vals[pos]
        scale = max(1.0, abs(prev_v), abs(cur_v))
        if abs(prev_v - cur_v) <= tol * scale:
            current.append(order[pos])
        else:
            blocks.append(current)
            current = [order[pos]]
    blocks.append(current)
    return blocks


def sbgcp_route_gradients(grad_plastic, grad_kd, basis, weights, stats=None,
                          eps: float = 1e-12):
    """Resolve SGCP conflict independently in identifiable C003 spectral blocks.

    For sample i and spectral block b, let p_ib=U_b^T g_p,i and
    q_ib=U_b^T g_k,i. Let D_i=||sqrt(W)p_i|| ||sqrt(W)q_i||. The block's
    negative cross contribution is
        eta_ib = max(0, -w_b <p_ib,q_ib>) / (D_i + eps),
    where w_b is the minimum normalized weight in the block. Then
        p'_ib = (1 - eta_ib) p_ib.

    This is a non-cancelling decomposition of SGCP's signed cross term:
    positive blocks cannot cancel a negative block, while the common global
    denominator keeps every eta in [0,1] and the sum of block doses <= 1.
    A singleton block is mode-resolved. Numerically degenerate modes share one
    gate, preserving invariance to arbitrary rotations within their eigenspace.
    Every contraction eigenvalue lies in [0,1], so the operator is symmetric
    PSD and non-expansive. The KD gradient is unchanged.
    """
    if grad_plastic.ndim != 2 or grad_kd.shape != grad_plastic.shape:
        raise ValueError("SBGCP gradients must share [B,D] shape")
    if basis.ndim != 2 or basis.shape[0] != grad_plastic.shape[1]:
        raise ValueError("SBGCP basis must have shape [D,K]")
    if weights.ndim != 1 or weights.shape[0] != basis.shape[1]:
        raise ValueError("SBGCP weights must have shape [K]")
    if basis.shape[1] < 1 or basis.shape[1] >= basis.shape[0]:
        raise ValueError("SBGCP basis rank must be in [1,D-1]")
    if not torch.isfinite(basis).all() or not torch.isfinite(weights).all():
        raise RuntimeError("SBGCP received non-finite basis/weights")
    if bool((weights < 0).any()):
        raise RuntimeError("SBGCP weights must be non-negative")
    with torch.no_grad(), torch.amp.autocast("cuda", enabled=False):
        gram = basis.float().t() @ basis.float()
        eye = torch.eye(basis.shape[1], device=basis.device, dtype=torch.float32)
        if float((gram - eye).abs().max()) > 1e-3:
            raise RuntimeError("SBGCP basis must be orthonormal")
        g_p = grad_plastic.detach().float()
        g_k = grad_kd.detach().float()
        u = basis.detach().to(device=g_p.device, dtype=torch.float32)
        w0 = weights.detach().to(device=g_p.device, dtype=torch.float32)
        w = (w0 / w0.max().clamp_min(float(eps))).clamp(0.0, 1.0)
        p = g_p @ u
        q = g_k @ u
        norm_p_global = (w.unsqueeze(0) * p.square()).sum(dim=1).clamp_min(0.0).sqrt()
        norm_q_global = (w.unsqueeze(0) * q.square()).sum(dim=1).clamp_min(0.0).sqrt()
        global_denom = norm_p_global * norm_q_global + float(eps)
        attenuation = torch.zeros_like(p)
        valid_all = torch.zeros((p.shape[0], p.shape[1]), device=p.device,
                                dtype=torch.bool)
        conflict_all = torch.zeros_like(valid_all)
        cosine_values = []
        gate_values = []
        blocks = _sbgcp_spectral_blocks(w)
        block_sizes = []

        for block in blocks:
            idx = torch.as_tensor(block, device=p.device, dtype=torch.long)
            # The minimum block weight is rotation-invariant and conservative:
            # it guarantees the normalized negative block contribution is <= 1.
            wb = w.index_select(0, idx).min()
            pb = p.index_select(1, idx)
            qb = q.index_select(1, idx)
            # Within a numerically degenerate block, the minimum weight is
            # common under rotations and keeps the block contribution conservative.
            np_b = (wb * pb.square().sum(dim=1)).clamp_min(0.0).sqrt()
            nq_b = (wb * qb.square().sum(dim=1)).clamp_min(0.0).sqrt()
            dot_b = wb * (pb * qb).sum(dim=1)
            valid = (np_b >= float(eps)) & (nq_b >= float(eps))
            cosine = (dot_b / (np_b * nq_b + float(eps))).clamp(-1.0, 1.0)
            eta = ((-dot_b).clamp_min(0.0) / global_denom).clamp(0.0, 1.0)
            eta = eta.masked_fill(~valid, 0.0)
            attenuation[:, idx] = eta.unsqueeze(1).expand(-1, len(block))
            valid_all[:, idx] = valid.unsqueeze(1).expand(-1, len(block))
            conflict_all[:, idx] = ((cosine < 0) & valid).unsqueeze(1).expand(-1, len(block))
            cosine_values.append(cosine[valid])
            gate_values.append(eta[valid])
            block_sizes.append(len(block))

        routed = g_p - (p * attenuation) @ u.transpose(0, 1)
        combined = routed + g_k
        if stats is not None:
            valid_count = valid_all.float().sum().clamp_min(1.0)
            conflict_count = conflict_all.float().sum()
            _cosine_all = torch.cat(cosine_values)
            _gate_all = torch.cat(gate_values)
            stats.update({
                "sbgcp_conflict_cosine_mean": (
                    float(_cosine_all.mean().item()) if _cosine_all.numel() else 0.0),
                "sbgcp_conflict_fraction": float((conflict_count / valid_count).item()),
                "sbgcp_gate_mean": (
                    float(_gate_all.mean().item()) if _gate_all.numel() else 0.0),
                "sbgcp_block_count": int(len(blocks)),
                "sbgcp_block_sizes": [int(x) for x in block_sizes],
                "sbgcp_basis_rank": int(basis.shape[1]),
                "sbgcp_plastic_norm_before": float(g_p.norm().item()),
                "sbgcp_plastic_norm_after": float(routed.norm().item()),
                "sbgcp_kd_norm_before": float(g_k.norm().item()),
                "sbgcp_kd_norm_after": float(g_k.norm().item()),
                "sbgcp_zero_norm_fraction": float((~valid_all).float().mean().item()),
                "sbgcp_mode_valid_fraction": [
                    float(x) for x in valid_all.float().mean(dim=0).cpu().tolist()],
                "sbgcp_mode_conflict_fraction": [
                    float(x) for x in (conflict_all.float().sum(dim=0) /
                                       valid_all.float().sum(dim=0).clamp_min(1.0)).cpu().tolist()],
                "sbgcp_mode_attenuation_mean": [
                    float(x) for x in attenuation.mean(dim=0).cpu().tolist()],
            })
    return routed.to(dtype=grad_plastic.dtype), combined.to(dtype=grad_plastic.dtype), stats


class SplitGradientBlockConflictProtection(torch.autograd.Function):
    """Two-view identity forward; atomic plastic/KD backward with SBGCP."""

    @staticmethod
    def forward(ctx, features, basis, weights, stats):
        if features.ndim != 2:
            raise RuntimeError("SBGCP features must be [N,S]")
        if basis.ndim != 2 or basis.shape[0] != features.shape[1]:
            raise RuntimeError("SBGCP basis shape does not match feature dimension")
        k = int(basis.shape[1])
        if weights.shape != (k,):
            raise RuntimeError("SBGCP weights shape does not match basis rank")
        if not torch.isfinite(basis).all() or not torch.isfinite(weights).all():
            raise RuntimeError("SBGCP received non-finite basis/weights")
        if bool((weights < 0).any()):
            raise RuntimeError("SBGCP weights must be non-negative")
        with torch.amp.autocast("cuda", enabled=False):
            gram = basis.float().t() @ basis.float()
            eye = torch.eye(k, device=basis.device, dtype=torch.float32)
            if float((gram - eye).abs().max()) > 1e-3:
                raise RuntimeError("SBGCP basis must be orthonormal")
        ctx.feature_shape = tuple(features.shape)
        ctx.feature_dtype = features.dtype
        ctx.basis = basis.detach().float()
        ctx.weights = weights.detach().float()
        ctx.stats = stats
        ctx.set_materialize_grads(False)
        return features.view_as(features), features.view_as(features)

    @staticmethod
    def backward(ctx, grad_plastic, grad_kd):
        if grad_plastic is None:
            grad_plastic = torch.zeros(ctx.feature_shape, device=ctx.basis.device,
                                       dtype=ctx.basis.dtype)
        if grad_kd is None:
            grad_kd = torch.zeros_like(grad_plastic)
        _, combined, stats = sbgcp_route_gradients(
            grad_plastic, grad_kd, ctx.basis, ctx.weights, ctx.stats)
        return combined.to(dtype=ctx.feature_dtype), None, None, None
