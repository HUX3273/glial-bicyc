"""H6 Plasticity Sidecar v1 (H6-PS).

Independent task-local image encoders providing a bounded, Gaussian-gated
residual on the deployed LEBT raw-gate logits.  No H6 mutable 64-D feature is
used for sidecar embeddings, no replay/old images, no task-ID at inference.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

SCHEMA_VERSION = 1
EMBED_DIM = 128
COS_SCALE = 10.0
SUPCON_TAU = 0.10
BETA_SC = 0.10
LAMBDA_PS = 0.5
CA_BETA = 0.08
N_DRAWS_PER_CLASS = 128
EPS = 1e-8
MAX_SIDECAR_PARAMS = 400_000


def ca_factor(ca_states: torch.Tensor, beta: float = CA_BETA) -> torch.Tensor:
    """Exact per-class Ca factor from bicyc_lebt.ca_protect_gate (unnormalized batch dim)."""
    c = ca_states.detach().float()
    c_min, c_max = c.min(), c.max()
    span = (c_max - c_min) if (c_max - c_min) > 1e-8 else None
    norm_ca = ((c - c_min) / span) if span is not None else torch.zeros_like(c)
    return (1.0 - beta * norm_ca).clamp(min=0.5, max=1.0)


def h6_raw_logits_for_z(z: torch.Tensor, means: torch.Tensor,
                        covs_inverted: torch.Tensor, ca_states: torch.Tensor,
                        beta: float = CA_BETA) -> Tuple[torch.Tensor, torch.Tensor]:
    """Deployed raw-gate distance/logits for arbitrary feature tensor z (B,S)."""
    z = z.detach().float()
    means = means.detach().float()
    covs_inverted = covs_inverted.detach().float()
    n = means.shape[0]
    diff = z.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    dist = res.squeeze(2).squeeze(2).clamp_min(0)
    gate = ca_factor(ca_states[:n], beta).unsqueeze(0)
    logits = -(dist * gate)
    return dist, logits


def _quantile(x: torch.Tensor, q: float) -> float:
    if x.numel() == 0:
        return float('nan')
    return float(torch.quantile(x.float().reshape(-1), q).item())


def _safe_sample_gaussian(mean: torch.Tensor, cov: torch.Tensor, n: int,
                          generator: torch.Generator) -> torch.Tensor:
    """Sample from N(mean, cov) in float32 with fixed local generator; fail closed."""
    mean = mean.detach().float().cpu()
    cov = cov.detach().float().cpu()
    cov = 0.5 * (cov + cov.T)
    L = torch.linalg.cholesky(cov + 1e-6 * torch.eye(cov.shape[0]))
    eps = torch.randn((n, cov.shape[0]), generator=generator, dtype=torch.float32)
    return mean.unsqueeze(0) + eps @ L.T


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
    Budget: ~0.25M parameters, ~0.029 GFLOPs/image (~0.57 GFLOPs/image at 20 tasks).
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
    """Same-label positive pairs within batch, no self-pairs; average over anchors with positives."""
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

    def __init__(self, embed_dim: int = EMBED_DIM):
        self.encoder = TinySidecarCNN(embed_dim)
        self.class_ids: List[int] = []
        self.prototypes: Optional[torch.Tensor] = None  # (n_local, D) normalized
        self.b: Optional[torch.Tensor] = None           # q95 negative per class
        self.q: Optional[torch.Tensor] = None           # q50 positive per class
        self.valid: Optional[torch.Tensor] = None       # bool per class
        self.frozen: bool = False
        self.train_meta: Dict = {}

    def parameter_count(self) -> int:
        return sum(p.numel() for p in self.encoder.parameters())

    def _local_labels(self, loader, offset: int) -> Tuple[torch.Tensor, torch.Tensor]:
        labels = torch.as_tensor(loader.dataset.labels, dtype=torch.long).reshape(-1)
        mask = (labels >= offset) & (labels < offset + len(self.class_ids))
        return labels[mask] - offset, mask

    def train_task(self, trn_loader, val_loader, class_ids: Sequence[int],
                   nepochs: int, seed: int, device: torch.device, lr: float = 0.01,
                   weight_decay: float = 5e-4):
        self.class_ids = [int(c) for c in class_ids]
        offset = self.class_ids[0]
        n_local = len(self.class_ids)
        self.encoder.to(device)
        self.encoder.train()
        # Normalized cosine classifier with fixed logit scale (no new persistent parameters).
        proto_head = nn.Parameter(torch.randn(n_local, EMBED_DIM, device=device) * 0.01)
        optimizer = torch.optim.SGD(
            list(self.encoder.parameters()) + [proto_head],
            lr=lr, momentum=0.9, weight_decay=weight_decay)
        gen = torch.Generator().manual_seed(int(seed))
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
        # Prototypes from current-task train embeddings (normalized mean per class).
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
                           "weight_decay": float(weight_decay), "params": self.parameter_count()}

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
                y = targets.to(device, non_blocking=True).reshape(-1).cpu() - int(offset)
                for c in range(n_local):
                    sel = y == c
                    if bool(sel.any().item()):
                        pos_vals[c].append(m[sel, c])
                    if bool((~sel).any().item()):
                        neg_vals[c].append(m[~sel, c])
        n = len(self.class_ids)
        self.b = torch.zeros(n)
        self.q = torch.zeros(n)
        self.valid = torch.zeros(n, dtype=torch.bool)
        for c in range(n):
            p = torch.cat(pos_vals[c]) if pos_vals[c] else torch.empty(0)
            ng = torch.cat(neg_vals[c]) if neg_vals[c] else torch.empty(0)
            b = _quantile(ng, 0.95)
            q = _quantile(p, 0.50)
            self.b[c] = b; self.q[c] = q
            self.valid[c] = (p.numel() > 0 and ng.numel() > 0
                             and math.isfinite(b) and math.isfinite(q)
                             and q > b + EPS)

    def residual(self, images: torch.Tensor, device: torch.device,
                 return_diag: bool = False) -> torch.Tensor:
        """Returns (B, n_local) residual in [0,1]; zero for invalid classes."""
        if self.prototypes is None or not self.valid.any():
            z = torch.zeros((images.shape[0], len(self.class_ids)), device=device)
            return (z, z.clone()) if return_diag else z
        self.encoder.eval()
        with torch.no_grad():
            h = self.encoder(images.to(device, non_blocking=True)).cpu()
            m = self._margins(h)
            b = self.b.unsqueeze(0); q = self.q.unsqueeze(0)
            r = ((m - b) / (q - b + EPS)).clamp(0.0, 1.0)
            r = r * self.valid.float().unsqueeze(0)
        r = r.to(device)
        return (r, m) if return_diag else r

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


class SidecarBank:
    """Task-ID-free inference bank keyed by global class-index sets."""

    def __init__(self, run_dir: str, run_seed: int = 0, device: Optional[torch.device] = None,
                 lambda_ps: float = LAMBDA_PS, ca_beta: float = CA_BETA):
        rd = str(run_dir or "").strip()
        if not rd:
            raise RuntimeError("H6-PS requires GLIA_FSCCL61_RUN_DIR")
        self.run_dir = rd
        self.out_dir = os.path.join(rd, "h6_ps")
        self.run_seed = int(run_seed)
        self.device = device or torch.device("cpu")
        self.lambda_ps = float(lambda_ps)
        self.ca_beta = float(ca_beta)
        self.sidecars: List[TaskSidecar] = []
        self.gate_state: Dict[frozenset, Dict] = {}
        os.makedirs(self.out_dir, exist_ok=True)
        # Read-only diagnostics (default off; enabled only by GLIA_H6PS_DIAG=1)
        self.diag_root = (str(os.environ.get("GLIA_H6PS_DIAG_DIR", "") or "").strip()
                          if str(os.environ.get("GLIA_H6PS_DIAG", "0") or "0").strip() == "1"
                          else None)
        self.diag_capture = None
        if self.diag_root:
            from . import h6_ps_diagnostics as _diag
            os.makedirs(self.diag_root, exist_ok=True)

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

    def recalibrate(self, means: torch.Tensor, covs_inverted: torch.Tensor,
                    ca_states: torch.Tensor, seen_classes: int,
                    task_index: int = -1, covs: Optional[torch.Tensor] = None,
                    covs_raw: Optional[torch.Tensor] = None,
                    task_offset: Optional[Sequence[int]] = None):
        """Recompute H6-Gaussian gate thresholds and A_t only; never sidecar weights."""
        mu = means.detach().float().cpu()
        P = covs_inverted.detach().float().cpu()
        ca = ca_states.detach().float().cpu()
        n = min(int(seen_classes), mu.shape[0])
        mu, P, ca = mu[:n], P[:n], ca[:n]
        for sidecar in self.sidecars:
            owned = set(sidecar.class_ids)
            non_owned = [j for j in range(n) if j not in owned]
            key = self._key(sidecar.class_ids)
            if not non_owned:
                self.gate_state[key] = {"alpha": 0.0, "gamma": 1.0, "A": 1.0,
                                        "valid": True, "reason": "no_non_owned_classes"}
                continue
            gen = torch.Generator().manual_seed(self.run_seed ^ (len(self.sidecars) * 1000003) ^ (min(owned) + 1) * 9176)
            null_u = []
            owned_u = []
            spread = []
            for j in range(n):
                zs = _safe_sample_gaussian(mu[j], P[j], N_DRAWS_PER_CLASS, gen)
                dist, logits = h6_raw_logits_for_z(zs, mu, P, ca, self.ca_beta)
                ca_m = ca_factor(ca, self.ca_beta)
                u = (dist * ca_m.unsqueeze(0))[:, non_owned].min(dim=1).values
                if j in non_owned:
                    null_u.append(u)
                else:
                    owned_u.append(u)
                    q90 = torch.quantile(logits, 0.90, dim=0)
                    q10 = torch.quantile(logits, 0.10, dim=0)
                    spread.append(torch.median(q90 - q10))
            null_all = torch.cat(null_u)
            owned_all = torch.cat(owned_u)
            alpha = _quantile(null_all, 0.99)
            gamma = _quantile(owned_all, 0.50)
            A = float(torch.stack(spread).median().item()) if spread else float('nan')
            valid = (math.isfinite(alpha) and math.isfinite(gamma) and math.isfinite(A)
                     and A > EPS and gamma > alpha + EPS)
            self.gate_state[key] = {
                "alpha": alpha if math.isfinite(alpha) else 0.0,
                "gamma": gamma if math.isfinite(gamma) else 1.0,
                "A": A if (math.isfinite(A) and A > EPS) else 0.0,
                "valid": bool(valid),
                "reason": None if valid else "invalid_gaussian_gate_or_scale",
                "null_false_open_frac": float((null_all > (alpha if math.isfinite(alpha) else 0.0)).float().mean().item()),
                "owned_open_frac": float((owned_all >= (gamma if math.isfinite(gamma) else 1.0)).float().mean().item()),
            }
        if self.diag_root:
            from . import h6_ps_diagnostics as _diag
            for idx, sc in enumerate(self.sidecars):
                _diag.capture_gaussian_boundary(
                    self.diag_root, task_index=task_index, sidecar_index=idx,
                    sidecar_class_ids=sc.class_ids, run_seed=self.run_seed,
                    means=mu, covs_inverted=P, ca_states=ca, seen_classes=n,
                    gate_state=self.gate_state[self._key(sc.class_ids)],
                    covs=covs, covs_raw=covs_raw, task_offset=task_offset,
                    generator_n_sidecars=len(self.sidecars))

    def residual(self, images: torch.Tensor, h6_z: torch.Tensor,
                 dist: torch.Tensor, gate: torch.Tensor,
                 means: torch.Tensor, covs_inverted: torch.Tensor,
                 ca_states: torch.Tensor, seen_classes: int,
                 diag_capture: Optional[Dict] = None) -> torch.Tensor:
        """No task-ID argument. Runs every sidecar on every query."""
        B = images.shape[0]
        n = int(seen_classes)
        out = torch.zeros((B, n), device=dist.device, dtype=dist.dtype)
        z = h6_z.detach().float()
        ca_m = ca_factor(ca_states[:n], self.ca_beta).to(dist.device).unsqueeze(0)
        for sidecar in self.sidecars:
            gs = self.gate_state.get(self._key(sidecar.class_ids))
            is_valid = gs is not None and bool(gs.get("valid", False))
            if not is_valid and diag_capture is None:
                continue
            owned = set(sidecar.class_ids)
            non_owned = [j for j in range(n) if j not in owned]
            u = None
            _alpha = float(gs["alpha"]) if gs is not None else 0.0
            _gamma = float(gs["gamma"]) if gs is not None else 1.0
            _A = float(gs["A"]) if gs is not None else 0.0
            if non_owned:
                u = (dist * ca_m)[:, non_owned].min(dim=1).values
                g_unclamped = (u - _alpha) / (_gamma - _alpha + EPS)
                g = g_unclamped.clamp(0.0, 1.0)
            else:
                g_unclamped = torch.ones(B, device=dist.device, dtype=dist.dtype)
                g = torch.ones(B, device=dist.device, dtype=dist.dtype)
            _diag_ret = diag_capture is not None
            _r_out = sidecar.residual(images, dist.device, return_diag=_diag_ret)
            r, margin_rec = _r_out if _diag_ret else (_r_out, None)
            if not is_valid:
                if diag_capture is not None:
                    diag_capture["sidecars"].append({
                        "class_ids": list(sidecar.class_ids), "valid_gate": False,
                        "alpha": _alpha, "gamma": _gamma, "A": _A,
                        "lambda_ps": float(self.lambda_ps),
                        "u": u.detach().float().cpu().clone() if u is not None else None,
                        "g": g.detach().float().cpu().clone(),
                        "g_unclamped": g_unclamped.detach().float().cpu().clone(),
                        "r": r.detach().float().cpu().clone(),
                        "margin": margin_rec.clone() if margin_rec is not None else None,
                        "delta": torch.zeros((B, len(sidecar.class_ids)), device=dist.device, dtype=dist.dtype),
                    })
                continue
            if r.shape[1] != len(sidecar.class_ids):
                continue
            delta = self.lambda_ps * _A * g.unsqueeze(1) * r
            if diag_capture is not None:
                diag_capture["sidecars"].append({
                    "class_ids": list(sidecar.class_ids), "valid_gate": True,
                    "alpha": _alpha, "gamma": _gamma, "A": _A,
                    "lambda_ps": float(self.lambda_ps),
                    "u": u.detach().float().cpu().clone() if u is not None else None,
                    "g": g.detach().float().cpu().clone(),
                    "g_unclamped": g_unclamped.detach().float().cpu().clone(),
                    "r": r.detach().float().cpu().clone(),
                    "margin": margin_rec.clone() if margin_rec is not None else None,
                    "delta": delta.detach().float().cpu().clone(),
                })
            for k, cid in enumerate(sidecar.class_ids):
                if 0 <= cid < n:
                    out[:, cid] += delta[:, k]
        return out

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
        gate_payload = {"schema_version": SCHEMA_VERSION, "gates": {str(list(k)): v for k, v in self.gate_state.items()}}
        gbuf = io.BytesIO(); torch.save(gate_payload, gbuf)
        self._atomic_write(os.path.join(self.out_dir, "gate_state.pt"), gbuf.getvalue())
        manifest = {
            "schema_version": SCHEMA_VERSION, "run_seed": self.run_seed,
            "lambda_ps": self.lambda_ps, "ca_beta": self.ca_beta,
            "code_commit": code_commit, "config_hash": config_hash,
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
        bank = cls(run_dir, run_seed=manifest["run_seed"], device=device,
                   lambda_ps=manifest["lambda_ps"], ca_beta=manifest["ca_beta"])
        for entry in manifest["sidecars"]:
            p = os.path.join(out_dir, entry["checkpoint"])
            with open(p, "rb") as f:
                data = f.read()
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise RuntimeError("checkpoint sha256 mismatch: " + p)
            try:
                payload = torch.load(io.BytesIO(data), map_location="cpu", weights_only=False)
            except TypeError:  # older torch without weights_only kwarg; dict/tensor-only payload
                payload = torch.load(io.BytesIO(data), map_location="cpu")
            sc = TaskSidecar()
            sc.load_payload(payload["payload"], bank.device)
            bank.add_sidecar(sc)
        bank.gate_state = {frozenset(int(c) for c in json.loads(k)): v
                           for k, v in manifest.get("gate_state", {}).items()}
        return bank
