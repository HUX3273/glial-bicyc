"""C021 local-Jacobian covariance closure: CPU numerical and dispatch tests."""
import ast
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.h6_jacobian_transport import (  # noqa: E402
    BoundaryAccumulator, covariance_transport_stats, jacobian_covariance,
)


class TestC021JacobianTransport(unittest.TestCase):
    def test_row_vector_affine_orientation_is_exact(self):
        weight = torch.tensor([[2.0, 1.0, 0.0], [0.0, 0.5, -1.0], [0.25, 0.0, 1.0]])
        bias = torch.tensor([0.3, -0.2, 0.1])
        mean = torch.tensor([0.7, -0.4, 0.2])
        cov = torch.tensor([[0.4, 0.1, 0.0], [0.1, 0.8, -0.2], [0.0, -0.2, 0.3]])

        def row_map(x):
            return x @ weight + bias

        got, diag = jacobian_covariance(row_map, mean, cov)
        expected = weight @ cov @ weight.t()
        self.assertTrue(torch.allclose(got, expected, atol=2e-5, rtol=2e-5))
        self.assertFalse(torch.allclose(got, weight.t() @ cov @ weight, atol=2e-4))
        self.assertGreater(diag["jac_fro_norm"], 0.0)
        self.assertGreater(float(torch.linalg.eigvalsh(got).min()), 0.0)

    def test_nonlinear_local_closure_is_affine_exact_in_tangent_limit(self):
        mean = torch.tensor([0.4, -0.3])
        cov = torch.diag(torch.tensor([0.2, 0.7]))

        def nonlinear(x):
            return torch.cat((2.0 * x[..., :1] + 0.1 * x[..., 1:] ** 2,
                              -x[..., 1:] + 0.2 * x[..., :1]), dim=-1)

        got, _ = jacobian_covariance(nonlinear, mean, cov)
        # Rows of the local W are output gradients: [2, -0.6] and [0.2, -1].
        # Autograd returns W directly; expected = W Sigma W^T.
        jac = torch.tensor([[2.0, 0.2], [-0.06, -1.0]])
        expected = jac @ cov @ jac.t()
        self.assertTrue(torch.allclose(got, expected, atol=2e-5, rtol=2e-5))

    def test_effect_stats_and_accumulator_are_finite_and_nonzero(self):
        empirical = torch.diag(torch.tensor([0.2, 0.8]))
        transported = torch.diag(torch.tensor([0.4, 0.4]))
        stats = covariance_transport_stats(transported, empirical)
        self.assertGreater(stats["shape_l1"], 0.0)
        self.assertAlmostEqual(stats["trace_ratio"], 0.8)
        acc = BoundaryAccumulator()
        acc.update(stats)
        out = acc.as_dict()
        self.assertEqual(out["h6_jacobian_cov_count"], 1)
        self.assertEqual(out["h6_jacobian_cov_nonzero"], 1)
        self.assertGreater(out["h6_jacobian_shape_l1_mean"], 0.0)
        self.assertTrue(all(torch.isfinite(torch.tensor(float(v))) for v in out.values()))

    def test_invalid_shapes_and_nonfinite_inputs_fail_closed(self):
        with self.assertRaises(ValueError):
            jacobian_covariance(lambda x: x, torch.zeros(2, 1), torch.eye(2))
        with self.assertRaises(RuntimeError):
            jacobian_covariance(lambda x: x, torch.zeros(2), torch.full((2, 2), float("nan")))
        with self.assertRaises(RuntimeError):
            jacobian_covariance(lambda x: x[:, :1], torch.zeros(2), torch.eye(2))
        with self.assertRaises(RuntimeError):
            covariance_transport_stats(torch.zeros(2, 2), torch.eye(2))

    def test_h6_ar_only_enablement_preserves_parent_config(self):
        self.assertFalse(H6InvariantConfig().use_jacobian_cov_transport)
        for name in ("QMC-GC", "QMC-GC-C003", "C003", "C015"):
            self.assertFalse(candidate_h6_config(name).use_jacobian_cov_transport)
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(ar.use_jacobian_cov_transport)
        self.assertEqual(ar.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertTrue(ar.use_apg_support_refresh)

    def test_both_deployed_transport_paths_consume_the_operator(self):
        path = ROOT / "src" / "approach" / "bicyc_lebt.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "jacobian_covariance":
                    names.append(ast.unparse(node.args[0]))
        self.assertCountEqual(names, ["adapter", "A_g"])
        text = path.read_text(encoding="utf-8")
        self.assertIn("_jacobian_acc.nonzero <= 0", text)
        self.assertIn("**_pgq_adapt_extra", text)


if __name__ == "__main__":
    unittest.main()
