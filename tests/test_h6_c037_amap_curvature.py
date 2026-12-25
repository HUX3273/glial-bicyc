"""C037: curvature-only A-map optimizer continuity with fresh momentum.

Verification Contract (research_spec.md Section 12) tests for the new
CurvatureContinuitySGD optimizer, the pure relative curvature gain and the
H6-AR integration into the two adaptation routes.  CPU-only, no training.
"""
import math
import sys
import types
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.bicyc_lebt import Appr  # noqa: E402
from approach.bicyc_lebt_apg import Appr as FusedAppr  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_amap_curvature import (  # noqa: E402
    C037_EPS, C037_NONUNIT_TOL, C037_RHO, C037_STATE_VERSION,
    CurvatureContinuitySGD, relative_curvature_gain,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402

RAW_RECORD_FIELDS = (
    "c037_curvature_enabled",
    "c037_curvature_steps",
    "c037_curvature_steps_total",
    "c037_curvature_loaded_tensors",
    "c037_curvature_carry_events",
    "c037_curvature_nonunit_elements",
    "c037_curvature_nonunit_total",
    "c037_curvature_q_min",
    "c037_curvature_q_max",
    "c037_curvature_q_mean",
    "c037_curvature_log_gain_absmean",
    "c037_curvature_reference_update_norm",
    "c037_curvature_actual_update_norm",
    "c037_curvature_update_norm_ratio",
    "c037_curvature_momentum_carried",
)


def make_appr(cfg, lr_adapter=0.01, with_emit=True):
    """Minimal Appr instance for the optimizer factory / finalizer."""
    obj = Appr.__new__(Appr)
    obj._h6_hooks = types.SimpleNamespace(cfg=cfg)
    obj.lr_adapter = lr_adapter
    obj._h6_amap_curvature_state = {"format_version": 1, "entries": {}}
    obj._h6_amap_curvature_boundaries = 0
    obj._h6_amap_curvature_steps_total = 0
    obj._h6_amap_curvature_nonunit_total = 0
    obj._h6_amap_curvature_carry_events = 0
    records = []
    if with_emit:
        obj._apg_emit = records.append
    return obj, records


def c037_oracle(p0, grads, lr, mu, wd, rho, eps):
    """Independent float64 oracle of the C037 recurrence."""
    p = p0.detach().double().clone()
    m = torch.zeros_like(p)
    v = torch.zeros_like(p)
    n = 0
    q_last = None
    v_hat_last = None
    for g in grads:
        gd = g.detach().double()
        g_opt = gd + wd * p
        m = mu * m + g_opt
        v = rho * v + (1.0 - rho) * gd * gd
        n += 1
        v_hat = v / (1.0 - rho ** n)
        r = torch.sqrt(v_hat.mean())
        q = 2.0 * (r + eps) / (torch.sqrt(v_hat) + r + 2.0 * eps)
        p = p - lr * q * m
        q_last = q
        v_hat_last = v_hat
    return p, m, v, q_last, v_hat_last, n


class TestC037AmapCurvature(unittest.TestCase):
    # ---- 1 ---------------------------------------------------------------
    def test_gain_uniform_and_zero_identity(self):
        for c in (0.0, 1e-12, 1.0, 4.0, 1e12):
            v = torch.full((8, 8), c, dtype=torch.float32)
            q = relative_curvature_gain(v)
            self.assertEqual(tuple(q.shape), tuple(v.shape))
            self.assertEqual(q.device, v.device)
            self.assertTrue(
                bool(torch.allclose(q, torch.ones_like(v), atol=1e-7, rtol=1e-7)),
                msg=f"uniform c={c!r} q_min={float(q.min())!r} q_max={float(q.max())!r}")
            self.assertTrue(bool((q > 0).all() and (q <= 2.0 + 1e-7).all()))

    # ---- 2 ---------------------------------------------------------------
    def test_gain_anisotropic_closed_form_and_bounds(self):
        v = torch.tensor([1.0, 4.0], dtype=torch.float32)
        q = relative_curvature_gain(v)
        expected = torch.tensor([1.2251482248, 0.8830368809], dtype=torch.float32)
        self.assertTrue(bool(torch.allclose(q, expected, atol=1e-6)),
                        msg=f"q={q.tolist()}")
        # log-spaced and zero mixtures
        for vals in (
            torch.cat([torch.zeros(2), torch.logspace(-12, 12, 14)]).float(),
            torch.tensor([0.0, 1e-12, 1e-6, 1e-2, 1.0, 1e2, 1e6, 1e12], dtype=torch.float32),
            torch.logspace(-20, 20, 41).float(),
        ):
            q2 = relative_curvature_gain(vals)
            self.assertTrue(bool(torch.isfinite(q2).all()))
            self.assertTrue(bool((q2 > 0).all()), msg="q must be strictly positive")
            self.assertTrue(bool((q2 <= 2.0 + 1e-7).all()), msg="q must be <= 2")
        # scalar input is allowed and yields exactly one
        q_scalar = relative_curvature_gain(torch.tensor(4.0))
        self.assertEqual(tuple(q_scalar.shape), ())
        self.assertAlmostEqual(float(q_scalar), 1.0, places=7)
        # input validation
        with self.assertRaises(FloatingPointError):
            relative_curvature_gain(torch.tensor([1.0, float("nan")]))
        with self.assertRaises(FloatingPointError):
            relative_curvature_gain(torch.tensor([1.0, float("inf")]))
        with self.assertRaises(ValueError):
            relative_curvature_gain(torch.tensor([1.0, -0.5]))
        with self.assertRaises(ValueError):
            relative_curvature_gain(torch.tensor([1.0, 2.0]), eps=0.0)
        with self.assertRaises(ValueError):
            relative_curvature_gain(torch.tensor([1.0, 2.0]), eps=-1e-8)

    # ---- 3 ---------------------------------------------------------------
    def test_first_step_bias_correction(self):
        p = nn.Parameter(torch.tensor([1.0, -2.0, 0.5], dtype=torch.float32))
        opt = CurvatureContinuitySGD([p], lr=0.0, momentum=0.9, weight_decay=0.0,
                                     rho=C037_RHO, eps=C037_EPS)
        g1 = torch.tensor([0.3, -0.7, 1.1], dtype=torch.float32)
        p.grad = g1.clone()
        opt.step()
        state = opt.state[p]
        self.assertEqual(int(state["c037_n"]), 1)
        self.assertTrue(bool(torch.allclose(
            state["c037_v"], (1.0 - C037_RHO) * g1 * g1, atol=1e-7)))
        v_hat_1 = state["c037_v"] / (1.0 - C037_RHO ** 1)
        self.assertTrue(bool(torch.allclose(v_hat_1, g1 * g1, atol=1e-6, rtol=1e-6)))

        g2 = torch.tensor([-0.2, 0.4, 0.9], dtype=torch.float32)
        p.grad = g2.clone()
        opt.step()
        state = opt.state[p]
        self.assertEqual(int(state["c037_n"]), 2)
        expected_v = C037_RHO * ((1.0 - C037_RHO) * g1 * g1) + (1.0 - C037_RHO) * g2 * g2
        self.assertTrue(bool(torch.allclose(state["c037_v"], expected_v, atol=1e-7)))
        # bias-corrected second moment uses 1 - rho^2
        v_hat_2 = state["c037_v"] / (1.0 - C037_RHO ** 2)
        expected_v_hat = expected_v / (1.0 - C037_RHO ** 2)
        self.assertTrue(bool(torch.allclose(v_hat_2, expected_v_hat, atol=1e-7)))
        # lr=0 leaves parameters untouched
        self.assertTrue(bool(torch.equal(p.detach(), torch.tensor([1.0, -2.0, 0.5]))))

    # ---- 4 ---------------------------------------------------------------
    def test_uniform_gradient_matches_torch_sgd(self):
        gen = torch.Generator().manual_seed(7)
        a0 = torch.randn(6, 5, generator=gen)
        b0 = torch.randn(5, 4, generator=gen)
        pa = nn.Parameter(a0.clone())
        pc = nn.Parameter(b0.clone())
        pb = nn.Parameter(a0.clone())
        pd = nn.Parameter(b0.clone())
        opt = CurvatureContinuitySGD([pa, pc], lr=0.01, momentum=0.9, weight_decay=5e-4)
        ref = torch.optim.SGD([pb, pd], lr=0.01, momentum=0.9, weight_decay=5e-4)
        for step in range(6):
            a_val = 0.10 + 0.05 * step
            b_val = -0.20 + 0.03 * step
            pa.grad = torch.full_like(pa, a_val)
            pc.grad = torch.full_like(pc, b_val)
            pb.grad = torch.full_like(pb, a_val)
            pd.grad = torch.full_like(pd, b_val)
            opt.step()
            ref.step()
            self.assertTrue(bool(torch.allclose(pa, pb, atol=1e-7, rtol=1e-6)),
                            msg=f"tensor a diverged at step {step}")
            self.assertTrue(bool(torch.allclose(pc, pd, atol=1e-7, rtol=1e-6)),
                            msg=f"tensor b diverged at step {step}")

    # ---- 5 ---------------------------------------------------------------
    def test_anisotropic_update_exact_formula(self):
        p0 = torch.tensor([[0.5, -1.0], [0.25, 0.75]], dtype=torch.float32)
        lr, mu, wd, rho, eps = 0.05, 0.9, 5e-4, 0.99, 1e-8
        g1 = torch.tensor([[0.2, -0.4], [0.8, 0.1]], dtype=torch.float32)
        g2 = torch.tensor([[-0.3, 0.5], [0.05, -0.6]], dtype=torch.float32)
        p = nn.Parameter(p0.clone())
        opt = CurvatureContinuitySGD([p], lr=lr, momentum=mu, weight_decay=wd,
                                     rho=rho, eps=eps)
        p_oracle = p0.double().clone()
        m_o = torch.zeros_like(p_oracle)
        v_o = torch.zeros_like(p_oracle)
        p_at_step = []
        for step, g in enumerate((g1, g2), start=1):
            p_at_step.append(p_oracle.clone())
            p.grad = g.clone()
            opt.step()
            gd = g.double()
            g_opt = gd + wd * p_oracle
            m_o = mu * m_o + g_opt
            v_o = rho * v_o + (1.0 - rho) * gd * gd
            v_hat = v_o / (1.0 - rho ** step)
            r = torch.sqrt(v_hat.mean())
            q = 2.0 * (r + eps) / (torch.sqrt(v_hat) + r + 2.0 * eps)
            p_oracle = p_oracle - lr * q * m_o
            self.assertTrue(bool(torch.allclose(p.detach().double(), p_oracle, atol=1e-7)),
                            msg=f"parameter mismatch at step {step}")
            state = opt.state[p]
            self.assertTrue(bool(torch.allclose(
                state["momentum_buffer"].double(), m_o, atol=1e-7)),
                msg=f"momentum mismatch at step {step}")
            self.assertTrue(bool(torch.allclose(
                state["c037_v"].double(), v_o, atol=1e-7)),
                msg=f"second moment mismatch at step {step}")
        # second moments use pre-weight-decay g_tilde, momentum uses g_tilde + wd*p
        g2_wd = g2.double() + wd * p_at_step[1]
        v_wrong = rho * (1.0 - rho) * g1.double() ** 2 + (1.0 - rho) * g2_wd ** 2
        self.assertFalse(bool(torch.allclose(v_o, v_wrong, atol=1e-7)))

    # ---- 6 ---------------------------------------------------------------
    def test_boundary_carries_v_but_never_momentum(self):
        p1 = nn.Parameter(torch.tensor([1.0, -0.5, 0.25, 2.0], dtype=torch.float32))
        opt1 = CurvatureContinuitySGD([p1], lr=0.01, momentum=0.9, weight_decay=5e-4)
        g1 = torch.tensor([0.5, -1.0, 2.0, 0.25], dtype=torch.float32)
        p1.grad = g1.clone()
        opt1.step()
        snap = opt1.export_curvature_state()
        self.assertEqual(snap["format_version"], C037_STATE_VERSION)
        self.assertEqual(set(snap["entries"].keys()), {"p0"})
        entry = snap["entries"]["p0"]
        self.assertEqual(int(entry["n"]), 1)
        self.assertEqual(tuple(entry["shape"]), (4,))
        self.assertEqual(entry["v"].device.type, "cpu")
        self.assertEqual(entry["v"].dtype, torch.float32)
        self.assertNotIn("momentum_buffer", entry)

        p2_init = p1.detach().clone()
        p2 = nn.Parameter(p2_init.clone())
        opt2 = CurvatureContinuitySGD([p2], lr=0.01, momentum=0.9, weight_decay=5e-4,
                                      curvature_state=snap)
        st2 = opt2.state[p2]
        self.assertIn("c037_v", st2)
        self.assertIn("c037_n", st2)
        self.assertNotIn("momentum_buffer", st2)
        self.assertEqual(int(st2["c037_n"]), 1)
        self.assertTrue(bool(torch.allclose(st2["c037_v"], entry["v"], atol=0.0)))
        self.assertEqual(opt2.diagnostics()["loaded_tensors"], 1)
        self.assertEqual(opt2.diagnostics()["steps"], 0)

        g2 = torch.tensor([-0.3, 0.8, -0.1, 0.4], dtype=torch.float32)
        p2.grad = g2.clone()
        opt2.step()
        expected_m = g2 + 5e-4 * p2_init
        got_m = opt2.state[p2]["momentum_buffer"]
        self.assertTrue(bool(torch.allclose(got_m, expected_m, atol=1e-7)))
        # explicitly no mu * m_old term from boundary 1
        m_old = g1 + 5e-4 * torch.tensor([1.0, -0.5, 0.25, 2.0])
        self.assertFalse(bool(torch.allclose(got_m, expected_m + 0.9 * m_old, atol=1e-3)))

    # ---- 7 ---------------------------------------------------------------
    def test_zero_and_none_gradients(self):
        # zero data gradient, zero weight decay -> zero update, q = 1
        p = nn.Parameter(torch.tensor([1.0, -2.0], dtype=torch.float32))
        p_before = p.detach().clone()
        opt = CurvatureContinuitySGD([p], lr=0.1, momentum=0.9, weight_decay=0.0)
        p.grad = torch.zeros_like(p)
        opt.step()
        self.assertTrue(bool(torch.equal(p.detach(), p_before)))
        d = opt.diagnostics()
        self.assertAlmostEqual(d["q_min"], 1.0, places=7)
        self.assertAlmostEqual(d["q_max"], 1.0, places=7)
        self.assertEqual(d["nonunit_elements"], 0)

        # zero data gradient, nonzero weight decay -> matches parent SGD
        pa = nn.Parameter(torch.tensor([1.0, -2.0, 0.5], dtype=torch.float32))
        pb = nn.Parameter(pa.detach().clone())
        opt_a = CurvatureContinuitySGD([pa], lr=0.1, momentum=0.9, weight_decay=5e-4)
        ref = torch.optim.SGD([pb], lr=0.1, momentum=0.9, weight_decay=5e-4)
        pa.grad = torch.zeros_like(pa)
        pb.grad = torch.zeros_like(pb)
        opt_a.step()
        ref.step()
        self.assertTrue(bool(torch.allclose(pa, pb, atol=1e-7, rtol=1e-6)))
        self.assertGreater(float((pa.detach() - torch.tensor([1.0, -2.0, 0.5])).abs().max()), 0.0)

        # grad=None leaves p, m, v, n unchanged
        p2 = nn.Parameter(torch.tensor([0.7, -0.3], dtype=torch.float32))
        opt2 = CurvatureContinuitySGD([p2], lr=0.05, momentum=0.9, weight_decay=5e-4)
        p2.grad = torch.tensor([0.2, -0.4], dtype=torch.float32)
        opt2.step()
        st = opt2.state[p2]
        p_snap = p2.detach().clone()
        m_snap = st["momentum_buffer"].clone()
        v_snap = st["c037_v"].clone()
        n_snap = int(st["c037_n"])
        steps_snap = opt2.diagnostics()["steps"]
        p2.grad = None
        ret = opt2.step()
        self.assertIsNone(ret)
        self.assertTrue(bool(torch.equal(p2.detach(), p_snap)))
        self.assertTrue(bool(torch.equal(st["momentum_buffer"], m_snap)))
        self.assertTrue(bool(torch.equal(st["c037_v"], v_snap)))
        self.assertEqual(int(st["c037_n"]), n_snap)
        self.assertEqual(opt2.diagnostics()["steps"], steps_snap)

    # ---- 8 ---------------------------------------------------------------
    def test_nonfinite_step_is_atomic(self):
        p1 = nn.Parameter(torch.tensor([1.0, 2.0, 3.0], dtype=torch.float32))
        p2 = nn.Parameter(torch.tensor([-1.0, 0.5], dtype=torch.float32))
        opt = CurvatureContinuitySGD([p1, p2], lr=0.01, momentum=0.9, weight_decay=5e-4)
        p1.grad = torch.tensor([0.1, 0.2, 0.3], dtype=torch.float32)
        p2.grad = torch.tensor([0.4, -0.5], dtype=torch.float32)
        opt.step()

        def snapshot():
            out = []
            for p in (p1, p2):
                st = opt.state[p]
                out.append((p.detach().clone(),
                            st["momentum_buffer"].clone(),
                            st["c037_v"].clone(),
                            int(st["c037_n"])))
            return out

        def assert_same(snap):
            for p, (p_ref, m_ref, v_ref, n_ref) in zip((p1, p2), snap):
                st = opt.state[p]
                self.assertTrue(bool(torch.equal(p.detach(), p_ref)))
                self.assertTrue(bool(torch.equal(st["momentum_buffer"], m_ref)))
                self.assertTrue(bool(torch.equal(st["c037_v"], v_ref)))
                self.assertEqual(int(st["c037_n"]), n_ref)

        snap = snapshot()
        p1.grad = torch.tensor([0.5, 0.6, 0.7], dtype=torch.float32)
        p2.grad = torch.tensor([float("nan"), 0.1], dtype=torch.float32)
        with self.assertRaises(FloatingPointError):
            opt.step()
        assert_same(snap)

        p1.grad = torch.tensor([float("inf"), 0.0, 0.0], dtype=torch.float32)
        p2.grad = torch.tensor([0.1, 0.1], dtype=torch.float32)
        with self.assertRaises(FloatingPointError):
            opt.step()
        assert_same(snap)

        # sparse gradient fails closed before any mutation
        p1.grad = torch.sparse_coo_tensor(
            torch.tensor([[0, 1]]), torch.tensor([1.0, 2.0]), size=(3,))
        p2.grad = torch.tensor([0.1, 0.1], dtype=torch.float32)
        with self.assertRaises(RuntimeError):
            opt.step()
        assert_same(snap)

        # malformed imported state fails closed at construction
        good_v = torch.zeros(3)
        bad_states = [
            "not-a-dict",
            {"format_version": 99, "entries": {}},
            {"format_version": 1, "entries": "bad"},
            {"format_version": 1, "entries": {"p9": {"shape": (3,), "v": good_v, "n": 1}}},
            {"format_version": 1, "entries": {"p0": "bad"}},
            {"format_version": 1, "entries": {"p0": {"shape": (4,), "v": good_v, "n": 1}}},
            {"format_version": 1, "entries": {"p0": {"shape": (3,), "v": torch.zeros(4), "n": 1}}},
            {"format_version": 1, "entries": {"p0": {"shape": (3,), "v": [0.0, 0.0, 0.0], "n": 1}}},
            {"format_version": 1, "entries": {"p0": {"shape": (3,), "v": good_v, "n": 0}}},
            {"format_version": 1, "entries": {"p0": {"shape": (3,),
                                                     "v": torch.tensor([1.0, -1.0, 0.0]), "n": 1}}},
            {"format_version": 1, "entries": {"p0": {"shape": (3,),
                                                     "v": torch.tensor([1.0, float("nan"), 0.0]),
                                                     "n": 1}}},
        ]
        for bad in bad_states:
            with self.assertRaises((ValueError, TypeError, RuntimeError)):
                CurvatureContinuitySGD([nn.Parameter(torch.zeros(3))], lr=0.01,
                                       curvature_state=bad)

        # constructor argument validation
        with self.assertRaises(ValueError):
            CurvatureContinuitySGD([nn.Parameter(torch.zeros(2))], lr=-1.0)
        with self.assertRaises(ValueError):
            CurvatureContinuitySGD([nn.Parameter(torch.zeros(2))], lr=0.01, momentum=1.0)
        with self.assertRaises(ValueError):
            CurvatureContinuitySGD([nn.Parameter(torch.zeros(2))], lr=0.01, weight_decay=-1e-4)
        with self.assertRaises(ValueError):
            CurvatureContinuitySGD([nn.Parameter(torch.zeros(2))], lr=0.01, rho=1.0)
        with self.assertRaises(ValueError):
            CurvatureContinuitySGD([nn.Parameter(torch.zeros(2))], lr=0.01, eps=0.0)
        with self.assertRaises(ValueError):
            CurvatureContinuitySGD([], lr=0.01)

    # ---- 9 ---------------------------------------------------------------
    def test_scheduler_and_parameter_order(self):
        torch.manual_seed(0)
        adapter = nn.Sequential(nn.Linear(64, 2048), nn.GELU(), nn.Linear(2048, 64))
        cfg = H6InvariantConfig(use_amap_curvature_continuity=True)
        obj, _ = make_appr(cfg, lr_adapter=0.01)
        opt, sched = obj.get_adapter_optimizer(adapter.parameters())
        self.assertIsInstance(opt, CurvatureContinuitySGD)
        self.assertIsInstance(sched, torch.optim.lr_scheduler.MultiStepLR)
        milestones = sched.milestones
        if hasattr(milestones, "keys"):
            milestones = list(milestones.keys())
        self.assertEqual(list(milestones), [30, 60, 90])
        self.assertAlmostEqual(float(sched.gamma), 0.1, places=8)

        # learning-rate trajectory matches the parent MultiStepLR
        ref_opt = torch.optim.SGD(adapter.parameters(), lr=0.01, momentum=0.9,
                                  weight_decay=5e-4)
        ref_sched = torch.optim.lr_scheduler.MultiStepLR(
            optimizer=ref_opt, milestones=(30, 60, 90), gamma=0.1)
        self.assertEqual(opt.param_groups[0]["lr"], ref_opt.param_groups[0]["lr"])
        for _ in range(100):
            sched.step()
            ref_sched.step()
            self.assertEqual(sched.get_last_lr(), ref_sched.get_last_lr())

        # deterministic key order p0..p3 and shapes from adapter.parameters()
        params = list(adapter.parameters())
        self.assertEqual([tuple(p.shape) for p in params],
                         [(2048, 64), (2048,), (64, 2048), (64,)])
        opt2, _ = obj.get_adapter_optimizer(params)
        for p in params:
            p.grad = torch.full_like(p, 0.01)
        opt2.step()
        snap = opt2.export_curvature_state()
        self.assertEqual(sorted(snap["entries"].keys()), ["p0", "p1", "p2", "p3"])
        for i, p in enumerate(params):
            entry = snap["entries"][f"p{i}"]
            self.assertEqual(tuple(entry["shape"]), tuple(p.shape))
            self.assertEqual(tuple(entry["v"].shape), tuple(p.shape))
            self.assertEqual(entry["v"].dtype, torch.float32)

        # malformed exported state raises on rehydration
        import copy
        bad_variants = []
        s1 = copy.deepcopy(snap)
        s1["entries"]["p4"] = {"shape": (2,), "v": torch.zeros(2), "n": 1}
        bad_variants.append(s1)
        s2 = copy.deepcopy(snap)
        s2["entries"]["p1"] = {"shape": (3,), "v": torch.zeros(3), "n": 1}
        bad_variants.append(s2)
        s3 = copy.deepcopy(snap)
        s3["entries"]["p1"]["v"] = -s3["entries"]["p1"]["v"]
        bad_variants.append(s3)
        s4 = copy.deepcopy(snap)
        s4["format_version"] = C037_STATE_VERSION + 1
        bad_variants.append(s4)
        for bad in bad_variants:
            fresh = list(nn.Sequential(nn.Linear(64, 2048), nn.GELU(),
                                       nn.Linear(2048, 64)).parameters())
            with self.assertRaises(ValueError):
                CurvatureContinuitySGD(fresh, lr=0.01, curvature_state=bad)

    # ---- 10 --------------------------------------------------------------
    def test_config_and_legacy_parity(self):
        default = H6InvariantConfig()
        self.assertFalse(default.use_amap_curvature_continuity)
        self.assertAlmostEqual(default.amap_curvature_rho, 0.99, places=12)
        self.assertAlmostEqual(default.amap_curvature_eps, 1e-8, places=20)
        self.assertFalse(candidate_h6_config("QMC-GC").use_amap_curvature_continuity)
        self.assertTrue(candidate_h6_config("H6-AR").use_amap_curvature_continuity)
        self.assertAlmostEqual(candidate_h6_config("H6-AR").amap_curvature_rho, 0.99)
        self.assertAlmostEqual(candidate_h6_config("H6-AR").amap_curvature_eps, 1e-8)

        # disabled factory returns the parent torch SGD path
        params = [nn.Parameter(torch.zeros(3)), nn.Parameter(torch.zeros(2))]
        obj, records = make_appr(H6InvariantConfig())
        self.assertFalse(obj._c037_amap_curvature_enabled())
        opt, sched = obj.get_adapter_optimizer(params)
        self.assertIs(type(opt), torch.optim.SGD)
        self.assertEqual(opt.param_groups[0]["lr"], 0.01)
        self.assertEqual(opt.param_groups[0]["momentum"], 0.9)
        self.assertEqual(opt.param_groups[0]["weight_decay"], 5e-4)
        self.assertIsInstance(sched, torch.optim.lr_scheduler.MultiStepLR)
        # disabled finalizer is a no-op and needs no emitter
        obj._c037_finish_amap_optimizer(object(), 0, "unrouted")
        self.assertEqual(records, [])

        # missing _h6_hooks also takes the parent path
        obj2 = Appr.__new__(Appr)
        obj2.lr_adapter = 0.01
        self.assertFalse(obj2._c037_amap_curvature_enabled())
        opt2, _ = obj2.get_adapter_optimizer(params)
        self.assertIs(type(opt2), torch.optim.SGD)

        # fused APG class inherits the C037 hooks and owns _apg_emit
        self.assertTrue(callable(getattr(FusedAppr, "_apg_emit", None)))
        self.assertIs(FusedAppr.get_adapter_optimizer, Appr.get_adapter_optimizer)
        self.assertIs(FusedAppr._c037_finish_amap_optimizer,
                      Appr._c037_finish_amap_optimizer)

    # ---- 11 --------------------------------------------------------------
    def test_boundary_finalizer_and_raw_diagnostics(self):
        gen = torch.Generator().manual_seed(11)
        scale1 = torch.tensor([[1.0, 2.0, 4.0], [8.0, 16.0, 32.0],
                               [0.5, 0.25, 0.125], [1.0, 1.0, 1.0]])
        scale2 = torch.tensor([0.1, 0.2, 0.4, 0.8])
        cfg = H6InvariantConfig(use_amap_curvature_continuity=True)
        obj, records = make_appr(cfg, lr_adapter=0.05)

        p1 = nn.Parameter(torch.randn(4, 3, generator=gen))
        p2 = nn.Parameter(torch.randn(4, generator=gen))
        opt, _ = obj.get_adapter_optimizer([p1, p2])
        self.assertIsInstance(opt, CurvatureContinuitySGD)
        for step in range(3):
            p1.grad = scale1 * (0.1 * (step + 1))
            p2.grad = scale2 * (step + 1)
            opt.step()
        obj._c037_finish_amap_optimizer(opt, 0, "unrouted")
        self.assertEqual(len(records), 1)
        r0 = records[0]
        for field in RAW_RECORD_FIELDS:
            self.assertIn(field, r0)
        self.assertEqual(r0["event"], "c037_curvature_boundary")
        self.assertEqual(r0["task"], 0)
        self.assertEqual(r0["route"], "unrouted")
        self.assertIs(r0["c037_curvature_enabled"], True)
        self.assertEqual(r0["c037_curvature_steps"], 3)
        self.assertEqual(r0["c037_curvature_steps_total"], 3)
        self.assertEqual(r0["c037_curvature_loaded_tensors"], 0)
        self.assertEqual(r0["c037_curvature_carry_events"], 0)
        self.assertGreater(r0["c037_curvature_nonunit_elements"], 0)
        self.assertEqual(r0["c037_curvature_nonunit_total"],
                         r0["c037_curvature_nonunit_elements"])
        self.assertGreater(r0["c037_curvature_q_min"], 0.0)
        self.assertLessEqual(r0["c037_curvature_q_min"], r0["c037_curvature_q_max"])
        self.assertLessEqual(r0["c037_curvature_q_max"], 2.0 + 1e-6)
        self.assertGreater(r0["c037_curvature_q_mean"], 0.0)
        self.assertGreater(r0["c037_curvature_log_gain_absmean"], 0.0)
        self.assertGreater(r0["c037_curvature_reference_update_norm"], 0.0)
        self.assertGreater(r0["c037_curvature_actual_update_norm"], 0.0)
        self.assertGreater(r0["c037_curvature_update_norm_ratio"], 0.0)
        self.assertLessEqual(r0["c037_curvature_update_norm_ratio"], 2.0 + 1e-6)
        self.assertEqual(r0["c037_curvature_momentum_carried"], 0)
        for key, val in r0.items():
            if isinstance(val, float):
                self.assertTrue(math.isfinite(val), msg=key)

        # boundary 2 carries (v, n) and is labelled routed
        p3 = nn.Parameter(p1.detach().clone())
        p4 = nn.Parameter(p2.detach().clone())
        opt2, _ = obj.get_adapter_optimizer([p3, p4])
        self.assertEqual(opt2.diagnostics()["loaded_tensors"], 2)
        for step in range(2):
            p3.grad = scale1 * (0.05 * (step + 2))
            p4.grad = scale2 * (step + 2)
            opt2.step()
        obj._c037_finish_amap_optimizer(opt2, 1, "routed")
        self.assertEqual(len(records), 2)
        r1 = records[1]
        self.assertEqual(r1["task"], 1)
        self.assertEqual(r1["route"], "routed")
        self.assertEqual(r1["c037_curvature_steps"], 2)
        self.assertEqual(r1["c037_curvature_steps_total"], 5)
        self.assertEqual(r1["c037_curvature_loaded_tensors"], 2)
        self.assertEqual(r1["c037_curvature_carry_events"], 1)
        self.assertEqual(r1["c037_curvature_nonunit_total"],
                         r0["c037_curvature_nonunit_elements"]
                         + r1["c037_curvature_nonunit_elements"])
        self.assertEqual(r1["c037_curvature_momentum_carried"], 0)
        self.assertEqual(obj._h6_amap_curvature_boundaries, 2)
        self.assertEqual(obj._h6_amap_curvature_carry_events, 1)

        # fail-closed: enabled path requires the fused APG emitter
        obj_bad, _ = make_appr(cfg, lr_adapter=0.05, with_emit=False)
        p5 = nn.Parameter(torch.randn(4, 3, generator=gen))
        opt_bad, _ = obj_bad.get_adapter_optimizer([p5])
        p5.grad = scale1 * 0.1
        opt_bad.step()
        with self.assertRaises(RuntimeError):
            obj_bad._c037_finish_amap_optimizer(opt_bad, 0, "unrouted")

        # wrong optimizer type fails closed
        with self.assertRaises(RuntimeError):
            obj._c037_finish_amap_optimizer(torch.optim.SGD([p5], lr=0.01), 2, "routed")

    # ---- 12 --------------------------------------------------------------
    def test_update_norm_accounting(self):
        p = nn.Parameter(torch.tensor([[1.0, -1.0, 0.5], [0.25, 2.0, -0.75]],
                                      dtype=torch.float32))
        lr, mu, wd, rho, eps = 0.03, 0.9, 5e-4, 0.99, 1e-8
        opt = CurvatureContinuitySGD([p], lr=lr, momentum=mu, weight_decay=wd,
                                     rho=rho, eps=eps)
        grads = [
            torch.tensor([[0.2, -0.5, 1.0], [0.1, 0.3, -0.8]], dtype=torch.float32),
            torch.tensor([[-0.4, 0.25, 0.6], [0.9, -0.1, 0.05]], dtype=torch.float32),
            torch.tensor([[0.15, 0.35, -0.2], [-0.7, 0.5, 0.4]], dtype=torch.float32),
        ]
        p_o = p.detach().double().clone()
        m_o = torch.zeros_like(p_o)
        v_o = torch.zeros_like(p_o)
        ref_sq = 0.0
        act_sq = 0.0
        for n, g in enumerate(grads, start=1):
            gd = g.double()
            g_opt = gd + wd * p_o
            m_o = mu * m_o + g_opt
            v_o = rho * v_o + (1.0 - rho) * gd * gd
            v_hat = v_o / (1.0 - rho ** n)
            r = torch.sqrt(v_hat.mean())
            q = 2.0 * (r + eps) / (torch.sqrt(v_hat) + r + 2.0 * eps)
            ref_update = lr * m_o
            act_update = ref_update * q
            ref_sq += float((ref_update ** 2).sum())
            act_sq += float((act_update ** 2).sum())
            p_o = p_o - act_update
            p.grad = g.clone()
            opt.step()
        d = opt.diagnostics()
        ref_norm = math.sqrt(ref_sq)
        act_norm = math.sqrt(act_sq)
        self.assertAlmostEqual(d["reference_update_norm"], ref_norm, delta=1e-6)
        self.assertAlmostEqual(d["actual_update_norm"], act_norm, delta=1e-6)
        self.assertAlmostEqual(d["update_norm_ratio"], act_norm / ref_norm, delta=1e-6)
        self.assertLessEqual(d["update_norm_ratio"], 2.0 + 1e-6)
        self.assertLessEqual(d["actual_update_norm"], 2.0 * d["reference_update_norm"] + 1e-6)
        self.assertTrue(bool(torch.allclose(p.detach().double(), p_o, atol=1e-6)))
        self.assertEqual(d["steps"], 3)

    # ---- structural call-site checks -------------------------------------
    def test_finalizer_call_sites_in_both_adaptation_routes(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        for fname, label in (("def _adapt_unrouted_quadrature", "unrouted"),
                             ("def _adapt_routed", "routed")):
            start = src.index(fname)
            next_def = src.find("\n    def ", start + 10)
            body = src[start: next_def if next_def != -1 else len(src)]
            call = f'self._c037_finish_amap_optimizer(optimizer, t, "{label}")'
            self.assertIn(call, body)
            self.assertIn("adapter.eval()", body)
            self.assertLess(body.index(call), body.index("adapter.eval()"),
                            msg=f"{label} finalizer must precede adapter.eval()")
            self.assertGreater(body.index(call), body.index("for epoch in range("),
                               msg=f"{label} finalizer must follow the epoch loop")


if __name__ == "__main__":
    unittest.main(verbosity=2)
