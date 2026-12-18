#!/usr/bin/env python3
"""R340 shared library: exact source reconstruction, Gaussian closure paths and metrics.

All offline/read-only. No optimizer, no backward, no parameter update, no old-image
training access. Everything here mirrors the audited R330 source (repo_r330_v3 @
e2e5ef5008a6bd4b7a3d4e08d1c0b2557b1b148e) and the official BiCyc B0 source
(73c9717621cfdb9d47d2a07b74809b1c2156a046).
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

BASE = "/data/hxz/fsccl74_h6_autoresearch"
R340_ROOT = os.path.join(BASE, "r340_gaussian_closure")
EVIDENCE = os.path.join(R340_ROOT, "inputs", "r330_evidence")
OUTPUTS = os.path.join(R340_ROOT, "outputs")
RUNS = os.path.join(BASE, "runs")
REPO_R330 = os.path.join(BASE, "repo_r330_v3")
OFFICIAL_REPO = "/data/hxz/official_repro/BiCyc_official30_v1/code/official"

# Fixed analysis constants (documented in the report; never tuned on outcomes).
QMC_SEED = 20261218
QMC_N = 2048
QMC_DIM = 64
DIR_SEED = 20261219
N_DIRECTIONS = 128
SHRINK_STATE = 0.0      # self.shrink in R330 args
SHRINK_READOUT = 3.0    # shrink_cov(covs[i], 3) in train_loop
STATE_EPS = 1e-8        # shrink_cov(..., 0.0) adds 1e-8 * I
MC_N = 10000            # saved per-run N (args/config authoritative)
MC_REPEATS = 8
EPS = 1e-12


# ----------------------------------------------------------------------------
# basic io / hashing
# ----------------------------------------------------------------------------
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


# ----------------------------------------------------------------------------
# models (exact source reconstruction)
# ----------------------------------------------------------------------------
def build_mlp(S: int = 64, mult: int = 32) -> nn.Module:
    return nn.Sequential(nn.Linear(S, mult * S), nn.GELU(), nn.Linear(mult * S, S))


def load_mlp(state: dict) -> nn.Module:
    """Build the exact 2-layer GELU MLP from a saved state_dict (shapes authoritative)."""
    w0 = state["0.weight"]
    S = int(w0.shape[1])
    hidden = int(w0.shape[0])
    m = nn.Sequential(nn.Linear(S, hidden), nn.GELU(), nn.Linear(hidden, S))
    m.load_state_dict(state, strict=True)
    return m.eval()


def load_transport(bundle_dir: str):
    """Reconstruct A_g and D_g exactly from one task-boundary bundle.

    Routed H6 tasks (t>=5, lebt_active): y = z + (mlp(z) - z) @ P
    B0 and pre-onset H6 tasks:            y = mlp(z)  (P = I, unwrapped)
    Returns (A_g, D_g, info) where info records routed/wrapper/P shapes.
    """
    flags = load_json(os.path.join(bundle_dir, "loss_flags.json"))
    router = torch.load(os.path.join(bundle_dir, "router.pt"), map_location="cpu")
    tr_state = torch.load(os.path.join(bundle_dir, "transport_adapter_state.pt"), map_location="cpu")
    if isinstance(tr_state, dict) and tr_state.get("absent"):
        return None, None, {"available": False, "reason": tr_state.get("reason")}
    A_mlp = load_mlp(tr_state)
    D_state = torch.load(os.path.join(bundle_dir, "backbone_distiller_state.pt"), map_location="cpu")
    D_mlp = load_mlp(D_state)
    routed = bool(flags.get("transport", {}).get("routed"))
    P_A = router.get("P_A") if routed else None
    P_D = router.get("P_D") if routed else None
    if routed and (not torch.is_tensor(P_A)):
        raise RuntimeError(f"routed bundle missing P_A: {bundle_dir}")
    if routed:
        P_A = P_A.float()
        P_D = P_D.float()
        def A_g(z, _m=A_mlp, _P=P_A):
            return z + (_m(z) - z) @ _P
        def D_g(z, _m=D_mlp, _P=P_D):
            return z + (_m(z) - z) @ _P
    else:
        def A_g(z, _m=A_mlp):
            return _m(z)
        def D_g(z, _m=D_mlp):
            return _m(z)
    info = {
        "available": True,
        "routed": routed,
        "wrapper": flags.get("transport", {}).get("meta", {}).get("wrapper"),
        "basis": flags.get("transport", {}).get("meta", {}).get("basis"),
        "router_kind": router.get("kind"),
        "router_version": router.get("version"),
        "P_A": P_A,
        "P_D": P_D,
        "A_mlp": A_mlp,
        "flags": flags,
        "router": router,
        "transport_state": tr_state,
    }
    return A_g, D_g, info


def load_distiller(bundle_dir: str):
    state = torch.load(os.path.join(bundle_dir, "backbone_distiller_state.pt"), map_location="cpu")
    return load_mlp(state)


def build_distiller_router(bundle_dir: str):
    """Return D_g (routed/unwrapped) built from backbone_distiller_state + router."""
    flags = load_json(os.path.join(bundle_dir, "loss_flags.json"))
    router = torch.load(os.path.join(bundle_dir, "router.pt"), map_location="cpu")
    D_mlp = load_distiller(bundle_dir)
    routed = bool(flags.get("transport", {}).get("routed"))
    P_D = router.get("P_D") if routed else None
    if routed:
        P_D = P_D.float()
        def D_g(z, _m=D_mlp, _P=P_D):
            return z + (_m(z) - z) @ _P
    else:
        def D_g(z, _m=D_mlp):
            return _m(z)
    return D_g


# ----------------------------------------------------------------------------
# covariance processing (exact official code)
# ----------------------------------------------------------------------------
def symmetrize(cov: torch.Tensor) -> torch.Tensor:
    return 0.5 * (cov + cov.transpose(-1, -2))


def safe_cholesky(cov: torch.Tensor, init_jitter: float = 1e-6, max_tries: int = 6):
    """Exact copy of BiCyc Appr._safe_cholesky; returns (L, jitter, fallback)."""
    cov = symmetrize(cov)
    I = torch.eye(cov.shape[-1], dtype=cov.dtype, device=cov.device)
    jitter = 0.0
    for k in range(max_tries):
        try:
            return torch.linalg.cholesky(cov + jitter * I), float(jitter), False
        except RuntimeError:
            jitter = init_jitter if k == 0 else jitter * 10.0
    ev, V = torch.linalg.eigh(cov)
    ev = ev.clamp_min(init_jitter)
    cov_spd = (V * ev) @ V.T
    return torch.linalg.cholesky(symmetrize(cov_spd)), float(init_jitter), True


def shrink_cov(cov: torch.Tensor, alpha1: float = 1.0, alpha2: float = 0.0) -> torch.Tensor:
    """Exact BiCyc Appr.shrink_cov for scalar or batched covariances."""
    if alpha2 == -1.0:
        I = torch.eye(cov.shape[-1], dtype=cov.dtype, device=cov.device)
        return cov + alpha1 * I
    diag_mean = torch.diagonal(cov, dim1=-2, dim2=-1).mean(-1)
    I = torch.eye(cov.shape[-1], dtype=cov.dtype, device=cov.device)
    if cov.ndim == 2:
        mask = I == 0.0
        off = torch.mean(cov[mask]) if mask.any() else torch.tensor(0.0, dtype=cov.dtype)
        return cov + alpha1 * diag_mean * I + alpha2 * off * (1 - I) + STATE_EPS * I
    # batched (..., S, S) with alpha2 == 0 (only used path)
    if alpha2 != 0.0:
        raise NotImplementedError("batched shrink_cov only implemented for alpha2=0")
    return cov + (alpha1 * diag_mean)[..., None, None] * I + STATE_EPS * I


def norm_cov(cov: torch.Tensor) -> torch.Tensor:
    diag = torch.diagonal(cov, dim1=-2, dim2=-1)
    std = torch.sqrt(diag + 1e-12)
    return cov / (std.unsqueeze(-1) * std.unsqueeze(-2) + 1e-12)


def state_process_cov(cov_raw: torch.Tensor) -> torch.Tensor:
    """R330 run-specific state covariance processing: shrink_cov(cov_raw, 0.0), full strategy."""
    return shrink_cov(cov_raw, SHRINK_STATE)


def readout_prepare(means: torch.Tensor, covs_stored: torch.Tensor, normalize: bool):
    """Exact train_loop readout preparation -> (means, covs_inverted)."""
    covs = shrink_cov(covs_stored, SHRINK_READOUT)
    covs = symmetrize(covs)
    if normalize:
        covs = norm_cov(covs)
    inv = torch.linalg.inv(covs)
    return means, inv


# ----------------------------------------------------------------------------
# deterministic Gaussian particle design (scrambled Sobol-normal)
# ----------------------------------------------------------------------------
def qmc_design(n: int = QMC_N, d: int = QMC_DIM, seed: int = QMC_SEED, whiten: bool = True):
    """Scrambled Sobol-normal design Z (n, d), float32, deterministic per scipy version.

    With whiten=True the Gaussian design is moment-matched to exact zero mean and
    unbiased sample covariance I (Z^T Z / (n-1) = I), so the Gaussian projection
    operator Pi_G is idempotent on the design bank: Pi_G(bank(mu, cov)) = bank(mu, cov).
    This removes design-level drift from the projected path and isolates the true
    repeated-Gaussian-closure effect. Documented in qmc_design.json.
    """
    from scipy.stats import qmc, norm
    eng = qmc.Sobol(d=d, scramble=True, seed=seed)
    m = int(round(np.log2(n)))
    if 2 ** m != n:
        raise ValueError("n must be a power of two for random_base2")
    U = eng.random_base2(m=m)
    E = norm.ppf(np.clip(U, 1e-12, 1.0 - 1e-12)).astype(np.float64)
    if whiten:
        E = E - E.mean(0, keepdims=True)
        C = (E.T @ E) / (n - 1)
        ev, V = np.linalg.eigh(C)
        E = E @ (V * (1.0 / np.sqrt(ev))) @ V.T
        E = E - E.mean(0, keepdims=True)
    return torch.from_numpy(E.astype(np.float32))


def projection_directions(d: int = QMC_DIM, k: int = N_DIRECTIONS, seed: int = DIR_SEED):
    """k fixed unit-norm random directions in R^d, returned as (d, k)."""
    rng = np.random.default_rng(seed)
    A = rng.standard_normal((k, d))
    A = A / np.linalg.norm(A, axis=1, keepdims=True)
    return torch.from_numpy(A.T.astype(np.float32))


def gaussian_bank(mu: torch.Tensor, cov: torch.Tensor, Z: torch.Tensor):
    """X = mu + Z @ L^T with exact official safe_cholesky; returns (X, L, jitter, fallback)."""
    L, jit, fb = safe_cholesky(symmetrize(cov.float()))
    X = mu.float().unsqueeze(0) + Z @ L.t()
    return X, L, jit, fb


# ----------------------------------------------------------------------------
# shape / closure / readout metrics
# ----------------------------------------------------------------------------
def sliced_wasserstein(A: torch.Tensor, B: torch.Tensor, U: torch.Tensor):
    """Mean 1D Wasserstein-1 over fixed orthonormal directions (raw)."""
    pa = torch.sort(A @ U, dim=0).values
    pb = torch.sort(B @ U, dim=0).values
    w1 = (pa - pb).abs().mean()
    return float(w1)


def moment_match_gaussian(X: torch.Tensor, Z: torch.Tensor):
    """Gaussian with the empirical (unbiased) mean/cov of X, generated with the same base design Z."""
    mu = X.mean(0)
    cov = torch.cov(X.t())
    L, jit, fb = safe_cholesky(symmetrize(cov))
    G = mu.unsqueeze(0) + Z @ L.t()
    return G, mu, cov, jit, fb


def skew_kurt_stats(X: torch.Tensor, U: torch.Tensor):
    """Standardized skewness / excess kurtosis summaries across dims and random projections."""
    def one(M):
        mu = M.mean(0)
        d = M - mu
        m2 = (d * d).mean(0)
        m3 = (d * d * d).mean(0)
        m4 = (d * d * d * d).mean(0)
        sd = torch.sqrt(m2 + 1e-12)
        skew = m3 / (sd ** 3 + 1e-12)
        kurt = m4 / (m2 * m2 + 1e-12) - 3.0
        return skew, kurt
    sd, kd = one(X)
    sp, kp = one(X @ U)
    out = {
        "skew_dim_absmean": float(sd.abs().mean()),
        "skew_dim_absmax": float(sd.abs().max()),
        "kurt_dim_absmean": float(kd.abs().mean()),
        "kurt_dim_absmax": float(kd.abs().max()),
        "skew_proj_absmean": float(sp.abs().mean()),
        "skew_proj_absmax": float(sp.abs().max()),
        "kurt_proj_absmean": float(kp.abs().mean()),
        "kurt_proj_absmax": float(kp.abs().max()),
    }
    return out


def shape_metrics(X: torch.Tensor, Z: torch.Tensor, U: torch.Tensor):
    """Level A: non-Gaussianity of cloud X against its moment-matched Gaussian cloud."""
    G, mu, cov, jit, fb = moment_match_gaussian(X, Z)
    tr = float(torch.trace(cov))
    scale = float(np.sqrt(max(tr, 0.0) / X.shape[1]))
    w1 = sliced_wasserstein(X, G, U)
    out = {
        "sw1_raw": w1,
        "sw1_norm": w1 / (scale + 1e-12),
        "scale_rms": scale,
        "shape_gauss_jitter": jit,
        "shape_gauss_fallback": bool(fb),
        "trace_emp": tr,
    }
    out.update(skew_kurt_stats(X, U))
    return out


def _bures_w2(cov_c: torch.Tensor, cov_p: torch.Tensor):
    """Numerically stable W2 covariance distance in float64."""
    A = symmetrize(cov_c.double())
    B = symmetrize(cov_p.double())
    ev, V = torch.linalg.eigh(A)
    ev = ev.clamp_min(0.0)
    A_half = (V * torch.sqrt(ev)) @ V.T
    M = symmetrize(A_half @ B @ A_half)
    evm = torch.linalg.eigvalsh(M).clamp_min(0.0)
    tr_sqrt = float(torch.sqrt(evm).sum())
    tr_a = float(torch.trace(A))
    tr_b = float(torch.trace(B))
    w2_sq = max(tr_a + tr_b - 2.0 * tr_sqrt, 0.0)
    return float(np.sqrt(w2_sq)), tr_a, tr_b


def closure_metrics(mu_c: torch.Tensor, cov_c: torch.Tensor,
                    mu_p: torch.Tensor, cov_p: torch.Tensor):
    """Level B: continuous-vs-projected moment discrepancy at one boundary."""
    muc = mu_c.double()
    mup = mu_p.double()
    C = symmetrize(cov_c.double())
    P = symmetrize(cov_p.double())
    tr_c = float(torch.trace(C))
    diff = muc - mup
    d_mu = float(diff.norm() / np.sqrt(max(tr_c, 0.0) + EPS))
    S = C.shape[0]
    try:
        sol = torch.linalg.solve(C + EPS * torch.eye(S, dtype=torch.float64), diff)
        d_mu_white = float(torch.sqrt(torch.clamp(diff @ sol, min=0.0) / S))
    except RuntimeError:
        d_mu_white = float("nan")
    cov_fro = float((C - P).norm() / (C.norm() + EPS))
    w2, _, _ = _bures_w2(C, P)
    bures_norm = w2 / np.sqrt(max(tr_c, 0.0) + EPS)
    # extra scalar views (kept for diagnostics; not primary)
    tr_p = float(torch.trace(P))
    trace_rel = float(abs(tr_c - tr_p) / (tr_c + EPS))
    return {
        "d_mu": d_mu,
        "d_mu_white": d_mu_white,
        "cov_fro": cov_fro,
        "bures_w2": w2,
        "bures_norm": bures_norm,
        "trace_rel": trace_rel,
    }


def readout_distances(Q: torch.Tensor, mn: torch.Tensor, invs: torch.Tensor, normalize: bool):
    """Exact BiCyc Bayes readout distances for one query bank Q (Nq,S)."""
    qn = F.normalize(Q, p=2, dim=-1) if normalize else Q
    n = mn.shape[0]
    D = torch.empty((Q.shape[0], n), dtype=torch.float32, device=Q.device)
    for j in range(n):
        diff = qn - mn[j].unsqueeze(0)
        tmp = diff @ invs[j]
        D[:, j] = (tmp * diff).sum(-1)
    return D


def margin_summary(D: torch.Tensor, c: int, cols: torch.Tensor | None = None):
    """Correct-class hit rate and score margin (nearest competitor minus correct distance)."""
    if cols is not None:
        D = D[:, cols]
        c = int((cols == c).nonzero(as_tuple=True)[0].item())
    pred = torch.argmin(D, dim=1)
    counts = torch.bincount(pred, minlength=D.shape[1]).cpu().numpy()
    hit = float(counts[c] / D.shape[0])
    dc = D[:, c]
    D2 = D.clone()
    D2[:, c] = float("inf")
    min_comp = D2.min(dim=1).values
    margin = (min_comp - dc).cpu().numpy().astype(np.float64)
    q10, q50, q90 = np.percentile(margin, [10, 50, 90])
    return {
        "hit": hit,
        "margin_mean": float(np.mean(margin)),
        "margin_q10": float(q10),
        "margin_q50": float(q50),
        "margin_q90": float(q90),
        "margin_frac_pos": float(np.mean(margin > 0)),
        "counts": counts,
    }


# ----------------------------------------------------------------------------
# run metadata / canonical matrix
# ----------------------------------------------------------------------------
def run_meta(manifest_run: dict) -> dict:
    proto = manifest_run["protocol"]
    T = 10 if proto == "P0" else 20
    nc = 10 if proto == "P0" else 5
    return {
        "protocol": proto,
        "arm": manifest_run["arm"],
        "seed": int(manifest_run["seed"]),
        "run_root": manifest_run["run_root"],
        "run_id": manifest_run["run_id"],
        "tals_dump_dir": manifest_run["tals_dump_dir"],
        "probe_json": manifest_run["probe_json"],
        "probe_sha256": manifest_run["probe_sha256"],
        "T": T,
        "nc": nc,
        "n_classes": T * nc,
        "label": f"{proto}_{manifest_run['arm']}_s{manifest_run['seed']}",
    }


def find_canonical_acc_tag(run_root: str):
    hits = []
    for root, _, files in os.walk(run_root):
        for f in files:
            if f.startswith("acc_tag-") and f.endswith(".txt"):
                hits.append(os.path.join(root, f))
    if not hits:
        raise FileNotFoundError(f"no acc_tag under {run_root}")
    hits.sort(key=lambda p: os.path.getmtime(p))
    return hits[-1]


def load_canonical(run_meta_d: dict):
    """Load canonical raw acc_tag matrix and recompute official metrics."""
    if REPO_R330 not in sys.path:
        sys.path.insert(0, os.path.join(REPO_R330, "src"))
    from official_metrics import compute_official_metrics
    acc_path = find_canonical_acc_tag(run_meta_d["run_root"])
    raw = np.loadtxt(acc_path)
    if raw.shape != (run_meta_d["T"], run_meta_d["T"]):
        raise ValueError(f"unexpected matrix shape {raw.shape} for {acc_path}")
    matrix = raw * 100.0
    metrics = compute_official_metrics(matrix, [run_meta_d["nc"]] * run_meta_d["T"])
    return {
        "acc_tag_path": acc_path,
        "acc_tag_sha256": sha256_file(acc_path),
        "matrix": matrix.tolist(),
        "metrics": metrics,
    }
