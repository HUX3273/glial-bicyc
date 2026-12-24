"""Current-class nullspace release for H6's additional old-class projector.

The helper acts only on the C009/C015 protection matrix R, not on native APG.
Given a current-class discriminative basis N, it returns
``(I - N N^T) R (I - N N^T)``.  This is the unique rank-preserving-in-the-
complement PSD contraction whose nullspace contains the current-class span.
"""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np


def current_class_basis(class_means: np.ndarray) -> np.ndarray:
    """Return the full numerical-rank basis of centred current-class means.

    There is no candidate-selected rank or energy threshold.  The rank is the
    standard floating-point numerical rank of the observed class-mean matrix.
    """
    means = np.asarray(class_means, dtype=np.float64)
    if means.ndim != 2 or means.shape[0] < 2 or means.shape[1] < 1:
        raise ValueError(f"class_means must be [C>=2,D], got {means.shape}")
    if not np.isfinite(means).all():
        raise ValueError("class_means contains non-finite values")
    centred = means - means.mean(axis=0, keepdims=True)
    _, singular, vt = np.linalg.svd(centred, full_matrices=False)
    if singular.size == 0 or float(singular[0]) <= 0.0:
        raise ValueError("current-class means have no discriminative direction")
    tolerance = (np.finfo(np.float64).eps * max(centred.shape)
                 * float(singular[0]))
    rank = int(np.count_nonzero(singular > tolerance))
    if rank < 1:
        raise ValueError("current-class means are numerically rank zero")
    basis = np.ascontiguousarray(vt[:rank].T, dtype=np.float64)
    orth_error = float(np.linalg.norm(basis.T @ basis - np.eye(rank), ord="fro"))
    if orth_error > 1e-10:
        raise RuntimeError(f"current-class basis is not orthonormal: {orth_error}")
    return basis


def release_current_class_subspace(
    protection: np.ndarray,
    current_basis: np.ndarray,
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Remove exactly the current-class component of an old-protection matrix.

    ``R -> (I-N) R (I-N)`` with ``N = current_basis current_basis^T`` keeps
    the operator symmetric PSD and makes its action zero on the current-class
    span.  Directions orthogonal to that span retain their pairwise protection
    geometry; no rescaling or global exposure gain is introduced.
    """
    R = np.asarray(protection, dtype=np.float64)
    N_basis = np.asarray(current_basis, dtype=np.float64)
    if R.ndim != 2 or R.shape[0] != R.shape[1] or R.shape[0] < 1:
        raise ValueError(f"protection must be nonempty and square, got {R.shape}")
    if (N_basis.ndim != 2 or N_basis.shape[0] != R.shape[0]
            or N_basis.shape[1] < 1 or N_basis.shape[1] > R.shape[0]):
        raise ValueError(
            f"current_basis shape {N_basis.shape} incompatible with R {R.shape}")
    if not (np.isfinite(R).all() and np.isfinite(N_basis).all()):
        raise ValueError("release inputs contain non-finite values")
    # Re-orthogonalize only to remove numerical drift at the integration edge.
    Q, _ = np.linalg.qr(N_basis)
    Pi = np.eye(R.shape[0], dtype=np.float64) - Q @ Q.T
    R_sym = 0.5 * (R + R.T)
    released = Pi @ R_sym @ Pi
    released = 0.5 * (released + released.T)
    trace_before = float(np.trace(R))
    trace_after = float(np.trace(released))
    stats = {
        "current_basis_rank": int(Q.shape[1]),
        "protection_trace_before": trace_before,
        "protection_trace_after": trace_after,
        "released_trace": max(0.0, trace_before - trace_after),
        "released_fro": float(np.linalg.norm(R - released, ord="fro")),
        "current_null_error": float(np.linalg.norm(released @ Q, ord="fro")),
    }
    if not np.isfinite(released).all() or not all(np.isfinite(v) for v in stats.values()):
        raise RuntimeError("current-class release produced non-finite output")
    if stats["current_null_error"] > 1e-8:
        raise RuntimeError(
            f"current-class nullspace verification failed: {stats['current_null_error']}")
    return released, stats
