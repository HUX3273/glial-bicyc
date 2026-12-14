"""C29: the subspace-restricted operator leaves the orthogonal complement invariant.

Claim under test: with Pi the projector onto span(old class means), the operator
I + Pi (P - I) Pi maps every vector orthogonal to that span to itself, exactly. If
that holds, the current task's out-of-span directions are not constrained at all, so
the peak cost measured on late tasks cannot be paid there.
"""
import unittest

import numpy as np

from approach.apg_geometry import restrict_to_span


class SubspaceRestriction(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.d = 32
        self.n_old = 10
        self.means = rng.normal(size=(self.n_old, self.d))
        A = rng.normal(size=(self.d, self.d))
        self.P = (A + A.T) / 2 + 2.0 * np.eye(self.d)     # a generic full-space operator

    def test_complement_is_pointwise_invariant(self):
        R = restrict_to_span(self.P, self.means, 0)
        # build a vector orthogonal to the span
        A = self.means.T
        Q, _ = np.linalg.qr(A)
        v = np.random.default_rng(1).normal(size=self.d)
        v = v - Q @ (Q.T @ v)
        self.assertLess(np.linalg.norm(Q.T @ v), 1e-9)
        out = R @ v
        np.testing.assert_allclose(out, v, atol=1e-8,
                                   err_msg="out-of-span direction was modified")

    def test_inside_span_the_action_is_the_in_span_part_of_the_original(self):
        """R v = Pi (P v), NOT P v: the out-of-span response is dropped by design.

        A first version of this test asserted R v == P v and failed, which is the
        correct outcome - restricting an operator to a subspace necessarily projects
        its action back into that subspace.
        """
        R = restrict_to_span(self.P, self.means, 0)
        A = self.means.T
        Q, _ = np.linalg.qr(A)
        Pi = Q @ Q.T
        v = Q @ np.random.default_rng(2).normal(size=Q.shape[1])
        np.testing.assert_allclose(R @ v, Pi @ (self.P @ v), atol=1e-8,
                                   err_msg="in-span action is not the in-span part of P")

    def test_span_is_mapped_into_itself(self):
        R = restrict_to_span(self.P, self.means, 0)
        A = self.means.T
        Q, _ = np.linalg.qr(A)
        v = Q @ np.random.default_rng(3).normal(size=Q.shape[1])
        out = R @ v
        np.testing.assert_allclose(Q @ (Q.T @ out), out, atol=1e-8,
                                   err_msg="a vector in the span left the span")

    def test_no_span_means_identity_on_the_operator(self):
        np.testing.assert_array_equal(restrict_to_span(self.P, None, 0), self.P)
        np.testing.assert_array_equal(restrict_to_span(self.P, np.zeros((0, self.d)), 0), self.P)

    def test_rank_cap_shrinks_the_constrained_subspace(self):
        full = restrict_to_span(self.P, self.means, 0)
        capped = restrict_to_span(self.P, self.means, 4)
        A = self.means.T
        Q, _ = np.linalg.qr(A)
        v = Q[:, 6]                       # inside the old span, outside the top-4 basis
        Pi = Q @ Q.T
        np.testing.assert_allclose(full @ v, Pi @ (self.P @ v), atol=1e-8,
                                   err_msg="uncapped operator should act inside the whole span")
        np.testing.assert_allclose(capped @ v, v, atol=1e-8,
                                   err_msg="capped operator should leave that direction untouched")


if __name__ == "__main__":
    unittest.main()
