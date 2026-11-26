"""Invariant tests for ECAF (Engram-Conditioned Astrocytic Fisher Capture).

Runs on CPU, no dataset, no training loop — only the pure operators plus one
end-to-end `ecaf_batch` call against a stub `appr`. Every assertion below is quoted
in ECAF_DESIGN.md, so a failure means the shipped mechanism does not match the math
it claims to implement.

    BICYC_SRC=/path/to/BiCyc/src python scripts/test_ecaf_ops.py

Exit code 0 = all invariants hold.
"""
from __future__ import annotations

import os
import sys

import torch
import torch.nn as nn

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.environ.get("BICYC_SRC") or os.path.join(os.path.dirname(_HERE), "src")
sys.path.insert(0, os.path.abspath(_SRC))

from approach.lebt_controller import (                      # noqa: E402
    fisher_discriminative_basis, discriminative_share, fisher_d_operator,
    half_complement, capture_operator, capture_gram, LEBTController,
    gauss_stats, posterior_logits, relational_kl, gaussian_w2_sq)

torch.manual_seed(1993)
S = 64
FAIL = []


def check(name, cond, detail=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("   " + detail if detail else ""))
    if not cond:
        FAIL.append(name)


def orth_err(U):
    K = U.shape[1]
    return float((U.t() @ U - torch.eye(K)).abs().max())


def make_gaussians(C, S, sep=2.0, seed=0):
    g = torch.Generator().manual_seed(seed)
    means = torch.randn(C, S, generator=g) * sep
    covs = torch.zeros(C, S, S)
    for c in range(C):
        A = torch.randn(S, S, generator=g) * 0.15
        covs[c] = A @ A.t() / S + 0.05 * torch.eye(S)
    return means, covs


def rand_orth(S, seed=1):
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(S, S, generator=g)
    Q, _ = torch.linalg.qr(A)
    return Q


# ---------------------------------------------------------------- 1. Fisher basis
print("[1] fisher_discriminative_basis")
C = 20
means, covs = make_gaussians(C, S, sep=2.0)
f = fisher_discriminative_basis(means, covs, reg_rel=1e-2, cover=0.9, kmax=32)
check("returns an object", f is not None)
U_F, p, K = f["U_F"], f["p"], f["K"]
check("U_F orthonormal", orth_err(U_F) < 1e-5, "max|U'U-I| = %.2e" % orth_err(U_F))
check("K in [1, kmax]", 1 <= K <= 32, "K=%d" % K)
check("share sums to 1", abs(float(p.sum()) - 1.0) < 1e-5, "sum=%.6f" % float(p.sum()))
check("share sorted descending", bool((p[:-1] >= p[1:] - 1e-8).all()))
check("cumulative cover reached", float(p[:K].sum()) >= 0.9 - 1e-4 or K == 32,
      "cum(K)=%.4f K=%d" % (float(p[:K].sum()), K))
check("between-class signal dominates (eig>1)", float(f["eig"][0]) > 1.0,
      "eig1=%.3f" % float(f["eig"][0]))
check("vhat rows unit norm",
      float((f["vhat"].norm(dim=1) - 1).abs().max()) < 1e-5)
check("reg is relative to tr(S_w)/S", f["reg"] > 0)

# ------------------------------------------------- 2. rotation invariance of U_F
print("[2] rotation invariance (the subspace must not depend on coordinates)")
Q = rand_orth(S)
f2 = fisher_discriminative_basis(means @ Q.t(), Q @ covs @ Q.t(),
                                 reg_rel=1e-2, cover=0.9, kmax=32)
P1 = U_F[:, :f2["K"] if f2["K"] <= U_F.shape[1] else U_F.shape[1]]
P1 = U_F @ U_F.t()
U2 = f2["U_F"]
P2 = U2 @ U2.t()
d = float((P2 - Q @ P1 @ Q.t()).abs().max())
check("Pi_F rotates with the data", d < 1e-4, "max|dPi| = %.2e" % d)

