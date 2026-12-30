# -*- coding: utf-8 -*-
"""C123 OCT - off-support contraction-restoring boundary transport.

Scientific object
-----------------
At every task boundary H6-AR deploys a 64 -> 2048 -> 64 GELU adapter
``adapter`` as the routed transport map

    A_g(x) = x + (adapter(x) - x) P_A,   P_A = U_new diag(M_A) U_new^T,

fitted by clipped SGD on the *current-task* pairs ``(z_old(x), z_new(x))``.
The deployed map is however applied to a completely different support: the
stored old-class prototypes ``old_means`` and their Gaussian clouds, which
lie far outside the current-task feature cloud (Mahalanobis leverage of the
stored centres against the boundary pair cloud is two orders of magnitude
above the in-cloud median).

An over-parameterised GELU MLP fitted on a narrow task cloud reverts to the
mean of its training targets outside that support.  Since the target of the
refit is close to the identity on the fitting cloud, the MLP transport
therefore acts on the stored old-class support as a *contraction toward the
current-task cloud centroid*: the transported prototype cloud loses a large
fraction of its between-prototype scatter and its prototypes become much more
similar to each other and to the current-task data (hub-ization).  The defect
is invisible to the in-support refit loss (which the MLP minimises) and grows
with the per-boundary covariate shift, i.e. with the training budget: it is
tiny at short budgets and severe at long budgets, and it accumulates over
boundary hops.

The same boundary already fits a ridge-affine teacher

    T(x) = x W_aff + b_aff

on the very same current-task pairs (``h6_affine_support.fit_ridge_affine``,
used by the parent only as a weak support anchor with weight C_old/N).  An
affine map has no mean-reversion off support: its extrapolation preserves the
between-prototype scatter of the stored cloud up to its linear part.  The
contraction of the MLP map relative to this affine extrapolator is directly
measurable on the deployment support itself:

    s_MLP = mean_c || A_g(mu_c) - mean_c'(A_g(mu_c')) ||^2
    s_AFF = mean_c || A_aff(mu_c) - mean_c'(A_aff(mu_c')) ||^2
    A_aff(x) = x + (T(x) - x) P_A
    w     = clip(1 - s_MLP / s_AFF, 0, 1).

``w`` is the exact fraction of the affine transported scatter that the MLP
map lost.  C123 restores that fraction of the affine displacement on the
deployment support by the convex displacement blend

    A_OCT(x) = x + (1 - w) (A_g(x) - x) + w (A_aff(x) - x)

which leaves the in-support refit (and the whole training trajectory)
untouched, has no tuned scalar (``w`` is measured on the stored prototypes),
reduces to the parent map when the MLP does not contract (``w = 0``), and is
strictly bounded between the two maps.  Fail-closed on degenerate or
non-finite statistics: any structural problem leaves the parent map in place.
"""
from __future__ import annotations

import math
import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_C123"
_EPS = 1e-12
# Safety cap: the affine teacher displacement on the stored support must stay
# within this multiple of the stored prototype spread; otherwise the affine
# extrapolation is considered degenerate and the mechanism fails closed.
DISP_CAP_REL = 16.0


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the OCT flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_transport_contraction_restore", False))


def _centered_scatter(M: torch.Tensor) -> float:
    X = M.detach().double()
    C = X - X.mean(dim=0, keepdim=True)
    return float((C * C).sum(dim=1).mean())


def _hub_cosine(M: torch.Tensor) -> float:
    X = M.detach().float()
    ctr = X.mean(dim=0)
    n = float(ctr.norm())
    if not math.isfinite(n) or n <= _EPS:
        return 0.0
    u = F.normalize(X, p=2, dim=-1)
    return float((u @ (ctr / n)).mean())


class BlendedTransport:
    """Callable map ``x -> x + (1-w)(adapter(x)-x)P + w(T(x)-x)P``.

    The affine branch is ``T(x) = x W_aff + b_aff``.  ``P`` may be ``None``
    (pre-onset, unrouted path).  The object is stateless and safe under
    ``torch.no_grad`` (the state write is always a no-grad block).
    """

    def __init__(self, adapter, P, w: float, weight: torch.Tensor, bias: torch.Tensor):
        self.adapter = adapter
        self.P = None if P is None else P.detach().float().clone()
        self.w = float(w)
        self.weight = weight.detach().float().clone()
        self.bias = bias.detach().float().clone()

    def __call__(self, x: torch.Tensor) -> torch.Tensor:
        xf = x.float()
        dev = xf.device
        T = xf @ self.weight.to(device=dev) + self.bias.to(device=dev)
        d_mlp = self.adapter(xf).float() - xf
        d_aff = T - xf
        if self.P is not None:
            P = self.P.to(device=dev)
            d_mlp = d_mlp @ P
            d_aff = d_aff @ P
        return xf + (1.0 - self.w) * d_mlp + self.w * d_aff


