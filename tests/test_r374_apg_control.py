"""R374 tests for the native-APG QMC-GC+C003 diagnostic control."""
from __future__ import annotations

import unittest
from pathlib import Path
from dataclasses import asdict

from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import validate_quadrature_config


class TestR374APGControl(unittest.TestCase):
    def test_control_is_exactly_c003_plus_qmc_closure(self):
        name = "QMC-GC-C003-APG"
        self.assertIn(name, candidate_h6_config_ids())
        c003 = candidate_h6_config("C003")
        control = candidate_h6_config(name)

        before, after = asdict(c003), asdict(control)
        changed = [key for key in before if before[key] != after[key]]
        self.assertEqual(changed, ["quadrature_state_mode"])
        self.assertEqual(control.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertEqual(control.spectral_basis_mode, "efm_grad")
        self.assertTrue(control.use_adaptive_rank)
        self.assertEqual((control.min_rank, control.max_rank), (2, 12))
        self.assertTrue(control.use_soft_spectral_mask)
        self.assertFalse(control.use_sgcp)
        self.assertFalse(control.disable_apg_routing)

    def test_qmc_seed_validation_and_mode_are_registered(self):
        name = "QMC-GC-C003-APG"
        result = validate_quadrature_config(
            name, "qmc_gaussian_closure", 10000, 64, "full", "2", "0"
        )
        self.assertEqual(result, {
            "variant": name,
            "mode": "qmc_gaussian_closure",
            "N": 10000,
            "S": 64,
            "run_seed": 2,
        })
        with self.assertRaises(RuntimeError):
            validate_quadrature_config(name, "off", 10000, 64, "full", "2", "0")
        with self.assertRaises(RuntimeError):
            validate_quadrature_config(
                name, "qmc_gaussian_closure", 10000, 64, "full", "", "0"
            )

    def test_runner_registers_seed_and_diagnostic_allowlists(self):
        runner = Path("fsccl74/run_h6_reset.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(runner.count('"QMC-GC-C003-APG"'), 2)

    def test_only_sgcp_variant_enters_the_special_bypass_branch(self):
        source = Path("src/approach/bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn(
            'os.environ.get("GLIA_H6_VARIANT", "").strip() == "QMC-GC-C003-SGCP"',
            source,
        )
        self.assertNotIn(
            'os.environ.get("GLIA_H6_VARIANT", "").strip() == "QMC-GC-C003-APG"',
            source,
        )


if __name__ == "__main__":
    unittest.main()
