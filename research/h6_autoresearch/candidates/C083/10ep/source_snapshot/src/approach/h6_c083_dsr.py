# -*- coding: utf-8 -*-
"""C083 DSR — discriminative-subspace release of the LEBT distillation bypass.

On LEBT-active tasks the new->old anchor is D_g(x) = x + (D(x) - x) P_D with
P_D = U_old diag(M_D) U_old^T.  The bypass (I - P_D) pins current-task
features directly to the previous-frame coordinates on every mode with
M_D < 1, which biases the stationary point of the current task.  A C-class
linear head needs at most C - 1 directions, so this module releases the
bypass exactly on the current task's between-class discriminant subspace Q
(rank <= C - 1, estimated online from the live training features):

    P_D^rel = P_D + (I - P_D)^{1/2} Q (I - P_D)^{1/2}   (0 <= P_D <= P_D^rel <= I)

The complement keeps the parent pin.  No index, class count, protocol
literal, replay buffer or new trainable parameter enters; Q uses only the
current task's training features and labels.
"""
from __future__ import annotations

import torch

EPS = 1e-12


def _sym(m):
    return 0.5 * (m + m.t())


@torch.no_grad()
def scatter_projector_from_means(means, weights=None, max_rank=None):
    """Projector onto the top-r eigenspace of the weighted between-class scatter.

    means: (K, S) class means; weights: (K,) non-negative class weights
    (default uniform).  S_b = sum_c w_c (m_c - mbar)(m_c - mbar)^T with w_c
    normalised to sum 1.  r = min(K - 1, max_rank or S, S).  Returns
    (Q, info); Q is None when fewer than two classes are present.
    """
    m = torch.as_tensor(means, dtype=torch.float32).detach()
    if m.ndim != 2:
        raise ValueError("means must be 2-D")
    K, S = int(m.shape[0]), int(m.shape[1])
    if K < 2 or S < 1:
        return None, {"rank": 0, "n_present": K}
    if weights is None:
        w = torch.full((K,), 1.0 / float(K), dtype=torch.float32, device=m.device)
    else:
        w = torch.as_tensor(weights, dtype=torch.float32, device=m.device).reshape(-1)
        if int(w.numel()) != K or not bool(torch.isfinite(w).all()):
            raise ValueError("weights must match means and be finite")
        w = w.clamp_min(0.0)
        tot = float(w.sum())
        if tot <= 0.0:
            return None, {"rank": 0, "n_present": K}
        w = w / tot
    mbar = (w.unsqueeze(1) * m).sum(0)
    mc = m - mbar.unsqueeze(0)
    sb = _sym((mc * w.unsqueeze(1)).t() @ mc)
    ev, U = torch.linalg.eigh(sb)
    ev = ev.flip(0).clamp_min(0.0)
    U = U.flip(1)
    r = K - 1
    if max_rank is not None:
        r = min(r, int(max_rank))
    r = max(0, min(r, S))
    if r == 0:
        return None, {"rank": 0, "n_present": K}
    Ur = U[:, :r]
    Q = _sym(Ur @ Ur.t()).detach()
    total = float(ev.sum().clamp_min(EPS))
    info = {
        "rank": int(r),
        "n_present": int(K),
        "eig_top1": float(ev[0]),
        "eig_trace": float(ev.sum()),
        "energy_frac": float(ev[:r].sum() / total),
    }
    return Q, info


@torch.no_grad()
def class_scatter_projector(features, labels, max_rank=None):
    """Projector from one (features, labels) batch: class means then Q."""
    z = torch.as_tensor(features, dtype=torch.float32).detach()
    y = torch.as_tensor(labels).detach().reshape(-1).long()
    if z.ndim != 2 or int(y.numel()) != int(z.shape[0]) or int(z.shape[0]) == 0:
        return None, {"rank": 0, "n_present": 0}
    if int(y.min().item()) < 0:
        return None, {"rank": 0, "n_present": 0}
    C = int(y.max().item()) + 1
    sums = torch.zeros(C, int(z.shape[1]), dtype=torch.float32, device=z.device)
    counts = torch.zeros(C, dtype=torch.float32, device=z.device)
    sums.index_add_(0, y, z)
    counts.index_add_(0, y, torch.ones_like(y, dtype=torch.float32))
    valid = counts > 0
    k = int(valid.sum().item())
    if k < 2:
        return None, {"rank": 0, "n_present": k}
    means = sums[valid] / counts[valid].unsqueeze(1)
    return scatter_projector_from_means(means, counts[valid], max_rank=max_rank)


