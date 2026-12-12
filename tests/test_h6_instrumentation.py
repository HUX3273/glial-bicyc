"""Gate A tests for H6-TC2 instrumentation-only diagnostics.

Run with:
    python -m unittest tests.test_h6_instrumentation -v

The suite uses only the Python standard library plus the repository's existing
Torch/NumPy runtime.  It does not need pytest, a network, or a GPU.
"""
import copy
import json
import os
import random
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from approach import h6_diag  # noqa: E402
from approach.h6_diag import (  # noqa: E402
    H6Diagnostics,
    bayes_predictions,
    diagnostic_covs_inverted,
    module_state_hashes,
    rng_states_equal,
    run_readout_audit,
    run_support_audit,
    save_npz_arrays,
    snapshot_rng,
    state_dict_hashes,
)


class _FeatureModel(nn.Module):
    def __init__(self, scale=1.0):
        super(_FeatureModel, self).__init__()
        self.scale = float(scale)

    def forward(self, x):
        return x * self.scale


class _BnFeatureModel(nn.Module):
    def __init__(self, dim=4):
        super(_BnFeatureModel, self).__init__()
        self.linear = nn.Linear(dim, dim)
        self.bn = nn.BatchNorm1d(dim)

    def forward(self, x):
        return self.bn(self.linear(x))


class _CountingFeatureModel(nn.Module):
    def __init__(self, scale=1.0):
        super(_CountingFeatureModel, self).__init__()
        self.scale = float(scale)
        self.forward_calls = 0

    def forward(self, x):
        self.forward_calls += 1
        return x * self.scale


class _CountingLinear(nn.Linear):
    def __init__(self, in_features, out_features):
        super(_CountingLinear, self).__init__(in_features, out_features)
        self.forward_calls = 0

    def forward(self, x):
        self.forward_calls += 1
        return super(_CountingLinear, self).forward(x)


def _fixture(dim=4, n=8, classes=2, seed=3):
    generator = torch.Generator()
    generator.manual_seed(seed)
    features = torch.randn(n, dim, generator=generator)
    labels = torch.arange(n) % classes
    return features, labels


class DiagnosticsDisabledTest(unittest.TestCase):
    def test_disabled_creates_no_file_and_captures_no_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "diag" / "h6_internal"
            with unittest.mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop(h6_diag.ENV_DIR, None)
                diagnostics = H6Diagnostics(root=str(root), enabled=False)
            module = nn.Linear(4, 4)
            diagnostics.observe_built_mlp(module)
            diagnostics.begin_transport_adapter_capture(0)
            diagnostics.observe_built_mlp(module)
            self.assertIsNone(diagnostics.end_transport_adapter_capture(0))
            self.assertFalse(root.exists())
            self.assertEqual([], list(Path(tmp).rglob("*")))


