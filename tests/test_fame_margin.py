# -*- coding: utf-8 -*-
"""FAMe Stage 2 deterministic tests: margin, gradient, sparse residual, bounds."""
import math
import unittest

import numpy as np
import torch
import torch.nn as nn

from fame.margin import (Facet, SparseSpec, build_facet, margin_and_grad,
                         smooth_margin, topk_sparsify_fp16)


class TinyMLP(nn.Module):
    def __init__(self, d=2, h=3, c=3, seed=0, dtype=torch.float64):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.fc1 = nn.Linear(d, h, dtype=dtype)
        self.fc2 = nn.Linear(h, c, dtype=dtype)
        with torch.no_grad():
            self.fc1.weight.copy_(0.4 * torch.randn(h, d, generator=g, dtype=dtype))
            self.fc1.bias.copy_(0.2 * torch.randn(h, generator=g, dtype=dtype))
            self.fc2.weight.copy_(0.4 * torch.randn(c, h, generator=g, dtype=dtype))
            self.fc2.bias.copy_(0.1 * torch.randn(c, generator=g, dtype=dtype))

    def forward(self, x):
        return self.fc2(torch.tanh(self.fc1(x)))


class LinearClassifier(nn.Module):
    def __init__(self, d=4, c=3, seed=0, dtype=torch.float64):
        super().__init__()
        self.fc = nn.Linear(d, c, dtype=dtype)
        g = torch.Generator().manual_seed(seed)
        with torch.no_grad():
            self.fc.weight.copy_(0.3 * torch.randn(c, d, generator=g, dtype=dtype))
            self.fc.bias.copy_(0.1 * torch.randn(c, generator=g, dtype=dtype))

    def forward(self, x):
        return self.fc(x)


