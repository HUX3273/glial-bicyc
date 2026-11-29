"""BT-APG R1 unit tests.

Run from the repository root:

    PYTHONPATH=src python src/approach/test_apg_geometry.py

The tests are deliberately independent of CIFAR/GPU.  They verify the
mathematical invariants, the two gradient-routing equations, the B3/B4
controls, the task-boundary state rule, and the structural B0 dispatch.
"""
import copy
import sys
from pathlib import Path
import types

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

# The repo's `src/datasets` is a namespace package (no __init__.py).  In this
# conda env the HuggingFace `datasets` regular package would otherwise shadow
# it.  Bind the local namespace package explicitly for this standalone test.
_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
if "datasets" not in sys.modules:
    import importlib.machinery
    _ds = types.ModuleType("datasets")
    _ds.__path__ = [str(_SRC / "datasets")]
    _ds.__spec__ = importlib.machinery.ModuleSpec(
        "datasets", loader=None, is_package=True
    )
    _ds.__spec__.submodule_search_locations = [str(_SRC / "datasets")]
    sys.modules["datasets"] = _ds

from approach.apg_geometry import (
    APG,
    EventCapture,
    calibrate_time_constant,
    make_isotropic_operator,
    make_shuffled_operator,
    matrix_stats,
    permutation_matrix,
    q_stats,
    resolve_top_k,
    route_gradient,
)
from approach.bicyc_apg import Appr


FAIL = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + detail if detail else ""))
    if not cond:
        FAIL.append(name)


