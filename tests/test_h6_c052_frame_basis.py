"""C052 live-frame protection basis: orthogonal Procrustes rotation tracking.

CPU contract tests:
  1. procrustes_rotation recovers an exact known orthogonal rotation, is
     orthogonal, reduces to identity when the two frames coincide and fails
     closed on degenerate inputs;
  2. rotate_basis maps a stored direction into the live frame so that a linear
     functional evaluated on rotated features is preserved exactly;
  3. _current_operator applies the rotated basis to the old-class protection
     projector only when the H6-AR flag is on and a rotation exists; the
     resulting operator stays symmetric PSD-bounded;
  4. _c052_update_frame_rotation accumulates telemetry and stores R;
  5. config: default False, H6-AR-only enablement.
"""
import sys
import types
import unittest
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.h6_c052_frame_basis import (  # noqa: E402
    basis_subspace_distance,
    procrustes_rotation,
    rotate_basis,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402


def _random_rotation(dim, seed=0):
    rng = np.random.default_rng(seed)
    A = rng.standard_normal((dim, dim))
    Q, R = np.linalg.qr(A)
    Q = Q @ np.diag(np.sign(np.diag(R)))
    return torch.tensor(Q, dtype=torch.float32)


class TestC052Procrustes(unittest.TestCase):
    def test_recovers_exact_orthogonal_rotation(self):
        torch.manual_seed(0)
        dim = 8
        R0 = _random_rotation(dim, seed=3)
        x = torch.randn(32, dim) * 2.0 + 0.7
        y = x @ R0
        R, st = procrustes_rotation(x, y)
        self.assertIsNotNone(R)
        self.assertTrue(torch.allclose(R, R0, atol=1e-4))
        self.assertAlmostEqual(st["frob_dev"], float((R0 - torch.eye(dim)).norm()), places=3)
        self.assertLess(st["orth_err"], 1e-4)
        self.assertLess(st["resid"], 1e-4)

    def test_identity_frames_give_identity_and_zero_deviation(self):
        torch.manual_seed(1)
        x = torch.randn(24, 6)
        R, st = procrustes_rotation(x, x.clone())
        self.assertIsNotNone(R)
        self.assertTrue(torch.allclose(R, torch.eye(6), atol=1e-5))
        self.assertLess(st["frob_dev"], 1e-4)
        self.assertEqual(st["dim"], 6)
        self.assertEqual(st["batch"], 24)

    def test_returns_orthogonal_matrix_and_centered_fit(self):
        torch.manual_seed(2)
        x = torch.randn(40, 5)
        y = x @ _random_rotation(5, seed=9) + torch.randn(40, 5) * 0.05 + 3.0
        R, st = procrustes_rotation(x, y)
        eye = torch.eye(5)
        self.assertTrue(torch.allclose(R.t() @ R, eye, atol=1e-4))
        # centering makes the fit translation-invariant
        R2, _ = procrustes_rotation(x + 5.0, y - 2.0)
        self.assertTrue(torch.allclose(R, R2, atol=1e-4))
        self.assertGreater(st["frob_dev"], 0.0)

    def test_degenerate_inputs_fail_closed(self):
        self.assertEqual(procrustes_rotation(None, torch.zeros(4, 3)), (None, None))
        self.assertEqual(procrustes_rotation(torch.zeros(4, 3), None), (None, None))
        self.assertEqual(procrustes_rotation(torch.zeros(4, 3), torch.zeros(4, 2)), (None, None))
        self.assertEqual(procrustes_rotation(torch.zeros(1, 3), torch.zeros(1, 3)), (None, None))
        self.assertEqual(procrustes_rotation(torch.zeros(4, 3), torch.zeros(4, 3)), (None, None))
        bad = torch.zeros(4, 3)
        bad[0, 0] = float("nan")
        self.assertEqual(procrustes_rotation(bad, torch.randn(4, 3)), (None, None))

    def test_rotate_basis_preserves_functional_along_moved_features(self):
        torch.manual_seed(4)
        dim = 6
        R0 = _random_rotation(dim, seed=5)
        a = torch.randn(10, dim)          # old-frame features
        b = a @ R0                        # live-frame features
        Q, _ = torch.linalg.qr(torch.randn(dim, 2))
        Q_live = rotate_basis(Q.numpy(), R0)
        self.assertTrue(np.allclose(Q_live, (R0.t() @ Q).numpy(), atol=1e-5))
        self.assertTrue(np.allclose(Q_live.T @ Q_live, np.eye(2), atol=1e-4))
        lhs = (a @ Q).numpy()             # functional in old frame
        rhs = (b @ torch.tensor(Q_live, dtype=torch.float32)).numpy()
        self.assertTrue(np.allclose(lhs, rhs, atol=1e-4))
        # 90-degree rotation moves the projector strictly
        R90 = torch.tensor([[0.0, -1.0, 0.0, 0.0],
                            [1.0, 0.0, 0.0, 0.0],
                            [0.0, 0.0, 1.0, 0.0],
                            [0.0, 0.0, 0.0, 1.0]])
        Q4 = np.eye(4)[:, :2]
        Q4_live = rotate_basis(Q4, R90)
        self.assertTrue(np.allclose(Q4_live, R90.t().numpy() @ Q4))
        self.assertFalse(np.allclose(Q4_live, Q4))
        # an in-plane rotation maps the span onto itself: projector unchanged
        self.assertAlmostEqual(basis_subspace_distance(Q4, Q4_live), 0.0, places=6)
        # a rotation taking e0 -> e2 moves the span by Frobenius distance sqrt(2)
        R02 = torch.eye(4)
        R02[0, 0] = 0.0
        R02[2, 2] = 0.0
        R02[0, 2] = -1.0
        R02[2, 0] = 1.0
        Q4_live2 = rotate_basis(Q4, R02)
        self.assertAlmostEqual(basis_subspace_distance(Q4, Q4_live2), np.sqrt(2.0), places=5)


class _DummyAPG:
    def operator(self):
        return np.eye(4, dtype=np.float64)


class TestC052OperatorWiring(unittest.TestCase):
    def _obj(self, flag_on, rot):
        from approach.bicyc_lebt_apg import Appr

        obj = Appr.__new__(Appr)
        obj._apg = _DummyAPG()
        obj.apg_mode = "plastic"
        obj.apg_subspace = -1
        obj.fusion_arm = "lebt_apg_transport_aware"
        obj.task_proj = 0.0
        obj._task_p = None
        obj._glia_action = None
        obj.apg_blend = 1.0
        obj.apg_frac_mode = "off"
        obj.apg_frac_kappa = 0.0
        obj.apg_old_proj = 0.5
        obj.apg_old_mix = 0.75
        obj.means = None
        obj.classes_in_tasks = []
        obj._apg_old_q = np.eye(4, dtype=np.float64)[:, :2]
        obj._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_amap_separability_apg=False,
                                      use_live_frame_protection_basis=bool(flag_on)))
        obj._h6_apg_exposure_gain = 1.0
        obj._h6_apg_pold_weights = np.array([1.0, 0.5], dtype=np.float64)
        obj._c052_rot = rot
        return obj

    def _expected(self, Q):
        p_old = np.eye(4) - 0.5 * (Q * np.array([1.0, 0.5])) @ Q.T
        return 0.25 * np.eye(4) + 0.75 * p_old

    def test_flag_off_ignores_rotation(self):
        R = torch.tensor([[0.0, -1.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0],
                          [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]])
        obj = self._obj(False, R)
        P = obj._current_operator()
        self.assertTrue(np.allclose(P, self._expected(obj._apg_old_q), atol=1e-12))

    def test_flag_on_without_rotation_matches_parent(self):
        obj = self._obj(True, None)
        P = obj._current_operator()
        self.assertTrue(np.allclose(P, self._expected(obj._apg_old_q), atol=1e-12))

    def test_flag_on_rotates_basis_in_operator(self):
        R = torch.tensor([[0.0, -1.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0],
                          [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]])
        obj = self._obj(True, R)
        P = obj._current_operator()
        Q_live = (R.t().numpy() @ np.eye(4)[:, :2])
        exp = self._expected(Q_live)
        self.assertTrue(np.allclose(P, exp, atol=2e-3))
        self.assertTrue(np.allclose(P, P.T, atol=1e-6))
        self.assertGreater(float(np.linalg.eigvalsh(P).min()), 0.2)
        # differs from the stale un-rotated operator
        self.assertFalse(np.allclose(P, self._expected(obj._apg_old_q), atol=1e-3))


