"""H6 Plasticity Sidecar v2 (H6-PS) — official L2-normalized Bayes readout.

Task-local raw-image encoders provide a bounded, class-gated residual on the
official Bayes logits ``ell_H = -dist_official`` computed in
``bicyc.Appr.eval``.  All Gaussian gate thresholds and the H6 score scale are
calibrated in the exact official distance geometry (no Ca factor, no raw-gate
distance).  No replay, old-task image access, or task-ID inference.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import random
import tempfile
from contextlib import contextmanager
from typing import Dict, List, Optional, Sequence, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

SCHEMA_VERSION = 2
EMBED_DIM = 128
COS_SCALE = 10.0
SUPCON_TAU = 0.10
BETA_SC = 0.10
LAMBDA_PS = 0.5
N_DRAWS_PER_CLASS = 128
EPS = 1e-8
MAX_SIDECAR_PARAMS = 400_000


# ------------------------------------------------------------------ geometry
@torch.no_grad()
def official_distance(z: torch.Tensor, means: torch.Tensor,
                      covs_inverted: torch.Tensor,
                      is_normalization: bool) -> torch.Tensor:
    """Exact official Bayes distance matrix [B, n_classes].

    Mirrors bicyc.Appr.eval arithmetic verbatim (no clamp, no Ca factor):
      diff = T(z).unsqueeze(1) - T(means).unsqueeze(0)
      res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
      res = res @ diff.unsqueeze(3)
      dist = res.squeeze(2).squeeze(2)
    """
    z = z.detach().float()
    means = means.detach().float()
    covs_inverted = covs_inverted.detach().float()
    diff = (F.normalize(z.unsqueeze(1), p=2, dim=-1)
            - F.normalize(means.unsqueeze(0), p=2, dim=-1)) if is_normalization \
        else (z.unsqueeze(1) - means.unsqueeze(0))
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)


@contextmanager
def isolated_rng_state(seed: int):
    """Run Sidecar-only work under a private seed and restore all global RNG states.

    Snapshots Python ``random``, NumPy, CPU torch and every CUDA device RNG state,
    seeds them deterministically for the scoped work, and restores the captured
    states byte-for-byte on exit (never a global reseed shortcut).
    """
    s = int(seed)
    py_state = random.getstate()
    np_state = None
    try:
        import numpy as _np
        np_state = _np.random.get_state()
    except Exception:
        _np = None
    torch_cpu_state = torch.get_rng_state().clone()
    cuda_states = None
    cuda_current = None
    if torch.cuda.is_available():
        cuda_current = torch.cuda.current_device()
        cuda_states = [torch.cuda.get_rng_state(i).clone() for i in range(torch.cuda.device_count())]
    try:
        random.seed(s)
        if _np is not None:
            _np.random.seed(s % (2 ** 32))
        torch.manual_seed(s)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(s)
        yield
    finally:
        random.setstate(py_state)
        if _np is not None and np_state is not None:
            _np.random.set_state((np_state[0], np_state[1].copy(), *np_state[2:]))
        torch.set_rng_state(torch_cpu_state)
        if cuda_states is not None:
            for i, st in enumerate(cuda_states):
                torch.cuda.set_rng_state(st, i)
            torch.cuda.set_device(cuda_current)


def _loader_rng_objects(loaders):
    """Enumerate every explicit torch.Generator owned by loaders/samplers/datasets.

    Covers the independent ``sampler.generator`` (created when a DataLoader is
    given a prebuilt RandomSampler/BatchSampler, in which case ``loader.generator``
    is None), nested ``batch_sampler.sampler.generator`` and ``dataset.generator``.
    Only loader/sampler/dataset attributes are traversed; no data is touched.
    """
    found = []
    seen = set()
    stack = [ld for ld in loaders if ld is not None]
    attrs = ("generator", "sampler", "batch_sampler", "dataset", "data_source")
    while stack:
        obj = stack.pop()
        oid = id(obj)
        if oid in seen:
            continue
        seen.add(oid)
        if isinstance(obj, torch.Generator):
            found.append(obj)
            continue
        for attr in attrs:
            try:
                child = getattr(obj, attr, None)
            except Exception:
                continue
            if isinstance(child, torch.Generator):
                cid = id(child)
                if cid not in seen:
                    seen.add(cid)
                    found.append(child)
            elif child is not None and not isinstance(
                    child, (int, float, str, bytes, bool, tuple, list, dict)):
                stack.append(child)
    return found


@contextmanager
def _loader_rng_guard(loaders):
    """Snapshot/restore every explicit torch.Generator on loaders and samplers."""
    saved = [(gen, gen.get_state().clone()) for gen in _loader_rng_objects(loaders)]
    try:
        yield
    finally:
        for gen, state in saved:
            gen.set_state(state)


def _make_isolated_loader(loader, seed: int, role: str):
    """Build a private single-process loader over the same dataset.

    Sidecar work must NEVER iterate the shared H6 DataLoader: with
    ``persistent_workers=True`` an extra iteration advances worker-local RNG
    (changing next-task augmentation / sample draws) in ways that restoring
    parent-process RNG cannot undo.  The private loader mirrors the shared
    sampling order by *copying* the shared sampler generator's state (never
    advancing it), and runs with ``num_workers=0`` inside ``isolated_rng_state``
    so no persistent worker process is created or perturbed.
    """
    from torch.utils.data import DataLoader, RandomSampler, SequentialSampler

    dataset = loader.dataset
    orig_sampler = getattr(loader, "sampler", None)
    orig_bsampler = getattr(loader, "batch_sampler", None)
    batch_size = getattr(loader, "batch_size", None)
    if batch_size is None:
        batch_size = getattr(orig_bsampler, "batch_size", 1) or 1
    drop_last = getattr(orig_bsampler, "drop_last",
                        bool(getattr(loader, "drop_last", False)))
    priv_gen = torch.Generator()
    shared_gen = getattr(orig_sampler, "generator", None)
    if isinstance(shared_gen, torch.Generator) and shared_gen.device.type == "cpu":
        priv_gen.set_state(shared_gen.get_state().clone())
    else:
        priv_gen.manual_seed(int(seed) + (17 if role == "val" else 0))
    if isinstance(orig_sampler, SequentialSampler):
        priv_sampler = SequentialSampler(dataset)
    elif isinstance(orig_sampler, RandomSampler):
        priv_sampler = RandomSampler(
            dataset,
            replacement=bool(getattr(orig_sampler, "replacement", False)),
            num_samples=getattr(orig_sampler, "num_samples", None),
            generator=priv_gen,
        )
    else:
        # Unknown / custom sampler: do not iterate or consume it.  Sidecar uses
        # its own deterministic private order; upstream H6 order stays intact.
        priv_sampler = RandomSampler(dataset, generator=priv_gen)
    return DataLoader(
        dataset,
        batch_size=int(batch_size),
        sampler=priv_sampler,
        shuffle=False,
        drop_last=bool(drop_last),
        num_workers=0,
        pin_memory=bool(getattr(loader, "pin_memory", False)),
        collate_fn=getattr(loader, "collate_fn", None),
        persistent_workers=False,
    )


def _quantile(x: torch.Tensor, q: float) -> float:
    if x.numel() == 0:
        return float('nan')
    return float(torch.quantile(x.float().reshape(-1), q).item())


def _safe_sample_gaussian(mean: torch.Tensor, cov: torch.Tensor, n: int,
                          generator: torch.Generator) -> torch.Tensor:
    """Sample from stored raw-feature N(mean, cov) in fp32 with a local generator."""
    mean = mean.detach().float().cpu()
    cov = cov.detach().float().cpu()
    cov = 0.5 * (cov + cov.T)
    L = torch.linalg.cholesky(cov + 1e-6 * torch.eye(cov.shape[0]))
    eps = torch.randn((n, cov.shape[0]), generator=generator, dtype=torch.float32)
    return mean.unsqueeze(0) + eps @ L.T


def covariance_telemetry(covs: torch.Tensor,
                         covs_raw: Optional[torch.Tensor] = None) -> Dict:
    """Read-only eigenvalue/condition/effective-rank/finite/SPD diagnostics."""
    c = covs.detach().float().cpu()
    sym = 0.5 * (c + c.transpose(-1, -2))
    finite = bool(torch.isfinite(sym).all().item())
    per_class = []
    try:
        eigs = torch.linalg.eigvalsh(sym)
        spd = finite and bool((eigs > 0).all().item())
        eig_pos = eigs.clamp_min(0)
        for i in range(eig_pos.shape[0]):
            ev = eig_pos[i]
            s = float(ev.sum().item())
            p = (ev / s) if s > 0 else torch.zeros_like(ev)
            ent = float(-(p * p.clamp_min(1e-30).log()).sum().item())
            mn, mx = float(ev.min().item()), float(ev.max().item())
            per_class.append({
                "class_id": i, "eig_min": mn, "eig_max": mx,
                "condition_number": float(mx / max(mn, 1e-30)),
                "effective_rank": float(math.exp(ent)),
                "trace": s,
            })
    except Exception as exc:
        spd = False
        per_class = [{"class_id": i, "factorization_error": repr(exc)}
                     for i in range(sym.shape[0])]
    cond = [r.get("condition_number", float("nan")) for r in per_class]
    rank = [r.get("effective_rank", float("nan")) for r in per_class]
    out = {
        "finite": finite, "spd": spd,
        "cond_median": _quantile(torch.tensor(cond), 0.50) if cond else float("nan"),
        "cond_max": max(cond) if cond else float("nan"),
        "effective_rank_mean": sum(rank) / len(rank) if rank else float("nan"),
        "per_class": per_class,
    }
    if covs_raw is not None:
        cr = covs_raw.detach().float().cpu()
        try:
            raw_eigs = torch.linalg.eigvalsh(0.5 * (cr + cr.transpose(-1, -2))).clamp_min(0)
            out["raw_cond_median"] = _quantile(
                torch.tensor([float((r.max() / max(r.min(), 1e-30)).item()) for r in raw_eigs]), 0.50)
            out["raw_finite"] = bool(torch.isfinite(cr).all().item())
        except Exception as exc:
            out["raw_cond_median"] = float("nan")
            out["raw_factorization_error"] = repr(exc)
    return out


# ------------------------------------------------------------------- encoder
class _DSBlock(nn.Module):
    def __init__(self, in_ch: int, dw_ch: int, out_ch: int, stride: int = 1):
        super().__init__()
        self.dw = nn.Conv2d(in_ch, dw_ch, 3, stride=stride, padding=1,
                            groups=in_ch, bias=False)
        self.bn1 = nn.BatchNorm2d(dw_ch)
        self.pw = nn.Conv2d(dw_ch, out_ch, 1, bias=False)
        self.bn2 = nn.BatchNorm2d(out_ch)

    def forward(self, x):
        x = F.relu6(self.bn1(self.dw(x)))
        return F.relu6(self.bn2(self.pw(x)))


class TinySidecarCNN(nn.Module):
    """CIFAR-resolution depthwise-separable encoder -> L2-normalized 128-D embedding.

    Consumes raw images only; never references H6 model or H6 features.
    """
    def __init__(self, embed_dim: int = EMBED_DIM):
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv2d(3, 96, 3, stride=2, padding=1, bias=False),
            nn.BatchNorm2d(96),
            nn.ReLU6(),
        )
        self.blocks = nn.Sequential(
            _DSBlock(96, 96, 192, stride=1),
            _DSBlock(192, 192, 256, stride=2),
            _DSBlock(256, 256, 256, stride=1),
            _DSBlock(256, 256, 256, stride=2),
        )
        self.pool = nn.AdaptiveAvgPool2d((1, 1))
        self.head = nn.Linear(256, embed_dim)

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        x = self.stem(images)
        x = self.blocks(x)
        x = self.pool(x).flatten(1)
        return F.normalize(self.head(x), p=2, dim=-1)


def supcon_loss(emb: torch.Tensor, local_y: torch.Tensor, tau: float = SUPCON_TAU) -> torch.Tensor:
    h = F.normalize(emb, p=2, dim=-1)
    y = local_y.reshape(-1)
    same = (y.unsqueeze(0) == y.unsqueeze(1))
    eye = torch.eye(y.shape[0], device=y.device, dtype=torch.bool)
    pos = same & (~eye)
    anchors = pos.any(dim=1)
    if not bool(anchors.any().item()):
        return h.sum() * 0.0
    logits = (h @ h.T) / max(float(tau), EPS)
    logits = logits - logits.max(dim=1, keepdim=True).values.detach()
    log_prob = logits - torch.logsumexp(logits, dim=1, keepdim=True)
    pos_cnt = pos.float().sum(dim=1).clamp_min(1.0)
    anchor_loss = -(pos.float() * log_prob).sum(dim=1) / pos_cnt
    return anchor_loss[anchors].mean()


class TaskSidecar:
    """One task-local encoder + prototypes + margin calibration; frozen after finalization."""

    def __init__(self, embed_dim: int = EMBED_DIM, seed: Optional[int] = None):
        if seed is None:
            self.encoder = TinySidecarCNN(embed_dim)
        else:
            with isolated_rng_state(int(seed)):
                self.encoder = TinySidecarCNN(embed_dim)
        self.class_ids: List[int] = []
        self.prototypes: Optional[torch.Tensor] = None
        self.b: Optional[torch.Tensor] = None
        self.q: Optional[torch.Tensor] = None
        self.valid: Optional[torch.Tensor] = None
        self.frozen: bool = False
        self.train_meta: Dict = {}

    def parameter_count(self) -> int:
        return sum(p.numel() for p in self.encoder.parameters())

    def train_task(self, trn_loader, val_loader, class_ids: Sequence[int],
                   nepochs: int, seed: int, device: torch.device, lr: float = 0.01,
                   weight_decay: float = 5e-4):
        """Deterministic task-local training with full global + loader RNG isolation.

        Shared H6 loaders (including independent sampler.generator and persistent
        worker processes) are neither iterated nor advanced; private single-process
        loaders mirror their order under isolated_rng_state.
        """
        with isolated_rng_state(int(seed)), _loader_rng_guard((trn_loader, val_loader)):
            local_trn = _make_isolated_loader(trn_loader, int(seed), "trn")
            local_val = _make_isolated_loader(val_loader, int(seed), "val")
            self._train_task_body(local_trn, local_val, class_ids, nepochs,
                                  seed, device, lr, weight_decay)

    def _train_task_body(self, trn_loader, val_loader, class_ids: Sequence[int],
                         nepochs: int, seed: int, device: torch.device, lr: float = 0.01,
                         weight_decay: float = 5e-4):
        self.class_ids = [int(c) for c in class_ids]
        offset = self.class_ids[0]
        n_local = len(self.class_ids)
        self.encoder.to(device)
        self.encoder.train()
        proto_head = nn.Parameter(torch.randn(n_local, EMBED_DIM, device=device) * 0.01)
        optimizer = torch.optim.SGD(
            list(self.encoder.parameters()) + [proto_head],
            lr=lr, momentum=0.9, weight_decay=weight_decay)
        for _ in range(int(nepochs)):
            for images, targets in trn_loader:
                images = images.to(device, non_blocking=True)
                y = (targets.to(device, non_blocking=True).reshape(-1) - int(offset))
                if y.min() < 0 or y.max() >= n_local:
                    raise ValueError("local label out of range in sidecar training")
                h = self.encoder(images)
                logits = COS_SCALE * (h @ F.normalize(proto_head, p=2, dim=-1).T)
                loss = F.cross_entropy(logits, y) + BETA_SC * supcon_loss(h, y)
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
        self.encoder.eval()
        sums = torch.zeros((n_local, EMBED_DIM), device=device)
        cnts = torch.zeros(n_local, device=device)
        with torch.no_grad():
            for images, targets in trn_loader:
                h = self.encoder(images.to(device, non_blocking=True))
                y = targets.to(device, non_blocking=True).reshape(-1) - int(offset)
                for c in range(n_local):
                    m = y == c
                    if bool(m.any().item()):
                        sums[c] += h[m].sum(dim=0)
                        cnts[c] += float(m.sum().item())
        self.prototypes = F.normalize(sums / cnts.clamp_min(1.0).unsqueeze(1), p=2, dim=-1).detach().cpu()
        self._calibrate_margins(val_loader, offset, device)
        self.freeze()
        self.train_meta = {"nepochs": int(nepochs), "seed": int(seed), "lr": float(lr),
                           "weight_decay": float(weight_decay), "params": self.parameter_count(),
                           "isolated_loaders": True, "shared_loaders_iterated": 0}

    def _margins(self, h: torch.Tensor) -> torch.Tensor:
        sim = h @ self.prototypes.T
        best_other = torch.full_like(sim, -1e9)
        for c in range(sim.shape[1]):
            other = torch.cat([sim[:, :c], sim[:, c + 1:]], dim=1)
            best_other[:, c] = other.max(dim=1).values
        return sim - best_other

    def _calibrate_margins(self, val_loader, offset: int, device: torch.device):
        n_local = len(self.class_ids)
        pos_vals = [[] for _ in range(n_local)]
        neg_vals = [[] for _ in range(n_local)]
        with torch.no_grad():
            for images, targets in val_loader:
                h = self.encoder(images.to(device, non_blocking=True)).cpu()
                m = self._margins(h)
                y = targets.reshape(-1).cpu() - int(offset)
                for c in range(n_local):
                    sel = y == c
                    if bool(sel.any().item()):
                        pos_vals[c].append(m[sel, c])
                    if bool((~sel).any().item()):
                        neg_vals[c].append(m[~sel, c])
        self.b = torch.zeros(n_local)
        self.q = torch.zeros(n_local)
        self.valid = torch.zeros(n_local, dtype=torch.bool)
        for c in range(n_local):
            p = torch.cat(pos_vals[c]) if pos_vals[c] else torch.empty(0)
            ng = torch.cat(neg_vals[c]) if neg_vals[c] else torch.empty(0)
            b = _quantile(ng, 0.95)
            q = _quantile(p, 0.50)
            self.b[c] = b; self.q[c] = q
            self.valid[c] = (p.numel() > 0 and ng.numel() > 0
                             and math.isfinite(b) and math.isfinite(q)
                             and q > b + EPS)

    def residual(self, images: torch.Tensor, device: torch.device) -> torch.Tensor:
        """Returns (B, n_local) residual in [0,1]; zero for invalid classes."""
        if self.prototypes is None or not self.valid.any():
            return torch.zeros((images.shape[0], len(self.class_ids)), device=device)
        self.encoder.eval()
        with torch.no_grad():
            h = self.encoder(images.to(device, non_blocking=True)).cpu()
            m = self._margins(h)
            b = self.b.unsqueeze(0); q = self.q.unsqueeze(0)
            r = ((m - b) / (q - b + EPS)).clamp(0.0, 1.0)
            r = r * self.valid.float().unsqueeze(0)
        return r.to(device)

    def freeze(self):
        self.frozen = True
        self.encoder.eval()
        for p in self.encoder.parameters():
            p.requires_grad_(False)
        for b in self.encoder.buffers():
            b.requires_grad_(False)

    def payload(self) -> Dict:
        return {
            "encoder": {k: v.detach().cpu() for k, v in self.encoder.state_dict().items()},
            "class_ids": list(self.class_ids),
            "prototypes": self.prototypes,
            "b": self.b, "q": self.q, "valid": self.valid,
            "train_meta": dict(self.train_meta),
        }

    def load_payload(self, payload: Dict, device: torch.device):
        self.encoder.load_state_dict(payload["encoder"])
        self.class_ids = [int(c) for c in payload["class_ids"]]
        self.prototypes = payload["prototypes"].detach().cpu()
        self.b = payload["b"].detach().cpu()
        self.q = payload["q"].detach().cpu()
        self.valid = payload["valid"].detach().bool().cpu()
        self.train_meta = dict(payload.get("train_meta") or {})
        self.freeze()
        self.encoder.to(device)


# ---------------------------------------------------------------------- bank
class SidecarBank:
    """v2 task-ID-free inference bank calibrated in official Bayes geometry."""

    def __init__(self, run_dir: str, run_seed: int = 0, device: Optional[torch.device] = None,
                 lambda_ps: float = LAMBDA_PS, is_normalization: bool = True):
        rd = str(run_dir or "").strip()
        if not rd:
            raise RuntimeError("H6-PS requires GLIA_FSCCL61_RUN_DIR")
        self.run_dir = rd
        self.out_dir = os.path.join(rd, "h6_ps")
        self.run_seed = int(run_seed)
        self.device = device or torch.device("cpu")
        self.lambda_ps = float(lambda_ps)
        self.is_normalization = bool(is_normalization)
        self.sidecars: List[TaskSidecar] = []
        self.gate_state: Dict[frozenset, Dict] = {}
        os.makedirs(self.out_dir, exist_ok=True)

    @staticmethod
    def _key(class_ids: Sequence[int]) -> frozenset:
        return frozenset(int(c) for c in class_ids)

    def add_sidecar(self, sidecar: TaskSidecar):
        if not sidecar.frozen:
            raise RuntimeError("sidecar must be frozen before registration")
        key = self._key(sidecar.class_ids)
        if any(self._key(s.class_ids) == key for s in self.sidecars):
            raise RuntimeError("duplicate sidecar class set")
        self.sidecars.append(sidecar)

    def recalibrate_official(self, means: torch.Tensor, covs_inverted: torch.Tensor,
                             seen_classes: int, task_index: int = -1,
                             covs: Optional[torch.Tensor] = None,
                             covs_raw: Optional[torch.Tensor] = None,
                             task_offset: Optional[Sequence[int]] = None):
        """Recompute official-geometry alpha, per-class gamma_c and A_t.

        Samples from stored H6 class covariance ``covs`` (raw feature space, with
        sampling-only 1e-6 Cholesky jitter) and scores with official precision
        ``covs_inverted``.  Missing ``covs`` fails closed; never falls back to
        precision as a sampling covariance.  Never alters sidecar weights,
        buffers, prototypes or margin calibration.
        """
        mu = means.detach().float().cpu()
        precision = covs_inverted.detach().float().cpu()
        n = min(int(seen_classes), mu.shape[0])
        mu, precision = mu[:n], precision[:n]
        sample_covs = None if covs is None else covs.detach().float().cpu()[:n]
        spectrum = covariance_telemetry(sample_covs, covs_raw) if sample_covs is not None else None
        finite_state = bool(torch.isfinite(mu).all().item() and torch.isfinite(precision).all().item())
        if sample_covs is not None:
            finite_state = finite_state and bool(torch.isfinite(sample_covs).all().item())
        for sidecar in self.sidecars:
            owned = set(int(c) for c in sidecar.class_ids)
            non_owned = [j for j in range(n) if j not in owned]
            key = self._key(sidecar.class_ids)
            if not non_owned:
                self.gate_state[key] = {
                    "schema_version": SCHEMA_VERSION, "alpha": 0.0,
                    "gamma_by_class": {str(c): 1.0 for c in sorted(owned)},
                    "valid_by_class": {str(c): True for c in sorted(owned)},
                    "A": 1.0, "valid": True, "reason": "no_non_owned_classes",
                    "task_index": int(task_index), "seen_classes": int(n),
                }
                continue
            if sample_covs is None:
                self.gate_state[key] = {
                    "schema_version": SCHEMA_VERSION, "alpha": 0.0,
                    "gamma_by_class": {str(c): 1.0 for c in sorted(owned)},
                    "valid_by_class": {str(c): False for c in sorted(owned)},
                    "A": 0.0, "valid": False,
                    "reason": "missing_sample_covs_fail_closed",
                    "task_index": int(task_index), "seen_classes": int(n),
                }
                continue
            if not finite_state or (spectrum is not None and not spectrum["spd"]):
                self.gate_state[key] = {
                    "schema_version": SCHEMA_VERSION, "alpha": 0.0,
                    "gamma_by_class": {str(c): 1.0 for c in sorted(owned)},
                    "valid_by_class": {str(c): False for c in sorted(owned)},
                    "A": 0.0, "valid": False,
                    "reason": "non_finite_or_non_spd_official_state",
                    "task_index": int(task_index), "seen_classes": int(n),
                    "covariance_telemetry": spectrum,
                }
                continue
            gen = torch.Generator().manual_seed(
                self.run_seed ^ (len(self.sidecars) * 1000003) ^ (min(owned) + 1) * 9176)
            null_u = []
            owned_u_by_class: Dict[int, List[torch.Tensor]] = {c: [] for c in owned if c < n}
            spread = []
            null_dist_q = []
            owned_dist_q = []
            try:
                for j in range(n):
                    zs = _safe_sample_gaussian(mu[j], sample_covs[j], N_DRAWS_PER_CLASS, gen)
                    dist = official_distance(zs, mu, precision, self.is_normalization)
                    u = dist[:, non_owned].min(dim=1).values
                    if j in non_owned:
                        null_u.append(u)
                        null_dist_q.append(_quantile(dist[:, j], 0.99))
                    elif j in owned_u_by_class:
                        owned_u_by_class[j].append(u)
                        owned_dist_q.append(_quantile(dist[:, j], 0.50))
                        ell_H = -dist
                        q90 = torch.quantile(ell_H, 0.90, dim=0)
                        q10 = torch.quantile(ell_H, 0.10, dim=0)
                        spread.append(torch.median(q90 - q10))
            except Exception as exc:
                self.gate_state[key] = {
                    "schema_version": SCHEMA_VERSION, "alpha": 0.0,
                    "gamma_by_class": {str(c): 1.0 for c in sorted(owned)},
                    "valid_by_class": {str(c): False for c in sorted(owned)},
                    "A": 0.0, "valid": False,
                    "reason": "official_calibration_factorization_failed:" + repr(exc),
                    "task_index": int(task_index), "seen_classes": int(n),
                    "covariance_telemetry": spectrum,
                }
                continue
            null_all = torch.cat(null_u) if null_u else torch.empty(0)
            alpha = _quantile(null_all, 0.99)
            A = float(torch.stack(spread).median().item()) if spread else float('nan')
            scale_ok = math.isfinite(A) and A > EPS
            gamma_by_class: Dict[int, float] = {}
            valid_by_class: Dict[int, bool] = {}
            owned_open_frac: Dict[int, float] = {}
            for c in sorted(owned_u_by_class):
                if not owned_u_by_class[c]:
                    gamma = float('nan'); valid = False; open_frac = 0.0
                else:
                    uc = torch.cat(owned_u_by_class[c])
                    gamma = _quantile(uc, 0.50)
                    valid = bool(scale_ok and math.isfinite(alpha) and math.isfinite(gamma)
                                 and gamma > alpha + EPS)
                    open_frac = float((uc >= alpha).float().mean().item()) if math.isfinite(alpha) else 0.0
                gamma_by_class[c] = gamma if math.isfinite(gamma) else 1.0
                valid_by_class[c] = valid
                owned_open_frac[c] = open_frac
            null_open_frac = float((null_all > alpha).float().mean().item()) if math.isfinite(alpha) else 0.0
            self.gate_state[key] = {
                "schema_version": SCHEMA_VERSION,
                "alpha": alpha if math.isfinite(alpha) else 0.0,
                "gamma_by_class": {str(c): v for c, v in gamma_by_class.items()},
                "valid_by_class": {str(c): v for c, v in valid_by_class.items()},
                "A": A if scale_ok else 0.0,
                "valid": bool(scale_ok and any(valid_by_class.values())),
                "reason": None if (scale_ok and any(valid_by_class.values())) else "invalid_official_gate_or_scale",
                "task_index": int(task_index), "seen_classes": int(n),
                "null_false_open_frac": null_open_frac,
                "owned_open_frac_by_class": {str(c): v for c, v in owned_open_frac.items()},
                "null_dist_q99": _quantile(torch.tensor(null_dist_q), 0.99) if null_dist_q else float('nan'),
                "owned_dist_q50": _quantile(torch.tensor(owned_dist_q), 0.50) if owned_dist_q else float('nan'),
                "covariance_telemetry": spectrum,
            }

    @torch.no_grad()
    def residual_official(self, images: torch.Tensor, dist_official: torch.Tensor,
                          seen_classes: int) -> torch.Tensor:
        """Task-ID-free residual on official Bayes logits ell_H = -dist_official.

        Runs every stored sidecar on every query; writes only to owned columns.
        """
        B = images.shape[0]
        n = int(seen_classes)
        out = torch.zeros((B, n), device=dist_official.device, dtype=dist_official.dtype)
        for sidecar in self.sidecars:
            gs = self.gate_state.get(self._key(sidecar.class_ids))
            if gs is None or gs.get("schema_version") != SCHEMA_VERSION or not gs.get("valid", False):
                continue
            owned = set(int(c) for c in sidecar.class_ids)
            non_owned = [j for j in range(n) if j not in owned]
            if non_owned:
                u = dist_official[:, non_owned].min(dim=1).values
            else:
                u = torch.zeros(B, device=dist_official.device, dtype=dist_official.dtype)
            alpha = float(gs["alpha"])
            A = float(gs["A"])
            r = sidecar.residual(images, dist_official.device)  # (B, n_local)
            if r.shape[1] != len(sidecar.class_ids):
                continue
            g_cols = []
            for c in sidecar.class_ids:
                vc = bool(gs.get("valid_by_class", {}).get(str(c), False))
                if vc and non_owned:
                    gamma_c = float(gs["gamma_by_class"][str(c)])
                    g_c = ((u - alpha) / (gamma_c - alpha + EPS)).clamp(0.0, 1.0)
                elif vc:
                    g_c = torch.ones(B, device=dist_official.device, dtype=dist_official.dtype)
                else:
                    g_c = torch.zeros(B, device=dist_official.device, dtype=dist_official.dtype)
                g_cols.append(g_c)
            if not g_cols:
                continue
            G = torch.stack(g_cols, dim=1)  # (B, n_local)
            delta = self.lambda_ps * A * G * r
            for k, cid in enumerate(sidecar.class_ids):
                if 0 <= cid < n:
                    out[:, cid] += delta[:, k]
        return out

    # v1 raw-gate residual is intentionally absent in v2.
    residual = None

    @staticmethod
    def _atomic_write(path: str, data: bytes):
        fd, tmp = tempfile.mkstemp(prefix=".h6ps_", dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def save(self, code_commit: str, config_hash: str, source_manifest_sha256: str,
             extra: Optional[Dict] = None):
        os.makedirs(self.out_dir, exist_ok=True)
        entries = []
        for idx, sc in enumerate(self.sidecars):
            ckpt = os.path.join(self.out_dir, "task_%04d.pt" % idx)
            payload = {"schema_version": SCHEMA_VERSION, "class_ids": sc.class_ids,
                       "encoder_arch": "TinySidecarCNN", "payload": sc.payload()}
            buf = io.BytesIO()
            torch.save(payload, buf)
            data = buf.getvalue()
            self._atomic_write(ckpt, data)
            entries.append({
                "task_index": idx, "class_ids": sc.class_ids,
                "checkpoint": os.path.basename(ckpt),
                "sha256": hashlib.sha256(data).hexdigest(),
                "param_count": sc.parameter_count(),
                "frozen": sc.frozen,
                "train_meta": sc.train_meta,
                "b": sc.b.tolist() if sc.b is not None else None,
                "q": sc.q.tolist() if sc.q is not None else None,
                "valid": sc.valid.tolist() if sc.valid is not None else None,
                "prototypes": sc.prototypes.tolist() if sc.prototypes is not None else None,
            })
        gate_payload = {"schema_version": SCHEMA_VERSION,
                        "gates": {str(list(k)): v for k, v in self.gate_state.items()}}
        gbuf = io.BytesIO(); torch.save(gate_payload, gbuf)
        self._atomic_write(os.path.join(self.out_dir, "gate_state.pt"), gbuf.getvalue())
        manifest = {
            "schema_version": SCHEMA_VERSION, "run_seed": self.run_seed,
            "lambda_ps": self.lambda_ps, "is_normalization": self.is_normalization,
            "code_commit": code_commit, "config_hash": str(config_hash),
            "source_manifest_sha256": source_manifest_sha256,
            "n_sidecars": len(self.sidecars),
            "total_params": sum(e["param_count"] for e in entries),
            "sidecars": entries,
            "gate_state": {str(list(k)): v for k, v in self.gate_state.items()},
            "extra": extra or {},
        }
        self._atomic_write(os.path.join(self.out_dir, "manifest.json"),
                           (json.dumps(manifest, indent=1, sort_keys=True) + "\n").encode("utf-8"))
        return manifest

    @classmethod
    def load(cls, run_dir: str, device: Optional[torch.device] = None):
        out_dir = os.path.join(str(run_dir), "h6_ps")
        mpath = os.path.join(out_dir, "manifest.json")
        if not os.path.isfile(mpath):
            raise RuntimeError("missing H6-PS manifest")
        with open(mpath, encoding="utf-8") as f:
            manifest = json.loads(f.read())
        if int(manifest.get("schema_version", 0)) != SCHEMA_VERSION:
            raise RuntimeError("incompatible H6-PS manifest schema (v1 raw-gate calibration cannot be used by v2)")
        bank = cls(run_dir, run_seed=manifest["run_seed"], device=device,
                   lambda_ps=manifest["lambda_ps"],
                   is_normalization=bool(manifest.get("is_normalization", True)))
        for entry in manifest["sidecars"]:
            p = os.path.join(out_dir, entry["checkpoint"])
            with open(p, "rb") as f:
                data = f.read()
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise RuntimeError("checkpoint sha256 mismatch: " + p)
            try:
                payload = torch.load(io.BytesIO(data), map_location="cpu", weights_only=False)
            except TypeError:
                payload = torch.load(io.BytesIO(data), map_location="cpu")
            if int(payload.get("schema_version", 0)) != SCHEMA_VERSION:
                raise RuntimeError("incompatible sidecar checkpoint schema")
            sc = TaskSidecar()
            sc.load_payload(payload["payload"], bank.device)
            bank.add_sidecar(sc)
        bank.gate_state = {frozenset(int(c) for c in json.loads(k)): v
                           for k, v in manifest.get("gate_state", {}).items()}
        return bank