# ------------------------------------------------------ 3. discriminative share
print("[3] discriminative_share")
U_old = torch.linalg.qr(torch.randn(S, S, generator=torch.Generator().manual_seed(7)))[0]
s = discriminative_share(U_old, U_F, p, K)
check("share sums to 1", abs(float(s.sum()) - 1.0) < 1e-5, "sum=%.6f" % float(s.sum()))
check("share non-negative", bool((s >= -1e-9).all()))
perm = torch.randperm(S, generator=torch.Generator().manual_seed(3))
s_perm = discriminative_share(U_old[:, perm], U_F, p, K)
check("share follows the basis permutation",
      float((s_perm - s[perm]).abs().max()) < 1e-5)

# ------------------------------------------------------- 4. D operator bounds
print("[4] fisher_d_operator + capture_operator (PSD bounds + degeneracy)")
P0 = fisher_d_operator(U_F, S, floor_D=0.05)
ev0 = torch.linalg.eigvalsh(P0)
check("P_D^0 >= 0", float(ev0.min()) > -1e-6, "min eig=%.2e" % float(ev0.min()))
check("P_D^0 <= I", float(ev0.max()) <= 1.0 + 1e-6, "max eig=%.8f" % float(ev0.max()))
check("P_D^0 rank == K_F", int((ev0 > 0.5).sum()) == int(f["K"]),
      "%d vs K=%d" % (int((ev0 > 0.5).sum()), int(f["K"])))
check("P_D^0 trace == K + (S-K)*floor",
      abs(float(P0.diagonal().sum()) - (f["K"] + (S - f["K"]) * 0.05)) < 1e-4,
      "trace=%.4f" % float(P0.diagonal().sum()))

B = half_complement(P0)
check("B = (I-P0)^1/2", float((B @ B - (torch.eye(S) - P0)).abs().max()) < 1e-5,
      "max|B^2-(I-P0)|=%.2e" % float((B @ B - (torch.eye(S) - P0)).abs().max()))

a = torch.zeros(C)
a[:4] = torch.tensor([1.0, 0.8, 0.5, 0.2])
G = capture_gram(f["vhat"], a)
lam = float(torch.linalg.eigvalsh(G).max())
check("G <= I", lam <= 1.0 + 1e-6, "lam_max=%.6f" % lam)

P_eff, inc = capture_operator(P0, B, G, eta=0.75)
ev = torch.linalg.eigvalsh(P_eff)
check("P_eff >= 0", float(ev.min()) > -1e-6, "min eig=%.2e" % float(ev.min()))
check("P_eff <= I", float(ev.max()) <= 1.0 + 1e-5, "max eig=%.8f" % float(ev.max()))
dP = torch.linalg.eigvalsh(P_eff - P0)
check("P_eff >= P0 (monotone opening)", float(dP.min()) > -1e-7,
      "min eig(dP)=%.2e" % float(dP.min()))
check("trace increases", float(P_eff.diagonal().sum()) >= float(P0.diagonal().sum()) - 1e-9)
# the increment must live where the base is CLOSED: it vanishes on every direction the
# base already transmits fully, and it is PSD (so no eigenvalue can be pushed down).
# Tolerance is 1e-3, not 1e-6: float32 cannot represent lambda=1 exactly, so the
# sqrt(1-lambda) factor is ~1e-3 rather than 0 on that subspace (eigh error ~1e-7).
check("increment vanishes on the open Fisher subspace",
      float((inc @ f["U_F"][:, :f["K"]]).abs().max()) < 1e-3,
      "max|inc @ U_F|=%.2e" % float((inc @ f["U_F"][:, :f["K"]]).abs().max()))
check("increment is PSD", float(torch.linalg.eigvalsh(inc).min()) > -1e-7)
Uc = torch.linalg.svd(torch.eye(S) - f["U_F"][:, :f["K"]] @ f["U_F"][:, :f["K"]].t(),
                      full_matrices=False)[0][:, :S - f["K"]]
check("increment is live in the complement",
      float((inc @ Uc).abs().max()) > 1e-4,
      "max|inc @ U_perp|=%.2e" % float((inc @ Uc).abs().max()))

P_zero, inc_zero = capture_operator(P0, B, torch.zeros(S, S), eta=0.75)
print("   [dbg] P0 trace=%.6f P_zero trace=%.6f inc_zero=%.2e"
      % (float(P0.diagonal().sum()), float(P_zero.diagonal().sum()),
         float(inc_zero.abs().max())))
