"""C009 (direction F): separability-gated APG old-class readout exposure.

CPU-only tests of the bounded Fisher-separability loss and gain.
"""
import sys
import unittest

import torch

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import (  # noqa: E402
    H6InvariantConfig, H6InvariantHooks, amap_separability_loss,
)


class TestC009SeparabilityApgExposure(unittest.TestCase):
    def test_separability_loss_is_bounded_and_readout_relevant(self):
        means = torch.tensor([[-2.0, 0.0], [2.0, 0.0]], dtype=torch.float32)
        cov = torch.eye(2).unsqueeze(0).repeat(2, 1, 1)
        # Rigid translation preserves between-class scatter -> zero loss.
        self.assertAlmostEqual(amap_separability_loss(means, means + 5.0, cov), 0.0, places=6)
        # Isotropic expansion of class separation increases separability -> zero loss.
        self.assertAlmostEqual(amap_separability_loss(means, 3.0 * means, cov), 0.0, places=6)
        # Collapsing between-class scatter by half reduces r -> positive bounded loss.
        loss = amap_separability_loss(means, 0.5 * means, cov)
        self.assertGreater(loss, 0.0)
        self.assertLessEqual(loss, 1.0)
        # Total collapse -> loss bounded at 1.
        self.assertAlmostEqual(amap_separability_loss(means, torch.zeros_like(means), cov),
                               1.0, places=6)

    def test_degenerate_inputs_are_safe(self):
        self.assertEqual(amap_separability_loss(torch.zeros(0, 4), torch.zeros(0, 4),
                                                torch.zeros(0, 4, 4)), 0.0)
        self.assertEqual(amap_separability_loss(torch.zeros(2, 4), torch.zeros(3, 4),
                                                torch.eye(4).unsqueeze(0).repeat(2, 1, 1)), 0.0)

    def test_gain_has_natural_floor_and_is_inert_by_default(self):
        legacy = H6InvariantHooks(H6InvariantConfig())
        self.assertEqual(legacy.amap_apg_separability_gain(1.0), 1.0)
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_amap_separability_apg)
        self.assertEqual(cfg.amap_separability_scale, 1.0)
        hooks = H6InvariantHooks(cfg)
        self.assertAlmostEqual(hooks.amap_apg_separability_gain(0.0), 1.0, places=6)
        self.assertAlmostEqual(hooks.amap_apg_separability_gain(0.5), 1.0 / 1.5, places=6)
        self.assertAlmostEqual(hooks.amap_apg_separability_gain(1.0), 0.5, places=6)
        gains = [hooks.amap_apg_separability_gain(x) for x in (0.0, 0.25, 0.5, 0.75, 1.0)]
        self.assertTrue(all(0.5 <= g <= 1.0 for g in gains))
        self.assertEqual(gains, sorted(gains, reverse=True))


if __name__ == "__main__":
    unittest.main()
