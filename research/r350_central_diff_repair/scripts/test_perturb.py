#!/usr/bin/env python3
"""R350 Stage 0A tests: perturbation symmetry + central difference correctness.

These tests are designed to FAIL under the R349 implementation
(step_by(params, dvec, sign*eps) using live params after plus evaluation).
"""
import os
import sys
import unittest

import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from perturb import make_perturbed_params, perturbation_diagnostics, assert_perturbation  # noqa: E402


class TestR350Perturb(unittest.TestCase):

    def test_1_signed_displacement_from_frozen_base(self):
        theta0 = [torch.tensor([1.0, 2.0, 3.0]), torch.tensor([[0.5], [-1.0]])]
        d = [torch.tensor([0.1, -0.2, 0.3]), torch.tensor([[0.4], [0.5]])]
        eps = 0.01
        plus = make_perturbed_params(theta0, d, +eps)
        minus = make_perturbed_params(theta0, d, -eps)
        for t0, dp, dm, dd in zip(theta0, plus, minus, d):
            self.assertTrue(torch.allclose(dp, t0 + eps * dd, atol=1e-7))
            self.assertTrue(torch.allclose(dm, t0 - eps * dd, atol=1e-7))
            self.assertFalse(torch.allclose(dp, t0))  # nonzero
            self.assertFalse(torch.allclose(dm, t0))

    def test_2_symmetry_theta_plus_plus_theta_minus_eq_2theta0(self):
        g = torch.Generator().manual_seed(0)
        theta0 = [torch.randn(7, 5, generator=g), torch.randn(3, generator=g)]
        d = [torch.randn(7, 5, generator=g), torch.randn(3, generator=g)]
        plus = make_perturbed_params(theta0, d, 0.02)
        minus = make_perturbed_params(theta0, d, -0.02)
        for tp, tm, t0 in zip(plus, minus, theta0):
            self.assertTrue(torch.allclose(tp + tm, 2 * t0, atol=1e-6))
        diag = perturbation_diagnostics(theta0, plus, minus, 0.02)
        self.assertTrue(diag["ok"], diag)

    def test_3_r349_bug_would_fail(self):
        """Under R349: minus built from live theta+ -> equals theta0; diagnostics must reject."""
        theta0 = [torch.tensor([1.0, 2.0])]
        d = [torch.tensor([0.5, -0.5])]
        plus_buggy = make_perturbed_params(theta0, d, +0.01)      # theta + eps*d
        minus_buggy = make_perturbed_params(plus_buggy, d, -0.01)  # R349: base = live theta+
        self.assertTrue(torch.allclose(minus_buggy[0], theta0[0], atol=1e-7))  # bug reproduced
        diag = perturbation_diagnostics(theta0, plus_buggy, minus_buggy, 0.01)
        self.assertFalse(diag["ok"])
        self.assertFalse(diag["detail"]["minus_nonzero"])
        with self.assertRaises(AssertionError):
            assert_perturbation(theta0, plus_buggy, minus_buggy, 0.01)

    def test_4_quadratic_central_difference_matches_analytic(self):
        torch.manual_seed(1)
        n = 6
        H = torch.randn(n, n); H = H @ H.T + 0.5 * torch.eye(n)
        b = torch.randn(n)
        theta0 = torch.randn(n, requires_grad=True)

        def f(x):
            return 0.5 * x @ H @ x + b @ x

        direction = [torch.randn(n)]
        direction = [d / d.norm() for d in direction]
        grad = torch.autograd.grad(f(theta0), [theta0])[0]
        analytic = float(grad.dot(direction[0]))

        for eps in (1e-3, 1e-2, 3e-2):
            tp = make_perturbed_params([theta0.detach()], direction, +eps)[0]
            tm = make_perturbed_params([theta0.detach()], direction, -eps)[0]
            central = float((f(tp) - f(tm)) / (2 * eps))
            self.assertLess(abs(central - analytic), 0.01 * abs(analytic) + 1e-5,
                            (eps, central, analytic))
            diag = perturbation_diagnostics([theta0.detach()], [tp], [tm], eps)
            self.assertTrue(diag["ok"])

    def test_5_restore_after_evaluations(self):
        theta0 = [torch.randn(4) for _ in range(3)]
        backup = [t.clone() for t in theta0]
        work = [t.clone() for t in theta0]
        d = [torch.randn(4) for _ in range(3)]
        for eps in (1e-4, 1e-3, 1e-2, 3e-2):
            for sign in (+1, -1):
                cand = make_perturbed_params(work, d, sign * eps)  # work never mutated
                self.assertTrue(all(torch.equal(w, b) for w, b in zip(work, backup)))
        self.assertTrue(all(torch.equal(w, b) for w, b in zip(work, backup)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
