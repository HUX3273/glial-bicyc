"""Glial modulation of the P0B3 spectral mask  (ASTRO-MEM · Spectral Glial Control).

The P0B3 transport is
    P = U diag(M) U^T ,      y = x + (net(x) - x) @ P
so a LARGER M means "the residual transport is allowed through this direction"
(= protected / retained), and M is bounded above by 1.  Modulating the mask must
therefore be positive-definite preserving:

    M_eff = M_base + (1 - M_base) * (lambda_A * dA + lambda_C * dC)

with dA, dC in [0, 1].  This keeps M_eff in [M_base, 1] and never breaks PSD.

GUARANTEE (checked by tests/test_glial_off.py):
    lambda_A = lambda_C = 0  ->  M_eff == M_base  bitwise, so base 10/10 equivalence
    with the official baseline is untouched.

Two mechanisms, deliberately separate (Brain: never combine before A1/C1 are known):

  A  eligibility-capture  (continuous, resource limited)
       a_i  spectral activity  = E_b[h_i^2] / sum_j E_b[h_j^2]
       p_i  slow permission    rho_p p + alpha_p a          (rho_p high)
       e_i  short eligibility  rho_e e + alpha_e a          (rho_e low -> faster)
       g_t  global novelty proxy (NOT "NE")
       q_i  = p_i e_i g_t                       three-factor coincidence
       x    = SparseAllocate(q, P_pool)         hard capacity -> exact zeros
       c   += x ;  P_pool <- min(Pmax, P_pool - sum x + r)
       dA   = c / max(c)

  C  spectral ensemble memory (discrete identities)
       per task, TopM directions -> P_b = U[:,S] U[:,S]^T   (64x64, feature space,
       so the identity is coordinate free and survives basis rotation)
       match   r_k = Tr(P_k P_b) / sqrt(Tr(P_k^2) Tr(P_b^2))
       react   h_k <- h_k + eta (1 - h_k) if r_k > theta
       dC      = sum_k r_k h_k diag(U_t^T P_k U_t)   (back in the CURRENT basis)

Everything here is state, never a parameter: it is excluded from the optimizer and
from `state_dict` (registered as plain tensors, updated under no_grad).
"""
from __future__ import annotations

import os

import torch


def _envf(name, default):
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return float(default)


