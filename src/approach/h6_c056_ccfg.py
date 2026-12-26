"""C056 CCFG: cycle-closed feature gradient on the LEBT new-space cycle.

In ``bicyc_lebt.Appr._distill_routed`` the forward new-space cycle residual is

    r_new = A_g(D_g(z_new)) - z_new,
    L_cycle_new = mean(((r_new @ U_new) ** 2) * W_cyc_new).

The parent computes ``r_new`` with ``z_old_hat = D_g(z_new)`` detached before entering
``A_g``.  Its forward value is unchanged, but its gradient reaches only the outer adapter
``A``: both the live backbone features ``z_new`` and the inner distiller ``D`` receive
exactly zero gradient from this cycle term.  Closing only that inner detach gives

    g_z = (2 / (B S)) (r M_w) (J_{A_g}(u) J_{D_g}(z) - I),
    g_D = (2 / (B S)) (r M_w) J_{A_g}(u) (dD_g/dtheta_D),

with ``M_w = U_new diag(W_cyc_new) U_new^T``.  At any exact fixed point
``A_g(D_g(z)) = z`` the residual is zero and all gradients vanish, so the term imposes no
coordinate pull on cycle-consistent features (unlike ``L_new2old``).  Whenever
``D_g(A_g(u)) = u`` (trained by ``L_cycle_old``), ``A_g(u)`` is a fixed point of ``A_g o D_g``,
so the closed residual moves live features toward the forward-transported old-frame
locations that stored prototypes occupy in the readout.
"""
from __future__ import annotations

import torch


def ccfg_enabled(cfg) -> bool:
    """True iff CCFG is requested on an H6 config."""
    return cfg is not None and bool(getattr(cfg, "use_cycle_closed_feature_grad", False))


def new_space_cycle_residual(z_new, z_old_hat, A_g, close_inner: bool):
    """New-space cycle residual; forward value is identical for both ``close_inner`` values."""
    if close_inner:
        return A_g(z_old_hat) - z_new.detach()
    return A_g(z_old_hat.detach()) - z_new.detach()


def new_space_cycle_loss(r_new, U_new, W_cyc_new):
    """Weighted spectral cycle metric ``mean(((r @ U)^2) * W)``."""
    return (((r_new @ U_new) ** 2) * W_cyc_new).mean()


@torch.no_grad()
def cycle_relative_residual(r_new, z_new, eps: float = 1e-12) -> float:
    """Detached relative round-trip residual ``||r||_F / (||z_new||_F + eps)``."""
    return float(r_new.detach().norm()) / (float(z_new.detach().norm()) + float(eps))
