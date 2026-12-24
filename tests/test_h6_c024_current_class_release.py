"""C024: current-class nullspace release of the extra old-class projector."""
import random
import sys
import types
import unittest
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_current_class_release import (  # noqa: E402
    current_class_basis, release_current_class_subspace,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class TestC024CurrentClassRelease(unittest.TestCase):
    def test_basis_has_full_numerical_rank_and_is_translation_invariant(self):
        means = np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 2.0, 0.0]])
        Q = current_class_basis(means)
        Q_shift = current_class_basis(means + np.array([7.0, -3.0, 2.0]))
        self.assertEqual(Q.shape, (3, 2))
        self.assertTrue(np.allclose(Q.T @ Q, np.eye(2), atol=1e-12))
        self.assertTrue(np.allclose(np.abs(Q), np.abs(Q_shift), atol=1e-12))
        with self.assertRaises(ValueError):
            current_class_basis(np.ones((3, 4)))
        bad = means.copy()
        bad[0, 0] = np.nan
        with self.assertRaises(ValueError):
            current_class_basis(bad)

    def test_release_is_psd_bounded_and_exactly_null_on_current_span(self):
        R = np.diag([1.0, 0.5, 0.25])
        N = np.eye(3)[:, :1]
        released, stats = release_current_class_subspace(R, N)
        self.assertTrue(np.allclose(released, np.diag([0.0, 0.5, 0.25]), atol=1e-12))
        self.assertTrue(np.allclose(released @ N, 0.0, atol=1e-12))
        self.assertAlmostEqual(stats["released_trace"], 1.0, places=10)
        self.assertLessEqual(stats["current_null_error"], 1e-12)
        P_old = np.eye(3) - 0.5 * released
        eig = np.linalg.eigvalsh(P_old)
        self.assertGreaterEqual(float(eig.min()), 0.5 - 1e-12)
        self.assertLessEqual(float(eig.max()), 1.0 + 1e-12)

    def test_disjoint_current_span_leaves_protection_bit_identical(self):
        R = np.diag([1.0, 0.5, 0.0])
        N = np.eye(3)[:, 2:]
        released, stats = release_current_class_subspace(R, N)
        self.assertTrue(np.array_equal(released, R))
        self.assertEqual(stats["released_trace"], 0.0)
        self.assertEqual(stats["released_fro"], 0.0)

    def test_release_rejects_malformed_or_nonfinite_inputs(self):
        with self.assertRaises(ValueError):
            release_current_class_subspace(np.eye(2), np.zeros((3, 1)))
        bad = np.eye(2)
        bad[0, 0] = np.nan
        with self.assertRaises(ValueError):
            release_current_class_subspace(bad, np.eye(2)[:, :1])

    @staticmethod
    def _operator_fixture(release_on=True, install_basis=True):
        from approach.bicyc_lebt_apg import Appr

        class _DummyAPG:
            def operator(self):
                return np.eye(4, dtype=np.float64)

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
        obj._h6_hooks = types.SimpleNamespace(cfg=types.SimpleNamespace(
            use_amap_separability_apg=False,
            use_current_class_subspace_release=release_on))
        obj._h6_apg_exposure_gain = 1.0
        obj._h6_apg_pold_weights = np.array([1.0, 0.5], dtype=np.float64)
        obj._h6_current_class_q = (np.eye(4, dtype=np.float64)[:, :1]
                                   if install_basis else None)
        obj._h6_c024_release_pending = release_on
        obj._h6_c024_release_events = 0
        obj._h6_c024_release_last = {}
        obj._h6_c024_boundary_task = 1
        records = []
        obj._apg_emit = records.append
        return obj, records

    def test_operator_releases_only_additional_projector_and_emits_effect(self):
        obj, records = self._operator_fixture()
        P = obj._current_operator()
        R = np.diag([1.0, 0.5, 0.0, 0.0])
        R_released = np.diag([0.0, 0.5, 0.0, 0.0])
        expected = np.eye(4) - 0.375 * R_released
        self.assertTrue(np.allclose(P, expected, atol=1e-12))
        self.assertAlmostEqual(P[0, 0], 1.0, places=12)
        parent = np.eye(4) - 0.375 * R
        self.assertFalse(np.allclose(P, parent, atol=1e-6))
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["phase"], "operator_applied")
        self.assertEqual(rec["release_applied"], 1)
        self.assertEqual(rec["release_events"], 1)
        self.assertEqual(rec["current_basis_rank"], 1)
        self.assertAlmostEqual(rec["released_trace"], 1.0, places=10)
        self.assertLessEqual(rec["current_null_error"], 1e-12)
        self.assertTrue(np.allclose(obj._current_operator(), P, atol=1e-12))
        self.assertEqual(len(records), 1, "effect event must be once per boundary")

    def test_operator_parent_parity_and_missing_basis_fail_closed(self):
        obj, records = self._operator_fixture(release_on=False)
        R = np.diag([1.0, 0.5, 0.0, 0.0])
        expected = np.eye(4) - 0.375 * R
        self.assertTrue(np.allclose(obj._current_operator(), expected, atol=1e-12))
        self.assertEqual(records, [])
        broken, _ = self._operator_fixture(install_basis=False)
        with self.assertRaises(RuntimeError):
            broken._current_operator()

    def test_boundary_collection_preserves_rng_and_model_mode(self):
        from approach.bicyc_lebt_apg import Appr

        class _RandomDataset(torch.utils.data.Dataset):
            def __len__(self):
                return 8

            def __getitem__(self, index):
                noise = torch.rand(())
                label = index % 2
                base = torch.tensor([0.0, 0.0]) if label == 0 else torch.tensor([2.0, 0.0])
                return base + noise, label

        class _Model(torch.nn.Module):
            def forward(self, x):
                return x

        loader = torch.utils.data.DataLoader(_RandomDataset(), batch_size=2, shuffle=False)
        obj = Appr.__new__(Appr)
        obj.model = _Model()
        obj.model.train()
        obj.device = torch.device("cpu")
        obj.apg_old_proj = 0.5
        obj.means = torch.tensor([[1.0, 0.0], [0.0, 1.0]])
        obj._apg_old_q = np.eye(2)
        obj._h6_hooks = types.SimpleNamespace(cfg=types.SimpleNamespace(
            use_current_class_subspace_release=True))
        obj._h6_current_class_q = None
        obj._h6_c024_release_pending = False
        obj._h6_c024_boundary_task = -1
        records = []
        obj._apg_emit = records.append

        random.seed(11)
        np.random.seed(11)
        torch.manual_seed(11)
        py_before = random.getstate()
        np_before = np.random.get_state()
        torch_before = torch.get_rng_state().clone()
        obj._build_current_class_release_basis(3, loader)
        self.assertTrue(obj.model.training)
        self.assertEqual(random.getstate(), py_before)
        np_after = np.random.get_state()
        self.assertEqual(np_after[0], np_before[0])
        self.assertTrue(np.array_equal(np_after[1], np_before[1]))
        self.assertEqual(np_after[2:], np_before[2:])
        self.assertTrue(torch.equal(torch.get_rng_state(), torch_before))
        self.assertEqual(obj._h6_current_class_q.shape, (2, 1))
        self.assertTrue(obj._h6_c024_release_pending)
        self.assertEqual(obj._h6_c024_boundary_task, 3)
        self.assertEqual(records[0]["current_class_count"], 2)
        self.assertEqual(records[0]["current_basis_rank"], 1)

    def test_config_is_h6_ar_only_and_default_inert(self):
        self.assertFalse(H6InvariantConfig().use_current_class_subspace_release)
        self.assertFalse(candidate_h6_config("QMC-GC").use_current_class_subspace_release)
        self.assertTrue(candidate_h6_config("H6-AR").use_current_class_subspace_release)


if __name__ == "__main__":
    unittest.main()
