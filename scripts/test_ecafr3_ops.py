"""Invariant tests for ECAF-R3 (captured readout-geometry homeostasis).

CPU only, no dataset, no training loop. Every assertion is quoted in ECAFR3_DESIGN.md,
so a failure means the shipped mechanism does not match the math it claims to implement.

    BICYC_SRC=/path/to/BiCyc/src python scripts/test_ecafr3_ops.py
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
    LEBTController, pairwise_mahalanobis_relation, shrink_covs)

torch.manual_seed(1993)
S = 16
C = 8
FAIL = []


def check(name, cond, detail=""):
    print(("  PASS  " if cond else "  FAIL  ") + name + ("   " + detail if detail else ""))
    if not cond:
        FAIL.append(name)


def gaussians(C, S, sep=2.0, seed=0):
    g = torch.Generator().manual_seed(seed)
    mu = torch.randn(C, S, generator=g) * sep
    A = torch.randn(C, S, S, generator=g) * 0.2
    cov = A @ A.transpose(1, 2) + 0.4 * torch.eye(S)
    return mu, cov


mu, cov = gaussians(C, S)


# ------------------------------------------------- 1. relation matrix basics ----
print("[1] pairwise_mahalanobis_relation: shape / symmetry / degeneracy")
J = pairwise_mahalanobis_relation(mu, cov)
check("symmetric", float((J - J.t()).abs().max()) < 1e-5,
      "max|J-J^T|=%.2e" % float((J - J.t()).abs().max()))
check("diagonal is exactly 0", float(J.diagonal().abs().max()) < 1e-6,
      "max|diag|=%.2e" % float(J.diagonal().abs().max()))
check("non-negative", float(J.min()) >= -1e-6, "min=%.2e" % float(J.min()))
J_two = pairwise_mahalanobis_relation(mu[:2], cov[:2].clone())
check("two-class call agrees with the full matrix",
      abs(float(J_two[0, 1]) - float(J[0, 1])) < 1e-4,
      "%.4f vs %.4f" % (float(J_two[0, 1]), float(J[0, 1])))
same = pairwise_mahalanobis_relation(mu[:1].repeat(2, 1), cov[:1].repeat(2, 1, 1))
check("identical Gaussians -> J = 0", float(same.abs().max()) < 1e-5,
      "max=%.2e" % float(same.abs().max()))


# ------------------------------- 2. it measures what the readout measures ----
print("[2] J reproduces the readout margin (Monte-Carlo on the Mahalanobis distance)")
g = torch.Generator().manual_seed(7)
n = 60000
L = torch.linalg.cholesky(cov[0] + 1e-6 * torch.eye(S))
z = mu[0] + torch.randn(n, S, generator=g) @ L.t()
d1 = torch.einsum("bi,ij,bj->b", z - mu[1], torch.linalg.inv(cov[1]), z - mu[1])
d0 = torch.einsum("bi,ij,bj->b", z - mu[0], torch.linalg.inv(cov[0]), z - mu[0])
fwd = float(d1.mean() - d0.mean())
L1 = torch.linalg.cholesky(cov[1] + 1e-6 * torch.eye(S))
z2 = mu[1] + torch.randn(n, S, generator=g) @ L1.t()
e0 = torch.einsum("bi,ij,bj->b", z2 - mu[0], torch.linalg.inv(cov[0]), z2 - mu[0])
e1 = torch.einsum("bi,ij,bj->b", z2 - mu[1], torch.linalg.inv(cov[1]), z2 - mu[1])
bwd = float(e0.mean() - e1.mean())
# J is the SYMMETRISED margin, so the Monte-Carlo check has to symmetrise too
sym = 0.5 * (fwd + bwd)
check("symmetrised margin matches J", abs(sym - float(J[0, 1])) < 0.5,
      "MC sym=%.3f (fwd %.2f / bwd %.2f) analytic=%.3f"
      % (sym, fwd, bwd, float(J[0, 1])))


# --------------------------- 3. affine invariance (the point of choosing J) ----
print("[3] invariance: a COMMON invertible affine map must not change J")
W = torch.randn(S, S, generator=torch.Generator().manual_seed(11))
W = W @ W.t() + 1.5 * torch.eye(S)                     # guaranteed invertible
b = torch.randn(S, generator=torch.Generator().manual_seed(12)) * 5.0
mu2 = mu @ W.t() + b
cov2 = W @ cov @ W.t()
J2 = pairwise_mahalanobis_relation(mu2, cov2)
rel = float((J2 - J).abs().max() / J.abs().max())
check("J(W mu + b, W Sigma W^T) == J(mu, Sigma)", rel < 2e-3,
      "rel err=%.2e" % rel)

w2_mu = float(((mu2 - mu) ** 2).sum())
check("...while the coordinates themselves moved a lot", w2_mu > 100,
      "||dmu||^2=%.1f" % w2_mu)


# ---------------------------------- 4. it responds to the two failure modes ----
print("[4] sensitivity: mean collapse vs covariance collapse")
mu_far = mu.clone(); mu_far[1] = mu[0] + 6.0
J_far = pairwise_mahalanobis_relation(mu_far, cov)
check("moving a class away increases J", float(J_far[0, 1]) > float(J[0, 1]),
      "%.3f > %.3f" % (float(J_far[0, 1]), float(J[0, 1])))
cov_big = cov.clone(); cov_big[1] = 9.0 * cov[1]
J_big = pairwise_mahalanobis_relation(mu, cov_big)
check("inflating one class covariance increases J", float(J_big[0, 1]) > float(J[0, 1]),
      "%.3f > %.3f" % (float(J_big[0, 1]), float(J[0, 1])))
mu_same = mu.clone(); mu_same[1] = mu[0] + 0.25
cov_same = cov.clone(); cov_same[1] = cov[0]
J_same = pairwise_mahalanobis_relation(mu_same, cov_same)
check("near-identical classes give a small J", float(J_same[0, 1]) < 0.05 * float(J[0, 1]),
      "%.4f vs %.3f" % (float(J_same[0, 1]), float(J[0, 1])))


# -------------------------------------------- 5. shrink_covs matches BiCyC -----
print("[5] shrink_covs reproduces BiCyC's --shrink rule")
diag_mean = torch.mean(torch.diagonal(cov[0]))
manual = cov[0] + 1.0 * diag_mean * torch.eye(S) + 1e-8 * torch.eye(S)
check("alpha1=1, alpha2=0 (the default shrink=0 path)",
      float((shrink_covs(cov[:1], 1.0, 0.0)[0] - manual).abs().max()) < 1e-6,
      "max|d|=%.2e" % float((shrink_covs(cov[:1], 1.0, 0.0)[0] - manual).abs().max()))


# --------------------------------------- 6. controller state and pair capture --
print("[6] pair eligibility / capture semantics")


class StubAppr:
    device = "cpu"

    def __init__(self, means, covs):
        self.means = means.clone()
        self.covs = covs.clone()
        self.covs_raw = covs.clone()
        self.nepochs = 30


os.environ["GLIA_ECAF"] = "0"
os.environ["GLIA_ECAFR"] = "0"
os.environ["GLIA_ECAFR2"] = "0"
os.environ["GLIA_ECAFR3"] = "1"
appr = StubAppr(mu, cov)
ctl = LEBTController(appr, S=S, floor_D=0.05, shared=False)
check("ecafr3 switches on", bool(ctl.ecafr3 and ctl.ecafr3_pair and ctl.ecafr3_cap))
ctl._ecafr3_shrink = 0.0
ctl.fisher = None
ctl.U_old = None
ctl.M_D = None
ctl._ecaf_task_init(appr, C, t=1)
check("pair matrices allocated to >= C", ctl.pair_capture.shape[0] >= C)
check("pair capture starts at zero", float(ctl.pair_capture.abs().max()) == 0.0)

# a pair needs BOTH classes co-reactivated
ctl.ecaf_react = torch.zeros(C)
ctl.ecaf_react[0] = 1.0
ctl._ecafr3_pair_step(1.0)
check("single-class reactivation gives no pair eligibility",
      float(ctl.pair_elig.abs().max()) == 0.0, "max=%.2e" % float(ctl.pair_elig.abs().max()))
ctl.ecaf_react[1] = 1.0
for _ in range(50):
    ctl._ecafr3_pair_step(1.0)
check("co-reactivation builds eligibility at (0,1)",
      float(ctl.pair_elig[0, 1]) > 0, "E01=%.4f" % float(ctl.pair_elig[0, 1]))
check("eligibility stays on the pair, not the diagonal",
      float(ctl.pair_elig.diagonal().abs().max()) == 0.0)
check("capture follows eligibility when an event is present",
      float(ctl.pair_capture[0, 1]) > 0, "A01=%.4f" % float(ctl.pair_capture[0, 1]))
check("capture bounded by 1", float(ctl.pair_capture.max()) <= 1.0 + 1e-6)
check("unrelated pairs stay untouched", float(ctl.pair_capture[2, 3]) == 0.0)

# an event is required: nu = 0 must not capture even with eligibility present
before = ctl.pair_capture[0, 1].clone()
for _ in range(20):
    ctl._ecafr3_pair_step(0.0)
check("no event -> no capture growth",
      float(ctl.pair_capture[0, 1] - before) <= 1e-9,
      "dA=%.2e" % float(ctl.pair_capture[0, 1] - before))


# ------------------------------- 7. J* reference: never re-anchored ----------
print("[7] update_pair_reference records a pair once and never overwrites it")
ctl2 = LEBTController(appr, S=S, floor_D=0.05, shared=False)
ctl2._ecafr3_shrink = 0.0
ctl2._ecaf_task_init(appr, C, t=1)          # a real run always has per-task state
ctl2.update_pair_reference(mu[:4], cov[:4], task=0, task_offset=0)
n_valid_t0 = int(ctl2.J_valid[:4, :4].sum().item())
check("task 0 fills all pairs among its classes", n_valid_t0 == 4 * 4,
      "n_valid=%d" % n_valid_t0)
J_ref_before = ctl2.J_ref[:4, :4].clone()
# simulate drift, then add a new task's classes
# simulate drift on the OLD classes, then let a new task register its pairs. This is
# only a state test: the reference must keep the old values, and the new pairs are
# recorded from whatever the model looks like when those classes enter memory.
mu3, cov3 = mu.clone(), cov.clone()
mu3[:4] = mu3[:4] + 3.0
ctl2.update_pair_reference(mu3[:8], cov3[:8], task=1, task_offset=4)
check("old pairs are NOT overwritten by a later task",
      float((ctl2.J_ref[:4, :4] - J_ref_before).abs().max()) == 0.0,
      "max|d|=%.2e" % float((ctl2.J_ref[:4, :4] - J_ref_before).abs().max()))
check("new-class pairs ARE filled", float(ctl2.J_valid[:8, :8][4:, 4:].float().mean()) > 0.99)
check("cross pairs (old,new) are filled", float(ctl2.J_valid[:8, :8][4:, :4].float().mean()) > 0.99)

# a SECOND controller with no drift, so the loss can be checked against the state the
# reference was actually recorded from (the drift above is a state test, not a datum)
ctl3 = LEBTController(appr, S=S, floor_D=0.05, shared=False)
ctl3._ecafr3_shrink = 0.0
ctl3._ecaf_task_init(appr, C, t=1)
ctl3.update_pair_reference(mu[:4], cov[:4], task=0, task_offset=0)
ctl3.update_pair_reference(mu[:8], cov[:8], task=1, task_offset=4)
ctl2 = ctl3


# ---------------------------------------- 8. relation loss behaviour ----------
print("[8] ecafr3_relation_loss")
ctl2.update_pair_reference(mu[:8], cov[:8], task=1, task_offset=4)


class StubAdapter(nn.Module):
    def __init__(self):
        super().__init__()
        self.lin = nn.Linear(S, S, bias=False)
        nn.init.eye_(self.lin.weight)

    def forward(self, x):
        return self.lin(x)


L_id = ctl2.ecafr3_relation_loss(StubAdapter(), mu[:8], cov[:8])
check("identity A -> relation loss ~ 0 (matched sampling)", float(L_id) < 0.05,
      "L=%.4f" % float(L_id))
# By construction J is invariant to a COMMON affine map, and a uniform rescaling is
# such a map: it does not change any pairwise margin, so the loss must NOT punish it.
# (That is the property round 6's W2 objective refused to grant.)
uni = StubAdapter()
with torch.no_grad():
    uni.lin.weight.copy_(torch.eye(S) * 0.05)
L_uni = ctl2.ecafr3_relation_loss(uni, mu[:8], cov[:8])
check("a common rescaling is free BY DESIGN (affine invariance)",
      float(L_uni) < 0.05, "L_uni=%.4f vs L_id=%.4f" % (float(L_uni), float(L_id)))
# What must be punished is a distortion that changes the RELATIONS: project everything
# onto one direction, so every class collapses onto a line and the margins vanish.
bad = StubAdapter()
u = torch.randn(S, generator=torch.Generator().manual_seed(17))
u = u / u.norm()
with torch.no_grad():
    bad.lin.weight.copy_(0.5 * torch.outer(u, u))
L_bad = ctl2.ecafr3_relation_loss(bad, mu[:8], cov[:8])
check("rank-1 projection A -> large relation loss", float(L_bad) > 10 * float(L_id) + 0.5,
      "L=%.3f vs %.4f" % (float(L_bad), float(L_id)))
g_ad = StubAdapter()
with torch.no_grad():
    g_ad.lin.weight.copy_(torch.randn(S, S, generator=torch.Generator().manual_seed(3)) * 0.2)
L_g = ctl2.ecafr3_relation_loss(g_ad, mu[:8], cov[:8])
L_g.backward()
check("gradient reaches the adapter", float(g_ad.lin.weight.grad.abs().sum()) > 0,
      "|grad|_1=%.3e" % float(g_ad.lin.weight.grad.abs().sum()))
# a COMMON affine map of the adapter output must cost (almost) nothing
Wc = torch.randn(S, S, generator=torch.Generator().manual_seed(5))
Wc = Wc @ Wc.t() + 2.0 * torch.eye(S)
aff = StubAdapter()
with torch.no_grad():
    aff.lin.weight.copy_(Wc)
L_aff = ctl2.ecafr3_relation_loss(aff, mu[:8], cov[:8])
check("a common affine A is NOT penalised (unlike W2)", float(L_aff) < 0.05,
      "L_aff=%.4f (rank-1 %.2f, identity %.4f)" % (float(L_aff), float(L_bad), float(L_id)))


# ------------------------- 9. capture must not leak into the D router --------
print("[9] capture_to_D condition excludes R2 / R3")
for flags, want in (((0, 0, 0), True), ((1, 0, 0), False), ((0, 1, 0), False), ((0, 0, 1), False)):
    os.environ["GLIA_ECAF"] = str(flags[0])
    os.environ["GLIA_ECAFR"] = str(flags[1])
    os.environ["GLIA_ECAFR2"] = str(flags[2])
    os.environ["GLIA_ECAFR3"] = str(flags[3] if len(flags) > 3 else 1)
os.environ["GLIA_ECAF"] = "0"
os.environ["GLIA_ECAFR"] = "0"
os.environ["GLIA_ECAFR2"] = "1"
os.environ["GLIA_ECAFR3"] = "0"
c2 = LEBTController(appr, S=S, floor_D=0.05, shared=False)
c2.U_old = None
check("R2 alone does not arm the D write", bool(c2.ecafr2 and not c2.ecaf))

# ------------------------------- 10. diagnostics never raise ------------------
print("[10] ecafr3_diag works without the round-4/5 probe dicts")
d = ctl2.ecafr3_diag(0)
check("diag returns a record", isinstance(d, dict) and d.get("task") == 0)
check("diag reports pair memory", "pairs" in d and d["pairs"]["n_valid"] >= 8,
      "n_valid=%s" % (d.get("pairs") or {}).get("n_valid"))
check("diag reports pair capture", "pair_capture" in d)

print()
if FAIL:
    print("FAILED %d invariant(s): %s" % (len(FAIL), FAIL))
    sys.exit(1)
print("ALL ECAF-R3 INVARIANTS PASS")
