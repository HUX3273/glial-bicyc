"""Read-only diagnostic capture for H6-PS v1 Gaussian Gate Forensic Postmortem.

Activated ONLY when GLIA_H6PS_DIAG=1.  Never mutates model parameters, optimizer
state, RNG streams, or any tensor used in training/inference.  All captures are
``.detach().cpu().clone()`` copies of values already computed by v1 plus
independent same-seed synthetic Gaussian draws reconstructed with the exact
v1 generator formula.

Files are written under GLIA_H6PS_DIAG_DIR (outside the git worktree).
"""
from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional, Sequence

import torch

from . import h6_plasticity_sidecar as h6ps


def enabled() -> bool:
    return str(os.environ.get("GLIA_H6PS_DIAG", "0") or "0").strip() == "1"


def diag_dir() -> Optional[str]:
    if not enabled():
        return None
    d = str(os.environ.get("GLIA_H6PS_DIAG_DIR", "") or "").strip()
    return d or None


def _atomic_write(path: str, data: bytes):
    import tempfile
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".h6psdiag_", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _save_pt(path: str, obj):
    import io
    buf = io.BytesIO()
    torch.save(obj, buf)
    _atomic_write(path, buf.getvalue())


def _quantile_np(vals: Sequence[float], q: float) -> float:
    if not vals:
        return float("nan")
    t = torch.tensor(vals, dtype=torch.float64)
    return float(torch.quantile(t, q).item())


def _auc(x_pos: torch.Tensor, x_neg: torch.Tensor) -> float:
    """P(pos > neg) + 0.5 P(pos == neg), computed on CPU float64."""
    p = x_pos.detach().float().reshape(-1).double()
    n = x_neg.detach().float().reshape(-1).double()
    if p.numel() == 0 or n.numel() == 0:
        return float("nan")
    # exact rank-statistic AUC without sorting ties away
    both = torch.cat([p, n])
    order = torch.argsort(both)
    sorted_v = both[order]
    ranks = torch.arange(1, both.numel() + 1, dtype=torch.float64)
    # average rank for tied groups
    uniq, inv, counts = torch.unique(sorted_v, return_inverse=True, return_counts=True)
    csum = torch.cat([torch.zeros(1, dtype=torch.float64), torch.cumsum(counts, dim=0).float()])
    avg_rank = (csum[inv] + 0.5 * (counts[inv].float() + 1.0))
    rank_p = torch.empty_like(ranks)
    rank_p[order] = avg_rank
    sum_pos = rank_p[:p.numel()].sum()
    return float(((sum_pos - p.numel() * (p.numel() + 1) / 2.0)
                  / (p.numel() * n.numel())).item())


def _ks_dist(x_pos: torch.Tensor, x_neg: torch.Tensor) -> float:
    p = x_pos.detach().float().reshape(-1).double()
    n = x_neg.detach().float().reshape(-1).double()
    if p.numel() == 0 or n.numel() == 0:
        return float("nan")
    grid = torch.cat([p, n])
    sp = (p.unsqueeze(1) <= grid.unsqueeze(0)).double().mean(dim=0)
    sn = (n.unsqueeze(1) <= grid.unsqueeze(0)).double().mean(dim=0)
    return float((sp - sn).abs().max().item())


def covariance_spectrum(covs: torch.Tensor, covs_raw: Optional[torch.Tensor] = None) -> Dict:
    """Read-only eigen-spectrum / effective rank / condition number per class."""
    c = covs.detach().float().cpu()
    sym = 0.5 * (c + c.transpose(-1, -2))
    eigs = torch.linalg.eigvalsh(sym).clamp_min(0)
    out = {"per_class": []}
    for i in range(eigs.shape[0]):
        ev = eigs[i]
        s = float(ev.sum().item())
        p = (ev / s) if s > 0 else torch.zeros_like(ev)
        ent = float(-(p * p.clamp_min(1e-30).log()).sum().item())
        erank = float(math.exp(ent))
        mn, mx = float(ev.min().item()), float(ev.max().item())
        out["per_class"].append({
            "class_id": i,
            "eig_min": mn, "eig_max": mx,
            "cond": float(mx / max(mn, 1e-30)),
            "effective_rank": erank,
            "trace": s,
            "eigenvalues": ev.tolist(),
        })
    vals = [r["cond"] for r in out["per_class"]]
    ranks = [r["effective_rank"] for r in out["per_class"]]
    out["summary"] = {
        "cond_median": _quantile_np(vals, 0.50),
        "cond_max": max(vals) if vals else float("nan"),
        "effective_rank_mean": sum(ranks) / len(ranks) if ranks else float("nan"),
    }
    if covs_raw is not None:
        cr = covs_raw.detach().float().cpu()
        raw_eigs = torch.linalg.eigvalsh(0.5 * (cr + cr.transpose(-1, -2))).clamp_min(0)
        out["raw_cond_median"] = _quantile_np(
            [float((r.max() / max(r.min(), 1e-30)).item()) for r in raw_eigs], 0.50)
    return out


