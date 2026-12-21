# -*- coding: utf-8 -*-
"""FAMe Stage 2 deterministic tests: convex solver, feasibility, descent, selection."""
import copy
import unittest

import numpy as np
import torch
import torch.nn as nn

from fame.margin import SparseSpec, build_facet
from fame.solver import (facet_h_values, facet_lower_bounds, solve_projection,
                         solve_projection_slsqp)
from fame.learner import FAMeConfig, FAMeLearner, _flat_grad_of_loss, _theta_vec, select_active_indices


class TinyLinear(nn.Module):
    def __init__(self, d=3, c=3, seed=0, dtype=torch.float64):
        super().__init__()
        self.fc = nn.Linear(d, c, dtype=dtype)
        g = torch.Generator().manual_seed(seed)
        with torch.no_grad():
            self.fc.weight.copy_(0.4 * torch.randn(c, d, generator=g, dtype=dtype))
            self.fc.bias.copy_(0.1 * torch.randn(c, generator=g, dtype=dtype))

    def forward(self, x):
        return self.fc(x)


def _random_facets(seed, p=8, m=5, k=5, kappa_scale=0.0, shift=0.05, u0_scale=1.5):
    rng = np.random.RandomState(seed)
    theta0 = rng.randn(p)
    delta = rng.randn(p) * shift
    theta = theta0 + delta
    facets = []
    for i in range(m):
        g = rng.randn(p) * 0.8
        marg = 0.3 + 0.2 * rng.rand()
        kap = kappa_scale * (0.5 + rng.rand())
        f = build_facet(g, marg, theta0, SparseSpec(k=k), kappa=kap)
        f.d = np.float32(np.linalg.norm(delta))
        facets.append(f)
    u0 = rng.randn(p) * u0_scale
    return facets, theta, u0


