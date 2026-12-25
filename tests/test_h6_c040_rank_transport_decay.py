"""C040: discriminative-subspace-aware transport decay for the APG blend.

At every task boundary the APG routing blend is scaled by

    g = 1 - (r_eff / S)^3,   f_eff = r_eff / S

where r_eff is the effective rank of the stored old-class between-class
scatter Sb = Mc^T Mc / (C - 1): the smallest r whose eigenvalues cover 90%
of trace(Sb).  The decay only exists for the H6-AR candidate config
(``use_apg_rank_transport_decay``); legacy and every other variant stay
bit-identical.

CPU tests cover the eigenvalue/rank computation, the decay shape, the blend
scaling, edge cases, operator activation across boundaries, legacy parity,
the boundary telemetry record and the config switch.
"""
import json
import sys
import types
import unittest
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.bicyc_lebt_apg import Appr  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _synthetic_means(C, S, scales, seed=0, dtype=torch.float32):
    """Class means whose Sb eigenvalues are scales^2 / (C - 1) (+ zeros)."""
    rng = np.random.default_rng(seed)
    r = len(scales)
    A = rng.normal(size=(C, r))
    A = A - A.mean(axis=0, keepdims=True)
    Q, _ = np.linalg.qr(A)
    B = rng.normal(size=(S, r))
    V, _ = np.linalg.qr(B)
    M = (Q * np.asarray(scales, dtype=np.float64)[None, :]) @ V.T
    return torch.tensor(M, dtype=dtype)


class _DummyAPG:
    def __init__(self, P):
        self._P = np.asarray(P, dtype=np.float64)

    def operator(self):
        return self._P.copy()


def _make_obj(P, means, *, decay=True, blend=0.10, old_proj=0.0, old_mix=0.75,
              hooks="cfg"):
    obj = Appr.__new__(Appr)
    obj._apg = _DummyAPG(P)
    obj.apg_mode = "plastic"
    obj.apg_subspace = -1
    obj.fusion_arm = "lebt_apg_transport_aware"
    obj.task_proj = 0.0
    obj._task_p = None
    obj._glia_action = None
    obj.apg_blend = float(blend)
    obj.apg_frac_mode = "off"
    obj.apg_frac_kappa = 0.0
    obj.apg_old_proj = float(old_proj)
    obj.apg_old_mix = float(old_mix)
    obj.means = means
    obj.classes_in_tasks = []
    obj.S = int(P.shape[0])
    obj._apg_old_q = None
    if hooks == "none":
        obj._h6_hooks = None
    elif hooks == "empty_cfg":
        obj._h6_hooks = types.SimpleNamespace(cfg=types.SimpleNamespace())
    elif hooks == "cfg_none":
        obj._h6_hooks = types.SimpleNamespace(cfg=None)
    else:
        obj._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_amap_separability_apg=False,
                                      use_apg_rank_transport_decay=bool(decay)))
    obj._h6_apg_exposure_gain = 1.0
    obj._h6_apg_pold_weights = None
    return obj