def _envi(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return int(default)


def sparse_allocate(q: torch.Tensor, pool: float) -> torch.Tensor:
    """Greedy hard-capacity allocation: winners take, losers get EXACT zeros.

    This is what makes the pool a real competition. A proportional split
    (`pool * q / sum q`) gives every direction a non-zero share and is
    reducible to a scalar gate -- rejected on purpose.
    """
    x = torch.zeros_like(q)
    left = float(pool)
    if left <= 0:
        return x
    order = torch.argsort(q, descending=True)
    for j in order.tolist():
        if left <= 0:
            break
        take = min(float(q[j]), left)
        if take <= 0:
            break                      # requests are sorted: everything after is also 0
        x[j] = take
        left -= take
    return x


class EligibilityCapture:
    """Mechanism A: slow permission x short eligibility x global novelty -> capture."""

    def __init__(self, S, rho_p=0.98, rho_e=0.90, alpha_p=0.02, alpha_e=0.10,
                 pool_max=4.0, pool_replenish=0.05, dev="cpu"):
        self.S = S
        self.rho_p, self.rho_e = rho_p, rho_e
        self.alpha_p, self.alpha_e = alpha_p, alpha_e
        self.pool_max, self.pool_replenish = pool_max, pool_replenish
        self.p = torch.zeros(S, device=dev)
        self.e = torch.zeros(S, device=dev)
        self.c = torch.zeros(S, device=dev)
        self.pool = pool_max
        self.mu_ref = None
        self.nov_ref = None
        # diagnostics
        self.n_steps = 0
        self.n_losers = 0          # directions requesting but getting exactly 0
        self.alloc_sum = 0.0       # sum of allocations over the run
        self.alloc_total = 0.0     # requests sum, for the loss ratio

    @torch.no_grad()
    def step(self, h: torch.Tensor):
        """h: (B, S) spectral coefficients of the current batch (NEW basis)."""
        B = h.shape[0]
        act = (h * h).mean(0)                      # E_b[h_i^2]
        a = act / act.sum().clamp_min(1e-12)       # normalised activity contribution

        # ---- global novelty proxy g_t (explicitly NOT called NE) -------------
        mu = h.mean(0)
        if self.mu_ref is None:
            self.mu_ref = mu.clone()
            self.nov_ref = 1.0
            g = torch.tensor(1.0, device=h.device)
        else:
            nov = float((mu - self.mu_ref).norm() / (self.mu_ref.norm() + 1e-8))
            self.nov_ref = 0.99 * self.nov_ref + 0.01 * max(nov, 1e-6)
            g = torch.tensor(min(2.0, nov / self.nov_ref), device=h.device)
            self.mu_ref = 0.99 * self.mu_ref + 0.01 * mu

        # ---- two timescales --------------------------------------------------
        self.p = self.rho_p * self.p + self.alpha_p * a
        self.e = self.rho_e * self.e + self.alpha_e * a

        # ---- three-factor coincidence ---------------------------------------
        q = self.p * self.e * g
        # PRIORITY NORMALISATION (found by test: raw q summed to ~0.02 while the
        # pool was 4.0, so nobody ever lost and there was no competition at all).
        # Dividing by the max makes the strongest direction request 1.0, so a pool
        # of size P grants P full directions per step and the rest get exactly 0.
        q_pri = q / q.max().clamp_min(1e-12)
        self.pool = min(self.pool_max, self.pool + self.pool_replenish)
        x = sparse_allocate(q_pri, self.pool)
        self.c = self.c + x
        self.pool = max(0.0, self.pool - float(x.sum()))

        self.n_steps += 1
        self.n_losers += int(((q > 0) & (x == 0)).sum())
        self.alloc_sum += float(x.sum())
        self.alloc_total += float(q_pri.sum())

        denom = self.c.max().clamp_min(1e-12)
        return (self.c / denom).clamp(0.0, 1.0)

    def stats(self):
        return {
            "A_n_steps": self.n_steps,
            "A_pool": round(float(self.pool), 4),
            "A_sum_c": round(float(self.c.sum()), 4),
            "A_max_c": round(float(self.c.max()), 4),
            "A_n_active_c": int((self.c > 1e-6).sum()),
            "A_losers": self.n_losers,
            "A_alloc_over_request": round(self.alloc_sum / max(self.alloc_total, 1e-9), 4),
        }


class SpectralEnsembles:
    """Mechanism C: discrete spectral subspaces with identity and reactivation."""

    def __init__(self, S, K=16, topm=8, theta=0.5, eta=0.3, dev="cpu"):
        self.S, self.K, self.topm = S, K, topm
        self.theta, self.eta = theta, eta
        self.bank = []        # list of (64,64) projection operators in feature space
        self.h = torch.zeros(K, device=dev)      # reactivation level per ensemble
        self.dev = dev
        self.n_match = 0
        self.n_formed = 0
        self.r_max = 0.0

    @torch.no_grad()
    def _proj_from_h(self, U, h_batch):
        """P_b = U[:,S] U[:,S]^T with S = TopM(|h|) aggregated over the batch."""
        imp = (h_batch * h_batch).mean(0)
        idx = torch.argsort(imp, descending=True)[: self.topm]
        Ub = U[:, idx]                            # (S, topm)
        return Ub @ Ub.t()

    @torch.no_grad()
    def step(self, U, h):
        """Return dC in the CURRENT basis, and update the bank / reactivation."""
        if U is None or h is None:
            return None
        Pb = self._proj_from_h(U, h)
        dC = torch.zeros(self.S, device=U.device)
        if not self.bank:
            return dC
        tr_b = float((Pb * Pb).sum())
        rs = []
        for Pk in self.bank:
            num = float((Pk * Pb).sum())                       # Tr(Pk Pb)
            den = (float((Pk * Pk).sum()) * tr_b) ** 0.5 + 1e-8
            rs.append(num / den)
        r = torch.tensor(rs, device=U.device)
        self.r_max = max(self.r_max, float(r.max()))
        hit = r > self.theta
        if hit.any():
            self.n_match += int(hit.sum())
            kk = torch.nonzero(hit).flatten()
            self.h[kk] = self.h[kk] + self.eta * (1.0 - self.h[kk])
            for k in kk.tolist():
                dC = dC + float(r[k]) * float(self.h[k]) * torch.diagonal(U.t() @ self.bank[k] @ U)
        return dC.clamp(0.0, 1.0)

    @torch.no_grad()
    def form(self, U, h):
        """Called at task end: register the current task's subspace as a new identity."""
        if U is None or h is None:
            return
        if len(self.bank) >= self.K:
            # evict the least reactivated ensemble
            k = int(torch.argmin(self.h).item())
            self.bank[k] = self._proj_from_h(U, h)
            self.h[k] = 0.0
        else:
            self.bank.append(self._proj_from_h(U, h))
            self.h[len(self.bank) - 1] = 0.5
        self.n_formed += 1

    def stats(self):
        return {
            "C_n_formed": self.n_formed,
            "C_bank": len(self.bank),
            "C_n_match": self.n_match,
            "C_r_max": round(self.r_max, 4),
            "C_h_mean": round(float(self.h.mean()), 4),
            "C_h_max": round(float(self.h.max()), 4),
        }


class GlialMask:
    """Combines A and C into the mask modulation, and owns the audit counters."""

    def __init__(self, S, dev="cpu", mode="A", lambda_A=0.5, lambda_C=0.5,
                 rho_p=0.98, rho_e=0.90, alpha_p=0.02, alpha_e=0.10,
                 pool_max=4.0, pool_replenish=0.05,
                 K=16, topm=8, theta=0.5, eta=0.3):
        self.S = S
        self.dev = dev
        self.mode = mode                      # "A" | "C" | "AC" | "off"
        self.lambda_A = float(lambda_A)
        self.lambda_C = float(lambda_C)
        self.A = EligibilityCapture(S, rho_p, rho_e, alpha_p, alpha_e,
                                    pool_max, pool_replenish, dev) \
            if mode in ("A", "AC") else None
        self.C = SpectralEnsembles(S, K, topm, theta, eta, dev) \
            if mode in ("C", "AC") else None
        # audit
        self.last_dA = None
        self.last_dC = None
        self.last_dM = None
        self.trace = []                       # per-step (n_changed, mean, max, corr_alloc_dM)
        self.alloc_hist = []

    @torch.no_grad()
    def delta(self, U, h):
        """Return (delta, dA, dC) with delta in [0,1] and additive-safe.

        delta = lambda_A * dA + lambda_C * dC, clipped to [0,1].  The caller then
        forms M_eff = M + (1 - M) * delta.
        """
        if self.mode == "off":
            return None, None, None
        dA = self.A.step(h) if self.A is not None else None
        dC = self.C.step(U, h) if self.C is not None else None
        delta = torch.zeros(self.S, device=h.device)
        if dA is not None:
            delta = delta + self.lambda_A * dA
        if dC is not None and self.lambda_C > 0:
            delta = delta + self.lambda_C * dC
        delta = delta.clamp(0.0, 1.0)
        self.last_dA, self.last_dC = dA, dC
        return delta, dA, dC

    @torch.no_grad()
    def apply(self, M_base: torch.Tensor, delta: torch.Tensor):
        """M_eff = M + (1-M) * delta.  delta=0 -> bitwise identical to M_base."""
        if delta is None:
            return M_base
        Meff = M_base + (1.0 - M_base) * delta
        dM = Meff - M_base
        self.last_dM = dM
        self.trace.append((int((dM.abs() > 1e-9).sum()),
                           float(dM.mean()), float(dM.max())))
        return Meff

    def stats(self):
        out = {}
        if self.A is not None:
            out.update(self.A.stats())
        if self.C is not None:
            out.update(self.C.stats())
        if self.trace:
            n = [t[0] for t in self.trace]
            m = [t[1] for t in self.trace]
            mx = [t[2] for t in self.trace]
            out.update({"dM_n_changed_mean": round(sum(n) / len(n), 2),
                        "dM_n_changed_max": max(n),
                        "dM_mean": round(sum(m) / len(m), 6),
                        "dM_max": round(max(mx), 6),
                        "dM_steps": len(self.trace)})
        return out


def build_from_env(S, dev, mode_default="A"):
    """Construct from GLIA_GLIAL* env vars; returns None when disabled."""
    mode = os.environ.get("GLIA_GLIAL", "off").lower()
    if mode in ("off", "0", "", "none"):
        return None
    return GlialMask(
        S, dev=dev, mode=mode.upper() if mode != "ac" else "AC",
        lambda_A=_envf("GLIA_GLIAL_LAMBDA_A", 0.5),
        lambda_C=_envf("GLIA_GLIAL_LAMBDA_C", 0.5),
        rho_p=_envf("GLIA_GLIAL_RHO_P", 0.98),
        rho_e=_envf("GLIA_GLIAL_RHO_E", 0.90),
        alpha_p=_envf("GLIA_GLIAL_ALPHA_P", 0.02),
        alpha_e=_envf("GLIA_GLIAL_ALPHA_E", 0.10),
        pool_max=_envf("GLIA_GLIAL_POOL", 4.0),
        pool_replenish=_envf("GLIA_GLIAL_POOL_R", 0.05),
        K=_envi("GLIA_GLIAL_K", 16),
        topm=_envi("GLIA_GLIAL_TOPM", 8),
        theta=_envf("GLIA_GLIAL_THETA", 0.5),
        eta=_envf("GLIA_GLIAL_ETA", 0.3),
    )
