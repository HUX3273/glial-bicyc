# -*- coding: utf-8 -*-
"""R341 Persistent Gaussian Quadrature (PGQ) state and matched QMC-GC control.

Offline-safe, feature-space only.  This module implements the state recursion
specified by research/R341_PERSISTENT_GAUSSIAN_QUADRATURE_STATE.md:

  * PGQ  (mode="persistent"): each class owns a fixed N x S float32 quadrature
    cloud on CPU, initialised once at class birth from the stored Gaussian
    (mu, cov) with a deterministic whitened scrambled-Sobol standard-normal
    design Z, then pushed through every later task-local A_g map.  Stored
    means/covariances are estimated from the pushed cloud; the cloud itself is
    the transport state and is never fed to any loss or optimizer.
  * QMC-GC (mode="qmc_gaussian_closure"): matched control that uses the exact
    same Z, N, Cholesky convention, adapter, moment estimator and covariance
    processing, but regenerates the cloud from the currently stored Gaussian at
    every boundary and discards it after the moment write.

The only difference between the two modes is persistence of the pushed cloud.
No training-path state (parameters, buffers, optimizer, RNG) is mutated here.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import warnings

import numpy as np
import torch
import torch.nn.functional as F

from scipy.stats import qmc
from scipy.special import ndtri

MODES = ("off", "persistent", "qmc_gaussian_closure")
VARIANT_TO_MODE = {
    "PGQ": "persistent",
    "QMC-GC": "qmc_gaussian_closure",
    "QMC-GC-C003": "qmc_gaussian_closure",
    "H6-AR": "qmc_gaussian_closure",
}

# Predeclared numerical tolerances for the whitened quadrature design.
DESIGN_MEAN_TOL = 1e-4
DESIGN_COV_FRO_TOL = 1e-3


def tensor_sha256(t: torch.Tensor) -> str:
    """Deterministic SHA256 of a float32 CPU-contiguous tensor's raw bytes."""
    x = t.detach().to("cpu", dtype=torch.float32).contiguous()
    return hashlib.sha256(x.numpy().tobytes()).hexdigest()


def derive_quadrature_seed(run_seed: int, S: int) -> int:
    """Seed depends ONLY on the run seed and feature dimension.

    No task index, protocol id, class age, class count or future information
    enters the derivation.  Deterministic across processes/platforms.
    """
    payload = f"R341-PGQ|run_seed={int(run_seed)}|S={int(S)}".encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:4], "big")