check("G = 0 -> exactly P0", float((P_zero - P0).abs().max()) < 1e-7,
      "max|dP|=%.2e" % float((P_zero - P0).abs().max()))
P_eta0, _ = capture_operator(P0, B, G, eta=0.0)
check("eta = 0 -> exactly P0", float((P_eta0 - P0).abs().max()) < 1e-7)

# diagonal-mask special case (the P0B3 ordering) must obey the same bounds
M = torch.rand(S, generator=torch.Generator().manual_seed(11)).clamp(0.05, 1.0)
M[:8] = 1.0
P_diag = (U_old * M) @ U_old.t()
B_diag = half_complement(P_diag)
P_diag_eff, _ = capture_operator(P_diag, B_diag, G, eta=1.0)
ev = torch.linalg.eigvalsh(P_diag_eff)
check("diagonal base: still <= I", float(ev.max()) <= 1.0 + 1e-5)
check("diagonal base: still >= base", float(torch.linalg.eigvalsh(P_diag_eff - P_diag).min()) > -1e-7)

# --------------------------------------------------------- 5. ecaf_batch (E2E)
print("[5] ecaf_batch end-to-end (stub appr)")
os.environ["GLIA_ECAF"] = "1"
os.environ.setdefault("GLIA_GLIAL", "off")


class StubAppr:
    device = "cpu"
    S = S
    nepochs = 30

    def __init__(self, means, covs):
        self.means = means.clone()
        self.covs = covs.clone() + 1e-8 * torch.eye(S)
        self.covs_raw = covs.clone()


class StubAdapter(nn.Module):
    def __init__(self):
        super().__init__()
        self.lin = nn.Linear(S, S, bias=False)
        nn.init.eye_(self.lin.weight)

    def forward(self, x):
        return self.lin(x)


appr = StubAppr(means, covs)
ctl = LEBTController(appr, S=S, floor_D=0.05, shared=False)
check("ecaf switches on", bool(ctl.ecaf and ctl.ecaf_fisher and ctl.ecaf_capture))
ctl.U_old = U_old
ctl.M_D = torch.diagonal(U_old.t() @ P0 @ U_old)
ctl.P_D = P0.clone()
ctl.P_D_base = P0.clone()
ctl.P_D_half = B.clone()
ctl.fisher = f
ctl._ecaf_task_init(appr, C, t=1)
check("capture starts at zero", float(ctl.ecaf_cap.abs().max()) == 0.0)
P_before = ctl.P_D.clone()
ctl.ecaf_batch(1, torch.tensor(2.5), means[:8].clone())
check("zero capture -> P_D untouched", float((ctl.P_D - P_before).abs().max()) == 0.0)

# samples drawn from class 3 must re-touch class 3
Lc = torch.linalg.cholesky(covs[3] + 1e-6 * torch.eye(S))
zz = means[3] + torch.randn(64, S, generator=torch.Generator().manual_seed(5)) @ Lc.t()
ctl.ecaf_batch(1, torch.tensor(2.5), zz)
check("reactivation peaks at the sampled class",
      int(ctl.ecaf_react.argmax()) == 3,
      "argmax=%d, r=%.4f" % (int(ctl.ecaf_react.argmax()), float(ctl.ecaf_react.max())))
check("eligibility in [0,1]", float(ctl.ecaf_elig.max()) <= 1.0 + 1e-6)

# many event batches -> capture grows, stays bounded, operator stays legal
for i in range(400):
    ctl.ecaf_batch(1, torch.tensor(3.0), zz)
check("capture bounded by 1", float(ctl.ecaf_cap.max()) <= 1.0 + 1e-6,
      "max a=%.4f" % float(ctl.ecaf_cap.max()))
check("captured class is the re-touched one", int(ctl.ecaf_cap.argmax()) == 3,
      "argmax a=%d" % int(ctl.ecaf_cap.argmax()))
ev = torch.linalg.eigvalsh(ctl.P_D)
check("live P_D <= I", float(ev.max()) <= 1.0 + 1e-5, "max eig=%.8f" % float(ev.max()))
check("live P_D >= 0", float(ev.min()) > -1e-6)
check("live P_D opens above base",
      float(ctl.P_D.diagonal().sum()) > float(ctl.P_D_base.diagonal().sum()),
      "gain=%.4f" % float(ctl.P_D.diagonal().sum() - ctl.P_D_base.diagonal().sum()))