@torch.no_grad()
def contraction_restore(adapter, old_means, affine_teacher, P) -> dict:
    """Measure the off-support contraction and build the blended map.

    ``affine_teacher`` is the parent's ``(weight, bias, loss_weight)`` triple
    fitted on the same boundary pairs.  Returns a stats dict; when the
    mechanism applies, ``stats["map"]`` is a :class:`BlendedTransport`.
    """
    st = {
        "applied": 0, "fallback": 1, "reason": "",
        "n_old": 0, "w": 0.0,
        "scatter_before": 0.0, "scatter_mlp": 0.0, "scatter_aff": 0.0,
        "scatter_ratio": 1.0,
        "disp_mlp": 0.0, "disp_aff": 0.0,
        "hub_before": 0.0, "hub_mlp": 0.0, "hub_aff": 0.0,
        "centroid_shift_mlp": 0.0, "centroid_shift_aff": 0.0,
    }
    try:
        if old_means is None or old_means.ndim != 2 or int(old_means.shape[0]) < 2:
            st["reason"] = "too_few_centres"
            return st
        if affine_teacher is None:
            st["reason"] = "no_affine_teacher"
            return st
        try:
            w_aff, b_aff, _loss_w = affine_teacher
        except Exception:
            st["reason"] = "bad_affine_teacher"
            return st
        if w_aff is None or b_aff is None:
            st["reason"] = "no_affine_teacher"
            return st
        M = old_means.detach().float()
        if not bool(torch.isfinite(M).all()):
            st["reason"] = "non_finite_centres"
            return st
        st["n_old"] = int(M.shape[0])
        P_t = None if P is None else P.detach().float()
        if P_t is not None:
            P_t = 0.5 * (P_t + P_t.t())
        Wa = w_aff.detach().float().to(M.device)
        ba = b_aff.detach().float().to(M.device)
        T = M @ Wa + ba
        d_mlp = adapter(M).detach().float() - M
        d_aff = T - M
        if P_t is not None:
            d_mlp = d_mlp @ P_t
            d_aff = d_aff @ P_t
        A_mlp = M + d_mlp
        A_aff = M + d_aff
        if not (bool(torch.isfinite(A_mlp).all()) and bool(torch.isfinite(A_aff).all())):
            st["reason"] = "non_finite_transport"
            return st
        s0 = _centered_scatter(M)
        s1 = _centered_scatter(A_mlp)
        s2 = _centered_scatter(A_aff)
        disp_mlp = float(d_mlp.norm(dim=1).mean())
        disp_aff = float(d_aff.norm(dim=1).mean())
        st.update({
            "scatter_before": float(s0),
            "scatter_mlp": float(s1),
            "scatter_aff": float(s2),
            "disp_mlp": disp_mlp,
            "disp_aff": disp_aff,
            "hub_before": _hub_cosine(M),
            "hub_mlp": _hub_cosine(A_mlp),
            "hub_aff": _hub_cosine(A_aff),
            "centroid_shift_mlp": float((A_mlp.mean(0) - M.mean(0)).norm()),
            "centroid_shift_aff": float((A_aff.mean(0) - M.mean(0)).norm()),
        })
        if not (math.isfinite(s1) and math.isfinite(s2) and s2 > _EPS):
            st["reason"] = "degenerate_scatter"
            return st
        st["scatter_ratio"] = float(s1 / s2)
        scale = math.sqrt(max(s0, _EPS))
        if not math.isfinite(disp_aff) or disp_aff > DISP_CAP_REL * max(scale, _EPS):
            st["reason"] = "affine_disp_cap"
            return st
        w = 1.0 - float(s1) / float(s2)
        if not math.isfinite(w):
            st["reason"] = "non_finite_w"
            return st
        w = max(0.0, min(1.0, float(w)))
        st["w"] = w
        if w <= 1e-6:
            st["reason"] = "no_contraction"
            return st
        st["map"] = BlendedTransport(adapter, P_t, w, Wa, ba)
        st["applied"] = 1
        st["fallback"] = 0
        st["reason"] = "ok"
        return st
    except Exception as exc:                      # fail-closed to the parent map
        st["reason"] = f"exception:{type(exc).__name__}"
        return st


def telemetry_record(st: dict, task: int) -> dict:
    return {
        "event": "h6_c123_oct",
        "phase": "boundary",
        "task": int(task),
        "oct_active": 1,
        "oct_applied": int(st.get("applied", 0)),
        "oct_fallback": int(st.get("fallback", 1)),
        "oct_reason": str(st.get("reason", "")),
        "oct_n_old": int(st.get("n_old", 0)),
        "oct_w": float(st.get("w", 0.0)),
        "oct_scatter_before": float(st.get("scatter_before", 0.0)),
        "oct_scatter_mlp": float(st.get("scatter_mlp", 0.0)),
        "oct_scatter_aff": float(st.get("scatter_aff", 0.0)),
        "oct_scatter_ratio": float(st.get("scatter_ratio", 1.0)),
        "oct_disp_mlp": float(st.get("disp_mlp", 0.0)),
        "oct_disp_aff": float(st.get("disp_aff", 0.0)),
        "oct_hub_before": float(st.get("hub_before", 0.0)),
        "oct_hub_mlp": float(st.get("hub_mlp", 0.0)),
        "oct_hub_aff": float(st.get("hub_aff", 0.0)),
        "oct_centroid_shift_mlp": float(st.get("centroid_shift_mlp", 0.0)),
        "oct_centroid_shift_aff": float(st.get("centroid_shift_aff", 0.0)),
    }
