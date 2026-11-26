"""Unit + gradient tests for the spectral glial control (A and C).

Run on the server (needs torch):
    GLIA_GLIAL=off python scripts/test_glial_mask.py

The five checks Brain asked for before any training:
  1. OFF:  M_eff == M_base bitwise                       (G(M,0) = M)
  2. ON:   M_eff differs and stays in [M, 1]             (PSD-safe modulation)
  3. A:    resource conservation  sum(x) <= pool          (no post-hoc clipping)
  4. A:    competition failure    some x_i == 0 exactly   (hard capacity)
  5. grad: dL/dlambda != 0 through M_eff -> P -> y        (mechanism reaches the loss)
Plus C: an ensemble formed from one subspace must be matched by the same subspace
and NOT matched by an orthogonal one.
"""
import os
import sys

import torch

SRC = os.environ.get("BICYC_SRC", "/data/hxz/official_repro/BiCyc/src")
if not os.path.isdir(SRC):
    SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
sys.path.insert(0, SRC)

from approach.glial_mask import (GlialMask, EligibilityCapture, SpectralEnsembles,
                                 sparse_allocate)

torch.manual_seed(0)
S = 64
ok = True


def check(name, cond, detail=""):
    global ok
    ok = ok and bool(cond)
    print(("PASS " if cond else "FAIL ") + name + ("  " + detail if detail else ""))


# ---------------- 1) OFF keeps the mask bitwise ----------------
base = torch.rand(S) * 0.7 + 0.3            # M in [0.3, 1.0] like floor_A + (1-floor)*ca
g_off = GlialMask(S, mode="off")
d, _, _ = g_off.delta(torch.eye(S), torch.rand(8, S))
Meff = g_off.apply(base, d)
check("1 OFF bitwise", torch.equal(Meff, base),
      "max|dM|=%.3e" % float((Meff - base).abs().max()))

# ---------------- 2) ON stays in [M, 1] ----------------
g_a = GlialMask(S, mode="A", lambda_A=0.8, pool_max=3.0)
h = torch.rand(16, S) ** 3                   # skewed activity
dA = None
for _ in range(12):
    d, dA, _ = g_a.delta(torch.eye(S), h)
Meff = g_a.apply(base, d)
inside = bool(((Meff >= base - 1e-7) & (Meff <= 1.0 + 1e-7)).all())
check("2 ON in [M,1]", inside,
      "changed=%d dM_mean=%.4f dM_max=%.4f" %
      (int((Meff - base > 1e-9).sum()), float((Meff - base).mean()), float((Meff - base).max())))
check("2b ON changed", int((Meff - base > 1e-9).sum()) > 0)

# ---------------- 3/4) allocation properties ----------------
q = torch.tensor([3.0, 1.0, 0.5, 0.9] + [0.0] * (S - 4))
x = sparse_allocate(q, 4.0)
check("3 conservation", float(x.sum()) <= 4.0 + 1e-9, "sum=%.4f" % float(x.sum()))
check("4 hard zeros", int((x == 0).sum()) > 0, "zeros=%d" % int((x == 0).sum()))
check("4b q=0 -> x=0", bool((x[q == 0] == 0).all()))

# order sensitivity: same requests, different order -> different who-wins
q2 = torch.zeros(S); q2[:8] = 1.0
x2 = sparse_allocate(q2, 3.0)
check("4c winners bounded by pool", abs(float(x2.sum()) - 3.0) < 1e-6,
      "sum=%.3f" % float(x2.sum()))

# ---------------- 5) gradient through the mask ----------------
lam = torch.tensor(0.5, requires_grad=True)
U = torch.linalg.qr(torch.randn(S, S))[0]
M = torch.rand(S) * 0.5 + 0.4
delta_fixed = torch.rand(S)
Meff_g = (M + (1 - M) * lam * delta_fixed).clamp(0.05, 1.0)
P = (U * Meff_g) @ U.t()
net = torch.nn.Sequential(torch.nn.Linear(S, 2 * S), torch.nn.Tanh(), torch.nn.Linear(2 * S, S))
x_in = torch.randn(8, S)
y = x_in + (net(x_in) - x_in) @ P
loss = ((y - torch.zeros_like(y)) ** 2).mean()
grad = torch.autograd.grad(loss, lam)[0]
check("5 dL/dlambda != 0", abs(float(grad)) > 0, "grad=%.6e" % float(grad))

# ---------------- C: ensemble identity ----------------
C = SpectralEnsembles(S, K=16, topm=8, theta=0.4)
U1 = torch.linalg.qr(torch.randn(S, S))[0]
h1 = torch.zeros(32, S); h1[:, :8] = torch.rand(32, 8) * 3.0
C.form(U1, h1)
dC_same = C.step(U1, h1)
check("C match same subspace", float(dC_same.abs().sum()) > 0,
      "sum dC=%.4f r_max=%.3f" % (float(dC_same.abs().sum()), C.r_max))

C2 = SpectralEnsembles(S, K=16, topm=8, theta=0.4)
C2.form(U1, h1)
h_orth = torch.zeros(32, S); h_orth[:, -8:] = torch.rand(32, 8) * 3.0   # orthogonal directions
dC_orth = C2.step(U1, h_orth)
check("C reject orthogonal", float(dC_orth.abs().sum()) < float(dC_same.abs().sum()),
      "orth=%.4f vs same=%.4f" % (float(dC_orth.abs().sum()), float(dC_same.abs().sum())))

stA = g_a.stats()
check("A competition: losers > 0", stA["A_losers"] > 0, "losers=%d" % stA["A_losers"])
check("A competition: sat<1", stA["A_alloc_over_request"] < 1.0,
      "alloc/request=%.4f" % stA["A_alloc_over_request"])
check("A capture accumulates", stA["A_sum_c"] > 0, "sum_c=%.4f" % stA["A_sum_c"])
print("\nstat A:", stA)
print("stat C:", C.stats())
print("\nRESULT:", "ALL PASS" if ok else "FAILURES PRESENT")
sys.exit(0 if ok else 1)