def capture_gaussian_boundary(
    diag_root: str,
    task_index: int,
    sidecar_index: int,
    sidecar_class_ids: Sequence[int],
    run_seed: int,
    means: torch.Tensor,
    covs_inverted: torch.Tensor,
    ca_states: torch.Tensor,
    seen_classes: int,
    gate_state: Dict,
    covs: Optional[torch.Tensor] = None,
    covs_raw: Optional[torch.Tensor] = None,
    task_offset: Optional[Sequence[int]] = None,
    generator_n_sidecars: Optional[int] = None,
) -> Dict:
    """Reproduce U_{t,j}/G_{t,c} with v1's exact generator formula and verify alpha/gamma/A."""
    owned = set(int(c) for c in sidecar_class_ids)
    mu = means.detach().float().cpu()
    P = covs_inverted.detach().float().cpu()
    ca = ca_states.detach().float().cpu()
    n = min(int(seen_classes), mu.shape[0])
    mu, P, ca = mu[:n], P[:n], ca[:n]
    non_owned = [j for j in range(n) if j not in owned]
    if not non_owned:
        rec = {"schema_version": 1, "task_index": int(task_index),
               "sidecar_index": int(sidecar_index), "seen_classes": int(n),
               "sidecar_class_ids": sorted(owned), "n_non_owned": 0,
               "reason": "no_non_owned_classes",
               "parity": {"exact": True, "alpha_match": True, "gamma_match": True,
                          "A_match": True, "valid_match": True}}
        return rec
    _gns = int(sidecar_index if generator_n_sidecars is None else generator_n_sidecars)
    gen = torch.Generator().manual_seed(
        int(run_seed) ^ (_gns * 1000003) ^ (min(owned) + 1) * 9176)
    non_owned = [j for j in range(n) if j not in owned]
    ca_m = h6ps.ca_factor(ca, h6ps.CA_BETA)
    null_by_class: Dict[int, torch.Tensor] = {}
    owned_by_class: Dict[int, torch.Tensor] = {}
    logits_by_class: Dict[int, torch.Tensor] = {}
    spread = []
    for j in range(n):
        zs = h6ps._safe_sample_gaussian(mu[j], P[j], h6ps.N_DRAWS_PER_CLASS, gen)
        dist, logits = h6ps.h6_raw_logits_for_z(zs, mu, P, ca, h6ps.CA_BETA)
        u = (dist * ca_m.unsqueeze(0))[:, non_owned].min(dim=1).values
        logits_by_class[j] = logits
        if j in non_owned:
            null_by_class[j] = u
        else:
            owned_by_class[j] = u
            q90 = torch.quantile(logits, 0.90, dim=0)
            q10 = torch.quantile(logits, 0.10, dim=0)
            spread.append(torch.median(q90 - q10))
    null_all = torch.cat([null_by_class[j] for j in non_owned]) if non_owned else torch.empty(0)
    owned_all = torch.cat([owned_by_class[j] for j in owned if j in owned_by_class]) if owned else torch.empty(0)
    alpha = h6ps._quantile(null_all, 0.99)
    gamma = h6ps._quantile(owned_all, 0.50)
    A = float(torch.stack(spread).median().item()) if spread else float("nan")
    parity = {
        "alpha_match": bool(abs(alpha - float(gate_state["alpha"])) <= 1e-12),
        "gamma_match": bool(abs(gamma - float(gate_state["gamma"])) <= 1e-12),
        "A_match": bool(abs(A - float(gate_state["A"])) <= 1e-12),
        "valid_match": bool(math.isfinite(alpha) and math.isfinite(gamma) and math.isfinite(A)
                            and A > h6ps.EPS and gamma > alpha + h6ps.EPS) == bool(gate_state["valid"]),
        "alpha_recomputed": alpha, "gamma_recomputed": gamma, "A_recomputed": A,
        "alpha_recorded": float(gate_state["alpha"]),
        "gamma_recorded": float(gate_state["gamma"]),
        "A_recorded": float(gate_state["A"]),
    }
    parity["exact"] = all(parity[k] for k in ("alpha_match", "gamma_match", "A_match", "valid_match"))
    if not parity["exact"]:
        raise RuntimeError("H6-PS diag strict-reproduction parity mismatch: " + repr(parity))

    # Global q99 tail contribution by generating class
    q99 = alpha
    top_tail_counts = {}
    for j in non_owned:
        top_tail_counts[j] = int((null_by_class[j] >= q99).sum().item())

    per_null_class = {}
    for j, u in null_by_class.items():
        vals = u.tolist()
        per_null_class[j] = {
            "n": len(vals), "mean": sum(vals) / len(vals),
            "median": _quantile_np(vals, 0.50), "q90": _quantile_np(vals, 0.90),
            "q95": _quantile_np(vals, 0.95), "q99": _quantile_np(vals, 0.99),
            "max": max(vals), "above_global_q99": top_tail_counts.get(j, 0),
            "nearest_gaussian_match_frac": float(
                logits_by_class[j].argmax(dim=1).eq(j).float().mean().item()),
        }
    per_owned_class = {}
    for c, u in owned_by_class.items():
        vals = u.tolist()
        per_owned_class[c] = {q: _quantile_np(vals, q / 100.0)
                              for q in (10, 25, 50, 75, 90)}
        per_owned_class[c]["n"] = len(vals)
        per_owned_class[c]["auc_vs_null"] = _auc(u, null_all)
        per_owned_class[c]["ks_vs_null"] = _ks_dist(u, null_all)
    # Non-owned per-class false activation rate against owned scores at gamma
    non_owned_false_open = {}
    for j, u in null_by_class.items():
        non_owned_false_open[j] = float((u >= gamma).float().mean().item())
    auc_overall = _auc(owned_all, null_all)
    ks_overall = _ks_dist(owned_all, null_all)
    overlap = float(min(1.0, (null_all > gamma).float().mean().item()
                        + (owned_all < gamma).float().mean().item()))
    rec = {
        "schema_version": 1,
        "task_index": int(task_index), "sidecar_index": int(sidecar_index),
        "sidecar_class_ids": sorted(owned), "seen_classes": int(n),
        "n_non_owned": len(non_owned), "n_owned": len(owned),
        "run_seed": int(run_seed), "parity": parity,
        "null_q99": q99, "owned_q50": gamma, "A": A,
        "auc_owned_vs_null": auc_overall, "ks_owned_vs_null": ks_overall,
        "overlap_at_gamma": overlap,
        "gamma_pooled": gamma,
        "gamma_weak": _quantile_np([per_owned_class[c][50] for c in per_owned_class if c in owned], 0.50),
        "top_null_tail_counts": top_tail_counts,
        "per_null_class": per_null_class,
        "per_owned_class": per_owned_class,
        "non_owned_false_open_at_gamma": non_owned_false_open,
        "covariance_spectrum": covariance_spectrum(covs, covs_raw) if covs is not None else None,
        "task_offset": list(task_offset) if task_offset is not None else None,
    }
    _save_pt(os.path.join(diag_root, f"gaussian_t{task_index:02d}_sc{sidecar_index:02d}.pt"),
             {"meta": rec, "null_by_class": null_by_class,
              "owned_by_class": owned_by_class})
    return rec


