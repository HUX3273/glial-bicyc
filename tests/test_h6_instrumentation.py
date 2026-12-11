"""Gate A tests for H6-TC2 instrumentation-only diagnostics.

Run with:
    python -m unittest tests.test_h6_instrumentation -v

The suite uses only the Python standard library plus the repository's existing
Torch/NumPy runtime.  It does not need pytest, a network, or a GPU.
"""
import copy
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


if __name__ == "__main__":
    unittest.main()
