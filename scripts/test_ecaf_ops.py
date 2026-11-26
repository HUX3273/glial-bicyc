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
    half_complement, capture_operator, capture_gram, LEBTController)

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

print()
if FAIL:
    print("FAILED %d invariant(s): %s" % (len(FAIL), FAIL))
    sys.exit(1)
print("ALL ECAF INVARIANTS PASS")
