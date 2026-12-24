"""C032: synchronous raw moments on the pre-onset QMC-GC state path.

The tests execute the real adapter-training and moment-write method with small
fixtures; no dataset, model training, protocol or evaluator is involved.
"""
from __future__ import annotations

import json
import os
import tempfile
import types
import unittest
from dataclasses import asdict

import torch

from approach.bicyc_lebt import Appr
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import H6InvariantConfig
from approach.pgq_state import QuadratureState


class _IdentityAdapter(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.zero = torch.nn.Parameter(torch.zeros(1))

    def forward(self, value):
        return value + self.zero


class _TranslationAdapter(torch.nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.delta = torch.nn.Parameter(torch.full((dim,), 0.5))

    def forward(self, value):
        return value + self.delta


class _MeanAdapter(torch.nn.Module):
    def forward(self, value):
        if value.ndim != 2:
            raise AssertionError(f"image fixture must have shape [batch, channels], got {tuple(value.shape)}")
        return value


class _Loader:
    def __init__(self, tensors, labels):
        self.dataset = torch.utils.data.TensorDataset(tensors, labels)
        self.dataset.labels = labels.tolist()
        self.batch_size = len(tensors)
        self.num_workers = 0

    def __iter__(self):
        return iter(torch.utils.data.DataLoader(
            self.dataset, batch_size=self.batch_size, shuffle=False, drop_last=True))


class TestC032SynchronousRawClosure(unittest.TestCase):
    def _fixture(self, *, sync, diag_path="", with_covs=True):
        torch.manual_seed(3)
        dim = 4
        count = 2
        appr = Appr.__new__(Appr)
        appr.device = torch.device("cpu")
        appr.S = dim
        appr.N = 64
        appr.nepochs = 2
        appr.adaptation_strategy = "full"
        appr.alpha = 0.0
        appr.shrink = 0.0
        appr.means = torch.zeros(count, dim)
        appr.covs = 0.1 * torch.eye(dim).repeat(count, 1, 1)
        appr.covs_raw = appr.covs.clone()
        appr._pgq = QuadratureState(
            "qmc_gaussian_closure", appr.N, dim, 0, appr.device,
            diag_path=diag_path)
        appr._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_synchronous_raw_moment_closure=sync))
        appr.model = _MeanAdapter().eval()
        appr.old_model = _IdentityAdapter().eval()
        appr.adapter_module = None
        if with_covs:
            appr._build_mlp = lambda: _TranslationAdapter(dim)
        else:
            appr._build_mlp = lambda: _IdentityAdapter()
        appr._h6_affine_support_teacher = lambda loader, means: None
        def optimizer(params):
            opt = torch.optim.SGD(params, lr=0.0)
            return opt, torch.optim.lr_scheduler.MultiStepLR(opt, milestones=())
        appr.get_adapter_optimizer = optimizer
        tensors = torch.randn(4, dim)
        loader = _Loader(tensors, torch.tensor([0, 0, 1, 1]))
        return appr, loader

    def test_unrouted_raw_moment_is_exactly_the_mapped_cloud_covariance(self):
        appr, loader = self._fixture(sync=True)
        old_raw = appr.covs_raw.clone()
        old_shrunk = appr.covs.clone()
        appr._adapt_unrouted_quadrature(1, loader, loader)
        self.assertTrue(
            torch.equal(appr.means, torch.full_like(appr.means, 0.5)),
            msg=f"means mismatch: actual={appr.means.tolist()}, expected=0.5 everywhere")
        # X = mu + Z L^T and translation by delta leaves covariance unchanged.
        factor = torch.linalg.cholesky(0.1 * torch.eye(4))
        expected_raw = factor @ torch.cov(appr._pgq.Z.t()) @ factor.t()
        # shrink_cov(cov, alpha1=self.shrink=0, alpha2=0): no isotropic shell,
        # only the unconditional 1e-8 diagonal numerical regularizer remains.
        expected_shrunk = expected_raw + 1e-8 * torch.eye(4)
        for name, actual, expected in (
                ("covs_raw", appr.covs_raw, expected_raw),
                ("covs", appr.covs, expected_shrunk)):
            self.assertTrue(
                torch.allclose(actual, expected, atol=1e-6, rtol=1e-5),
                msg=f"{name} max_abs_diff={float((actual - expected).abs().max()):.9g}")
        self.assertFalse(torch.equal(appr.covs_raw, old_raw))
        self.assertFalse(torch.equal(appr.covs, old_shrunk))
        self.assertIsNone(appr.covs_raw.grad_fn)
        self.assertIsNone(appr.covs.grad_fn)
        # Do not require bitwise equality with the independent algebraic oracle:
        # L @ Cov(Z) @ L.T has a different floating-point reduction order from
        # Cov(Z @ L.T), although both approximate the same covariance.

    def test_telemetry_is_serialized_on_the_real_pgq_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "pgq.jsonl")
            appr, loader = self._fixture(sync=True, diag_path=path)
            appr._adapt_unrouted_quadrature(1, loader, loader)
            with open(path, encoding="utf-8") as handle:
                records = [json.loads(line) for line in handle if line.strip()]
        self.assertEqual(len(records), 1)
        stats = records[0]["c032_synchronous_raw_moment_closure"]
        self.assertEqual(stats["enabled"], 1)
        self.assertEqual(stats["calls"], 2)
        self.assertEqual(stats["written"], 2)
        self.assertEqual(stats["changed"], 2)
        self.assertEqual(stats["stale_before"], 2)
        self.assertEqual(stats["finite_after"], 2)
        self.assertGreater(stats["max_abs_change_sum"], 0.0,
                           msg=f"no measured raw-state change: {stats}")
        self.assertGreater(stats["max_abs_stale_before_sum"], 0.0,
                           msg=f"no measured stale raw covariance: {stats}")
        self.assertEqual(stats["write_error_sum"], 0.0)

    def test_disabled_control_retains_parent_state_and_has_no_candidate_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "pgq.jsonl")
            appr, loader = self._fixture(sync=False, diag_path=path)
            old_raw = appr.covs_raw.clone()
            appr._adapt_unrouted_quadrature(1, loader, loader)
            with open(path, encoding="utf-8") as handle:
                records = [json.loads(line) for line in handle if line.strip()]
        self.assertTrue(torch.equal(appr.covs_raw, old_raw),
                        msg="disabled control changed covs_raw")
        self.assertFalse(torch.equal(appr.covs, old_raw))
        self.assertNotIn("c032_synchronous_raw_moment_closure", records[0])

    def test_nonfinite_mapped_cloud_fails_closed_before_a_bad_raw_write(self):
        appr, loader = self._fixture(sync=True, with_covs=False)
        old_raw = appr.covs_raw.clone()
        def bad_map(*args):
            return torch.full((appr.N, appr.S), float("nan")), {"jitter": 0.0, "fallback": False}
        appr._pgq.map_class = bad_map
        with self.assertRaises(RuntimeError):
            appr._adapt_unrouted_quadrature(1, loader, loader)
        self.assertTrue(torch.equal(appr.covs_raw, old_raw),
                        msg="non-finite proposal changed covs_raw")
        self.assertTrue(torch.isfinite(appr.means).all(),
                        msg=f"non-finite means after rejected proposal: {appr.means}")
        self.assertTrue(torch.isfinite(appr.covs).all(),
                        msg=f"non-finite covs after rejected proposal: {appr.covs}")

    def test_config_enables_only_the_h6_ar_candidate(self):
        self.assertFalse(H6InvariantConfig().use_synchronous_raw_moment_closure)
        self.assertFalse(candidate_h6_config("QMC-GC").use_synchronous_raw_moment_closure)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_synchronous_raw_moment_closure)
        self.assertTrue(candidate_h6_config("H6-AR").use_synchronous_raw_moment_closure)

    def test_evolved_ar_changes_only_the_declared_c032_config_delta(self):
        ar = asdict(candidate_h6_config("H6-AR"))
        parent = dict(ar, use_synchronous_raw_moment_closure=False)
        self.assertEqual(parent["spectral_basis_mode"], "whitened_centers_fisher")
        self.assertTrue(parent["use_apg_support_refresh"],
                        msg="inherited C015 support refresh was not preserved")
        self.assertTrue(parent["use_amap_separability_apg"],
                        msg="inherited C015 separability APG was not preserved")
        self.assertTrue(ar.pop("use_synchronous_raw_moment_closure"),
                        msg="C032 flag is not enabled for H6-AR")
        parent.pop("use_synchronous_raw_moment_closure")
        self.assertEqual(ar, parent)


if __name__ == "__main__":
    unittest.main(verbosity=2)