# no event (nu = 0 forever) -> capture must not grow
ctl2 = LEBTController(appr, S=S, floor_D=0.05, shared=False)
ctl2.U_old = U_old
ctl2.M_D = M.clone()
ctl2.P_D = ((U_old * M) @ U_old.t()).detach()
ctl2.P_D_base = ctl2.P_D.clone()
ctl2.fisher = f
ctl2._ecaf_task_init(appr, C, t=1)
for i in range(200):
    ctl2.ecaf_batch(1, torch.tensor(1.0), zz)      # constant CE -> no surprise
check("no event -> no capture", float(ctl2.ecaf_cap.max()) < 1e-9,
      "max a=%.2e" % float(ctl2.ecaf_cap.max()))

# ------------------------------- 5b. unbounded accumulation (alpha > 1) ------
print("[5b] alpha > 1: unnormalised accumulator, normalised capture profile")
os.environ["GLIA_ECAF_ALPHA"] = "1.0"
ctl3 = LEBTController(appr, S=S, floor_D=0.05, shared=False)
ctl3.U_old = U_old
ctl3.M_D = torch.diagonal(U_old.t() @ P0 @ U_old)
ctl3.P_D = P0.clone()
ctl3.P_D_base = P0.clone()
ctl3.P_D_half = B.clone()
ctl3.fisher = f
ctl3._ecaf_task_init(appr, C, t=1)
ctl3.ecaf_batch(1, torch.tensor(2.5), zz)          # establish the CE baseline
for i in range(200):
    ctl3.ecaf_batch(1, torch.tensor(3.0), zz)      # sustained positive surprise
check("raw accumulator exceeds 1", float(ctl3.ecaf_cap_raw.max()) > 1.0,
      "raw_max=%.3f" % float(ctl3.ecaf_cap_raw.max()))
check("published capture normalised to 1", abs(float(ctl3.ecaf_cap.max()) - 1.0) < 1e-6,
      "a_max=%.6f" % float(ctl3.ecaf_cap.max()))
check("normalised capture keeps the identity ordering",
      int(ctl3.ecaf_cap.argmax()) == 3)
ev = torch.linalg.eigvalsh(ctl3.P_D)
check("live P_D still <= I", float(ev.max()) <= 1.0 + 1e-5, "max eig=%.8f" % float(ev.max()))
check("capture opening is materially larger than the bounded EMA",
      float(ctl3.P_D.diagonal().sum() - ctl3.P_D_base.diagonal().sum())
      > float(ctl.P_D.diagonal().sum() - ctl.P_D_base.diagonal().sum()),
      "gain %.4f vs %.4f" % (float(ctl3.P_D.diagonal().sum() - ctl3.P_D_base.diagonal().sum()),
                             float(ctl.P_D.diagonal().sum() - ctl.P_D_base.diagonal().sum())))
del os.environ["GLIA_ECAF_ALPHA"]

# ------------------------------------------------ 6. engram topology loss
print("[6] ecaf_engram_loss")
ad = StubAdapter()
L0 = ctl.ecaf_engram_loss(ad)
check("identity adapter -> loss ~ 0", float(L0) < 1e-6, "L=%.2e" % float(L0))
g = torch.Generator().manual_seed(9)
ad2 = StubAdapter()
with torch.no_grad():
    ad2.lin.weight.copy_(torch.randn(S, S, generator=g) * 0.5)
ad2 = StubAdapter()
with torch.no_grad():
    ad2.lin.weight.copy_(torch.randn(S, S, generator=g) * 0.5)
L1 = ctl.ecaf_engram_loss(ad2)
check("distorting adapter -> loss > 0", float(L1) > 1e-4, "L=%.4f" % float(L1))
# gradient must reach the adapter at a NON-minimal point (at the exact identity the
# loss is 0 and so is its gradient -- that is correct behaviour, not a missing link).
ad3 = StubAdapter()
with torch.no_grad():
    ad3.lin.weight.copy_(torch.randn(S, S, generator=g) * 0.3)
