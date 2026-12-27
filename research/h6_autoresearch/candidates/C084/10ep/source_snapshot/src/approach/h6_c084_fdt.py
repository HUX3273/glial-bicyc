# -*- coding: utf-8 -*-
"""C084 FDT — frame-decomposed boundary transport.

At every boundary the stored old-class Gaussians are pushed through the
routed adapter A_g(x) = x + (A(x) - x) P_A.  On P_A-closed modes the
displacement is damped to the P_A eigenvalue (down to 0.15) and the adapter
is trained only through the routed map, so the transported prototype lags
the global frame motion.  This module carries the global affine frame
motion R_t (the existing ridge-affine teacher fitted on the current task's
pairs) with unit gain on every mode and routes only the nonlinear residual:

    A_g^FDT(x) = R_t(x) + (A(x) - R_t(x)) P_A ,   R_t(x) = x @ W + b .

R_t = Id recovers the parent map exactly.  No training loss, router or
stored-state layout changes; no index, class count or protocol literal
enters.
"""
from __future__ import annotations

import torch


class FrameDecomposedTransport(torch.nn.Module):
    """Affine frame carrier plus P_A-routed nonlinear residual."""

    def __init__(self, net, weight, bias, P_A):
        super().__init__()
        self.net = net
        self.register_buffer("W", weight.detach().float().clone())
        self.register_buffer("b", bias.detach().float().reshape(-1).clone())
        self.register_buffer("P_A", P_A.detach().float().clone())

    def forward(self, x):
        W = self.W.to(device=x.device, dtype=x.dtype)
        b = self.b.to(device=x.device, dtype=x.dtype)
        P = self.P_A.to(device=x.device, dtype=x.dtype)
        R = x @ W + b
        return R + (self.net(x) - R) @ P


@torch.no_grad()
def fdt_boundary_stats(old_means, P_A, weight, bias, adapter):
    """Detached boundary telemetry for the frame-decomposed transport."""
    M = old_means.detach().float()
    if M.ndim != 2 or int(M.shape[0]) == 0:
        return {"fdt_active": 0}
    device = M.device
    S = int(M.shape[1])
    W = weight.detach().float().to(device)
    b = bias.detach().float().to(device).reshape(-1)
    P = P_A.detach().float().to(device)
    eye = torch.eye(S, dtype=torch.float32, device=device)
    B = eye - P
    norm = M.norm(dim=1).clamp_min(1e-8)
    R_M = M @ W + b
    frame = R_M - M
    A_M = adapter(M).detach().float()
    parent_disp = ((A_M - M) @ P) @ B
    fdt_disp = ((R_M - M) + (A_M - R_M) @ P) @ B
    closed_frame = frame @ B
    closed_frac = ((M @ B).pow(2).sum(1) / M.pow(2).sum(1).clamp_min(1e-12)).mean()
    stats = {
        "fdt_active": 1,
        "fdt_frame_motion_rel": float((frame.norm(dim=1) / norm).mean()),
        "fdt_open_frame_motion_rel": float(((frame @ P).norm(dim=1) / norm).mean()),
        "fdt_closed_frame_motion": float((closed_frame.norm(dim=1) / norm).mean()),
        "fdt_closed_parent_disp": float((parent_disp.norm(dim=1) / norm).mean()),
        "fdt_closed_fdt_disp": float((fdt_disp.norm(dim=1) / norm).mean()),
        "fdt_closed_frac": float(closed_frac),
        "fdt_closed_dim_frac": float(torch.diagonal(B).sum() / float(S)),
        "fdt_affine_fro": float(W.norm()),
        "fdt_n_old": int(M.shape[0]),
    }
    stats["fdt_gain_ratio"] = (
        stats["fdt_closed_fdt_disp"] / max(stats["fdt_closed_parent_disp"], 1e-8))
    return stats
