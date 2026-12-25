# -*- coding: utf-8 -*-
"""R358 Section-8 pure telemetry (default-off, diagnostic-only).

No training math, optimizer state, RNG stream, model parameters, or probe
generation/sampling behaviour is changed. All functions only read state and
append JSONL records when GLIA_R358_DIAG_PATH is set.
"""
from __future__ import annotations

import copy
import json
import os

import numpy as np
import torch
import torch.nn.functional as F

ENV_PATH = "GLIA_R358_DIAG_PATH"
ENV_PROTOCOL = "GLIA_R358_PROTOCOL"


def enabled() -> bool:
    return bool(str(os.environ.get(ENV_PATH, "") or "").strip())


def out_dir() -> str:
    p = str(os.environ.get(ENV_PATH, "")).strip()
    os.makedirs(p, exist_ok=True)
    return p


def append(name: str, rec: dict) -> None:
    if not enabled():
        return
    try:
        with open(os.path.join(out_dir(), name), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    except Exception:
        pass


def append_many(name: str, rows: list) -> None:
    if not enabled() or not rows:
        return
    try:
        with open(os.path.join(out_dir(), name), "a", encoding="utf-8") as fh:
            for rec in rows:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")
    except Exception:
        pass


def sem_records(rows: list) -> None:
    append_many("r358_probe_semantics.jsonl", rows)


def sem_record(rec: dict) -> None:
    append("r358_probe_semantics.jsonl", rec)


def sampling_record(rec: dict) -> None:
    append("r358_probe_sampling.jsonl", rec)


def boundary_record(rec: dict) -> None:
    append("r358_boundary.jsonl", rec)


def effective_rank(M: torch.Tensor) -> float:
    ev = torch.linalg.eigvalsh(0.5 * (M.float() + M.float().t())).clamp_min(0.0)
    s = float(ev.sum())
    if s <= 1e-12:
        return 0.0
    p = ev / s
    p = p[p > 1e-12]
    return float(torch.exp(-(p * p.log()).sum()))


def _wrapped(net: torch.nn.Module, z: torch.Tensor, P_A: torch.Tensor | None) -> torch.Tensor:
    y = net(z)
    if P_A is None:
        return y
    return z + (y - z) @ P_A


def boundary_report(appr, t: int, adapter: torch.nn.Module, ctl,
                    pair_old: torch.Tensor | None, pair_new: torch.Tensor | None,
                    asp) -> None:
    """Append one side-effect-free boundary telemetry record.

    `adapter` is the final trained adapter for this boundary. Gradient diagnostics
    are computed on an isolated deep copy and never touch the live optimizer.
    """
    if not enabled() or pair_old is None or pair_new is None:
        return
    protocol = str(os.environ.get(ENV_PROTOCOL, "") or "?")
    P_A = getattr(ctl, "P_A", None)
    if P_A is not None and torch.is_tensor(P_A):
        P_A = P_A.float().detach()
    else:
        P_A = None
    rec = {
        "protocol": protocol,
        "task_index": int(t),
        "task_1based": int(t) + 1,
        "lebt_active": bool(P_A is not None),
        "floor_A": float(os.environ.get("GLIA_LEBT_FLOOR_A", "0.0") or 0.0),
        "k_act": int(os.environ.get("GLIA_LEBT_K", "0") or 0),
        "n_pairs": int(pair_old.shape[0]),
    }
    dev = next(adapter.parameters()).device
    if P_A is not None:
        P_A = P_A.to(dev)
    z_old = pair_old.float().detach().to(dev)
    z_new = pair_new.float().detach().to(dev)
    n = min(int(z_old.shape[0]), 1024)
    zo = z_old[:n]
    zn = z_new[:n]
    with torch.no_grad():
        a = adapter(zo)
        ag = _wrapped(adapter, zo, P_A)
        E_A = float(F.mse_loss(a, zn))
        E_Ag = float(F.mse_loss(ag, zn))
        dz = zn - zo
        rA = a - zo
        rec.update({
            "E_A": E_A,
            "E_A_g": E_Ag,
            "E_route_gap": E_Ag - E_A,
            "target_energy": float((dz ** 2).mean()),
            "learned_residual_energy": float((rA ** 2).mean()),
        })
        if P_A is not None:
            I = torch.eye(P_A.shape[0], device=P_A.device, dtype=P_A.dtype)
            d = dz @ (I - P_A)
            r = rA @ (I - P_A)
            ev = torch.linalg.eigvalsh(P_A)
            rec.update({
                "R_atten_target": float((d ** 2).sum() / (dz ** 2).sum().clamp_min(1e-12)),
                "R_atten_learned": float((r ** 2).sum() / (rA ** 2).sum().clamp_min(1e-12)),
                "P_A_trace": float(P_A.diagonal().sum()),
                "P_A_eig_min": float(ev.min()),
                "P_A_eig_max": float(ev.max()),
                "P_A_effective_rank": effective_rank(P_A),
                "P_A_fro": float(P_A.norm()),
            })
        else:
            rec.update({
                "R_atten_target": 0.0, "R_atten_learned": 0.0,
                "P_A_trace": None, "P_A_eig_min": None, "P_A_eig_max": None,
                "P_A_effective_rank": None, "P_A_fro": None,
            })

    # Isolated gradient/loss decomposition (RAPG ON only). No live params touched.
    if asp is not None and getattr(asp, "u_flat", None) is not None:
        u = asp.u_flat.float().detach().to(dev)
        v = asp.v_flat.float().detach().to(dev)
        m = min(n, int(u.shape[0]))
        if m > 0:
            probe_copy = copy.deepcopy(adapter).eval()
            for p in probe_copy.parameters():
                p.requires_grad_(True)
            zo_g = zo[:m].clone()
            zn_g = zn[:m].clone()
            u_g = u[:m].clone()
            v_g = v[:m].clone()
            l_cur = F.mse_loss(_wrapped(probe_copy, zo_g, P_A), zn_g)
            l_probe = F.mse_loss(_wrapped(probe_copy, u_g, P_A), v_g)
            try:
                gc = torch.autograd.grad(l_cur, list(probe_copy.parameters()),
                                         retain_graph=True, allow_unused=True)
                gp = torch.autograd.grad(l_probe, list(probe_copy.parameters()),
                                         retain_graph=False, allow_unused=True)

                def flat(gs):
                    return torch.cat([g.reshape(-1) for g in gs if g is not None])
                gcf = flat(gc); gpf = flat(gp)
                ncu = float(gcf.norm()); npr = float(gpf.norm())
                cos = float((gcf * gpf).sum() / (ncu * npr + 1e-12))
                rec.update({
                    "L_cur_batch": float(l_cur.detach()),
                    "L_probe_batch": float(l_probe.detach()),
                    "rho_nominal": float(getattr(asp, "rho", 0.0)),
                    "weighted_cur": float((1.0 - getattr(asp, "rho", 0.0)) * l_cur.detach()),
                    "weighted_probe": float(getattr(asp, "rho", 0.0) * l_probe.detach()),
                    "g_cur_norm": ncu, "g_probe_norm": npr, "grad_cosine": cos,
                })
            except Exception as exc:
                rec["gradient_error"] = f"{type(exc).__name__}:{exc}"
            del probe_copy
        if hasattr(asp, "snapshot_diag"):
            snap = asp.snapshot_diag()
            M_actual = int(sum(snap.get("counts", [])))
            N_t = int(snap.get("N_t", 0))
            rho_act = M_actual / float(N_t + M_actual + 1e-12) if M_actual else 0.0
            rho_nom = float(snap.get("rho", 0.0))
            counts = [int(x) for x in snap.get("counts", [])]
            pc = snap.get("probe_counts", {})
            rep = [int(x) for x in pc.values()]
            rec.update({
                "C_valid": int(snap.get("C_valid", 0)),
                "accepted_per_class": counts,
                "M_actual": M_actual,
                "N_t": N_t,
                "rho_actual_reference": rho_act,
                "rho_nominal": rho_nom,
                "kappa_rho": rho_nom / (rho_act + 1e-12) if rho_act > 0 else None,
                "actual_probe_draws": int(snap.get("draws", 0)),
                "distinct_probes_sampled": len(pc),
                "probe_repeat_mean": float(np.mean(rep)) if rep else None,
                "probe_repeat_max": int(max(rep)) if rep else None,
                "probe_repeat_min": int(min(rep)) if rep else None,
                "class_counts": snap.get("class_counts", []),
                "p_i_given_c": [1.0 / max(1, int(snap.get("C_valid", 0)) * c) for c in counts],
            })
    boundary_record(rec)