L3 = ctl.ecaf_engram_loss(ad3)
L3.backward()
gn = float(ad3.lin.weight.grad.abs().sum())
check("gradient reaches the adapter", gn > 0, "|grad|_1=%.3e" % gn)
# capture weighting must concentrate on captured classes
w_all = 1.0 + ctl.ecaf_kappa * (ctl.ecaf_cap.unsqueeze(1) + ctl.ecaf_cap.unsqueeze(0))
iu = torch.triu_indices(C, C, offset=1)
w = w_all[iu[0], iu[1]]
check("weights >= 1 everywhere", float(w.min()) >= 1.0 - 1e-6)
check("captured pairs weigh more", float(w.max()) > 1.0 + 1e-3,
      "w_max=%.4f" % float(w.max()))

# ------------------------------------------------ 7. ECAF-R (round 5) --------
print("[7] ECAF-R: posterior, relational KL, A-support")
st = gauss_stats(means, covs)
noise = torch.randn(C, S, generator=torch.Generator().manual_seed(21)) * 0.1
lg, d2 = posterior_logits(means + noise, st)
check("posterior peaks at the right class",
      float((lg.argmax(1) == torch.arange(C)).float().mean()) > 0.95,
      "acc=%.3f" % float((lg.argmax(1) == torch.arange(C)).float().mean()))
check("gauss_stats prec inverts cov",
      float((st["prec"] @ st["chol"] @ st["chol"].transpose(1, 2)
             - torch.eye(S)).abs().max()) < 1e-4)
_ld = (st["logdet"] - 2 * torch.log(torch.diagonal(st["chol"], dim1=1, dim2=2)).sum(-1)).abs().max()
check("logdet consistent", float(_ld) < 0.1, "max|d|=%.3e" % float(_ld))

# the un-tempered posterior is saturated on 64-d statistics: pick the same auto
# temperature the controller uses (median cross-class logit spread at the centres).
_lg_c, _ = posterior_logits(means, st, 1.0)
TAU = float(_lg_c.std(dim=1).median().clamp_min(1e-6))
print("   [dbg] auto temperature tau=%.2f (logit spread %.1f)"
      % (TAU, float(_lg_c.std(dim=1).median())))
# rank-deficient covariance (collapsed adapter) must still yield usable statistics
bad_covs = covs.clone()
bad_covs[0] = torch.zeros(S, S)                       # zero variance everywhere
st_sing = gauss_stats(means, bad_covs)
check("gauss_stats survives a rank-deficient class",
      bool(torch.isfinite(st_sing["logdet"]).all()),
      "logdet0=%.3f" % float(st_sing["logdet"][0]))
z_ref = means[:8] + 0.3 * torch.randn(8, S, generator=torch.Generator().manual_seed(22))
L_same, s_same = relational_kl(z_ref, z_ref.clone(), st, S, tau=TAU)
check("KL(p||p) ~ 0", float(L_same) < 1e-5, "kl=%.2e" % float(L_same))
perm = torch.tensor([1, 0, 2, 3, 4, 5, 6, 7])
L_perm, s_perm = relational_kl(z_ref, z_ref[perm], st, S, tau=TAU)
check("KL grows when the class identity is swapped", float(L_perm) > 0.5,
      "kl=%.3f" % float(L_perm))
check("q is high for in-distribution rows", s_perm["q"] > 0.2, "q=%.3f" % s_perm["q"])
far = means[:8] + 40.0
L_far, s_far = relational_kl(far, far[perm], st, S, tau=TAU)
check("q collapses for rows that re-touch nothing", s_far["q"] < 0.02,
      "q=%.4f" % s_far["q"])
check("no re-touch -> loss gate closes", float(L_far) < float(L_perm) * 0.05,
      "far=%.4f vs perm=%.4f" % (float(L_far), float(L_perm)))
# gradient must be taken at a NON-minimal point: d KL / d logits = q - p = 0 at p == q,
# which is correct behaviour (the identity is the minimum), not a broken graph.
z_map = (z_ref + 0.5 * torch.randn(8, S, generator=torch.Generator().manual_seed(23))
         ).clone().requires_grad_(True)
