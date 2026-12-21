"""Foundation tests for the H6 continuous-autoresearch candidate arm H6-AR.

H6-AR is the stable runner variant measured by tools/autoresearch/h6_verify.py.
At the foundation commit it must be bit-identical in configuration to the clean
R368 composition QMC-GC Gaussian closure + C003 class-centre discriminative
routing + native H6 APG ON, and must be wired into every dispatch point that
the QMC-GC-C003 composition uses.
"""
import os
import unittest
from dataclasses import asdict

from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import VARIANT_TO_MODE, validate_quadrature_config

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestH6ArFoundation(unittest.TestCase):
    def test_variant_registered_and_equal_to_clean_foundation(self):
        self.assertIn("H6-AR", candidate_h6_config_ids())
        self.assertIn("QMC-GC-C003", candidate_h6_config_ids())
        ar = candidate_h6_config("H6-AR")
        clean = candidate_h6_config("QMC-GC-C003")
        self.assertEqual(asdict(ar), asdict(clean))
        self.assertEqual(ar.spectral_basis_mode, "efm_grad")
        self.assertTrue(ar.use_adaptive_rank)
        self.assertEqual((ar.min_rank, ar.max_rank), (2, 12))
        self.assertTrue(ar.use_soft_spectral_mask)
        self.assertEqual(ar.quadrature_state_mode, "qmc_gaussian_closure")
        # Native APG stays ON: no C019 disable flag, no SGCP field.
        self.assertFalse(getattr(ar, "disable_apg_routing", False))
        self.assertFalse(getattr(ar, "use_sgcp", False))

    def test_quadrature_mode_dispatch_for_h6_ar(self):
        self.assertEqual(VARIANT_TO_MODE["H6-AR"], "qmc_gaussian_closure")
        got = validate_quadrature_config("H6-AR", "qmc_gaussian_closure", 10000, 64, "full", "0", "0")
        self.assertEqual(got, {"variant": "H6-AR", "mode": "qmc_gaussian_closure", "N": 10000, "S": 64, "run_seed": 0})
        with self.assertRaises(RuntimeError):
            validate_quadrature_config("H6-AR", "off", 10000, 64, "full", "0", "0")
        with self.assertRaises(RuntimeError):
            validate_quadrature_config("H6-AR", "qmc_gaussian_closure", 10000, 64, "full", "", "0")

    def test_runner_and_router_allowlists_include_h6_ar(self):
        runner = open(os.path.join(ROOT, "fsccl74", "run_h6_reset.py"), encoding="utf-8").read()
        self.assertGreaterEqual(runner.count('"H6-AR"'), 2)
        lc = open(os.path.join(ROOT, "src", "approach", "lebt_controller.py"), encoding="utf-8").read()
        self.assertIn('"H6-AR"', lc)


if __name__ == "__main__":
    unittest.main()
