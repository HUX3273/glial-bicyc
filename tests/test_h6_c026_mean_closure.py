"""C026: centre-mean closure for nonlinear QMC Gaussian transport."""
import json
import math
import os
import tempfile
import unittest

import torch

from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import H6InvariantConfig
from approach.pgq_state import QuadratureState, close_mapped_mean


def spd(dim, seed=0):
    gen = torch.Generator().manual_seed(seed)
    mat = torch.randn(dim, dim, generator=gen) / math.sqrt(dim)
    return mat @ mat.T + 0.05 * torch.eye(dim)


def nonlinear_map(dim, seed=11):
    torch.manual_seed(seed)
    return torch.nn.Sequential(
        torch.nn.Linear(dim, 4 * dim), torch.nn.GELU(),
        torch.nn.Linear(4 * dim, dim)).eval()


class TestC026MeanClosure(unittest.TestCase):
    def test_rigid_translation_changes_only_the_mean(self):
        samples = torch.randn(257, 8)
        center = torch.randn(8)
        closed, meta = close_mapped_mean(samples, center)
        self.assertTrue(torch.allclose(closed.mean(0), center, atol=1e-6))
        self.assertTrue(torch.allclose(torch.cov(closed.T), torch.cov(samples.T),
                                       atol=2e-5, rtol=2e-5))
        self.assertTrue(torch.allclose(closed - closed.mean(0),
                                       samples - samples.mean(0), atol=1e-6))
        self.assertEqual(meta["mean_closure_applied"], 1)
        self.assertGreater(meta["mean_jensen_norm"], 0.0)

    def test_affine_transport_is_exact_and_default_off_is_unchanged(self):
        dim = 8
        mu = torch.randn(dim)
        cov = spd(dim, 3)
        weight = torch.randn(dim, dim) / math.sqrt(dim)
        bias = torch.randn(dim)
        amap = lambda z: z @ weight.T + bias
        off = QuadratureState("qmc_gaussian_closure", 1024, dim, 0,
                              torch.device("cpu"))
        on = QuadratureState("qmc_gaussian_closure", 1024, dim, 0,
                             torch.device("cpu"), mean_closure=True)
        y_off, meta_off = off.map_class(0, mu, cov, amap, torch.device("cpu"))
        y_on, meta_on = on.map_class(0, mu, cov, amap, torch.device("cpu"))
        expected = amap(mu.unsqueeze(0)).squeeze(0)
        self.assertTrue(torch.allclose(y_off.mean(0), expected, atol=2e-5))
        self.assertTrue(torch.allclose(y_on.mean(0), expected, atol=2e-6))
        self.assertLess(meta_on["mean_jensen_norm"], 2e-5)
        self.assertEqual(meta_off["mean_closure_applied"], 0)
        self.assertFalse(off.mean_closure)

    def test_nonlinear_two_hop_mean_is_center_composition(self):
        dim = 8
        mu = torch.randn(dim)
        cov = spd(dim, 5)
        amap = nonlinear_map(dim)
        state = QuadratureState("qmc_gaussian_closure", 2048, dim, 0,
                                torch.device("cpu"), mean_closure=True)
        state.on_birth(0, mu, cov, 0)
        y1, meta1 = state.map_class(0, mu, cov, amap, torch.device("cpu"))
        mu1 = y1.mean(0)
        cov1 = torch.cov(y1.T)
        expected1 = amap(mu.unsqueeze(0)).squeeze(0)
        self.assertTrue(torch.allclose(mu1, expected1, atol=1e-6))
        self.assertGreater(meta1["mean_jensen_norm"], 1e-5)
        y2, meta2 = state.map_class(0, mu1, cov1, amap, torch.device("cpu"))
        expected2 = amap(expected1.unsqueeze(0)).squeeze(0)
        self.assertTrue(torch.allclose(y2.mean(0), expected2, atol=1e-6))
        self.assertEqual(meta2["mean_closure_nonzero"], 1)
        self.assertFalse(y2.requires_grad)
        self.assertTrue(all(p.grad is None for p in amap.parameters()))

    def test_persistent_mode_has_same_covariance_invariance(self):
        dim = 8
        mu = torch.randn(dim)
        cov = spd(dim, 7)
        amap = nonlinear_map(dim, 13)
        state = QuadratureState("persistent", 1024, dim, 0, torch.device("cpu"),
                                mean_closure=True)
        state.on_birth(0, mu, cov, 0)
        raw_state = QuadratureState("persistent", 1024, dim, 0, torch.device("cpu"))
        raw_state.on_birth(0, mu, cov, 0)
        closed, _ = state.map_class(0, mu, cov, amap, torch.device("cpu"))
        raw, _ = raw_state.map_class(0, mu, cov, amap, torch.device("cpu"))
        self.assertTrue(torch.allclose(closed.mean(0),
                                       amap(mu.unsqueeze(0)).squeeze(0), atol=1e-6))
        self.assertTrue(torch.allclose(torch.cov(closed.T), torch.cov(raw.T),
                                       atol=2e-5, rtol=2e-5))

    def test_config_is_h6_ar_only_and_telemetry_is_serialized(self):
        self.assertFalse(H6InvariantConfig().use_qmc_centered_mean_closure)
        self.assertTrue(candidate_h6_config("H6-AR").use_qmc_centered_mean_closure)
        self.assertFalse(candidate_h6_config("QMC-GC").use_qmc_centered_mean_closure)
        self.assertFalse(candidate_h6_config("C015").use_qmc_centered_mean_closure)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "pgq.jsonl")
            state = QuadratureState("qmc_gaussian_closure", 256, 8, 0,
                                    torch.device("cpu"), diag_path=path,
                                    mean_closure=True)
            state.on_birth(0, torch.randn(8), spd(8), 0)
            state.map_class(0, torch.randn(8), spd(8, 1),
                            nonlinear_map(8), torch.device("cpu"))
            state.record_task(1, "adapt", {"mean_closure_applied_count": 1})
            with open(path, encoding="utf-8") as handle:
                record = json.loads(handle.read().splitlines()[-1])
            self.assertTrue(record["mean_closure_enabled"])
            self.assertEqual(record["mean_closure_applied_count"], 1)

    def test_nonfinite_or_mismatched_center_fails_closed(self):
        samples = torch.randn(16, 4)
        with self.assertRaises(RuntimeError):
            close_mapped_mean(samples, torch.full((4,), float("nan")))
        with self.assertRaises(ValueError):
            close_mapped_mean(samples, torch.randn(3))


if __name__ == "__main__":
    unittest.main(verbosity=2)
