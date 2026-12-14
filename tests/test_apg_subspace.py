"""C29, corrected form: importance-ordered restriction, and why the span version fails.

The first design restricted the operator to span(old class means). With S = 64 feature
dimensions and up to 100 classes, 64 means already span the whole space, so from task 6
onward the "orthogonal complement" is zero-dimensional and the restriction does nothing
exactly where the peak cost is paid. This module tests the replacement: restrict to the
top-r directions of between-class scatter, which stays low-rank for any number of classes.
"""
import unittest

import numpy as np

from approach.apg_geometry import discriminative_basis, restrict_to_basis, restrict_to_span


def make_P(d, seed=0):
    A = np.random.default_rng(seed).normal(size=(d, d))
    return (A + A.T) / 2 + 3.0 * np.eye(d)


class ImportanceOrderedRestriction(unittest.TestCase):
    def setUp(self):
        self.d = 64
        self.rng = np.random.default_rng(0)

    def test_span_version_becomes_vacuous_on_a_long_chain(self):
        """Documents the defect that forced the redesign."""
        d = self.d
        means = self.rng.normal(size=(90, d))
        rank = np.linalg.matrix_rank(means.T)
        self.assertEqual(rank, d, "90 means in 64 dims must span everything")
        R = restrict_to_span(make_P(d), means, 0)
        v = self.rng.normal(size=d)
        self.assertGreater(np.linalg.norm(R @ v - v), 1e-3,
                           "with a full-span means set nothing is left untouched: C29 v1 inert")

    def test_importance_version_keeps_the_complement_free(self):
        d, r = self.d, 8
        means = self.rng.normal(size=(90, d))
        Q = discriminative_basis(means, r)
        self.assertEqual(Q.shape, (d, r))
        self.assertAlmostEqual(float(np.trace(Q @ Q.T)), r, places=6)
        R = restrict_to_basis(make_P(d), Q, r)
        v = self.rng.normal(size=d)
        v = v - Q @ (Q.T @ v)
        np.testing.assert_allclose(R @ v, v, atol=1e-8,
                                   err_msg="complement is not invariant")

    def test_basis_rank_is_constant_in_the_number_of_classes(self):
        d, r = self.d, 8
        for n_old in (20, 50, 60, 90, 100):
            Q = discriminative_basis(self.rng.normal(size=(n_old, d)), r)
            self.assertEqual(Q.shape[1], r,
                             "basis rank must stay r regardless of n_old (n_old=%d)" % n_old)
            self.assertGreater(d - Q.shape[1], 0, "complement must stay non-empty")

    def test_rank_one_still_acts_inside_the_basis(self):
        d = self.d
        Q = discriminative_basis(self.rng.normal(size=(40, d)), 8)
        R = restrict_to_basis(make_P(d), Q, 8)
        v = Q[:, 0]
        self.assertGreater(np.linalg.norm(R @ v - v), 1e-6, "in-basis action must change")

    def test_no_basis_is_identity_on_the_operator(self):
        P = make_P(self.d)
        np.testing.assert_array_equal(restrict_to_basis(P, None), P)


if __name__ == "__main__":
    unittest.main()