Lg, _ = relational_kl(z_ref, z_map, st, S, tau=TAU)
Lg.backward()
check("KL gradient is usable at the auto temperature",
      float(z_map.grad.abs().sum()) > 1e-6,
      "|grad|=%.3e" % float(z_map.grad.abs().sum()))

os.environ["GLIA_ECAF"] = "0"
os.environ["GLIA_ECAFR"] = "1"
ctl4 = LEBTController(appr, S=S, floor_D=0.05, shared=False)
check("ecafr switches on", bool(ctl4.ecafr and ctl4.ecafr_aeng and ctl4.ecafr_drel))
ctl4.U_old = U_old
ctl4.M_D = torch.diagonal(U_old.t() @ P0 @ U_old)
ctl4.P_D = P0.clone(); ctl4.P_D_base = P0.clone(); ctl4.P_D_half = None
ctl4.fisher = f
ctl4._ecaf_task_init(appr, C, t=1)
check("ecafr builds posterior stats", bool(ctl4._ecafr_stats))
check("ecafr has a private generator", ctl4._ecafr_gen is not None)
Lc = torch.linalg.cholesky(covs[3] + 1e-6 * torch.eye(S))
zz = means[3] + torch.randn(64, S, generator=torch.Generator().manual_seed(5)) @ Lc.t()
ctl4.ecaf_batch(1, torch.tensor(2.5), zz)
for i in range(50):
    ctl4.ecaf_batch(1, torch.tensor(3.0), zz)
check("ecafr: capture never writes P_D (it moved to the A path)",
      float((ctl4.P_D - P0).abs().max()) == 0.0)
w = ctl4.ecafr_weight()
check("capture -> weight >= 1", float(w.min()) >= 1.0 - 1e-6)
check("weight max == 1 + kappa", abs(float(w.max()) - (1 + ctl4.ecafr_kappa)) < 1e-4,
      "w_max=%.4f" % float(w.max()))

L_id = ctl4.ecafr_engram_loss(StubAdapter(), lambda u: u, ctl4._ecafr_stats, w)
check("identity A + identity D -> small engram NLL", float(L_id) < 1.5,
      "L=%.3f" % float(L_id))
bad = StubAdapter()
with torch.no_grad():
    bad.lin.weight.copy_(torch.randn(S, S, generator=torch.Generator().manual_seed(33)) * 0.02)
L_bad = ctl4.ecafr_engram_loss(bad, lambda u: u, ctl4._ecafr_stats, w)
check("collapsing A -> large engram NLL", float(L_bad) > float(L_id) + 1.0,
      "L=%.3f vs %.3f" % (float(L_bad), float(L_id)))
ad4 = StubAdapter()
with torch.no_grad():
    ad4.lin.weight.copy_(torch.randn(S, S, generator=torch.Generator().manual_seed(34)) * 0.3)
L4 = ctl4.ecafr_engram_loss(ad4, lambda u: u + (u - u) * 0.0, ctl4._ecafr_stats, w)
L4.backward()
check("engram gradient reaches the adapter", float(ad4.lin.weight.grad.abs().sum()) > 0)
w_flat = torch.ones_like(w)
L_flat = ctl4.ecafr_engram_loss(StubAdapter(), lambda u: u, ctl4._ecafr_stats, w_flat)
check("weights are scale-free (flat weights still finite)", float(L_flat) >= 0)
del os.environ["GLIA_ECAFR"]

# ------------------------------------------- 8. ECAF-R2 (round 6) ------------
print("[8] ECAF-R2: frozen-D input Jacobian + Gaussian W2 distribution transport")
# --- the round-5 bug: no_grad on D killed dD/du, so d/du[u+(D(u)-u)P] = I - P = 0 on
# --- every direction the D router already transmits fully.
M8 = torch.rand(S, generator=torch.Generator().manual_seed(11)).clamp(0.05, 1.0)
M8[:8] = 1.0
P8 = (U_old * M8) @ U_old.t()
e_open = U_old[:, 0]                     # M8[0] = 1.0 -> fully open direction
Wd = StubAdapter()
with torch.no_grad():
    Wd.lin.weight.copy_(torch.randn(S, S, generator=torch.Generator().manual_seed(41)) * 0.3)


