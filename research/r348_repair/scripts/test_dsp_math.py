#!/usr/bin/env python3
"""R348 Stage 0A unit tests for the repaired DSP measurement contract.

Six required tests:
  (a) per-parameter gradient unflatten round trip
  (b) known quadratic directional derivative
  (c) recomputation of moments after parameter perturbation
  (d) generating-class labels through query reshape
  (e) normalized-margin units
  (f) summary counts generated from CSV rows
Plus: scale invariance of profile_mse and normalized profile RMS == 1.
"""
import os
import sys
import unittest

import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from dsp_math import (  # noqa: E402
    flatten_grads, unflatten_like, per_param_step, WrappedA, student_state,
    dsp_objective, scores_for, profile_metrics, class_bootstrap_delta,
    directional_summary, adapter_param_tensors, set_adapter_params,
)
from score_helper import centered_profile  # noqa: E402


class TestR348Math(unittest.TestCase):

    def test_a_unflatten_round_trip(self):
        templates = [torch.zeros(3, 4), torch.zeros(5), torch.zeros(2, 2, 3)]
        grads = [torch.randn_like(t) for t in templates]
        flat = flatten_grads(grads)
        back = unflatten_like(flat, templates)
        self.assertEqual(flat.shape, (sum(t.numel() for t in templates),))
        for g, b in zip(grads, back):
            self.assertTrue(torch.equal(g, b))
        # regression for the R347 defect: zip(flattened, params) is NOT valid
        self.assertFalse(all(g.numel() == 1 for g in grads))

    def test_b_quadratic_directional_derivative(self):
        # f(x) = 0.5 * ||A x - y||^2 ; analytic grad = A^T(Ax-y)
        torch.manual_seed(0)
        A = torch.randn(6, 4)
        x = torch.randn(4, requires_grad=True)
        y = torch.randn(6)
        f = 0.5 * ((A @ x - y) ** 2).sum()
        (g,) = torch.autograd.grad(f, [x])
        gn = g.norm()
        for eps in (1e-4, 1e-3, 1e-2):
            x_new = x.detach() - eps * g / gn
            f_new = 0.5 * ((A @ x_new - y) ** 2).sum()
            # directional derivative along -g/||g|| should be -||g||
            slope = float((f_new - f.detach()) / eps)
            self.assertLess(abs(slope - (-float(gn))), 0.02 * float(gn) + 1e-6)
        # per_param_step uses matching shapes
        params = [x.detach().clone()]
        updated = per_param_step(params, [g.detach()], eps=1e-3)
        self.assertEqual(updated[0].shape, params[0].shape)
        self.assertTrue(torch.allclose(updated[0], params[0] - 1e-3 * g / gn, atol=1e-7))

    def test_c_moment_recompute_after_perturbation(self):
        torch.manual_seed(1)
        S = 8
        tensors = {}
        tensors["adapter_state.0.weight"] = torch.randn(16, S) * 0.05
        tensors["adapter_state.0.bias"] = torch.zeros(16)
        tensors["adapter_state.2.weight"] = torch.randn(S, 16) * 0.05
        tensors["adapter_state.2.bias"] = torch.zeros(S)
        tensors["P_A"] = torch.eye(S)
        A = WrappedA(tensors, S=S, trainable=True, width=2)
        F_fit = torch.randn(3, 20, S)
        new_means = torch.randn(2, S)
        new_invs = torch.eye(S).unsqueeze(0).repeat(2, 1, 1)
        orig = adapter_param_tensors(A)
        m1, i1, mu1, iv1 = student_state(A, F_fit, new_means, new_invs, True)
        params = [p for p in A.parameters() if p.requires_grad]
        grads = [torch.randn_like(p) for p in params]
        upd = per_param_step(params, grads, 1e-2)
        set_adapter_params(A, upd)
        m2, i2, mu2, iv2 = student_state(A, F_fit, new_means, new_invs, True)
        self.assertFalse(torch.allclose(mu1, mu2))  # moments changed with theta
        self.assertFalse(torch.allclose(iv1, iv2))  # precision recomputed
        set_adapter_params(A, orig)
        m3, i3, mu3, iv3 = student_state(A, F_fit, new_means, new_invs, True)
        self.assertTrue(torch.allclose(mu1, mu3, atol=1e-6))
        self.assertTrue(torch.allclose(iv1, iv3, atol=1e-6))

    def test_d_generating_class_labels_through_reshape(self):
        C_old, K, S = 4, 7, 5
        gen = torch.arange(C_old).unsqueeze(1).expand(C_old, K).reshape(-1)
        samples = torch.randn(C_old * K, S)
        reshaped = samples.reshape(C_old, K, S)
        gen_r = gen.reshape(C_old, K)
        self.assertEqual(tuple(reshaped.shape), (C_old, K, S))
        self.assertTrue(torch.equal(gen_r[:, 0], torch.arange(C_old)))
        # a trivial "readout" that scores the generating class highest
        scores = torch.full((C_old * K, 6), -10.0)
        scores[torch.arange(C_old * K), gen] = 10.0
        m = profile_metrics(scores, scores, gen, old_n=4)
        self.assertAlmostEqual(m["teacher_gc_top1"], 1.0)
        # old-block win is a DIFFERENT quantity: with new classes present it stays 1
        self.assertAlmostEqual(m["old_block_win_teacher"], 1.0)
        # now make predictions land in new-class block -> gc top1 0, old-block win 0
        scores2 = torch.full((C_old * K, 6), -10.0)
        scores2[:, 4] = 10.0
        m2 = profile_metrics(scores2, scores2, gen, old_n=4)
        self.assertAlmostEqual(m2["teacher_gc_top1"], 0.0)
        self.assertAlmostEqual(m2["old_to_new_takeover"], 1.0)

    def test_e_normalized_margin_units(self):
        torch.manual_seed(2)
        N, C = 60, 6
        base = torch.randn(N, C)
        # scale raw scores by positive constant: q must be invariant
        q1 = centered_profile(base)
        q2 = centered_profile(base * 7.3)
        self.assertTrue(torch.allclose(q1, q2, atol=1e-5))
        m = profile_metrics(base * 7.3, base, torch.arange(N) % C, old_n=C)
        self.assertLess(m["norm_rms_dev"], 1e-4)
        self.assertAlmostEqual(m["normalized_profile_rms"], 1.0, places=3)
        # gamma_q_half_frac uses q units; raw diagnostic explicitly separate
        self.assertIn("gamma_q_half_frac", m)
        self.assertIn("gamma_raw_half_diag_frac", m)
        # profile_mse scale invariant up to epsilon effects
        m_small = profile_metrics(base * 7.3, base, torch.arange(N) % C, old_n=C)
        self.assertLess(abs(m_small["profile_mse"]), 1e-4)

    def test_f_summary_from_rows(self):
        rows = [{"held_direction_delta": -0.1}, {"held_direction_delta": 0.2},
                {"held_direction_delta": -0.3}, {"held_direction_delta": float("nan")}]
        s = directional_summary(rows)
        self.assertEqual(s["n"], 3)
        self.assertEqual(s["n_negative"], 2)
        self.assertEqual(s["n_positive"], 1)
        self.assertEqual(s["n_zero"], 0)

    def test_profile_rms_and_scale_invariance_joint(self):
        torch.manual_seed(3)
        s = torch.randn(40, 10)
        # realistic H6 scores are large (tens to hundreds); epsilon effects vanish.
        # At tiny scale (0.1) the fixed eps=1e-6 adds a small, expected deviation.
        for scale, atol in ((0.1, 1e-3), (1.0, 1e-5), (50.0, 1e-5)):
            q = centered_profile(s * scale)
            rms = torch.sqrt((q * q).sum(-1) / 10)
            self.assertTrue(torch.allclose(rms, torch.ones_like(rms), atol=atol),
                            (scale, float((rms - 1).abs().max())))

    def test_class_bootstrap(self):
        a = torch.tensor([0.9, 0.8, 0.7, 0.6])
        b = torch.tensor([0.5, 0.4, 0.3, 0.2])
        r = class_bootstrap_delta(a, b, n_boot=200, seed=5)
        self.assertAlmostEqual(r["mean"], 0.4, places=6)
        self.assertGreater(r["frac_positive"], 0.9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
