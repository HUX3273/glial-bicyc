"""C090 SPTR: support SNR-preserving boundary transport refit tests."""
import os
import sys
import unittest

import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from approach import h6_c090_snr_transport as sptr
from approach.glia61.config import candidate_h6_config


class TestSPTRFlagAndConfig(unittest.TestCase):
    def test_flag_enabled_on_h6_ar_only(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(cfg, "use_support_snr_transport_refit", False)))
        self.assertTrue(sptr.flag_enabled(cfg))
        self.assertFalse(sptr.flag_enabled(None))
        old = os.environ.get(sptr.ENV_KILL)
        try:
            os.environ[sptr.ENV_KILL] = "0"
            self.assertFalse(sptr.flag_enabled(cfg))
        finally:
            if old is None:
                os.environ.pop(sptr.ENV_KILL, None)
            else:
                os.environ[sptr.ENV_KILL] = old


class TestSPTRProbes(unittest.TestCase):
    def test_probe_bank_deterministic_and_antithetic(self):
        a = sptr.probe_eps_bank(5, 8, torch.device("cpu"))
        b = sptr.probe_eps_bank(5, 8, torch.device("cpu"))
        self.assertEqual(tuple(a.shape), (5, 2 * sptr.PROBE_PAIRS, 8))
        self.assertTrue(torch.equal(a, b))
        self.assertTrue(torch.allclose(a[:, 0], -a[:, sptr.PROBE_PAIRS]))
        self.assertTrue(torch.allclose(a[:, 1], -a[:, sptr.PROBE_PAIRS + 1]))

    def test_select_classes_rotates_and_stays_in_range(self):
        seen = set()
        for step in range(12):
            idx = sptr.select_classes(20, step, torch.device("cpu"))
            self.assertLessEqual(int(idx.numel()), sptr.MAX_CLASSES_PER_BATCH)
            self.assertGreaterEqual(int(idx.min()), 0)
            self.assertLess(int(idx.max()), 20)
            seen.update(int(x) for x in idx.tolist())
        self.assertEqual(seen, set(range(20)))


def _toy_gaussians(n_classes=6, dim=8):
    torch.manual_seed(0)
    means = torch.zeros(n_classes, dim)
    means[:, 0] = torch.linspace(-4.0, 4.0, n_classes)
    means[:, 1] = torch.linspace(1.0, -1.0, n_classes)
    covs = torch.eye(dim).unsqueeze(0).repeat(n_classes, 1, 1) * 0.25
    return means, covs


class TestSPTRPenalty(unittest.TestCase):
    def _run(self, map_fn, means, covs, classes=(0, 1, 2)):
        bank = sptr.probe_eps_bank(means.shape[0], means.shape[1], means.device)
        idx = torch.tensor(list(classes), dtype=torch.long)
        return sptr.snr_penalty(map_fn, means, covs, torch.tensor(2.0), idx, bank)

    def test_identity_map_is_inert(self):
        means, covs = _toy_gaussians()
        loss, st = self._run(lambda x: x, means, covs)
        self.assertIsNotNone(loss)
        self.assertAlmostEqual(float(loss), 0.0, places=8)
        self.assertAlmostEqual(st["ratio_mean"], 1.0, places=5)
        self.assertEqual(st["valid"], 1.0)

    def test_global_scale_is_ratio_invariant(self):
        means, covs = _toy_gaussians()
        loss, st = self._run(lambda x: 2.5 * x, means, covs)
        self.assertIsNotNone(loss)
        self.assertAlmostEqual(float(loss), 0.0, places=6)
        self.assertAlmostEqual(st["ratio_mean"], 1.0, places=4)

    def test_within_class_dilation_triggers_penalty_and_gradient(self):
        means, covs = _toy_gaussians()
        # Stretch off-separation coordinates (dims 2..) 3x, keep dim 0/1 scale.
        scale = torch.ones(8)
        scale[2:] = 3.0
        w = torch.nn.Parameter(torch.diag(scale))
        loss, st = self._run(lambda x: x @ w, means, covs)
        self.assertIsNotNone(loss)
        self.assertGreater(float(loss), 0.0)
        self.assertGreater(st["ratio_mean"], 1.0)
        loss.backward()
        self.assertIsNotNone(w.grad)
        self.assertGreater(float(w.grad.abs().sum()), 0.0)

    def test_contraction_is_one_sided_zero(self):
        means, covs = _toy_gaussians()
        scale = torch.ones(8)
        scale[2:] = 0.5
        w = torch.nn.Parameter(torch.diag(scale))
        loss, st = self._run(lambda x: x @ w, means, covs)
        self.assertIsNotNone(loss)
        self.assertAlmostEqual(float(loss), 0.0, places=8)
        self.assertLess(st["ratio_mean"], 1.0)

    def test_invalid_inputs_fail_open(self):
        means, covs = _toy_gaussians()
        bank = sptr.probe_eps_bank(6, 8, torch.device("cpu"))
        idx = torch.tensor([0, 1], dtype=torch.long)
        loss, st = sptr.snr_penalty(lambda x: x, means[:1], covs[:1], torch.tensor(1.0), idx, bank)
        self.assertIsNone(loss)
        self.assertEqual(st["valid"], 0.0)
        bad = covs.clone()
        bad[0, 0, 0] = float("nan")
        loss2, st2 = sptr.snr_penalty(lambda x: x, means, bad, torch.tensor(1.0), idx, bank)
        self.assertIsNone(loss2)
        self.assertEqual(st2["valid"], 0.0)
        # Non-PD covariance fails closed to None instead of raising.
        bad2 = covs.clone()
        bad2[0] = -torch.eye(8)
        loss3, st3 = sptr.snr_penalty(lambda x: x, means, bad2, torch.tensor(1.0), idx, bank)
        self.assertIsNone(loss3)
        self.assertEqual(st3["valid"], 0.0)


if __name__ == "__main__":
    unittest.main()