class TestC040RankTransportDecay(unittest.TestCase):
    # ------------------------------------------------------------ unit tests
    def test_effective_rank_computation(self):
        obj = Appr.__new__(Appr)
        # eigenvalues proportional to [100, 1, 1] -> cumulative [0.9804, 0.9902, 1.0]
        means = _synthetic_means(10, 64, [10.0, 1.0, 1.0], seed=0)
        self.assertEqual(obj._compute_effective_rank(means, theta=0.90), 1)
        self.assertEqual(obj._compute_effective_rank(means, theta=0.985), 2)
        self.assertEqual(obj._compute_effective_rank(means, theta=0.995), 3)
        # default theta is 0.90
        self.assertEqual(obj._compute_effective_rank(means), 1)
        # centring invariance: shifting every mean by a constant changes nothing
        shifted = means + torch.tensor([3.5, -2.0] * 32, dtype=torch.float32)
        self.assertEqual(obj._compute_effective_rank(shifted, theta=0.90), 1)
        # equal spectrum of 8 directions: cumulative k/8 -> theta 0.9 needs 8
        flat = _synthetic_means(12, 64, [1.0] * 8, seed=1)
        self.assertEqual(obj._compute_effective_rank(flat, theta=0.90), 8)
        self.assertEqual(obj._compute_effective_rank(flat, theta=0.875), 7)
        # rank bound: r_eff <= min(C - 1, S)
        small = _synthetic_means(4, 64, [2.0, 1.0, 1.0], seed=2)
        r = obj._compute_effective_rank(small, theta=0.90)
        self.assertGreaterEqual(r, 1)
        self.assertLessEqual(r, 3)
        # spectrum really is the synthetic one: top eigenvalue fraction ~0.9804
        ev = obj._c040_scatter_eigenvalues(means)
        self.assertAlmostEqual(float(ev[0] / np.sum(ev)), 100.0 / 102.0, places=4)

    def test_transport_decay_shape(self):
        obj = Appr.__new__(Appr)
        self.assertEqual(obj._transport_decay_from_rank(0, 64), 1.0)
        self.assertEqual(obj._transport_decay_from_rank(64, 64), 0.0)
        vals = [obj._transport_decay_from_rank(r, 64) for r in range(0, 65)]
        for a, b in zip(vals[:-1], vals[1:]):
            self.assertGreaterEqual(a, b)
        for r in (1, 8, 16, 24, 32, 48, 63):
            f = r / 64.0
            self.assertAlmostEqual(
                obj._transport_decay_from_rank(r, 64), 1.0 - f ** 3, places=12)
        # cubic shape: g(0.5) = 0.875
        self.assertAlmostEqual(obj._transport_decay_from_rank(32, 64), 0.875, places=12)
        # clamped outside [0, S]
        self.assertEqual(obj._transport_decay_from_rank(-4, 64), 1.0)
        self.assertEqual(obj._transport_decay_from_rank(128, 64), 0.0)

    def test_blend_scaling(self):
        P = np.diag([1.0, 0.5, 0.25, 0.75])
        # S=4, eigenvalues proportional to [9, 1, 0.25, 0.25] -> cum 0.857, 0.952 -> r=2
        means = _synthetic_means(10, 4, [3.0, 1.0, 0.5, 0.5], seed=3)
        obj = _make_obj(P, means, decay=True, blend=0.10)
        P_eff = obj._current_operator()
        g = 1.0 - (2.0 / 4.0) ** 3
        b_eff = 0.10 * g
        expected = (1.0 - b_eff) * np.eye(4) + b_eff * P
        self.assertEqual(obj._c040_r_eff, 2)
        self.assertAlmostEqual(obj._c040_f_eff, 0.5, places=12)
        self.assertAlmostEqual(obj._c040_g, g, places=12)
        self.assertAlmostEqual(obj._c040_b_eff, b_eff, places=12)
        self.assertTrue(np.allclose(P_eff, expected, atol=1e-12))
        # disabled control: same blend without the rank decay
        off = _make_obj(P, means, decay=False, blend=0.10)
        P_off = off._current_operator()
        self.assertTrue(np.allclose(P_off, 0.9 * np.eye(4) + 0.10 * P, atol=1e-12))
        self.assertFalse(np.allclose(P_eff, P_off, atol=1e-9))
        # the decay acts on the blend, i.e. before the P_old mixing
        obj2 = _make_obj(P, means, decay=True, blend=0.10, old_proj=0.5, old_mix=0.75)
        obj2._apg_old_q = np.eye(4)[:, :2]
        obj2._h6_apg_pold_weights = np.array([1.0, 0.5], dtype=np.float64)
        P_mix = obj2._current_operator()
        q_eff = obj2._apg_old_q * np.sqrt(np.clip(obj2._h6_apg_pold_weights, 0.0, 1.0))
        P_old = np.eye(4) - 0.5 * (q_eff @ q_eff.T)
        P_blend = (1.0 - b_eff) * np.eye(4) + b_eff * P
        expected_mix = 0.25 * P_blend + 0.75 * P_old
        self.assertTrue(np.allclose(P_mix, expected_mix, atol=1e-12))

    def test_edge_cases(self):
        obj = Appr.__new__(Appr)
        # None / single class
        self.assertEqual(obj._compute_effective_rank(None), 1)
        one = torch.zeros(1, 8)
        self.assertEqual(obj._compute_effective_rank(one), 1)
        # all classes identical -> Sb == 0 -> r_eff 1
        same = torch.ones(6, 8) * 2.5
        self.assertEqual(obj._compute_effective_rank(same), 1)
        ev_same = obj._c040_scatter_eigenvalues(same)
        self.assertIsNotNone(ev_same)
        self.assertEqual(float(np.max(ev_same)), 0.0)
        # non-finite means -> r_eff 1, no exception
        bad = _synthetic_means(6, 8, [2.0, 1.0], seed=4)
        bad[0, 0] = float("nan")
        self.assertEqual(obj._compute_effective_rank(bad), 1)
        # operator path: None / single class means leave the operator unchanged
        P = np.eye(4) * 0.5 + 0.5
        for means in (None, torch.zeros(1, 4)):
            o = _make_obj(P, means, decay=True, blend=0.10)
            out = o._current_operator()
            self.assertTrue(np.array_equal(out, 0.9 * np.eye(4) + 0.10 * P))
            self.assertFalse(hasattr(o, "_c040_g"))

    def test_config_enables_rank_decay_for_h6_ar_only(self):
        self.assertFalse(H6InvariantConfig().use_apg_rank_transport_decay)
        self.assertFalse(candidate_h6_config("QMC-GC").use_apg_rank_transport_decay)
        self.assertFalse(candidate_h6_config("C015").use_apg_rank_transport_decay)
        self.assertTrue(candidate_h6_config("H6-AR").use_apg_rank_transport_decay)
        # H6-AR keeps the C015 switches it was built on
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_apg_support_refresh)
        self.assertTrue(cfg.use_amap_separability_apg)

    # ----------------------------------------------------- integration tests
    def test_c040_operator_activation(self):
        P = np.diag([1.0, 0.6, 0.3, 0.8])
        # early boundary: 10 stored classes, r_eff 2 -> g 0.875
        m_early = _synthetic_means(10, 4, [3.0, 1.0, 0.5, 0.5], seed=5)
        # late boundary: 40 stored classes, r_eff 3 -> g 1 - 0.75^3 = 0.578125
        m_late = _synthetic_means(40, 4, [3.0, 2.0, 1.0, 1.0], seed=6)
        o = _make_obj(P, m_early, decay=True, blend=0.10)
        P_early = o._current_operator()
        r_early, g_early = o._c040_r_eff, o._c040_g
        o.means = m_late
        P_late = o._current_operator()
        r_late, g_late = o._c040_r_eff, o._c040_g
        self.assertEqual((r_early, r_late), (2, 3))
        self.assertAlmostEqual(g_early, 0.875, places=12)
        self.assertAlmostEqual(g_late, 1.0 - 0.75 ** 3, places=12)
        self.assertFalse(np.allclose(P_early, P_late, atol=1e-9))
        # both stay closer to identity than the undecayed operator
        P_plain = _make_obj(P, m_late, decay=False, blend=0.10)._current_operator()
        d_early = float(np.linalg.norm(P_early - np.eye(4)))
        d_late = float(np.linalg.norm(P_late - np.eye(4)))
        d_plain = float(np.linalg.norm(P_plain - np.eye(4)))
        self.assertLess(d_late, d_early)
        self.assertLess(d_late, d_plain)

    def test_c040_boundary_telemetry_record(self):
        P = np.eye(4)
        o = _make_obj(P, None, decay=True, blend=0.10)
        records = []
        o._apg_emit = records.append
        # task 0: no stored classes -> neutral record, no decay
        o._emit_c040_diagnostics(0)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c040_transport_decay")
        self.assertEqual(rec["task"], 0)
        self.assertEqual(rec["r_eff"], 0)
        self.assertEqual(rec["g"], 1.0)
        self.assertAlmostEqual(rec["b_eff"], 0.10, places=12)
        # boundary with stored classes -> rank fields populated
        o.means = _synthetic_means(10, 4, [3.0, 1.0, 0.5, 0.5], seed=7)
        o._emit_c040_diagnostics(1)
        rec = records[-1]
        self.assertEqual(rec["r_eff"], 2)
        self.assertAlmostEqual(rec["f_eff"], 0.5, places=12)
        self.assertAlmostEqual(rec["g"], 0.875, places=12)
        self.assertAlmostEqual(rec["b_eff"], 0.0875, places=12)
        self.assertAlmostEqual(rec["base_blend"], 0.10, places=12)
        self.assertGreater(rec["sb_trace"], 0.0)
        # S=4 spectrum proportional to [9, 1, 0.25, 0.25]: top-1 fraction 9/10.5
        self.assertAlmostEqual(rec["eig_top1_frac"], 9.0 / 10.5, places=4)
        self.assertAlmostEqual(rec["eig_top4_frac"], 1.0, places=5)
        self.assertLessEqual(rec["eig_top1_frac"], rec["eig_top4_frac"] + 1e-12)
        self.assertGreater(rec["eig_positive"], 0)
        # JSON-serialisable exactly as the diag jsonl writes it
        json.dumps(rec)

    def test_c040_bit_identity_legacy(self):
        P = np.diag([1.0, 0.5, 0.25, 0.75])
        means = _synthetic_means(10, 4, [3.0, 1.0, 0.5, 0.5], seed=8)
        base = (1.0 - 0.10) * np.eye(4) + 0.10 * P
        for hooks in ("none", "cfg_none", "empty_cfg"):
            o = _make_obj(P, means, blend=0.10, hooks=hooks)
            out = o._current_operator()
            self.assertTrue(np.array_equal(out, base), hooks)
            self.assertFalse(hasattr(o, "_c040_r_eff"), hooks)
        o = _make_obj(P, means, decay=False, blend=0.10)
        records = []
        o._apg_emit = records.append
        self.assertTrue(np.array_equal(o._current_operator(), base))
        o._emit_c040_diagnostics(3)
        self.assertEqual(records, [])


if __name__ == "__main__":
    unittest.main()