class TestFameSolver(unittest.TestCase):
    def test_07_dense_vs_conic_solver(self):
        for kappa_scale in (0.0, 0.2):
            facets, theta, u0 = _random_facets(7 + int(kappa_scale * 10), p=8, m=5,
                                               k=4, kappa_scale=kappa_scale)
            # make sure u0 violates at least one constraint
            h0 = facet_h_values(facets, theta, u0)
            self.assertLess(float(np.min(h0)), 0.0)
            dual = solve_projection(facets, theta, u0, tol=1e-8, eps0=1e-8)
            ref = solve_projection_slsqp(facets, theta, u0, tol=1e-8, eps0=1e-8)
            self.assertLessEqual(dual["max_violation"], 1e-5)
            self.assertLessEqual(ref["max_violation"], 1e-5)
            self.assertLessEqual(float(np.linalg.norm(dual["u"] - ref["u"])), 2e-3)
            self.assertLessEqual(abs(dual["objective"] - ref["objective"]), 2e-4)
            try:
                from fame.solver import solve_projection_cvxpy
                cp_res = solve_projection_cvxpy(facets, theta, u0)
                self.assertIn(str(cp_res["status"]).lower(), ("optimal", "optimal_inaccurate"))
                self.assertLessEqual(float(np.linalg.norm(dual["u"] - cp_res["u"])), 2e-3)
                self.assertLessEqual(abs(dual["objective"] - cp_res["objective"]), 2e-4)
            except ImportError:
                pass

    def test_08_feasibility_every_applied_update(self):
        torch.manual_seed(8)
        model = TinyLinear(3, 3, seed=8, dtype=torch.float64)
        cfg = FAMeConfig(tau=0.7, K=6, k=4, eta=0.05, eps0=1e-8, tol=1e-7)
        learner = FAMeLearner(model, cfg)
        rng = np.random.RandomState(8)
        for t in range(40):
            x = torch.tensor(rng.randn(3), dtype=torch.float64)
            y = int(rng.randint(0, 3))
            before = copy.deepcopy(learner.facets)
            theta0 = _theta_vec(model)
            out = learner.step(x, y)
            u = out["theta"] - theta0
            if before:
                h = facet_h_values(before, theta0, u)
                self.assertGreaterEqual(float(np.min(h)), -2e-5)
            if learner.facets:
                lb = facet_lower_bounds(learner.facets, out["theta"])
                self.assertGreaterEqual(float(np.min(lb)), -2e-5)
            self.assertLessEqual(len(learner.facets), cfg.K)

    def test_09_descent_and_variational_inequality(self):
        torch.manual_seed(9)
        model = TinyLinear(3, 3, seed=9, dtype=torch.float64)
        cfg = FAMeConfig(tau=0.7, K=6, k=4, eta=0.02, eps0=1e-8, tol=1e-7)
        learner = FAMeLearner(model, cfg)
        rng = np.random.RandomState(9)
        # acquire some facets first
        for _ in range(12):
            x = torch.tensor(rng.randn(3), dtype=torch.float64)
            learner.step(x, int(rng.randint(0, 3)))
        for t in range(20):
            x = torch.tensor(rng.randn(3), dtype=torch.float64)
            y = torch.as_tensor([int(rng.randint(0, 3))])
            theta0 = _theta_vec(model)
            lb0 = facet_lower_bounds(learner.facets, theta0)
            if lb0.size:
                self.assertGreaterEqual(float(np.min(lb0)), -1e-5)  # zero feasible
            logits = model(x.unsqueeze(0))
            loss0 = torch.nn.functional.cross_entropy(logits, y)
            g = _flat_grad_of_loss(model, loss0)
            out = learner.step(x, int(y.item()))
            u = out["theta"] - theta0
            un = float(np.sqrt(np.dot(u, u)))
            # variational inequality g^T u <= -||u||^2/eta
            self.assertLessEqual(float(np.dot(g, u)), -(un * un) / cfg.eta + 2e-5)
            # actual smooth loss descent for small eta
            self.assertLessEqual(out["loss_after"], out["loss_before"] + 1e-6)

    def test_10_zero_update_feasibility(self):
        facets, theta, _ = _random_facets(10, p=6, m=4, k=3, kappa_scale=0.1,
                                          shift=0.02, u0_scale=1.0)
        lb = facet_lower_bounds(facets, theta)
        self.assertGreaterEqual(float(np.min(lb)), 0.0)
        h0 = facet_h_values(facets, theta, np.zeros(6))
        self.assertTrue(np.allclose(h0, lb, atol=1e-6))
        res = solve_projection(facets, theta, np.zeros(6), tol=1e-8)
        self.assertLess(float(np.linalg.norm(res["u"])), 1e-9)
        self.assertLessEqual(res["max_violation"], 1e-9)

    def test_11_dual_selection_determinism(self):
        facets, theta, _ = _random_facets(11, p=6, m=6, k=3, kappa_scale=0.0,
                                          shift=0.02, u0_scale=2.0)
        # deterministic tie case: duplicate facets and equal duals
        f_dup = copy.deepcopy(facets[0])
        pool = facets + [f_dup]
        mu = np.zeros(len(pool))
        mu[:3] = 0.5
        a1 = select_active_indices(pool, mu, theta, 1e-8, K=3)
        a2 = select_active_indices(pool, mu, theta, 1e-8, K=3)
        self.assertEqual(a1, a2)
        self.assertEqual(len(a1), 3)
        # repeated learner runs on identical data/seed choose identical state
        def run():
            torch.manual_seed(11)
            model = TinyLinear(3, 3, seed=11, dtype=torch.float64)
            learner = FAMeLearner(model, FAMeConfig(tau=0.7, K=5, k=3, eta=0.05))
            rng = np.random.RandomState(11)
            for _ in range(25):
                x = torch.tensor(rng.randn(3), dtype=torch.float64)
                learner.step(x, int(rng.randint(0, 3)))
            return learner.state_bytes()
        self.assertEqual(run(), run())

    def test_14_numerical_edges(self):
        rng = np.random.RandomState(14)
        p = 6
        theta = rng.randn(p)
        # empty active set
        res = solve_projection([], theta, rng.randn(p))
        self.assertEqual(res["status"], "no_facets")
        # zero gradient / tiny sparse norm
        for g in (np.zeros(p), 1e-14 * rng.randn(p)):
            f = build_facet(g, 0.5, theta, SparseSpec(k=3), kappa=0.0)
            self.assertTrue(np.isfinite(f.norm_const(1e-8)))
            res = solve_projection([f], theta, rng.randn(p))
            self.assertLessEqual(res["max_violation"], 1e-7)
            mu = np.ones(1)
            sel = select_active_indices([f], mu, theta, 1e-8, K=1)
            self.assertEqual(sel, [0])
        # duplicate facets
        g = rng.randn(p)
        f1 = build_facet(g, 0.4, theta, SparseSpec(k=3))
        f2 = build_facet(g, 0.4, theta, SparseSpec(k=3))
        theta_shift = theta + 0.02 * rng.randn(p)
        for f in (f1, f2):
            f.d = np.float32(0.02)
        u0 = 2.0 * rng.randn(p)
        res = solve_projection([f1, f2], theta_shift, u0, tol=1e-8)
        self.assertLessEqual(res["max_violation"], 1e-5)
        self.assertEqual(select_active_indices([f1, f2], np.array([1.0, 1.0]),
                                               theta_shift, 1e-8, K=1), [0])
        # nearly dependent normals
        g2 = g + 1e-9 * rng.randn(p)
        fa = build_facet(g, 0.4, theta, SparseSpec(k=p), kappa=0.0)
        fb = build_facet(g2, 0.35, theta, SparseSpec(k=p), kappa=0.0)
        for f in (fa, fb):
            f.d = np.float32(0.03)
        res = solve_projection([fa, fb], theta_shift, u0, tol=1e-7)
        self.assertLessEqual(res["max_violation"], 1e-4)
        self.assertTrue(np.isfinite(res["u"]).all())
        # solver tolerance on a feasible problem
        facets, th, u0 = _random_facets(140, p=8, m=4, k=4, kappa_scale=0.1)
        res = solve_projection(facets, th, u0, tol=1e-8)
        self.assertLessEqual(res["max_violation"], 1e-5)
        # infeasible numerical state: a=0, b=-1, eps=0, kappa=0 (h == -1)
        bad = build_facet(np.zeros(p), -1.0, theta, SparseSpec(k=p), kappa=0.0)
        u0_bad = rng.randn(p)
        res = solve_projection([bad], theta, u0_bad, tol=1e-7, fallback_slsqp=True)
        self.assertTrue(np.isfinite(res["u"]).all())
        self.assertGreaterEqual(res["max_violation"], 0.5)
        # non-finite gradient rejected by build_facet
        with self.assertRaises(ValueError):
            build_facet(np.array([np.inf] + [0.0] * (p - 1)), 0.5, theta, SparseSpec(k=3))


if __name__ == "__main__":
    unittest.main()
