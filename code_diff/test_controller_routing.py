"""Controller-level tests for the A/D spectral routers (Brain 2026-11-26).

Why this file exists
--------------------
`glial_step` used to do, when `shared=1`:

    self.P_D.copy_(self.P_A)

P_A is built in the NEW basis (U_new), P_D in the OLD basis (U_old).  Both are
64x64, so the shape check never complained -- but the old-space router silently
became a new-space matrix.  This is a coordinate-system error, not a float
rounding issue, and it fires on EVERY batch whenever GLIAL is on.

These tests are deliberately independent of the training loop: they build a
synthetic controller with U_old != U_new and check the invariants directly.

Run:  PYTHONPATH=src python src/approach/test_controller_routing.py
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

import torch

from approach.glial_mask import GlialMask
from approach.lebt_controller import LEBTController, LEBTSpectralTransport

FAIL = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + detail if detail else ""))
    if not cond:
        FAIL.append(name)


def rand_orth(S: int, seed: int) -> torch.Tensor:
    g = torch.Generator().manual_seed(seed)
    Q, R = torch.linalg.qr(torch.randn(S, S, generator=g))
    return Q * torch.sign(torch.diagonal(R)).unsqueeze(0)


def make_ctrl(S=8, shared=True, same_basis=False, seed=7):
    U_old = rand_orth(S, seed)
    U_new = U_old.clone() if same_basis else rand_orth(S, seed + 1)
    M_A = torch.linspace(0.20, 1.00, S)
    M_D = M_A.clone() if shared else torch.linspace(0.10, 0.80, S)
    ctrl = SimpleNamespace(
        U_old=U_old, U_new=U_new, M_A=M_A, M_D=M_D,
        P_A=(U_new * M_A) @ U_new.t(),
        P_D=(U_old * M_D) @ U_old.t(),
        shared=shared, glial=None,
        glial_writes=0, glial_skips=0,
        glial_dM_D_max=0.0, glial_coord_err=0.0,
    )
    return ctrl


def build_P(U, M):
    return (U * M) @ U.t()


def main() -> int:
    S = 8
    z = torch.randn(32, S, generator=torch.Generator().manual_seed(11))

    # ---------------------------------------------------------------- test 1
    # zero modulation must be a TRUE no-op: buffers bitwise unchanged, no writes
    ctrl = make_ctrl(S)
    ctrl.glial = GlialMask(S, mode="A", lambda_A=0.0)
    pa0, pd0 = ctrl.P_A.clone(), ctrl.P_D.clone()
    LEBTController.glial_step(ctrl, z)
    check("T1 zero-mod P_A bitwise unchanged", torch.equal(ctrl.P_A, pa0))
    check("T1 zero-mod P_D bitwise unchanged", torch.equal(ctrl.P_D, pd0))
    check("T1 zero-mod no buffer write", ctrl.glial_writes == 0 and ctrl.glial_skips == 1,
          f"writes={ctrl.glial_writes} skips={ctrl.glial_skips}")

    # ---------------------------------------------------------------- test 1b
    # GLIA_GLIAL=off (glial is None) must also be a true no-op
    ctrl = make_ctrl(S)
    ctrl.glial = None
    pa0, pd0 = ctrl.P_A.clone(), ctrl.P_D.clone()
    LEBTController.glial_step(ctrl, z)
    check("T1b off-path P_A/P_D bitwise unchanged",
          torch.equal(ctrl.P_A, pa0) and torch.equal(ctrl.P_D, pd0))
    check("T1b off-path counts no writes", ctrl.glial_writes == 0 and ctrl.glial_skips == 0)

    # ---------------------------------------------------------------- test 2
    # new-space invariant: P_A == U_new diag(M_eff) U_new^T
    ctrl = make_ctrl(S)
    g = GlialMask(S, mode="A", lambda_A=0.5)
    ctrl.glial = g
    pa_before = ctrl.P_A.clone()
    LEBTController.glial_step(ctrl, z)
    delta = (0.5 * g.last_dA).clamp(0.0, 1.0)
    Meff = ctrl.M_A + (1.0 - ctrl.M_A) * delta
    P_A_exp = build_P(ctrl.U_new, Meff)
    err_a = float((ctrl.P_A - P_A_exp).abs().max())
    check("T2 P_A rebuilt in U_new", err_a < 1e-6, f"max|err|={err_a:.2e}")
    check("T2 P_A actually moved", float((ctrl.P_A - pa_before).abs().max()) > 1e-6)

    # ---------------------------------------------------------------- test 3
    # old-space invariant: P_D == U_old diag(M_D + diag(U_old^T dP U_old)) U_old^T
    dM = Meff - ctrl.M_A
    d_old = torch.diagonal(ctrl.U_old.t() @ (ctrl.U_new * dM) @ ctrl.U_new.t() @ ctrl.U_old)
    M_D_exp = (ctrl.M_D + d_old.clamp_min(0.0)).clamp(0.0, 1.0)
    P_D_exp = build_P(ctrl.U_old, M_D_exp)
    err_d = float((ctrl.P_D - P_D_exp).abs().max())
    check("T3 P_D rebuilt in U_old", err_d < 1e-6, f"max|err|={err_d:.2e}")

    # the historical bug signature: P_D would equal a NEW-basis matrix
    P_D_wrong = build_P(ctrl.U_new, M_D_exp)
    gap_wrong = float((ctrl.P_D - P_D_wrong).abs().max())
    gap_ap = float((ctrl.P_D - ctrl.P_A).abs().max())
    check("T3 P_D is NOT the new-basis matrix", gap_wrong > 1e-2, f"gap={gap_wrong:.3f}")
    check("T3 P_D is NOT a copy of P_A", gap_ap > 1e-2, f"gap={gap_ap:.3f}")

    # ---------------------------------------------------------------- test 4
    # routing output: forward through both routers must match the analytic form
    torch.manual_seed(3)
    net = torch.nn.Linear(S, S, bias=False)
    x = torch.randn(16, S, generator=torch.Generator().manual_seed(5))
    y_D = LEBTSpectralTransport(net, ctrl.P_D)(x)
    y_A = LEBTSpectralTransport(net, ctrl.P_A)(x)
    exp_D = x + (net(x) - x) @ ctrl.P_D
    exp_A = x + (net(x) - x) @ ctrl.P_A
    check("T4 D router output matches analytic", float((y_D - exp_D).abs().max()) < 1e-6)
    check("T4 A router output matches analytic", float((y_A - exp_A).abs().max()) < 1e-6)
    check("T4 A and D outputs differ", float((y_D - y_A).abs().max()) > 1e-3,
          f"max|diff|={float((y_D - y_A).abs().max()):.3f}")

    # ---------------------------------------------------------------- test 5
    # degenerate case: when U_old == U_new the projection reduces to shared dM,
    # so P_D must equal P_A (sanity check of the formula, not of the basis)
    ctrl = make_ctrl(S, same_basis=True)
    g = GlialMask(S, mode="A", lambda_A=0.5)
    ctrl.glial = g
    LEBTController.glial_step(ctrl, z)
    check("T5 U_old==U_new => P_D==P_A", float((ctrl.P_D - ctrl.P_A).abs().max()) < 1e-6)

    # ---------------------------------------------------------------- test 6
    # diagnostic record must expose the routing bookkeeping
    ctrl = make_ctrl(S)
    ctrl.glial = GlialMask(S, mode="A", lambda_A=0.5)
    LEBTController.glial_step(ctrl, z)
    rec = LEBTController.glial_diag(ctrl, 1)
    need = {"glial_writes", "glial_skips", "glial_dM_D_max", "glial_coord_err", "shared"}
    check("T6 diag exposes routing fields", need.issubset(rec.keys()),
          f"missing={sorted(need - set(rec))}")

    print("\nRESULT:", "ALL PASS" if not FAIL else f"{len(FAIL)} FAIL -> {FAIL}")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