class EvalCapture:
    """Accumulates one `_evaluate_raw_gate` call's per-sample diagnostic tensors."""

    def __init__(self, call_idx: int, t: int, split: str, n_seen: int):
        self.call_idx = int(call_idx)
        self.t = int(t)
        self.split = str(split)
        self.n_seen = int(n_seen)
        self.batches: List[Dict] = []
        self.sidecar_records: List[Dict] = []

    def add_batch(self, raw_logits, hyb_logits, final_logits, dist, gate, target,
                  pred_raw, pred_final, sidecar_records, sidecar_meta):
        self.batches.append({
            "raw_logits": raw_logits.detach().float().cpu().clone(),
            "hyb_logits": hyb_logits.detach().float().cpu().clone(),
            "final_logits": final_logits.detach().float().cpu().clone(),
            "dist": dist.detach().float().cpu().clone(),
            "gate": gate.detach().float().cpu().clone(),
            "target": target.detach().long().cpu().clone(),
            "pred_raw": pred_raw.detach().long().cpu().clone(),
            "pred_final": pred_final.detach().long().cpu().clone(),
            "sidecars": sidecar_records,
        })
        if sidecar_meta and not self.sidecar_records:
            self.sidecar_records = sidecar_meta

    def save(self, diag_root: str):
        payload = {
            "schema_version": 1,
            "call_idx": self.call_idx, "task": self.t, "split": self.split,
            "n_seen": self.n_seen, "n_batches": len(self.batches),
            "sidecar_meta": self.sidecar_records,
            "batches": self.batches,
        }
        _save_pt(os.path.join(diag_root, f"eval_call_{self.call_idx:04d}.pt"), payload)