class TestC052RotationUpdate(unittest.TestCase):
    def test_update_stores_rotation_and_accumulates_stats(self):
        from approach.bicyc_lebt import Appr

        obj = types.SimpleNamespace()
        torch.manual_seed(0)
        R0 = _random_rotation(5, seed=2)
        x = torch.randn(16, 5)
        ok = Appr._c052_update_frame_rotation(obj, x, x @ R0)
        self.assertTrue(ok)
        self.assertTrue(torch.allclose(obj._c052_rot, R0, atol=1e-4))
        acc = obj._c052_acc
        self.assertEqual(acc["events"], 1)
        self.assertEqual(acc["batch_last"], 16)
        self.assertGreater(acc["frob_sum"], 0.0)
        self.assertLess(acc["orth_max"], 1e-4)
        # a degenerate batch is skipped without touching the counter
        ok2 = Appr._c052_update_frame_rotation(obj, x, x)  # identity update
        self.assertTrue(ok2)
        self.assertEqual(acc["events"], 2)
        self.assertFalse(Appr._c052_update_frame_rotation(
            obj, torch.zeros(1, 5), torch.zeros(1, 5)))


class TestC052Config(unittest.TestCase):
    def test_flag_defaults_false_and_enabled_only_for_h6_ar(self):
        self.assertFalse(H6InvariantConfig().use_live_frame_protection_basis)
        self.assertTrue(candidate_h6_config("H6-AR").use_live_frame_protection_basis)
        for name in ("QMC-GC", "C015", "QMC-GC-C003"):
            self.assertFalse(candidate_h6_config(name).use_live_frame_protection_basis)


if __name__ == "__main__":
    unittest.main()