def dr_old(u, _D=Wd, _P=P8):
    with torch.no_grad():
        _d = _D(u)
    return u + (_d - u) @ _P


def dr_new(u, _D=Wd, _P=P8):
    return u + (_D(u) - u) @ _P


def jac_probe(fn):
    u = torch.zeros(1, S, requires_grad=True)
    y = fn(u)
    (y @ e_open).sum().backward()
    return float(u.grad.norm())


g_old, g_new = jac_probe(dr_old), jac_probe(dr_new)
check("old detach-D kills the Jacobian on open modes", g_old < 1e-6, "|g|=%.2e" % g_old)
check("frozen-param D keeps the input Jacobian", g_new > 1e-2, "|g|=%.4f" % g_new)
with torch.no_grad():
    Wd.lin.weight.requires_grad_(False)
check("freezing removes only the parameter gradient", not Wd.lin.weight.requires_grad)
u2 = torch.zeros(1, S, requires_grad=True)
(dr_new(u2) @ e_open).sum().backward()
check("input gradient survives parameter freezing", float(u2.grad.norm()) > 1e-2,
      "|g|=%.4f" % float(u2.grad.norm()))

# --- W2 sanity: identity, pure shift, pure scale
mu4, cov4 = means[:4], covs[:4]
w2_same = gaussian_w2_sq(mu4, cov4, mu4, cov4)
check("W2(X,X) = 0 (float32)", float(w2_same.abs().max()) < 1e-4,
      "max=%.2e" % float(w2_same.abs().max()))
delta = torch.zeros(S); delta[0] = 2.0
w2_shift = gaussian_w2_sq(mu4 + delta, cov4, mu4, cov4)
check("W2 shift equals ||dmu||^2",
      float((w2_shift - 4.0).abs().max()) < 1e-3, "max|err|=%.2e" % float((w2_shift - 4.0).abs().max()))
w2_scale = gaussian_w2_sq(mu4, 0.25 * cov4, mu4, cov4)
tr4 = torch.diagonal(cov4, dim1=-2, dim2=-1).sum(-1)
check("W2 scale = (1+a-2*sqrt(a)) tr(Sigma)",
      float(((w2_scale - 0.25 * tr4) / tr4.clamp_min(1e-6)).abs().max()) < 0.02,
      "rel err=%.4f" % float(((w2_scale - 0.25 * tr4) / tr4.clamp_min(1e-6)).abs().max()))
w2_collapse = gaussian_w2_sq(mu4, 1e-4 * cov4, mu4, cov4)
check("W2 detects covariance collapse", float(w2_collapse.min()) > 0.9 * float(tr4.min()),
      "min=%.3f vs tr=%.3f" % (float(w2_collapse.min()), float(tr4.min())))

os.environ["GLIA_ECAFR2"] = "1"
ctl5 = LEBTController(appr, S=S, floor_D=0.05, shared=False)
check("ecafr2 switches on", bool(ctl5.ecafr2 and ctl5.ecafr2_dist and ctl5.ecafr2_between))
ctl5.U_old = U_old
ctl5.M_D = M8.clone()
ctl5.P_D = P8.clone()
ctl5.fisher = f
ctl5._ecaf_task_init(appr, C, t=1)
ctl5.ecaf_cap = torch.linspace(0.0, 0.5, C)
w5 = ctl5.ecafr2_capture_weight()
check("capture weight bounded in [1, 1+a_max]",
      float(w5.min()) >= 1.0 - 1e-9 and float(w5.max()) <= 1.5 + 1e-9,
      "w in [%.3f, %.3f]" % (float(w5.min()), float(w5.max())))
L_id = ctl5.ecafr2_distribution_loss(StubAdapter(), lambda u: u, ctl5._ecafr_stats, w5)
# NOTE: the loss has a SAMPLING FLOOR. With n samples in S dims the sample covariance
# differs from the true one by O(sqrt(2/n)), so identity A gives ~0.14 at n=96, not 0.
check("identity A + identity D -> only the sampling floor remains", float(L_id) < 0.30,
      "L=%.3f (floor ~sqrt(2/n))" % float(L_id))
