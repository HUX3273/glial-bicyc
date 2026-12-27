"""Numerical, non-training diagnostics for H6 protocol-generalization research.

These functions measure geometry only. They do not gate learning, read task IDs,
access future tasks, or define an official performance metric.
"""
from __future__ import annotations

import numpy as np


def normalized_spectral_profile(covariance, eps=1e-8):
    matrix = np.asarray(covariance, dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
        raise ValueError("covariance must be square")
    matrix = 0.5 * (matrix + matrix.T)
    if not np.isfinite(matrix).all():
        raise ValueError("nonfinite covariance")
    eigenvalues = np.clip(np.linalg.eigvalsh(matrix), 0.0, None)
    total = float(eigenvalues.sum())
    if total <= eps:
        raise ValueError("zero covariance has no defined normalized profile")
    return np.sort(eigenvalues / total)[::-1]


def spectral_profile_discrepancy(old_covariance, new_covariance, eps=1e-8):
    """Symmetric normalized covariance-profile distance in [0,1].

    This is a diagnostic of eigenvalue distributions, not a proof of class
    preservation or a learning gate. It deliberately ignores eigenvectors;
    subspace orientation must be measured separately.
    """
    old = normalized_spectral_profile(old_covariance, eps)
    new = normalized_spectral_profile(new_covariance, eps)
    if old.shape != new.shape:
        raise ValueError("profile dimensions differ")
    return float(0.5 * np.abs(old - new).sum())


def principal_subspace_mismatch(old_basis, new_basis, rank):
    """Normalized Frobenius mismatch between retained subspaces.

    Bases are columns of orthonormal eigenvectors. Sign flips do not change
    the projector, so this measures subspace orientation rather than eigenvector
    identity. It does not measure class means or covariance magnitude.
    """
    old = np.asarray(old_basis, dtype=np.float64)
    new = np.asarray(new_basis, dtype=np.float64)
    if old.shape != new.shape or old.ndim != 2 or rank < 1 or rank > old.shape[1]:
        raise ValueError("invalid subspace bases or rank")
    if not np.isfinite(old).all() or not np.isfinite(new).all():
        raise ValueError("nonfinite basis")
    old_q, _ = np.linalg.qr(old)
    new_q, _ = np.linalg.qr(new)
    overlap = old_q[:, :rank].T @ new_q[:, :rank]
    return float(max(0.0, rank - np.linalg.norm(overlap, ord="fro") ** 2) / rank)


def dimensionless_feature_scale(features, eps=1e-8):
    values = np.asarray(features, dtype=np.float64)
    if values.ndim != 2 or not np.isfinite(values).all():
        raise ValueError("features must be a finite batch-by-dimension matrix")
    scale = float(np.square(values).mean())
    if not np.isfinite(scale):
        raise ValueError("nonfinite feature scale")
    return max(scale, eps)