class NpzRoundTripTest(unittest.TestCase):
    def test_npz_is_pickle_free_and_preserves_tensors(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state" / "sample.npz"
            save_npz_arrays(path, {
                "weight": torch.arange(6, dtype=torch.float32).reshape(2, 3),
                "counts": np.asarray([1, 2, 3], dtype=np.int64),
            })
            with np.load(str(path), allow_pickle=False) as loaded:
                self.assertEqual(set(loaded.files), {"weight", "counts"})
                self.assertEqual(loaded["weight"].shape, (2, 3))
                self.assertEqual(loaded["weight"].dtype, np.float32)
                self.assertEqual(loaded["counts"].dtype, np.int64)
                self.assertTrue(np.array_equal(
                    loaded["weight"], np.arange(6, dtype=np.float32).reshape(2, 3)))
                self.assertTrue(np.array_equal(loaded["counts"], np.asarray([1, 2, 3])))


class StateHashTest(unittest.TestCase):
    def test_hash_is_deterministic_and_changes_with_one_tensor(self):
        state = {
            "a": torch.arange(4, dtype=torch.float32),
            "b": torch.ones(2, 2),
        }
        first = state_dict_hashes(state)
        second = state_dict_hashes(state)
        self.assertEqual(first, second)
        changed = {"a": state["a"] + 1.0, "b": state["b"]}
        third = state_dict_hashes(changed)
        self.assertNotEqual(first["whole"], third["whole"])
        self.assertNotEqual(first["layers"]["a"], third["layers"]["a"])
        self.assertEqual(first["layers"]["b"], third["layers"]["b"])

    def test_module_hash_uses_parameters_and_buffers(self):
        model = nn.BatchNorm1d(4)
        before = module_state_hashes(model)
        with torch.no_grad():
            model.running_mean.add_(1.0)
        after = module_state_hashes(model)
        self.assertNotEqual(before["whole"], after["whole"])


class CpuShadowIsolationTest(unittest.TestCase):
    def test_support_audit_never_forwards_live_modules(self):
        features, labels = _fixture()
        loader = DataLoader(TensorDataset(features, labels), batch_size=2)
        model = _CountingFeatureModel(1.5)
        old_model = _CountingFeatureModel(0.75)
        adapter = _CountingLinear(4, 4)
        controller = type("FakeController", (), {"P_A": torch.eye(4)})()
        result = run_support_audit(
            task=1,
            model=model,
            old_model=old_model,
            adapter=adapter,
            lebt_controller=controller,
            lebt_active=True,
            val_loaders=[loader],
            task_offset=[0, 1, 2],
            device=torch.device("cpu"),
        )
        self.assertEqual(0, model.forward_calls)
        self.assertEqual(0, old_model.forward_calls)
        self.assertEqual(0, adapter.forward_calls)
        self.assertEqual("cpu", result["audit_device"])
        self.assertFalse(result["live_forward_used"])
        self.assertTrue(result["lebt_transport_applied"])
        self.assertGreater(result["num_samples"], 0)
        self.assertTrue(result["coverage_complete"])

    def test_readout_audit_never_forwards_live_model(self):
        features, labels = _fixture(classes=2)
        loader = DataLoader(TensorDataset(features, labels), batch_size=2)
        model = _CountingFeatureModel(1.0)
        means = torch.tensor([
            [0.0, 0.0, 0.0, 0.0],
            [0.0, 0.0, 0.0, 0.0],
        ])
        covs = torch.stack([torch.eye(4), torch.eye(4)])
        result = run_readout_audit(
            task=1,
            model=model,
            means=means,
            covs=covs,
            shrink_cov=h6_diag._cpu_shrink_cov,
            symmetrize=h6_diag._cpu_symmetrize,
            norm_cov=h6_diag._cpu_norm_cov,
            is_normalization=False,
            val_loaders=[loader],
            task_offset=[0, 1, 2],
            device=torch.device("cpu"),
        )
        self.assertEqual(0, model.forward_calls)
        self.assertEqual("cpu", result["audit_device"])
        self.assertFalse(result["live_forward_used"])
        self.assertEqual(8, result["num_samples"])
        self.assertTrue(result["coverage_complete"])


class TaskZeroAdapterTest(unittest.TestCase):
    def test_task_zero_saves_a_joint_and_marks_transport_absent(self):
        features, labels = _fixture(classes=2)
        loader = DataLoader(TensorDataset(features, labels), batch_size=2)
        with tempfile.TemporaryDirectory() as tmp:
            diag = H6Diagnostics(root=str(Path(tmp) / "h6_internal"), enabled=True)
            model = _CountingFeatureModel(1.0)
            adapter = nn.Linear(4, 4)
            appr = type("FakeTaskZeroAppr", (), {})()
            appr.model = model
            appr.old_model = None
            appr.adapter_module = adapter
            appr.means = torch.zeros(2, 4)
            appr.covs = torch.stack([torch.eye(4), torch.eye(4)])
            appr.covs_raw = appr.covs.clone()
            appr.task_offset = [0, 2]
            appr.S = 4
            appr.is_normalization = False
            appr.val_data_loaders = [loader]
            appr.lebt_active = False
            appr._lebt = None
            appr._apg = None
            appr.adaptation_strategy = "none"
            appr.device = torch.device("cpu")

            diag.on_task_end(0, appr)

            with np.load(str(Path(tmp) / "h6_internal/state/task_00_adapters.npz"),
                         allow_pickle=False) as loaded:
                keys = set(loaded.files)
                self.assertIn("a_joint__weight", keys)
                self.assertIn("a_joint__bias", keys)
                self.assertNotIn("a_transport__weight", keys)
                self.assertEqual(1, int(loaded["a_joint_available"].item()))
                self.assertEqual(0, int(loaded["a_transport_available"].item()))
                self.assertEqual(0, int(loaded["transport_executed"].item()))
                self.assertEqual((4, 4), loaded["a_joint__weight"].shape)
                self.assertTrue(np.allclose(
                    loaded["a_joint__weight"],
                    adapter.weight.detach().cpu().numpy()))

            with np.load(str(Path(tmp) /
                              "h6_internal/state/task_00_operators_start_end.npz"),
                         allow_pickle=False) as operators:
                self.assertEqual(
                    0, int(operators["start_lebt_P_A_matrix_available"].item()))
                self.assertEqual(0, operators["start_lebt_P_A_matrix_shape"].size)
                self.assertEqual(
                    0, int(operators["start_apg_P_matrix_available"].item()))
                self.assertEqual(0, operators["start_apg_P_matrix_shape"].size)
                self.assertEqual(1, int(operators["start_operator_audit_ok"].item()))


class ApgMetadataTest(unittest.TestCase):
    @staticmethod
    def _appr(start_task):
        class _Apg(object):
            K = np.eye(4, dtype=np.float32)

        appr = type("FakeApgAppr", (), {})()
        appr._apg = _Apg()
        appr._current_operator = lambda: np.eye(4, dtype=np.float32)
        appr.S = 4
        appr.apg_mode = "plastic"
        appr.apg_start_task = int(start_task)
        appr.apg_end_task = 999999
        appr.apg_epoch_start = 0
        appr.apg_epoch_end = 999999
        appr._apg_epoch = 0
        appr.lebt_active = False
        appr._lebt = None
        appr.task_offset = [0, 4]
        return appr

    def test_p_available_is_not_p_applied_before_route_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            diag = H6Diagnostics(root=str(Path(tmp) / "h6_internal"), enabled=True)
            appr = self._appr(start_task=2)
            features = torch.zeros(2, 4, requires_grad=True)
            diag.on_task_start(1, appr)
            diag.on_first_training_batch(1, appr, features)
            with np.load(str(Path(tmp) / "h6_internal/state/task_01_operators_start_end.npz"),
                         allow_pickle=False) as loaded:
                self.assertEqual(1, int(loaded["start_apg_P_available"].item()))
                self.assertEqual(0, int(loaded["start_apg_P_applied_first_batch"].item()))
                self.assertEqual(2, int(loaded["start_apg_start_task"].item()))
                self.assertEqual(0, int(loaded["start_apg_epoch_first_batch"].item()))
                self.assertTrue(np.allclose(loaded["start_apg_P_pre_train"], np.eye(4)))
                self.assertTrue(np.allclose(loaded["start_apg_P"], np.eye(4)))
                self.assertEqual(
                    1, int(loaded["start_apg_P_matrix_available"].item()))
                self.assertEqual([4, 4], loaded["start_apg_P_matrix_shape"].tolist())
                self.assertEqual(
                    1, int(loaded["start_apg_P_pre_train_matrix_available"].item()))
                self.assertEqual(
                    [4, 4], loaded["start_apg_P_pre_train_matrix_shape"].tolist())

            diag.on_task_start(2, appr)
            diag.on_first_training_batch(2, appr, features)
            with np.load(str(Path(tmp) / "h6_internal/state/task_02_operators_start_end.npz"),
                         allow_pickle=False) as loaded:
                self.assertEqual(1, int(loaded["start_apg_P_available"].item()))
                self.assertEqual(1, int(loaded["start_apg_P_applied_first_batch"].item()))

            diag.on_task_start(3, appr)
            diag.on_first_training_batch(
                3, appr, torch.zeros(2, 4, requires_grad=False))
            with np.load(str(Path(tmp) / "h6_internal/state/task_03_operators_start_end.npz"),
                         allow_pickle=False) as loaded:
                self.assertEqual(1, int(loaded["start_apg_P_available"].item()))
                self.assertEqual(0, int(loaded["start_apg_P_applied_first_batch"].item()))
                self.assertEqual(
                    0, int(loaded["start_apg_features_requires_grad"].item()))


class OperatorAuditTest(unittest.TestCase):
    @staticmethod
    def _appr(dim=4):
        class _Lebt(object):
            def __init__(self, S):
                self.P_A = torch.eye(S)
                self.P_D = torch.eye(S)
                self.U_old = torch.eye(S)
                self.U_new = torch.eye(S)
                self.M_A = torch.ones(S)
                self.M_D = torch.ones(S)

        class _Apg(object):
            def __init__(self, S):
                self.K = np.eye(S, dtype=np.float32)
                self.P = np.eye(S, dtype=np.float32)

        appr = type("FakeOperatorAppr", (), {})()
        appr.S = int(dim)
        appr._lebt = _Lebt(dim)
        appr._apg = _Apg(dim)
        appr._current_operator = lambda: appr._apg.P
        appr.task_offset = [0, dim]
        appr.lebt_active = True
        appr.apg_mode = "plastic"
        appr.apg_start_task = 0
        appr.apg_end_task = 999999
        appr.apg_epoch_start = 0
        appr.apg_epoch_end = 999999
        appr._apg_epoch = 0
        return appr

    def test_records_available_and_shape_for_every_matrix(self):
        appr = self._appr()
        payload = h6_diag._operator_arrays("audit_", appr)
        self.assertEqual(1, int(payload["audit_operator_audit_ok"].item()))
        self.assertEqual(4, int(payload["audit_operator_feature_dim"].item()))
        expected = {
            "audit_lebt_P_A": [4, 4],
            "audit_lebt_P_D": [4, 4],
            "audit_lebt_U_old": [4, 4],
            "audit_lebt_U_new": [4, 4],
            "audit_lebt_M_A": [4],
            "audit_lebt_M_D": [4],
            "audit_apg_K": [4, 4],
            "audit_apg_P": [4, 4],
        }
        for key, shape in expected.items():
            self.assertEqual(1, int(payload[key + "_matrix_available"].item()))
            self.assertEqual(shape, payload[key + "_matrix_shape"].tolist())

    def test_missing_matrices_are_explicitly_marked_absent(self):
        appr = type("FakeMissingOperatorAppr", (), {})()
        appr.S = 4
        appr._lebt = None
        appr._apg = None
        payload = h6_diag._operator_arrays("audit_", appr)
        for name in h6_diag._OPERATOR_NAMES:
            key = "audit_" + name
            self.assertEqual(0, int(payload[key + "_matrix_available"].item()))
            self.assertEqual(0, payload[key + "_matrix_shape"].size)
            self.assertEqual(0, payload[key].size)

    def test_wrong_dimensions_fail_closed(self):
        cases = ("lebt_P_A", "lebt_M_D", "apg_K")
        for name in cases:
            with self.subTest(name=name):
                appr = self._appr()
                if name == "lebt_P_A":
                    appr._lebt.P_A = torch.eye(3)
                elif name == "lebt_M_D":
                    appr._lebt.M_D = torch.ones(4, 4)
                else:
                    appr._apg.K = np.eye(5, dtype=np.float32)
                with self.assertRaises(RuntimeError):
                    h6_diag._operator_arrays("audit_", appr)

    def test_task_file_records_start_and_end_matrix_shapes(self):
        appr = self._appr()
        with tempfile.TemporaryDirectory() as tmp:
            diag = H6Diagnostics(root=str(Path(tmp) / "h6_internal"), enabled=True)
            diag.on_task_start(0, appr)
            diag.on_first_training_batch(
                0, appr, torch.zeros(2, 4, requires_grad=True))
            diag._write_operators_end(0, appr)
            path = Path(tmp) / "h6_internal/state/task_00_operators_start_end.npz"
            with np.load(str(path), allow_pickle=False) as loaded:
                for prefix in ("start_", "end_"):
                    self.assertEqual(
                        1, int(loaded[prefix + "lebt_P_A_matrix_available"].item()))
                    self.assertEqual(
                        [4, 4], loaded[prefix + "lebt_P_A_matrix_shape"].tolist())
                    self.assertEqual(
                        1, int(loaded[prefix + "apg_P_matrix_available"].item()))
                    self.assertEqual(
                        [4, 4], loaded[prefix + "apg_P_matrix_shape"].tolist())
                self.assertEqual(
                    1, int(loaded["start_operator_audit_ok"].item()))
                self.assertEqual(1, int(loaded["end_operator_audit_ok"].item()))
                self.assertEqual(
                    4, int(loaded["start_operator_feature_dim"].item()))
                self.assertEqual(
                    4, int(loaded["end_operator_feature_dim"].item()))
            diag._write_manifest()
            manifest = json.loads(
                (Path(tmp) / "h6_internal/manifest.json").read_text(encoding="utf-8"))
            artifact = next(
                item for item in manifest["artifacts"]
                if item["path"] == "state/task_00_operators_start_end.npz")
            start_audit = artifact["metadata"]["start_operator_matrix_audit"]
            end_audit = artifact["metadata"]["end_operator_matrix_audit"]
            self.assertEqual(
                {"available": True, "shape": [4, 4]}, start_audit["lebt_P_A"])
            self.assertEqual(
                {"available": True, "shape": [4, 4]},
                start_audit["apg_P_pre_train"])
            self.assertEqual(
                {"available": True, "shape": [4, 4]}, end_audit["apg_P"])


class CoverageCompletenessTest(unittest.TestCase):
    def test_readout_reports_class_count_mismatch(self):
        features, _ = _fixture(classes=2)
        labels = torch.zeros(8, dtype=torch.long)
        loader = DataLoader(TensorDataset(features, labels), batch_size=4)
        model = _CountingFeatureModel(1.0)
        means = torch.zeros(2, 4)
        covs = torch.stack([torch.eye(4), torch.eye(4)])
        result = run_readout_audit(
            task=1,
            model=model,
            means=means,
            covs=covs,
            shrink_cov=h6_diag._cpu_shrink_cov,
            symmetrize=h6_diag._cpu_symmetrize,
            norm_cov=h6_diag._cpu_norm_cov,
            is_normalization=False,
            val_loaders=[loader],
            task_offset=[0, 1, 2],
        )
        self.assertFalse(result["readout_class_count_matches"])
        self.assertFalse(result["coverage_complete"])
        self.assertEqual(0, model.forward_calls)


class RngIsolationTest(unittest.TestCase):
    def test_support_audit_restores_python_numpy_and_torch_rng(self):
        features, labels = _fixture()
        loader = DataLoader(TensorDataset(features, labels), batch_size=2)
        model = _FeatureModel(1.5)
        old_model = _FeatureModel(0.75)
        adapter = nn.Linear(4, 4)
        random.seed(17)
        np.random.seed(17)
        torch.manual_seed(17)
        before = snapshot_rng()
        result = run_support_audit(
            task=1,
            model=model,
            old_model=old_model,
            adapter=adapter,
            lebt_controller=None,
            lebt_active=False,
            val_loaders=[loader],
            task_offset=[0, 1, 2],
            device=torch.device("cpu"),
        )
        after = snapshot_rng()
        self.assertTrue(rng_states_equal(before, after))
        self.assertTrue(result["rng_restored"])


class StateIsolationTest(unittest.TestCase):
    def test_support_audit_keeps_parameters_buffers_and_training_flags(self):
        features, labels = _fixture()
        loader = DataLoader(TensorDataset(features, labels), batch_size=2)
        model = _BnFeatureModel(4)
        model.train()
        old_model = copy.deepcopy(model)
        old_model.eval()
        adapter = nn.Linear(4, 4)
        adapter.train()
        before = {
            "model": module_state_hashes(model),
            "old_model": module_state_hashes(old_model),
            "adapter": module_state_hashes(adapter),
        }
        result = run_support_audit(
            task=1,
            model=model,
            old_model=old_model,
            adapter=adapter,
            lebt_controller=None,
            lebt_active=False,
            val_loaders=[loader],
            task_offset=[0, 1, 2],
            device=torch.device("cpu"),
        )
        after = {
            "model": module_state_hashes(model),
            "old_model": module_state_hashes(old_model),
            "adapter": module_state_hashes(adapter),
        }
        self.assertEqual(before, after)
        self.assertTrue(model.training)
        self.assertFalse(old_model.training)
        self.assertTrue(adapter.training)
        self.assertTrue(result["parameters_unchanged"])
        self.assertTrue(result["buffers_unchanged"])


class OfficialReadoutAgreementTest(unittest.TestCase):
    def test_diagnostic_readout_matches_inherited_official_h6_scoring(self):
        from approach.bicyc import Appr as OfficialAppr

        features = torch.tensor([
            [0.0, 0.0, 0.0, 0.0],
            [0.2, 0.1, 0.0, 0.0],
            [1.0, 1.0, 1.0, 1.0],
            [1.1, 0.9, 1.0, 1.0],
            [2.0, 2.0, 2.0, 2.0],
            [2.1, 2.0, 1.9, 2.0],
        ], dtype=torch.float32)
        labels = torch.tensor([0, 0, 1, 1, 2, 2], dtype=torch.long)
        means = torch.tensor([
            [0.1, 0.1, 0.0, 0.0],
            [1.0, 1.0, 1.0, 1.0],
            [2.0, 2.0, 2.0, 2.0],
        ], dtype=torch.float32)
        covs = torch.stack([torch.eye(4) * 0.5 + 0.1 for _ in range(3)])
        loader = DataLoader(TensorDataset(features, labels), batch_size=2)

        fake = type("FakeAppr", (), {})()
        fake.model = _FeatureModel(1.0)
        fake.device = torch.device("cpu")
        fake.is_normalization = False
        fake.classifier = "bayes"
        fake.task_offset = [0, 3]
        fake.classes_in_tasks = [3]
        fake.means = means

        def shrink(cov, alpha1=1.0, alpha2=0.0):
            return OfficialAppr.shrink_cov(fake, cov, alpha1, alpha2)

        def symmetrize(cov):
            return OfficialAppr._symmetrize(fake, cov)

        def norm_cov(cov):
            return OfficialAppr.norm_cov(fake, cov)

        fake.covs_inverted = diagnostic_covs_inverted(
            means, covs, shrink, symmetrize, norm_cov, False)
        _, taw, tag = OfficialAppr.eval(fake, 0, loader)
        result = run_readout_audit(
            task=2,
            model=fake.model,
            means=means,
            covs=covs,
            shrink_cov=shrink,
            symmetrize=symmetrize,
            norm_cov=norm_cov,
            is_normalization=False,
            val_loaders=[loader],
            task_offset=[0, 1, 2, 3],
            device=torch.device("cpu"),
        )
        self.assertAlmostEqual(float(result["accuracy"]), float(tag), places=12)
        self.assertAlmostEqual(float(result["accuracy"]), float(taw), places=12)


class AdapterCaptureTest(unittest.TestCase):
    def test_capture_only_wraps_transport_adapter_window(self):
        from approach.bicyc_lebt import Appr as LEBTAppr

        with tempfile.TemporaryDirectory() as tmp:
            appr = LEBTAppr.__new__(LEBTAppr)
            appr.S = 4
            appr.multiplier = 2
            appr.device = torch.device("cpu")
            appr._h6_diag = H6Diagnostics(
                root=str(Path(tmp) / "h6_internal"), enabled=True)
            plain = appr._build_mlp()
            self.assertEqual([], appr._h6_diag._captured)
            appr._h6_diag.begin_transport_adapter_capture(3)
            transport = appr._build_mlp()
            captured = appr._h6_diag.end_transport_adapter_capture(3)
            self.assertIs(captured, transport)
            self.assertIsNot(captured, plain)


class DisabledSourcePathTest(unittest.TestCase):
    def test_disabled_diagnostics_leave_build_mlp_identical(self):
        from approach.bicyc import Appr as OfficialAppr
        from approach.bicyc_lebt import Appr as LEBTAppr

        appr = LEBTAppr.__new__(LEBTAppr)
        appr.S = 4
        appr.multiplier = 3
        appr.device = torch.device("cpu")
        appr._h6_diag = H6Diagnostics(root=None, enabled=False)
        torch.manual_seed(11)
        expected = OfficialAppr._build_mlp(appr)
        torch.manual_seed(11)
        got = LEBTAppr._build_mlp(appr)
        self.assertEqual(set(expected.state_dict().keys()), set(got.state_dict().keys()))
        for key in expected.state_dict():
            self.assertTrue(torch.equal(expected.state_dict()[key], got.state_dict()[key]))
        appr._h6_diag.begin_transport_adapter_capture(0)
        self.assertIsNone(appr._h6_diag.end_transport_adapter_capture(0))


class BayesPrimitiveTest(unittest.TestCase):
    def test_bayes_predictions_is_argmin_of_mahalanobis(self):
        features = torch.tensor([[0.0, 0.0], [1.0, 1.0]])
        means = torch.tensor([[0.0, 0.0], [1.0, 1.0]])
        covs = torch.stack([torch.eye(2), torch.eye(2)])
        inv = torch.linalg.inv(covs)
        pred = bayes_predictions(features, means, inv, False)
        self.assertEqual(pred.tolist(), [0, 1])


class PrimaryReadoutTapTest(unittest.TestCase):
    def test_exact_primary_eval_pass_records_per_class_without_extra_forward(self):
        from approach.bicyc_lebt import Appr as LEBTAppr

        class _Accuracy(object):
            def __init__(self, *args, **kwargs):
                self.preds = []
                self.targets = []

            def update(self, preds, targets):
                self.preds.extend(preds.detach().cpu().tolist())
                self.targets.extend(targets.detach().cpu().tolist())

            def compute(self):
                if not self.targets:
                    return torch.tensor(0.0)
                return torch.tensor(sum(
                    int(p == y) for p, y in zip(self.preds, self.targets)
                ) / float(len(self.targets)))

        class _Model(nn.Module):
            def __init__(self):
                super(_Model, self).__init__()
                self.calls = 0

            def forward(self, x):
                self.calls += 1
                return x

        class _Diag(object):
            enabled = True

            def __init__(self):
                self.context = {"outer_task": 3, "eval_task": 0, "split": "test"}
                self.record = None

            def get_primary_context(self):
                return dict(self.context)

            def record_primary_readout(self, counts, correct, metadata=None):
                self.record = (counts, correct, metadata)

        fake = type("FakePrimaryReadoutAppr", (), {})()
        fake.model = _Model()
        fake.device = torch.device("cpu")
        fake.means = torch.tensor([[0.0, 0.0], [2.0, 2.0], [4.0, 4.0], [6.0, 6.0]])
        fake.covs_inverted = torch.stack([torch.eye(2) for _ in range(4)])
        fake.class_ca_states = torch.zeros(4)
        fake.classes_in_tasks = [2]
        fake.task_offset = [0, 2, 4, 6]
        fake._h6_diag = _Diag()
        loader = DataLoader(TensorDataset(
            torch.tensor([[0.1, 0.0], [0.2, 0.1], [2.0, 2.1], [0.8, 0.8]]),
            torch.tensor([0, 0, 1, 1])), batch_size=4)

        with unittest.mock.patch("torchmetrics.Accuracy", _Accuracy):
            result = LEBTAppr._evaluate_raw_gate(fake, 0, loader)

        self.assertEqual(len(loader), fake.model.calls)
        self.assertEqual(1, fake.model.calls)
        self.assertEqual(0, result[0])
        self.assertIsNotNone(fake._h6_diag.record)
        counts, correct, metadata = fake._h6_diag.record
        self.assertEqual([2, 2, 0, 0], counts)
        self.assertEqual([2, 1, 0, 0], correct)
        self.assertEqual("raw_mahalanobis_times_ca_gate", metadata["score"])

    def test_context_recorder_creates_unique_eval_task_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            appr = type("FakePrimaryAppr", (), {"task_offset": [0, 2, 4, 6]})()
            diag = H6Diagnostics(
                appr=appr, root=str(Path(tmp) / "h6_internal"), enabled=True)

            with diag.primary_readout_context(3, 1, "test"):
                diag.record_primary_readout(
                    [0, 0, 3, 4, 0, 0], [0, 0, 2, 3, 0, 0],
                    metadata={"score": "raw_mahalanobis_times_ca_gate",
                              "ca_protection_beta": 0.08,
                              "hybrid_early_tasks": 0,
                              "hybrid_early_weight": 1.0,
                              "hybrid_applied": False})
            self.assertIsNone(diag.get_primary_context())

            path = (Path(tmp) / "h6_internal/primary_readout/"
                    "boundary_03/eval_task_01_test.json")
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual("h6_primary_readout_v2", payload["schema"])
            self.assertEqual(3, payload["outer_task"])
            self.assertEqual(1, payload["eval_task"])
            self.assertEqual("test", payload["split"])
            self.assertEqual("H6_primary_raw_mahalanobis_ca_gate", payload["readout"])
            self.assertEqual(2, payload["classes_in_readout"])
            self.assertEqual([2, 3], [x["class_id"] for x in payload["classes"]])
            self.assertEqual([2, 2], [x["task_age"] for x in payload["classes"]])
            self.assertEqual(7, payload["num_samples"])
            self.assertEqual(5, payload["correct"])
            self.assertAlmostEqual(5.0 / 7.0, payload["accuracy"])
            self.assertFalse(payload["additional_forward"])
            self.assertEqual("same_live_eval_predictions_no_additional_forward",
                             payload["capture"])
            manifest = json.loads(
                (Path(tmp) / "h6_internal/manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(any(
                item["path"] == "primary_readout/boundary_03/eval_task_01_test.json"
                for item in manifest["artifacts"]))

            with diag.primary_readout_context(3, 2, "test"):
                diag.record_primary_readout(
                    [0, 0, 0, 0, 2, 2], [0, 0, 0, 0, 1, 2])
            other = (Path(tmp) / "h6_internal/primary_readout/"
                     "boundary_03/eval_task_02_test.json")
            self.assertTrue(other.is_file())
            self.assertEqual(1, len(json.loads(
                other.read_text(encoding="utf-8"))["classes"]))

    def test_recorder_rejects_bad_context_coverage_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            appr = type("FakePrimaryAppr", (), {"task_offset": [0, 2, 4, 6]})()
            diag = H6Diagnostics(
                appr=appr, root=str(Path(tmp) / "h6_internal"), enabled=True)

            with self.assertRaises(RuntimeError):
                with diag.primary_readout_context(2, 3, "test"):
                    pass

            with self.assertRaises(RuntimeError):
                diag.record_primary_readout([0, 0, 3, 4, 0, 0],
                                            [0, 0, 2, 3, 0, 0])

            with diag.primary_readout_context(3, 1, "test"):
                with self.assertRaises(RuntimeError):
                    diag.record_primary_readout([0, 0, 0, 4, 0, 0],
                                                [0, 0, 0, 3, 0, 0])
                with self.assertRaises(RuntimeError):
                    diag.record_primary_readout([1, 0, 3, 4, 0, 0],
                                                [1, 0, 2, 3, 0, 0])

            with self.assertRaises(RuntimeError):
                with diag.primary_readout_context(3, 1, "test"):
                    raise RuntimeError("simulated eval failure")
            self.assertIsNone(diag.get_primary_context())

            with diag.primary_readout_context(3, 1, "test"):
                diag.record_primary_readout([0, 0, 3, 4, 0, 0],
                                            [0, 0, 2, 3, 0, 0])
            with self.assertRaises(RuntimeError):
                with diag.primary_readout_context(3, 1, "test"):
                    diag.record_primary_readout([0, 0, 3, 4, 0, 0],
                                                [0, 0, 2, 3, 0, 0])


if __name__ == "__main__":
    unittest.main()