n_old = ctl5.ecafr2_nsamp
ctl5.ecafr2_nsamp = 4 * n_old
L_id_big = ctl5.ecafr2_distribution_loss(StubAdapter(), lambda u: u, ctl5._ecafr_stats, w5)
ctl5.ecafr2_nsamp = n_old
check("more samples lowers the floor", float(L_id_big) < 0.75 * float(L_id),
      "L(4n)=%.3f vs L(n)=%.3f" % (float(L_id_big), float(L_id)))
check("cov ratio ~ 1 under identity", abs(ctl5._ecafr2_probe["cov_ratio"][-1] - 1.0) < 0.02,
      "ratio=%.4f" % ctl5._ecafr2_probe["cov_ratio"][-1])
bad2 = StubAdapter()
with torch.no_grad():
    bad2.lin.weight.copy_(torch.eye(S) * 0.05)
L_bad = ctl5.ecafr2_distribution_loss(bad2, lambda u: u, ctl5._ecafr_stats, w5)
check("collapsing A -> large distribution loss", float(L_bad) > float(L_id) + 1.0,
      "L=%.2f vs %.2e" % (float(L_bad), float(L_id)))
check("cov ratio detects the collapse", ctl5._ecafr2_probe["cov_ratio"][-1] < 0.05,
      "ratio=%.4f" % ctl5._ecafr2_probe["cov_ratio"][-1])
ad5 = StubAdapter()
with torch.no_grad():
    ad5.lin.weight.copy_(torch.randn(S, S, generator=torch.Generator().manual_seed(42)) * 0.3)
L5 = ctl5.ecafr2_distribution_loss(ad5, lambda u: u, ctl5._ecafr_stats, w5)
L5.backward()
check("distribution loss gradient reaches the adapter",
      float(ad5.lin.weight.grad.abs().sum()) > 0)
# --- 8b. the distribution objective is INVARIANT to the null space of D ---------
# This documents the round-6 failure mechanism: D(A(z)) can be perfectly matched while
# A(z) is displaced arbitrarily far along ker(J_D), which is what the Bayes readout
# actually consumes. A synthetic D that annihilates e_0 is the minimal witness.
e0 = torch.zeros(S); e0[0] = 1.0
D_null = StubAdapter()
with torch.no_grad():
    D_null.lin.weight.copy_(torch.eye(S) - torch.outer(e0, e0))   # D(u) = u - (u.e0) e0


def A_shift(c):
    ad = StubAdapter()
    with torch.no_grad():
        ad.lin.weight.copy_(torch.eye(S) + c * torch.outer(e0, e0))
    ad.lin.weight.requires_grad_(False)
    return ad


w_flat2 = torch.ones(C)
# reseed the controller's private generator so BOTH calls see the same Gaussian draws
# (otherwise the difference only measures Monte-Carlo noise, not the invariance).
ctl5._ecafr_gen.manual_seed(1234)
L0 = ctl5.ecafr2_distribution_loss(A_shift(0.0), lambda u: D_null(u), ctl5._ecafr_stats, w_flat2)
ctl5._ecafr_gen.manual_seed(1234)
L9 = ctl5.ecafr2_distribution_loss(A_shift(9.0), lambda u: D_null(u), ctl5._ecafr_stats, w_flat2)
check("null-space shift leaves the distribution loss unchanged (degeneracy)",
      float((L0 - L9).abs()) < 1e-6, "L(0)=%.6f L(9)=%.6f" % (float(L0), float(L9)))
_dup = D_null(A_shift(9.0)(means[:4])) - D_null(A_shift(0.0)(means[:4]))
check("D o A is literally identical for both shifts",
      float(_dup.abs().max()) < 1e-6, "max|d|=%.2e" % float(_dup.abs().max()))
mu_probe = ctl5._ecafr_stats["mu"][:1].clone()
dsp = (A_shift(9.0)(mu_probe) - mu_probe).norm().item()
check("...while the prototype is displaced by 9 feature units", dsp > 8.9, "shift=%.2f" % dsp)

del os.environ["GLIA_ECAFR2"]

print()
if FAIL:
    print("FAILED %d invariant(s): %s" % (len(FAIL), FAIL))
    sys.exit(1)
print("ALL ECAF INVARIANTS PASS")