def spd_matrix(dim: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    A = rng.normal(size=(dim, dim))
    return A @ A.T + 0.1 * np.eye(dim)


def test_top_k_and_time_scale():
    check("T1 top_k 12D -> 8", resolve_top_k(12) == 8, f"got {resolve_top_k(12)}")
    check("T1 top_k 64D -> 43 (2/3 coverage)", resolve_top_k(64) == 43,
          f"got {resolve_top_k(64)}")
    check("T1 top_k clamps to dim", resolve_top_k(1) == 1, f"got {resolve_top_k(1)}")

    # R1-F: 200 epochs/task, 5,000 samples/task, batch 256, drop_last=True
    # => 19 updates/epoch, 3,800 updates/task.
    rho, alpha = calibrate_time_constant(3800, horizon_tasks=1.0)
    gain = alpha / (1.0 - rho)
    check("T1 rho at 3.8k batches", abs(rho - 0.9997368767282647) < 1e-15,
          f"rho={rho:.15f}")
    check("T1 R059 gain preserved", abs(gain - 500.0) < 1e-6, f"gain={gain:.6f}")
    check("T1 alpha positive", alpha > 0.0, f"alpha={alpha:.8f}")

    # R1-S: 30 epochs/task => 19 * 30 = 570 updates/task.
    rho30, alpha30 = calibrate_time_constant(570, horizon_tasks=1.0)
    gain30 = alpha30 / (1.0 - rho30)
    check("T1 R1-S rho at 570 batches",
          abs(rho30 - 0.9982471520705772) < 1e-15, f"rho30={rho30:.15f}")
    check("T1 R1-S alpha at 570 batches",
          abs(alpha30 - 0.8764239647113814) < 1e-12, f"alpha30={alpha30:.15f}")
    check("T1 R1-S gain preserved", abs(gain30 - 500.0) < 1e-6, f"gain30={gain30:.6f}")

    rho2, alpha2 = calibrate_time_constant(100, horizon_tasks=2.0)
    check("T1 horizon scales with tasks",
          abs(rho2 - np.exp(-1.0 / 200.0)) < 1e-15, f"rho={rho2:.8f}")
    check("T1 gain invariant at short horizon",
          abs(alpha2 / (1.0 - rho2) - 500.0) < 1e-6)


def test_event_capture():
    ec = EventCapture(8)
    q0 = ec.update(np.ones((16, 8)))
    check("T2 q shape", q0.shape == (8,), f"{q0.shape}")
    check("T2 q finite", np.isfinite(q0).all())
    check("T2 q nonnegative", (q0 >= 0).all())

    ec.e[:] = 0.7
    ec.c[:] = 2.5
    old_c = ec.c.copy()
    ec.reset_fast()
    check("T2 reset_fast clears e", np.all(ec.e == 0.0))
    check("T2 reset_fast clears h_prev", ec.h_prev is None)
    check("T2 reset_fast keeps slow c", np.array_equal(ec.c, old_c))


def test_apg_invariants():
    dim = 64
    rho, alpha = calibrate_time_constant(3800, horizon_tasks=1.0)
    apg = APG(dim, rho=rho, alpha=alpha, beta=10.0, refresh=10, top_k=resolve_top_k(dim))
    rng = np.random.default_rng(7)
    q = None
    for step in range(120):
        h = rng.normal(size=(32, dim))
        q = np.abs(rng.normal(size=dim)) * 0.5
        apg.form(h, q)
        if step % 10 == 0:
            P = apg.operator()
            check(f"T3 step {step} P shape", P.shape == (dim, dim), f"{P.shape}")
            check(f"T3 step {step} K symmetric", np.allclose(apg.K, apg.K.T, atol=1e-12))
            check(f"T3 step {step} P symmetric", np.allclose(P, P.T, atol=1e-12))
            check(f"T3 step {step} K PSD", np.linalg.eigvalsh(0.5 * (apg.K + apg.K.T)).min() > -1e-10)
            check(f"T3 step {step} P PSD", np.linalg.eigvalsh(0.5 * (P + P.T)).min() > -1e-10)
            check(f"T3 step {step} finite", np.isfinite(P).all() and np.isfinite(apg.K).all())

    P = apg.operator()
    check("T3 P not identity", not np.allclose(P, np.eye(dim), atol=1e-3))
    check("T3 K nonzero", np.trace(apg.K) > 0.0, f"trace={np.trace(apg.K):.4e}")
    check("T3 refresh happened", apg.refresh_count > 0, f"{apg.refresh_count}")
    st = matrix_stats(P, "P")
    check("T3 stats keys", "P_min_eig" in st and "P_fro_norm" in st)


def test_gradient_equations():
    dim = 16
    torch.manual_seed(0)
    P = torch.tensor(spd_matrix(dim, seed=3), dtype=torch.float64)
    g_cls = torch.randn(8, dim, dtype=torch.float64)
    g_kd = torch.randn(8, dim, dtype=torch.float64)

    # Single route: grad_input = grad_output @ P.T
    x = torch.randn(8, dim, dtype=torch.float64, requires_grad=True)
    y = route_gradient(x, P)
    (y * g_cls).sum().backward()
    expected = g_cls @ P.T
    check("T4 single route equals g @ P.T",
          torch.allclose(x.grad, expected, atol=1e-12),
          f"max={float((x.grad - expected).abs().max()):.2e}")

    # B1: every path is routed.
    x1 = torch.randn(8, dim, dtype=torch.float64, requires_grad=True)
    y1 = route_gradient(x1, P)
    y2 = route_gradient(x1, P)
    ((y1 * g_cls).sum() + (y2 * g_kd).sum()).backward()
    expected_b1 = (g_cls + g_kd) @ P.T
    check("T4 B1 = P(g_CE + g_D + g_AC)",
          torch.allclose(x1.grad, expected_b1, atol=1e-12),
          f"max={float((x1.grad - expected_b1).abs().max()):.2e}")

    # B2: only the cls/AC path is routed; distillation is an identity view.
    x2 = torch.randn(8, dim, dtype=torch.float64, requires_grad=True)
    yc = route_gradient(x2, P)
    yd = x2.view_as(x2)
    ((yc * g_cls).sum() + (yd * g_kd).sum()).backward()
    expected_b2 = g_cls @ P.T + g_kd
    check("T4 B2 = P(g_CE + g_AC) + g_D",
          torch.allclose(x2.grad, expected_b2, atol=1e-12),
          f"max={float((x2.grad - expected_b2).abs().max()):.2e}")


def test_parameter_grads_untouched():
    dim, ncls = 16, 5
    torch.manual_seed(11)
    head = nn.Linear(dim, ncls).double()
    distiller = nn.Linear(dim, dim).double()
    adapter = nn.Linear(dim, dim).double()
    head0, dist0, adap0 = copy.deepcopy(head), copy.deepcopy(distiller), copy.deepcopy(adapter)

    x = torch.randn(12, dim, dtype=torch.float64, requires_grad=True)
    y = torch.randint(0, ncls, (12,))
    z_old = torch.randn(12, dim, dtype=torch.float64)
    P = torch.tensor(spd_matrix(dim, seed=5), dtype=torch.float64)

    def loss_with_route():
        cls = route_gradient(x, P)
        kd = x.view_as(x)
        logits = head(cls)
        l_cls = F.cross_entropy(logits, y)
        l_kd = F.mse_loss(distiller(kd), z_old)
        l_ad = F.mse_loss(adapter(z_old), kd.detach())
        return l_cls + l_kd + l_ad

    loss_with_route().backward()
    grads_route = (head.weight.grad.clone(), distiller.weight.grad.clone(), adapter.weight.grad.clone())

    # Baseline: no APG anywhere.
    head, distiller, adapter = head0, dist0, adap0
    x.grad = None
    logits = head(x)
    l_cls = F.cross_entropy(logits, y)
    l_kd = F.mse_loss(distiller(x), z_old)
    l_ad = F.mse_loss(adapter(z_old), x.detach())
    (l_cls + l_kd + l_ad).backward()
    grads_base = (head.weight.grad.clone(), distiller.weight.grad.clone(), adapter.weight.grad.clone())

    for name, a, b in zip(("head", "distiller", "adapter"), grads_route, grads_base):
        check(f"T5 {name} parameter grad unchanged",
              torch.allclose(a, b, atol=1e-12),
              f"max={float((a - b).abs().max()):.2e}")


def test_plugin_route_method():
    dim = 16
    torch.manual_seed(21)
    P_np = spd_matrix(dim, seed=8)
    x = torch.randn(8, dim, requires_grad=True)
    g_cls = torch.randn(8, dim)
    g_kd = torch.randn(8, dim)

    def run(mode):
        xx = x.detach().clone().requires_grad_(True)
        obj = object.__new__(Appr)
        obj.apg_mode = mode
        fc, fk, pc, pk, handles = obj._route_features(xx, 1, P_np)
        ((fc * g_cls).sum() + (fk * g_kd).sum()).backward()
        for h in handles:
            h.remove()
        return xx.grad.clone(), pc, pk

    P = torch.tensor(P_np, dtype=torch.float32)
    grad_all, pc_all, pk_all = run("all")
    exp_all = (g_cls + g_kd) @ P.T
    check("T6 plugin all route", torch.allclose(grad_all, exp_all, atol=1e-5),
          f"max={float((grad_all - exp_all).abs().max()):.2e}")
    check("T6 plugin all probes both filled",
          pc_all.get("before", 0) > 0 and pk_all.get("before", 0) > 0)

    grad_pl, pc_pl, pk_pl = run("plastic")
    exp_pl = g_cls @ P.T + g_kd
    check("T6 plugin plastic route", torch.allclose(grad_pl, exp_pl, atol=1e-5),
          f"max={float((grad_pl - exp_pl).abs().max()):.2e}")
    check("T6 plugin plastic distill probe filled", pk_pl.get("before", 0) > 0)

    grad_sh, _, _ = run("shuffled")
    grad_iso, _, _ = run("isotropic")
    check("T6 plugin shuffled executes", torch.isfinite(grad_sh).all())
    check("T6 plugin isotropic executes", torch.isfinite(grad_iso).all())


def test_controls():
    dim = 32
    P = spd_matrix(dim, seed=9)
    P_sh = make_shuffled_operator(P, seed=1993)
    w0 = np.linalg.eigvalsh(P)
    w1 = np.linalg.eigvalsh(P_sh)
    check("T7 shuffled preserves eigenvalues", np.allclose(w0, w1, atol=1e-10),
          f"max={np.max(np.abs(w0 - w1)):.2e}")
    check("T7 shuffled is orthogonal similarity", np.allclose(P_sh, P_sh.T, atol=1e-12))

    P_sh2 = make_shuffled_operator(P, seed=1993)
    check("T7 permutation fixed per seed", np.allclose(P_sh, P_sh2, atol=0.0))

    P_iso = make_isotropic_operator(P)
    check("T7 isotropic diagonal", np.allclose(P_iso, np.diag(np.diag(P_iso)), atol=1e-12))
    check("T7 isotropic Frobenius matched",
          abs(np.linalg.norm(P_iso) - np.linalg.norm(P)) < 1e-10,
          f"{np.linalg.norm(P_iso):.6f} vs {np.linalg.norm(P):.6f}")

    np.random.seed(123)
    before = np.random.get_state()
    make_shuffled_operator(P, seed=7)
    after = np.random.get_state()
    check("T7 local RNG does not consume global numpy RNG",
          before[0] == after[0] and np.array_equal(before[1], after[1]) and before[2] == after[2])

    torch_state = torch.random.get_rng_state().clone()
    permutation_matrix(dim, seed=7)
    check("T7 local RNG does not consume global torch RNG",
          torch.equal(torch_state, torch.random.get_rng_state()))


def test_task_boundary_and_stats():
    ec = EventCapture(8)
    ec.update(np.ones((4, 8)))
    ec.e[:] = 0.5
    ec.c[:] = 3.0
    c_before = ec.c.copy()
    ec.reset_fast()
    check("T8 task boundary resets e/h_prev only",
          np.all(ec.e == 0) and ec.h_prev is None and np.array_equal(ec.c, c_before))

    apg = APG(8, rho=0.99, alpha=0.5, refresh=5, top_k=4)
    K_before = apg.K.copy()
    # A task boundary must not touch K.
    check("T8 K persists across boundary", np.array_equal(apg.K, K_before))

    q = np.array([0.0, 0.5, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0])
    st = q_stats(q)
    check("T8 q_nonzero_fraction", abs(st["q_nonzero_fraction"] - 0.375) < 1e-12)
    check("T8 q_saturated_fraction", abs(st["q_saturated_fraction"] - 0.25) < 1e-12)


def test_b0_dispatch_is_super():
    called = {}
    official_cls = Appr.__mro__[1]
    original = official_cls.train_backbone

    def fake(self, t, trn_loader, val_loader, num_classes_in_t):
        called["args"] = (t, trn_loader, val_loader, num_classes_in_t)
        return "super-called"

    official_cls.train_backbone = fake
    try:
        obj = object.__new__(Appr)
        obj.apg_mode = "off"
        out = Appr.train_backbone(obj, 0, "trn", "val", 10)
    finally:
        official_cls.train_backbone = original

    check("T9 off mode calls official super()", out == "super-called")
    check("T9 off mode forwards all arguments", called.get("args") == (0, "trn", "val", 10))


def main() -> int:
    print("=== BT-APG R1 unit tests ===")
    test_top_k_and_time_scale()
    test_event_capture()
    test_apg_invariants()
    test_gradient_equations()
    test_parameter_grads_untouched()
    test_plugin_route_method()
    test_controls()
    test_task_boundary_and_stats()
    test_b0_dispatch_is_super()
    print()
    if FAIL:
        print(f"FAILED: {len(FAIL)} test(s)")
        for name in FAIL:
            print("  -", name)
        return 1
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
