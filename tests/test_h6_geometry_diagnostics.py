import unittest

import numpy as np

from h6_geometry_diagnostics import (
    dimensionless_feature_scale,
    normalized_spectral_profile,
    principal_subspace_mismatch,
    spectral_profile_discrepancy,
)


class GeometryDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(7)
        q, _ = np.linalg.qr(self.rng.normal(size=(6, 6)))
        self.basis = q
        self.cov = q @ np.diag([5., 3., 2., 1., .5, .1]) @ q.T

    def test_identity_and_uniform_scale(self):
        self.assertAlmostEqual(spectral_profile_discrepancy(self.cov, self.cov), 0.)
        self.assertAlmostEqual(spectral_profile_discrepancy(self.cov, 10 * self.cov), 0.)
        self.assertAlmostEqual(principal_subspace_mismatch(self.basis, -self.basis, 2), 0.)

    def test_spectral_change_is_detected(self):
        changed = self.basis @ np.diag([5., 3., 2., 1., .5, .001]) @ self.basis.T
        self.assertGreater(spectral_profile_discrepancy(self.cov, changed), 0.)

    def test_subspace_rotation_is_detected(self):
        changed = self.basis.copy()
        changed[:, [0, 1]] = changed[:, [1, 0]]
        self.assertGreater(principal_subspace_mismatch(self.basis, changed, 1), 0.)
        self.assertAlmostEqual(principal_subspace_mismatch(self.basis, changed, 2), 0.)

    def test_degenerate_inputs_fail(self):
        with self.assertRaises(ValueError):
            normalized_spectral_profile(np.zeros((3, 3)))
        with self.assertRaises(ValueError):
            spectral_profile_discrepancy(np.eye(2), np.eye(3))
        with self.assertRaises(ValueError):
            principal_subspace_mismatch(self.basis, self.basis, 0)

    def test_feature_scale(self):
        x = self.rng.normal(size=(8, 4))
        self.assertAlmostEqual(dimensionless_feature_scale(x), np.square(x).mean())
        self.assertEqual(dimensionless_feature_scale(np.zeros((2, 2))), 1e-8)
        with self.assertRaises(ValueError):
            dimensionless_feature_scale(np.array([[np.nan]]))


if __name__ == "__main__":
    unittest.main()