class TestFameMargin(unittest.TestCase):
    def test_01_margin_semantics(self):
        torch.manual_seed(1)
        logits = torch.randn(64, 5, dtype=torch.float64)
        y = torch.randint(0, 5, (64,))
        for tau in (0.1, 0.5, 1.0, 2.0):
            m = smooth_margin(logits, y, tau)
            for i in range(64):
                zy = float(logits[i, y[i]])
                others = [float(logits[i, c]) for c in range(5) if c != int(y[i])]
                if float(m[i]) >= 0.0:
                    self.assertGreaterEqual(zy, max(others) - 1e-12)
                # scalar path matches batch path
                ms = smooth_margin(logits[i], y[i], tau)
                self.assertAlmostEqual(float(ms), float(m[i]), places=12)
        with self.assertRaises(ValueError):
            smooth_margin(torch.randn(2, 1), torch.tensor([0]), 1.0)
        with self.assertRaises(ValueError):
            smooth_margin(torch.randn(2, 3), torch.tensor([0]), 0.0)

    def test_02_dense_gradient_finite_difference(self):
        torch.manual_seed(2)
        model = TinyMLP(d=2, h=3, c=3, seed=2, dtype=torch.float64)
        x = torch.tensor([[0.7, -1.1]], dtype=torch.float64)
        y = 2
        tau = 0.7
        m0, a, _ = margin_and_grad(model, x, y, tau)
        params = [p for p in model.parameters()]
        theta0 = torch.nn.utils.parameters_to_vector(params).detach().clone()
        eps = 1e-6
        fd = np.zeros_like(a)
        for i in range(theta0.numel()):
            tp = theta0.clone()
            tp[i] += eps
            torch.nn.utils.vector_to_parameters(tp, params)
            mp = float(smooth_margin(model(x), torch.tensor([y]), tau).item())
            tm = theta0.clone()
            tm[i] -= eps
            torch.nn.utils.vector_to_parameters(tm, params)
            mm = float(smooth_margin(model(x), torch.tensor([y]), tau).item())
            fd[i] = (mp - mm) / (2.0 * eps)
        torch.nn.utils.vector_to_parameters(theta0, params)
        self.assertLess(float(np.max(np.abs(a - fd))), 1e-5)
        self.assertAlmostEqual(float(smooth_margin(model(x), torch.tensor([y]), tau).item()),
                               m0, places=12)

    def test_03_sparse_residual_identity(self):
        rng = np.random.RandomState(3)
        for p, k in ((17, 5), (12, 12), (30, 4)):
            g = rng.randn(p) * 1.7
            idx, val, eps = topk_sparsify_fp16(g, k)
            self.assertEqual(idx.shape, (k,))
            self.assertEqual(val.dtype, np.float16)
            tilde = np.zeros(p, dtype=np.float64)
            tilde[idx] = val.astype(np.float64)
            expect = float(np.linalg.norm(g - tilde))
            self.assertAlmostEqual(eps, expect, places=10)
            # quantization error alone is included when k >= p
            if k >= p:
                self.assertGreaterEqual(eps, 0.0)
                self.assertGreater(float(np.max(np.abs(g - tilde))), 0.0)
        # exact fp16 values have zero residual
        g = np.zeros(8)
        g[2] = 1.0
        g[5] = -2.0
        _, _, eps = topk_sparsify_fp16(g, 2)
        self.assertEqual(eps, 0.0)

    def test_04_anchor_identity(self):
        rng = np.random.RandomState(4)
        p = 13
        theta = rng.randn(p)
        g = rng.randn(p) * 0.8
        m = 0.37
        for dense in (False, True):
            spec = SparseSpec(k=p if dense else 6, dense=dense)
            f = build_facet(g, m, theta, spec, kappa=0.2)
            got = f.dot(theta) + float(f.b)
            self.assertAlmostEqual(got, m, places=4)
            self.assertEqual(float(f.d), 0.0)

    def test_05_linear_lower_bound_never_exceeds_affine(self):
        rng = np.random.RandomState(5)
        p = 25
        theta_i = rng.randn(p)
        g = rng.randn(p) * 0.9
        m_i = 0.5
        a = rng.randn(p)
        # random displacement with accumulated path length >= ||delta||
        for _ in range(50):
            delta = rng.randn(p) * 0.4
            theta = theta_i + delta
            spec = SparseSpec(k=7, dense=False)
            f = build_facet(g, m_i, theta_i, spec, kappa=0.0)
            f.d = np.float32(np.linalg.norm(delta) * 1.1)  # path length upper bound
            lb = f.lower_bound(theta)
            affine_exact = m_i + float(np.dot(g, delta))
            self.assertLessEqual(lb, affine_exact + 1e-5)
            # dense facet (fp32) with kappa=0: bound is exact affine up to fp32
            fd = build_facet(g, m_i, theta_i, SparseSpec(k=p, dense=True), kappa=0.0)
            fd.d = np.float32(np.linalg.norm(delta) * 1.1)
            self.assertAlmostEqual(fd.lower_bound(theta), affine_exact, places=4)

    def test_06_nonlinear_taylor_bound_valid(self):
        torch.manual_seed(6)
        rng = np.random.RandomState(6)
        d, h, c, tau = 2, 3, 3, 1.0
        model = TinyMLP(d=d, h=h, c=c, seed=6, dtype=torch.float64)
        x = torch.tensor([[0.9, -0.6]], dtype=torch.float64)
        y = 1
        X2 = float(x.norm().item() ** 2 + 1.0)
        U = math.sqrt(X2)
        # certified global curvature bound for ||W2||_F <= B2
        W2_norm0 = float(model.fc2.weight.detach().norm().item())
        B2 = W2_norm0 + 2.0
        kappa = ((B2 ** 2) * X2 + c * (h + 1)) / (4.0 * tau) \
            + 2.0 * (B2 * X2 + math.sqrt(2.0 * h) * U)
        m0, a, _ = margin_and_grad(model, x, y, tau)
        theta0 = torch.nn.utils.parameters_to_vector(
            [p.detach() for p in model.parameters()]).detach().clone()
        p = int(theta0.numel())
        spec_sparse = SparseSpec(k=12, dense=False)
        spec_dense = SparseSpec(k=p, dense=True)
        f_sparse = build_facet(a, m0, theta0.numpy(), spec_sparse, kappa=kappa)
        f_dense = build_facet(a, m0, theta0.numpy(), spec_dense, kappa=kappa)
        checked = 0
        for _ in range(40):
            direction = rng.randn(p)
            direction /= max(np.linalg.norm(direction), 1e-12)
            delta = direction * rng.uniform(0.01, 0.35)
            theta1 = theta0.numpy() + delta
            # enforce ||W2|| <= B2 on the path ball endpoints (bound is global in W2)
            params = [q for q in model.parameters()]
            torch.nn.utils.vector_to_parameters(
                torch.tensor(theta1, dtype=torch.float64), params)
            w2n = float(model.fc2.weight.detach().norm().item())
            if w2n > B2:
                continue
            m_true = float(smooth_margin(model(x), torch.tensor([y]), tau).item())
            path = float(np.linalg.norm(delta))
            for f in (f_sparse, f_dense):
                f.d = np.float32(path)
                lb = f.lower_bound(theta1)
                self.assertLessEqual(lb, m_true + 1e-6)
            checked += 1
        torch.nn.utils.vector_to_parameters(theta0, params)
        self.assertGreater(checked, 10)
        # verify analytic Hessian bound at a few random parameter points
        for _ in range(5):
            delta = rng.randn(p) * 0.05
            theta1 = theta0.numpy() + delta
            torch.nn.utils.vector_to_parameters(
                torch.tensor(theta1, dtype=torch.float64), params)
            if float(model.fc2.weight.detach().norm().item()) > B2:
                continue
            th = torch.nn.utils.parameters_to_vector(
                [q.detach() for q in model.parameters()]).detach()
            shapes = [tuple(q.shape) for q in model.parameters()]

            def f_margin(v):
                ws, off = [], 0
                for sh in shapes:
                    n = int(np.prod(sh))
                    ws.append(v[off:off + n].reshape(sh))
                    off += n
                z = ws[2] @ torch.tanh(ws[0] @ x[0] + ws[1]) + ws[3]
                return smooth_margin(z.unsqueeze(0), torch.tensor([y]), tau)[0]

            H = torch.autograd.functional.hessian(f_margin, th)
            eig = torch.linalg.eigvalsh(0.5 * (H + H.T))
            self.assertLessEqual(float(eig.abs().max()), kappa * 1.0001 + 1e-8)
        torch.nn.utils.vector_to_parameters(theta0, params)

    def test_14_nonfinite_kappa_rejected(self):
        rng = np.random.RandomState(14)
        theta = rng.randn(5)
        g = rng.randn(5)
        spec = SparseSpec(k=3)
        for bad in (float("nan"), float("inf"), -1.0):
            with self.assertRaises(ValueError):
                build_facet(g, 0.5, theta, spec, kappa=bad)
        with self.assertRaises(ValueError):
            build_facet(g, float("nan"), theta, spec, kappa=0.0)
        g2 = g.copy()
        g2[0] = np.nan
        with self.assertRaises(ValueError):
            build_facet(g2, 0.5, theta, spec, kappa=0.0)


if __name__ == "__main__":
    unittest.main()