def make_quadrature_design(N: int, S: int, seed: int, dtype=torch.float32):
    """Deterministic whitened scrambled-Sobol standard-normal design Z (N, S).

    Steps: Sobol(d=S, scramble=True, seed=seed).random(N) -> inverse normal
    (clipped [1e-12, 1-1e-12]) -> center -> whiten with unbiased sample
    covariance (N-1) in float64 -> center -> cast to float32.  No global RNG is
    touched.  Returns (Z, metadata).  Fails closed on non-finite values or if
    the design cannot meet the predeclared moment tolerances.
    """
    N = int(N)
    S = int(S)
    if N < 2 or S < 1:
        raise ValueError(f"invalid quadrature design size N={N}, S={S}")
    if N - 1 < S:
        raise ValueError(f"quadrature design requires N-1 >= S (got N={N}, S={S})")
    eng = qmc.Sobol(d=S, scramble=True, seed=int(seed))
    with warnings.catch_warnings():
        # scipy warns that Sobol balance requires a power of two; N is the
        # resolved H6 sample count (10000) and must not be silently changed.
        warnings.simplefilter("ignore")
        U = eng.random(N)
    U = np.clip(np.asarray(U, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    E = ndtri(U)
    if not np.all(np.isfinite(E)):
        raise RuntimeError("non-finite values in inverse-normal Sobol design")
    E = E - E.mean(axis=0, keepdims=True)
    C = (E.T @ E) / float(N - 1)
    ev, V = np.linalg.eigh(C)
    if not np.all(np.isfinite(ev)) or float(ev.min()) <= 0.0:
        raise RuntimeError(f"quadrature whitening covariance is not SPD: min eig {ev.min()!r}")
    E = E @ (V * (1.0 / np.sqrt(ev))) @ V.T
    E = E - E.mean(axis=0, keepdims=True)
    Z = torch.from_numpy(E.astype(np.float32))
    if not torch.isfinite(Z).all():
        raise RuntimeError("non-finite quadrature design after float32 cast")
    # Measure the exact empirical moments actually used (float32).
    mean_absmax = float(Z.mean(0).abs().max())
    cov = torch.cov(Z.t())
    cov_fro_dev = float((cov - torch.eye(S)).norm() / np.sqrt(S))
    if mean_absmax > DESIGN_MEAN_TOL or cov_fro_dev > DESIGN_COV_FRO_TOL:
        raise RuntimeError(
            f"quadrature design failed moment tolerance: mean_absmax={mean_absmax:.3e} "
            f"(tol {DESIGN_MEAN_TOL:.1e}), cov_fro_dev={cov_fro_dev:.3e} (tol {DESIGN_COV_FRO_TOL:.1e})")
    meta = {
        "seed": int(seed),
        "N": N,
        "S": S,
        "dtype": "float32",
        "design": "scipy.stats.qmc.Sobol(d=S, scramble=True, seed=seed).random(N) -> ndtri clipped [1e-12,1-1e-12] -> center -> unbiased-cov whitening (float64) -> center -> float32",
        "sha256": tensor_sha256(Z),
        "mean_absmax": mean_absmax,
        "cov_fro_dev": cov_fro_dev,
        "whiten_eig_min": float(ev.min()),
        "whiten_eig_max": float(ev.max()),
    }
    return Z, meta


def safe_cholesky_pgq(cov: torch.Tensor, init_jitter: float = 1e-6, max_tries: int = 6):
    """Exact copy of BiCyc Appr._safe_cholesky, returning (L, jitter, fallback).

    Fails closed on non-finite inputs/results.  Does not add any jitter beyond
    the existing source policy; jitter/fallback are reported for diagnostics.
    """
    cov = cov.detach().float()
    if cov.ndim != 2 or cov.shape[0] != cov.shape[1]:
        raise ValueError(f"covariance must be square, got {tuple(cov.shape)}")
    if not torch.isfinite(cov).all():
        raise RuntimeError("non-finite covariance passed to safe_cholesky_pgq")
    cov = 0.5 * (cov + cov.t())
    I = torch.eye(cov.shape[0], dtype=cov.dtype, device=cov.device)
    jitter = 0.0
    for k in range(max_tries):
        try:
            L = torch.linalg.cholesky(cov + jitter * I)
        except RuntimeError:
            jitter = init_jitter if k == 0 else jitter * 10.0
            continue
        if not torch.isfinite(L).all():
            raise RuntimeError("non-finite Cholesky factor in safe_cholesky_pgq")
        return L, float(jitter), False
    ev, V = torch.linalg.eigh(cov)
    if not torch.isfinite(ev).all() or not torch.isfinite(V).all():
        raise RuntimeError("non-finite eigendecomposition in safe_cholesky_pgq")
    ev = ev.clamp_min(init_jitter)
    cov_spd = (V * ev) @ V.T
    L = torch.linalg.cholesky(0.5 * (cov_spd + cov_spd.T))
    if not torch.isfinite(L).all():
        raise RuntimeError("non-finite fallback Cholesky factor in safe_cholesky_pgq")
    return L, float(init_jitter), True


def cloud_shape_stats(X: torch.Tensor):
    """Cheap standardized skewness / excess kurtosis summaries of a cloud."""
    with torch.no_grad():
        x = X.detach().float()
        d = x - x.mean(dim=0)
        m2 = (d * d).mean(dim=0)
        m3 = (d * d * d).mean(dim=0)
        m4 = (d * d * d * d).mean(dim=0)
        sd = torch.sqrt(m2 + 1e-12)
        skew = m3 / (sd ** 3 + 1e-12)
        kurt = m4 / (m2 * m2 + 1e-12) - 3.0
        return {
            "skew_absmean": float(skew.abs().mean()),
            "skew_absmax": float(skew.abs().max()),
            "kurt_absmean": float(kurt.abs().mean()),
            "kurt_absmax": float(kurt.abs().max()),
        }


def ca_gate_telemetry(dists, ca_states, beta=0.08):
    """Numerically identical local copy of bicyc_lebt.ca_protect_gate (eval only).

    Kept local to avoid a circular import: bicyc_lebt imports pgq_state.
    The Stage-0.1 test suite checks exact parity against the canonical function.
    """
    c_min, c_max = ca_states.min(), ca_states.max()
    span = (c_max - c_min) if float(c_max - c_min) > 1e-8 else None
    norm_ca = ((ca_states - c_min) / span) if span is not None else torch.zeros_like(ca_states)
    return (1.0 - beta * norm_ca).clamp(min=0.5, max=1.0).unsqueeze(0)


def telemetry_scores(appr, features, means, invs, n_seen):
    """Deployed primary-readout scores for evaluation-only telemetry.

    Mirrors bicyc_lebt.Appr.eval / _evaluate_raw_gate exactly:
      official branch when LEBT inactive or lebt_scope == 'train';
      LEBT raw+Ca gate otherwise, with optional early-task hybrid.
    Returns (scores, meta); scores is (batch, n_seen), higher is better.
    """
    lebt_active = bool(getattr(appr, "lebt_active", False))
    scope = str(getattr(appr, "lebt_scope", "full") or "full")
    if not torch.isfinite(means).all() or not torch.isfinite(invs).all():
        raise RuntimeError("non-finite Gaussian readout state in telemetry")
    if (not lebt_active) or scope == "train":
        if bool(getattr(appr, "is_normalization", True)):
            diff = (F.normalize(features.unsqueeze(1), p=2, dim=-1)
                    - F.normalize(means.unsqueeze(0), p=2, dim=-1))
        else:
            diff = features.unsqueeze(1) - means.unsqueeze(0)
        res = diff.unsqueeze(2) @ invs.unsqueeze(0)
        res = res @ diff.unsqueeze(3)
        dist = res.squeeze(2).squeeze(2)
        return -dist, {
            "readout_kind": "official_normalized_mahalanobis",
            "lebt_active": lebt_active, "lebt_scope": scope,
            "beta": None, "hybrid_tasks": 0, "hybrid_weight": None,
        }
    beta = float(os.environ.get("GLIA_ASG_PROT", 0.08) or 0.08)
    hybrid_tasks = int(os.environ.get("GLIA_EVAL_HYBRID_EARLY_TASKS", "0") or 0)
    hybrid_weight = float(os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0") or 1.0)
    ca = getattr(appr, "class_ca_states", None)
    if ca is None:
        raise RuntimeError("LEBT telemetry requires class_ca_states")
    ca = ca[:n_seen].detach().float()
    if not torch.isfinite(ca).all():
        raise RuntimeError("non-finite Ca state in telemetry")
    diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ invs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    dist = res.squeeze(2).squeeze(2).clamp_min(0)
    gate = ca_gate_telemetry(dist, ca, beta)
    scores = -(dist * gate)
    if hybrid_tasks > 0:
        offsets = list(getattr(appr, "task_offset", [0]))
        n_early = int(offsets[min(hybrid_tasks, len(offsets)) - 1])
        n_early = min(n_early, n_seen)
        if n_early > 0:
            feat_n = F.normalize(features, p=2, dim=-1)
            mean_n = F.normalize(means[:n_early], p=2, dim=-1)
            diff_n = feat_n.unsqueeze(1) - mean_n.unsqueeze(0)
            res_n = diff_n.unsqueeze(2) @ invs.unsqueeze(0)
            res_n = res_n @ diff_n.unsqueeze(3)
            dist_n = res_n.squeeze(2).squeeze(2).clamp_min(0)
            raw = (dist * gate)[:, :n_early]
            scores[:, :n_early] = -((1.0 - hybrid_weight) * raw + hybrid_weight * dist_n[:, :n_early])
        readout_kind = "lebt_raw_ca_hybrid"
    else:
        readout_kind = "lebt_raw_ca_gate"
    return scores, {
        "readout_kind": readout_kind,
        "lebt_active": lebt_active, "lebt_scope": scope,
        "beta": beta, "hybrid_tasks": hybrid_tasks,
        "hybrid_weight": hybrid_weight if hybrid_tasks > 0 else None,
    }


def _host_rss_mb():
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return float(line.split()[1]) / 1024.0
    except Exception:
        pass
    return None


def _cuda_mem_mb(device):
    try:
        if torch.cuda.is_available() and str(device).startswith("cuda"):
            return {
                "allocated_mb": float(torch.cuda.memory_allocated(device)) / 1024.0 ** 2,
                "max_allocated_mb": float(torch.cuda.max_memory_allocated(device)) / 1024.0 ** 2,
            }
    except Exception:
        pass
    return None


def validate_quadrature_config(variant: str, mode: str, N: int, S: int,
                               adaptation_strategy: str, run_seed_env: str,
                               iusm_env: str = "0"):
    """Fail-closed validation used by the H6 Appr constructor and unit tests."""
    variant = str(variant or "legacy").strip()
    mode = str(mode or "off").strip()
    if mode not in MODES:
        raise RuntimeError(f"unknown quadrature_state_mode {mode!r}")
    if variant in VARIANT_TO_MODE:
        if mode != VARIANT_TO_MODE[variant]:
            raise RuntimeError(
                f"variant {variant} requires quadrature_state_mode={VARIANT_TO_MODE[variant]!r}, got {mode!r}")
    elif mode != "off":
        raise RuntimeError(
            f"quadrature_state_mode={mode!r} is only valid for variants PGQ/QMC-GC, got {variant!r}")
    if mode == "off":
        return None
    if str(iusm_env) == "1":
        raise RuntimeError("PGQ/QMC-GC do not support IUSM checkpoint resume (fail closed)")
    if adaptation_strategy not in ("full", "diag"):
        raise RuntimeError(
            f"PGQ/QMC-GC require adaptation_strategy in ('full','diag'), got {adaptation_strategy!r}")
    seed_txt = str(run_seed_env or "").strip()
    if not seed_txt:
        raise RuntimeError("PGQ/QMC-GC require GLIA_H6_RUN_SEED (run seed) to be set")
    try:
        run_seed = int(seed_txt)
    except ValueError:
        raise RuntimeError(f"GLIA_H6_RUN_SEED is not an integer: {seed_txt!r}")
    if int(N) < 2 or int(S) < 1:
        raise RuntimeError(f"invalid quadrature size N={N}, S={S}")
    return {"variant": variant, "mode": mode, "N": int(N), "S": int(S), "run_seed": run_seed}


class QuadratureState:
    """Per-run quadrature state for PGQ (persistent) or QMC-GC (control)."""

    def __init__(self, mode: str, N: int, S: int, run_seed: int, device,
                 diag_path: str = "", eval_diag_path: str = ""):
        if mode not in ("persistent", "qmc_gaussian_closure"):
            raise ValueError(f"unsupported quadrature mode {mode!r}")
        self.mode = str(mode)
        self.N = int(N)
        self.S = int(S)
        self.run_seed = int(run_seed)
        self.device = device
        self.diag_path = str(diag_path or "")
        self.eval_diag_path = str(eval_diag_path or "")
        self.seed = derive_quadrature_seed(self.run_seed, self.S)
        self.Z, self.design_meta = make_quadrature_design(self.N, self.S, self.seed)
        self._Z_cache = {}
        self.clouds = {}          # c -> CPU float32 (N,S) ONLY for persistent mode
        self.cloud_hashes = {}    # c -> last cloud/mapped cloud sha256 (diagnostic)
        self.birth_task = {}
        self.last_meta = {}
        self._eval_calls = {}

    # ------------------------------------------------------------------ helpers
    def _Z_on(self, device):
        key = str(device)
        if key not in self._Z_cache:
            self._Z_cache[key] = self.Z.to(device=device, dtype=torch.float32)
        return self._Z_cache[key]

    def cloud_from_gaussian(self, mu: torch.Tensor, cov: torch.Tensor):
        """Return (X_on_device, meta) for X = mu + Z L^T with existing safe-Cholesky."""
        mu_f = mu.detach().float()
        cov_f = cov.detach().float()
        if not torch.isfinite(mu_f).all() or not torch.isfinite(cov_f).all():
            raise RuntimeError("non-finite Gaussian state in cloud_from_gaussian")
        L, jitter, fallback = safe_cholesky_pgq(cov_f)
        Z = self._Z_on(mu_f.device)
        with torch.no_grad():
            X = mu_f.unsqueeze(0) + Z @ L.t()
        if not torch.isfinite(X).all():
            raise RuntimeError("non-finite quadrature cloud generated")
        meta = {
            "jitter": float(jitter),
            "fallback": bool(fallback),
            "cloud_hash": tensor_sha256(X),
        }
        return X, meta

    def on_birth(self, c: int, mu: torch.Tensor, cov: torch.Tensor, task: int):
        """Initialise class c at birth from its stored Gaussian (both modes identical)."""
        c = int(c)
        X, meta = self.cloud_from_gaussian(mu, cov)
        h = meta["cloud_hash"]
        if self.mode == "persistent":
            self.clouds[c] = X.detach().to("cpu", dtype=torch.float32).clone()
            self.cloud_hashes[c] = h
            self.birth_task[c] = int(task)
        else:
            # QMC-GC discards the cloud; keep hash/meta for diagnostics only.
            self.cloud_hashes[c] = h
            self.birth_task[c] = int(task)
        # Empirical moment parity of the generated cloud vs the target Gaussian.
        with torch.no_grad():
            mu_emp = X.mean(0)
            cov_emp = torch.cov(X.t())
            meta.update({
                "class": c,
                "task": int(task),
                "mean_err_norm": float((mu_emp - mu.detach().float()).norm()
                                       / max(float(mu.detach().float().norm()), 1e-12)),
                "cov_fro_err": float((cov_emp - cov.detach().float()).norm()
                                     / max(float(cov.detach().float().norm()), 1e-12)),
            })
        self.last_meta[c] = meta
        return meta

    def map_class(self, c: int, mu: torch.Tensor, cov: torch.Tensor, A_g, device):
        """Transport class c through A_g using PGQ cloud or QMC-GC regeneration.

        Returns (samples_new_on_device, meta).  Caller must be inside no_grad or
        this method's internal no_grad still prevents any graph construction.
        """
        c = int(c)
        if self.mode == "persistent":
            X = self.clouds.get(c)
            if X is None:
                raise RuntimeError(
                    f"PGQ persistent cloud missing for class {c} (unsupported resume or init bug)")
            in_hash = self.cloud_hashes.get(c)
            Xd = X.to(device=device, dtype=torch.float32)
            with torch.no_grad():
                Y = A_g(Xd)
            Y = Y.detach().float()
            if not torch.isfinite(Y).all():
                raise RuntimeError(f"non-finite mapped quadrature cloud for class {c}")
            Y_cpu = Y.to("cpu", dtype=torch.float32).clone()
            h = tensor_sha256(Y_cpu)
            self.clouds[c] = Y_cpu
            self.cloud_hashes[c] = h
            meta = {"mode": self.mode, "input_hash": in_hash, "mapped_hash": h,
                    "jitter": 0.0, "fallback": False}
            self.last_meta[c] = meta
            return Y, meta
        # matched QMC-GC control: regenerate from stored Gaussian, map, discard
        Xd, meta = self.cloud_from_gaussian(mu, cov)
        with torch.no_grad():
            Y = A_g(Xd)
        Y = Y.detach().float()
        if not torch.isfinite(Y).all():
            raise RuntimeError(f"non-finite mapped quadrature cloud for class {c}")
        h = tensor_sha256(Y)
        meta = dict(meta)
        meta.update({"mode": self.mode, "mapped_hash": h, "input_hash": meta.get("cloud_hash")})
        self.cloud_hashes[c] = h
        self.last_meta[c] = meta
        return Y, meta

    def state_sha256(self) -> str:
        """Hash of the persistent clouds (PGQ) or last mapped cloud hashes (QMC-GC)."""
        if self.mode == "persistent":
            h = hashlib.sha256()
            for c in sorted(self.clouds.keys()):
                h.update(str(int(c)).encode("ascii"))
                h.update(self.clouds[c].detach().to("cpu", dtype=torch.float32).contiguous()
                         .numpy().tobytes())
            return h.hexdigest()
        h = hashlib.sha256()
        for c in sorted(self.cloud_hashes.keys()):
            h.update(f"{int(c)}:{self.cloud_hashes[c]}\n".encode("ascii"))
        return h.hexdigest()

    def record_task(self, t: int, phase: str, extra: dict | None = None):
        """Append one JSONL diagnostic record (append-only; no-op if path unset)."""
        rec = {
            "mode": self.mode,
            "task": int(t),
            "phase": str(phase),
            "quadrature_seed": int(self.seed),
            "run_seed": int(self.run_seed),
            "N": int(self.N),
            "S": int(self.S),
            "dtype": "float32",
            "Z_sha256": self.design_meta["sha256"],
            "Z_mean_absmax": self.design_meta["mean_absmax"],
            "Z_cov_fro_dev": self.design_meta["cov_fro_dev"],
            "cloud_count": (len(self.clouds) if self.mode == "persistent"
                            else len(self.cloud_hashes)),
            "state_sha256": self.state_sha256(),
            "class_hashes": {str(c): self.cloud_hashes[c] for c in sorted(self.cloud_hashes)},
            "host_rss_mb": _host_rss_mb(),
            "cuda_memory": _cuda_mem_mb(self.device),
            "timestamp": time.time(),
        }
        if extra:
            rec.update(extra)
        if self.diag_path:
            try:
                d = os.path.dirname(os.path.abspath(self.diag_path))
                if d:
                    os.makedirs(d, exist_ok=True)
                with open(self.diag_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
            except Exception as exc:
                print(f"[pgq-diag] append failed: {exc!r}", flush=True)
        return rec

    # ------------------------------------------------------ eval-only telemetry
    def maybe_record_eval_telemetry(self, appr, t, val_loader, force_split: str | None = None):
        """Aggregate old-class margins / accuracies / old-vs-new confusion (eval only)."""
        if not getattr(appr, "_pgq_stage_eval_active", False):
            return None
        # task_offset starts as [0] and is appended once per trained task;
        # main_incremental evaluates task u AFTER training task t, so the
        # current trained-task index is len(task_offset)-2 (not -1).
        stage = max(0, len(getattr(appr, "task_offset", [0])) - 2)
        key = (int(stage), int(t))
        if force_split is None:
            cnt = int(self._eval_calls.get(key, 0)) + 1
            self._eval_calls[key] = cnt
            # main_incremental stage loop calls eval(u, trn_loader_copy) first and
            # eval(u, tst_loader[u]) second; record the test call only.
            if cnt != 2:
                return None
            split = "test"
        else:
            split = str(force_split)
        rec = self._collect_eval_telemetry(appr, int(t), stage, val_loader, split)
        if self.eval_diag_path:
            try:
                d = os.path.dirname(os.path.abspath(self.eval_diag_path))
                if d:
                    os.makedirs(d, exist_ok=True)
                with open(self.eval_diag_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
            except Exception as exc:
                print(f"[pgq-eval-diag] append failed: {exc!r}", flush=True)
        return rec

    @torch.no_grad()
    def _collect_eval_telemetry(self, appr, t: int, stage: int, val_loader, split: str):
        means = appr.means.detach().float()
        invs = appr.covs_inverted.detach().float()
        n_seen = int(means.shape[0])
        n_old_stage = int(appr.task_offset[stage]) if stage >= 0 else 0
        counts = np.zeros(n_seen, dtype=np.int64)
        correct = np.zeros(n_seen, dtype=np.int64)
        margins_by_class = [[] for _ in range(n_seen)]
        old_all_correct = 0
        old_count = 0
        old_old_correct = 0
        new_all_correct = 0
        new_count = 0
        total_correct = 0
        total_count = 0
        conf_old_new = np.zeros((2, 2), dtype=np.int64)  # [true_is_old, pred_is_old]
        pred_hash = hashlib.sha256()
        score_meta = {}
        for images, target in val_loader:
            images = images.to(appr.device, non_blocking=True)
            target = target.long().to(appr.device)
            features = appr.model(images)
            scores, score_meta = telemetry_scores(appr, features, means, invs, n_seen)
            pred = scores.argmax(dim=1)
            pred_hash.update(pred.detach().cpu().numpy().astype(np.int32).tobytes())
            s_y = scores.gather(1, target.unsqueeze(1)).squeeze(1)
            masked = scores.clone()
            masked.scatter_(1, target.unsqueeze(1), float("-inf"))
            margin = (s_y - masked.max(dim=1).values).detach().cpu().numpy()
            y_np = target.detach().cpu().numpy()
            p_np = pred.detach().cpu().numpy()
            hit = (p_np == y_np)
            total_correct += int(hit.sum())
            total_count += int(len(y_np))
            for i in range(len(y_np)):
                c = int(y_np[i])
                if 0 <= c < n_seen:
                    counts[c] += 1
                    correct[c] += int(hit[i])
                    margins_by_class[c].append(float(margin[i]))
            old_mask = y_np < n_old_stage
            if old_mask.any():
                old_all_correct += int(hit[old_mask].sum())
                old_count += int(old_mask.sum())
                if n_old_stage > 0:
                    # Restricted-prototype diagnostic: same primary readout formula,
                    # but competition limited to old classes only.
                    old_scores, _ = telemetry_scores(
                        appr, features, means[:n_old_stage], invs[:n_old_stage], n_old_stage)
                    pred_old = old_scores.argmax(dim=1).detach().cpu().numpy()
                    old_old_correct += int((pred_old[old_mask] == y_np[old_mask]).sum())
            new_mask = ~old_mask
            if new_mask.any():
                new_all_correct += int(hit[new_mask].sum())
                new_count += int(new_mask.sum())
            true_old = old_mask
            pred_old_flag = p_np < n_old_stage
            for ti in (0, 1):
                tm = (true_old.astype(int) == ti)
                if tm.any():
                    for pi in (0, 1):
                        pm = (pred_old_flag.astype(int) == pi)
                        conf_old_new[ti, pi] += int(np.logical_and(tm, pm).sum())
        per_class = {}
        for c in range(n_seen):
            if counts[c] > 0:
                arr = np.asarray(margins_by_class[c], dtype=np.float64)
                per_class[str(c)] = {
                    "count": int(counts[c]),
                    "correct": int(correct[c]),
                    "margin_mean": float(arr.mean()),
                    "margin_median": float(np.median(arr)),
                }
        return {
            "mode": self.mode,
            "stage": int(stage),
            "eval_task": int(t),
            "split": split,
            "pred_sha256": pred_hash.hexdigest(),
            **score_meta,
            "n_seen": n_seen,
            "n_old_stage": n_old_stage,
            "n_samples": int(total_count),
            "all_seen_acc": float(total_correct / max(total_count, 1)),
            "old_query_all_proto_acc": (float(old_all_correct / old_count) if old_count else None),
            "old_query_old_proto_acc": (float(old_old_correct / old_count) if (old_count and n_old_stage) else None),
            "new_query_all_proto_acc": (float(new_all_correct / new_count) if new_count else None),
            "old_count": int(old_count),
            "new_count": int(new_count),
            "old_vs_new_confusion": {
                "true_old_pred_old": int(conf_old_new[0, 0]),
                "true_old_pred_new": int(conf_old_new[0, 1]),
                "true_new_pred_old": int(conf_old_new[1, 0]),
                "true_new_pred_new": int(conf_old_new[1, 1]),
            },
            "per_class": per_class,
            "Z_sha256": self.design_meta["sha256"],
            "quadrature_seed": int(self.seed),
            "timestamp": time.time(),
        }


# ============================================================================
# C038 RACE: Residual-Augmented Closure for Gaussian transport (state only)
#
# Post-training state-estimation helpers.  None of these functions touches
# any learned parameter, optimizer, loss, RNG or persistent state; the target
# residual is measured on the CURRENT training features only, once per
# adaptation boundary, under no-grad.  Diagnostics are returned as compact
# scalars and never read by the algorithm.
# ============================================================================

@torch.no_grad()
def collect_boundary_residual(appr, adapter, trn_loader):
    """Collect ``R = adapter(old_model(x)) - model(x)`` once per boundary.

    Iterates the complete current training dataset in deterministic order
    (``shuffle=False, drop_last=False``, same batch size / workers).  The raw
    (unwrapped) adapter must already be in eval mode; ``model`` and
    ``old_model`` are the frozen inference maps used to train it.  Returns
    ``(R, stats)`` with ``R`` of shape ``[M, S]`` (float32) and compact scalar
    statistics.  Fails closed on missing old_model, training-mode adapter,
    wrong shapes, non-finite residuals or incomplete dataset coverage.
    """
    if getattr(appr, "old_model", None) is None:
        raise RuntimeError("RACE requires the boundary old_model")
    if bool(getattr(adapter, "training", False)):
        raise RuntimeError("RACE requires the raw adapter in eval mode")
    dataset = trn_loader.dataset
    loader = torch.utils.data.DataLoader(
        dataset,
        batch_size=trn_loader.batch_size,
        num_workers=trn_loader.num_workers,
        shuffle=False,
        drop_last=False,
    )
    residual_parts = []
    sum_squared = 0.0
    sum_abs = 0.0
    count = 0
    for images, _targets in loader:
        images = images.to(appr.device, non_blocking=True)
        z_old = appr.old_model(images).detach()
        z_new = appr.model(images).detach()
        mapped = adapter(z_old).detach()
        residual = mapped - z_new
        if residual.ndim != 2 or residual.shape[1] != appr.S:
            raise RuntimeError("RACE residual must be [B,S]")
        if not torch.isfinite(residual).all():
            raise FloatingPointError("non-finite RACE boundary residual")
        residual_parts.append(residual.float())
        sum_squared += float(residual.float().pow(2).sum())
        sum_abs += float(residual.float().abs().sum())
        count += int(residual.shape[0])
    if count != len(dataset) or count <= 1:
        raise RuntimeError("RACE requires every current training sample exactly once and M>1")
    R = torch.cat(residual_parts, dim=0)
    if R.shape != (count, appr.S):
        raise RuntimeError("RACE concatenated residual shape mismatch")
    stats = {
        "c038_race_boundary_samples": int(count),
        "c038_race_boundary_residual_rms": (sum_squared / float(count * appr.S)) ** 0.5,
        "c038_race_boundary_residual_norm": sum_squared ** 0.5,
        "c038_race_boundary_residual_absmean": sum_abs / float(count * appr.S),
    }
    return R, stats


@torch.no_grad()
def compute_residual_closure(R, top_k=8, beta=0.5):
    """Residual mean and retained-trace-preserving covariance augmentation.

    With float64 residual covariance ``Sigma_R = U diag(v) U^T`` (descending),
    top ``r = min(top_k, D)`` retained eigenvalues ``v`` and mean ``bar_v``:
    ``a_j = max(0, 1 + beta*(v_j/bar_v - 1))``, ``Z = sum(a*v)``,
    ``w_j = a_j * bar_v * r / Z`` and ``Sigma_aug = U_r diag(w*v) U_r^T``
    (no 1/r factor).  Therefore ``sum(w*v) = sum(v) = trace_R =
    tr(Sigma_aug)`` and ``Sigma_aug`` is PSD.  Zero retained energy gives
    ``Sigma_aug = 0`` and ``zero_skip = 1``.  Full-D trace and tail trace are
    diagnostic-only scalars.  Fails closed on non-finite inputs or materially
    negative eigenvalues.
    """
    if R.ndim != 2 or R.shape[0] <= 1 or R.shape[1] < 1:
        raise ValueError("R must be [M,D] with M>1,D>0")
    if not torch.isfinite(R).all():
        raise FloatingPointError("non-finite residual")
    if top_k < 1 or beta < 0:
        raise ValueError("top_k>=1 and beta>=0 required")
    R64 = R.detach().to(dtype=torch.float64)
    r_bar = R64.mean(dim=0)
    centered = R64 - r_bar.unsqueeze(0)
    Sigma_R = (centered.t() @ centered) / float(R.shape[0] - 1)
    Sigma_R = 0.5 * (Sigma_R + Sigma_R.t())
    if not torch.isfinite(Sigma_R).all():
        raise FloatingPointError("non-finite residual covariance")
    eigvals, U = torch.linalg.eigh(Sigma_R)
    if not (torch.isfinite(eigvals).all() and torch.isfinite(U).all()):
        raise FloatingPointError("non-finite residual eigendecomposition")
    eigvals = torch.flip(eigvals, dims=[0])
    U = torch.flip(U, dims=[1])
    lambda_max = float(eigvals[0])
    negative_min = float(eigvals[-1])
    if negative_min < -1e-10 * max(1.0, abs(lambda_max)):
        raise FloatingPointError("materially negative residual eigenvalue")
    r = min(int(top_k), int(R.shape[1]))
    v = eigvals[:r].clamp_min(0.0)
    U_r = U[:, :r]
    trace_R = float(v.sum())  # retained top-r trace
    trace_full = float(eigvals.clamp_min(0.0).sum())  # diagnostic only
    tail_trace = trace_full - trace_R  # diagnostic only
    bar_v = trace_R / float(r)
    zero_skip = int(bar_v <= 1e-12)
    if zero_skip:
        Sigma_aug = torch.zeros_like(Sigma_R)
        w = torch.ones_like(v)
        normalization = 0.0
    else:
        a = (1.0 + float(beta) * (v / bar_v - 1.0)).clamp_min(0.0)
        normalization = float((a * v).sum())
        if normalization <= 1e-20:
            raise FloatingPointError("invalid residual gain normalization")
        w = a * (bar_v * float(r) / normalization)
        Sigma_aug = (U_r * (w * v).unsqueeze(0)) @ U_r.t()
        Sigma_aug = 0.5 * (Sigma_aug + Sigma_aug.t())
    if not torch.isfinite(Sigma_aug).all():
        raise FloatingPointError("non-finite residual augmentation")
    trace_aug = float(torch.diagonal(Sigma_aug).sum())
    if abs(trace_aug - trace_R) > 1e-6 * max(1.0, trace_R):
        raise FloatingPointError("RACE residual trace was not conserved")
    return {
        "r_bar": r_bar,
        "Sigma_R": Sigma_R,
        "Sigma_aug": Sigma_aug,
        "weights": w,
        "stats": {
            "c038_race_zero_skip": int(zero_skip),
            "c038_race_residual_trace": trace_R,
            "c038_race_residual_trace_full": trace_full,
            "c038_race_residual_tail_trace": tail_trace,
            "c038_race_augmented_trace": trace_aug,
            "c038_race_svd_eig_min": float(v[-1]),
            "c038_race_svd_eig_max": float(v[0]),
            "c038_race_svd_rank": int(r),
            "c038_race_gain_normalization": normalization,
        },
    }


@torch.no_grad()
def apply_race_moments(mu_Q, Sigma_Q, r_bar, Sigma_aug,
                       mean_gain=0.25, gamma=0.05):
    """Apply RACE to QMC-GC moments: mu* = mu_Q + g*r_bar, Sigma_RACE = Sigma_Q + gamma*Sigma_aug.

    Returns ``(mu_star, Sigma_race, stats)``.  ``Sigma_Q`` itself is never
    mutated and remains the routed ``covs_raw`` value; casts follow the stored
    moment dtype/device.  Fails closed on shape mismatches or non-finite values.
    """
    if mu_Q.ndim != 1 or Sigma_Q.shape != (mu_Q.shape[0], mu_Q.shape[0]):
        raise ValueError("invalid QMC moment shapes")
    if r_bar.shape != mu_Q.shape or Sigma_aug.shape != Sigma_Q.shape:
        raise ValueError("RACE residual/QMC shape mismatch")
    if not (torch.isfinite(mu_Q).all() and torch.isfinite(Sigma_Q).all()
            and torch.isfinite(r_bar).all() and torch.isfinite(Sigma_aug).all()):
        raise FloatingPointError("non-finite RACE moments")
    mu_star = mu_Q + float(mean_gain) * r_bar.to(device=mu_Q.device, dtype=mu_Q.dtype)
    Sigma_race = Sigma_Q + float(gamma) * Sigma_aug.to(device=Sigma_Q.device, dtype=Sigma_Q.dtype)
    Sigma_race = 0.5 * (Sigma_race + Sigma_race.t())
    if not (torch.isfinite(mu_star).all() and torch.isfinite(Sigma_race).all()):
        raise FloatingPointError("non-finite corrected RACE moments")
    mean_shift = float((mu_star - mu_Q).norm())
    cov_shift = float((Sigma_race - Sigma_Q).abs().max())
    trace_q = float(torch.diagonal(Sigma_Q).sum())
    trace_aug = float(torch.diagonal(Sigma_aug).sum())
    return mu_star, Sigma_race, {
        "c038_race_mean_shift": mean_shift,
        "c038_race_cov_absmax": cov_shift,
        "c038_race_mean_changed": int(mean_shift > 0.0),
        "c038_race_cov_changed": int(cov_shift > 0.0),
        # trace_aug == trace_R by construction, so this equals the retained residual ratio.
        "c038_race_residual_trace_to_qmc": trace_aug / max(trace_q, 1e-12),
        "c038_race_augmented_trace_to_qmc": (float(gamma) * trace_aug) / max(trace_q, 1e-12),
    }


def aggregate_race(records):
    """Aggregate per-class RACE records into one compact boundary adapt record."""
    if not records:
        return {}

    def total(key):
        return int(sum(int(r.get(key, 0)) for r in records))

    def mean(key):
        return float(sum(float(r.get(key, 0.0)) for r in records) / len(records))

    return {
        "c038_race_applied_count": total("c038_race_applied"),
        "c038_race_nonzero_count": int(len(records) - total("c038_race_zero_skip")),
        "c038_race_mean_changed_count": total("c038_race_mean_changed"),
        "c038_race_cov_changed_count": total("c038_race_cov_changed"),
        "c038_race_finite_after_count": total("c038_race_finite_after"),
        "c038_race_zero_skip_count": total("c038_race_zero_skip"),
        "c038_race_residual_trace_to_qmc_mean": mean("c038_race_residual_trace_to_qmc"),
        "c038_race_augmented_trace_to_qmc_mean": mean("c038_race_augmented_trace_to_qmc"),
        "c038_race_mean_shift_absmax": max(float(r.get("c038_race_mean_shift", 0.0)) for r in records),
        "c038_race_svd_eig_min": min(float(r.get("c038_race_svd_eig_min", 0.0)) for r in records),
        "c038_race_svd_eig_max": max(float(r.get("c038_race_svd_eig_max", 0.0)) for r in records),
        "c038_race_boundary_residual_norm": float(records[0].get("c038_race_boundary_residual_norm", 0.0)),
        "c038_race_boundary_samples": int(records[0].get("c038_race_boundary_samples", 0)),
        "c038_race_per_class": records,
    }