@torch.no_grad()
def release_router_matrix(P_D, Q):
    """P_D^rel = P_D + (I - P_D)^{1/2} Q (I - P_D)^{1/2}, spectrum in [0,1].

    Minimal symmetric completion of P_D that is the identity on range(Q) and
    keeps the parent router on the orthogonal complement.  Returns
    (P_rel, stats); Q=None returns the parent matrix with zero stats.
    """
    if P_D is None:
        raise ValueError("release_router_matrix requires the base P_D")
    P = torch.as_tensor(P_D, dtype=torch.float32).detach()
    if P.ndim != 2 or P.shape[0] != P.shape[1]:
        raise ValueError("P_D must be square")
    S = int(P.shape[0])
    P = _sym(P)
    eye = torch.eye(S, dtype=P.dtype, device=P.device)
    if Q is None:
        ev = torch.linalg.eigvalsh(P)
        return P.clone(), {
            "trace_delta": 0.0, "pin_removed_q": 0.0,
            "eig_min": float(ev.min()), "eig_max": float(ev.max()),
        }
    Qf = torch.as_tensor(Q, dtype=torch.float32, device=P.device).detach()
    if tuple(Qf.shape) != tuple(P.shape):
        raise ValueError("Q must match P_D shape")
    Qf = _sym(Qf)
    B = eye - P
    # symmetric PSD square root of the bypass B = I - P
    eb, Ub = torch.linalg.eigh(_sym(B))
    eb = eb.clamp_min(0.0)
    Bhalf = (Ub * eb.sqrt().unsqueeze(0)) @ Ub.t()
    inc = _sym(Bhalf @ Qf @ Bhalf)
    M = _sym(P + inc)
    ev, U = torch.linalg.eigh(M)
    ev_clipped = ev.clamp(0.0, 1.0)
    P_rel = _sym((U * ev_clipped) @ U.t()).detach()
    # tr(Q (B - B^{1/2} Q B^{1/2})) >= 0: the pin energy removed inside Q.
    pin_removed = float(torch.diagonal(Qf @ _sym(B - inc)).sum().clamp_min(0.0))
    stats = {
        "trace_delta": float(torch.diagonal(P_rel).sum() - torch.diagonal(P).sum()),
        "pin_removed_q": pin_removed,
        "eig_min": float(ev_clipped.min()),
        "eig_max": float(ev_clipped.max()),
    }
    return P_rel, stats


class OnlineDiscriminantTracker:
    """Accumulates per-class feature sums from training batches and installs Q.

    observe(features, labels) accumulates over a window of batches; step()
    increments the batch counter and installs a fresh projector every
    ``every`` steps; flush() installs the residual window at task end.
    """

    def __init__(self, controller, dim, every=20, max_rank=None):
        self.controller = controller
        self.dim = int(dim)
        self.every = max(1, int(every))
        self.max_rank = max_rank
        self._sum = None
        self._count = None
        self._samples = 0
        self.steps = 0
        self.windows = 0
        self.installed = 0
        self.last_info = {}

    def observe(self, features, targets):
        z = features.detach().float()
        y = targets.detach().reshape(-1).long()
        if z.ndim != 2 or int(z.shape[1]) != self.dim or int(y.numel()) != int(z.shape[0]):
            return
        if int(z.shape[0]) == 0:
            return
        if int(y.min().item()) < 0:
            return
        C = int(y.max().item()) + 1
        if self._sum is None or int(self._sum.shape[0]) < C or self._sum.device != z.device:
            old_sum = self._sum
            old_count = self._count
            self._sum = torch.zeros(C, self.dim, dtype=torch.float32, device=z.device)
            self._count = torch.zeros(C, dtype=torch.float32, device=z.device)
            if old_sum is not None and old_sum.device == z.device:
                k = min(int(old_sum.shape[0]), C)
                self._sum[:k] = old_sum[:k]
                self._count[:k] = old_count[:k]
        onehot = torch.zeros(int(z.shape[0]), C, dtype=torch.float32, device=z.device)
        onehot.scatter_(1, y.unsqueeze(1), 1.0)
        self._sum[:C] += onehot.t() @ z
        self._count[:C] += onehot.sum(0)
        self._samples += int(z.shape[0])

    def install(self):
        if self._samples <= 0 or self._sum is None or self._count is None:
            return False
        valid = self._count > 0
        k = int(valid.sum().item())
        if k < 2:
            return False
        means = self._sum[valid] / self._count[valid].unsqueeze(1)
        Q, info = scatter_projector_from_means(
            means, self._count[valid], max_rank=self.max_rank)
        self.last_info = dict(info or {})
        if Q is None:
            return False
        ok = bool(self.controller.set_dsr_projector(Q, info))
        self.windows += 1
        if ok:
            self.installed += 1
        self._sum.zero_()
        self._count.zero_()
        self._samples = 0
        return ok

    def step(self):
        self.steps += 1
        if self.steps % self.every == 0:
            return self.install()
        return False

    def flush(self):
        if self._samples > 0:
            return self.install()
        return False
