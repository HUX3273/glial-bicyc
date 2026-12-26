"""C053 RAH: readout-aligned radial-equalized acquisition head (CPU contract tests).

The canonical BiCyC readout compares L2-normalised features with L2-normalised
prototypes, while the training criterion feeds raw features to an affine head.
RAH equalises every training feature to the batch mean norm before the head
(cosine classifier with the batch mean norm as temperature) on the LEBT routed
path only.  These tests cover the map, its exact gradient, the CE wiring, the
legacy bit-parity and the H6-AR-only enablement.
"""
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.criterions.ce import CE  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_c053_rah import (  # noqa: E402
    accumulate_rah_stats,
    empty_rah_stats,
    radial_equalize_features,
    rah_enabled,
    summarize_rah_stats,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class TestC053RAH(unittest.TestCase):
    def test_equalization_gives_every_row_the_batch_mean_norm(self):
        torch.manual_seed(0)
        f = torch.randn(8, 16)
        f = f * torch.linspace(0.2, 3.0, 8).unsqueeze(1)
        eq, stats = radial_equalize_features(f)
        orig_mean = float(f.norm(dim=1).mean())
        eq_norms = eq.norm(dim=1)
        self.assertTrue(bool(torch.allclose(
            eq_norms, torch.full_like(eq_norms, orig_mean), atol=1e-5, rtol=1e-5)))
        self.assertEqual(stats["batch"], 8)
        self.assertAlmostEqual(stats["mean_norm"], orig_mean, places=5)
        self.assertGreater(stats["norm_cv"], 0.1)
        self.assertGreater(stats["nonunit_fraction"], 0.5)
        self.assertEqual(stats["zero_rows"], 0)
        row_norms = f.norm(dim=1)
        self.assertAlmostEqual(stats["scale_min"], orig_mean / float(row_norms.max()), places=4)
        self.assertAlmostEqual(stats["scale_max"], orig_mean / float(row_norms.min()), places=4)

    def test_zero_rows_stay_zero_and_bad_input_fails_closed(self):
        f = torch.tensor([[0.0, 0.0, 0.0], [3.0, 4.0, 0.0], [0.0, 0.0, 5.0]])
        eq, stats = radial_equalize_features(f)
        self.assertTrue(bool(torch.allclose(eq[0], torch.zeros(3))))
        self.assertEqual(stats["zero_rows"], 1)
        self.assertTrue(bool(torch.isfinite(eq).all()))
        with self.assertRaises(ValueError):
            radial_equalize_features(torch.zeros(4))
        with self.assertRaises(FloatingPointError):
            radial_equalize_features(torch.tensor([[float("nan"), 1.0], [1.0, 2.0]]))

    def test_exact_feature_gradient_suppresses_radial_component(self):
        torch.manual_seed(1)
        B, D = 5, 6
        f = torch.randn(B, D, dtype=torch.float64, requires_grad=True)
        c = torch.randn(B, D, dtype=torch.float64)
        eq, _ = radial_equalize_features(f)
        loss = (eq * c).sum()
        loss.backward()
        g = f.grad.detach()
        with torch.no_grad():
            r = f.detach().norm(dim=1)
            r_bar = r.mean()
            fhat = f.detach() / r.unsqueeze(1)
            radial = (c * fhat).sum(dim=1)  # g_i . fhat_i
            shared = radial.mean()
            expected = ((r_bar / r).unsqueeze(1)
                        * (c - radial.unsqueeze(1) * fhat)
                        + shared.unsqueeze(0) * fhat)
        self.assertTrue(bool(torch.allclose(g, expected, atol=1e-10, rtol=1e-9)))
        # The radial component of every row equals the batch-mean radial
        # derivative (one shared scale mode), not the sample's own derivative.
        radial_grad = (g * fhat).sum(dim=1)
        self.assertTrue(bool(torch.allclose(
            radial_grad, torch.full_like(radial_grad, float(shared)), atol=1e-10)))

    def test_ce_default_is_bit_identical_to_parent_affine_head(self):
        torch.manual_seed(2)
        crit = CE(4, 8, torch.device("cpu"), smoothing=0.0)
        self.assertFalse(crit.radial_equalize)
        f = torch.randn(6, 8)
        t = torch.tensor([0, 1, 2, 3, 0, 1])
        loss, logits = crit(f, t)
        ref_logits = crit.head(f)
        ref_loss = F.cross_entropy(ref_logits, t, label_smoothing=0.0)
        self.assertTrue(bool(torch.equal(logits, ref_logits)))
        self.assertTrue(bool(torch.equal(loss, ref_loss)))
        self.assertEqual(crit.rah_stats()["calls"], 0)

    def test_ce_rah_head_uses_equalized_features_and_counts_activation(self):
        torch.manual_seed(3)
        crit = CE(4, 8, torch.device("cpu"), smoothing=0.0, radial_equalize=True)
        f = torch.randn(7, 8) * torch.linspace(0.5, 2.0, 7).unsqueeze(1)
        t = torch.tensor([0, 1, 2, 3, 0, 1, 2])
        loss, logits = crit(f, t)
        eq, stats = radial_equalize_features(f)
        ref_logits = crit.head(eq)
        ref_loss = F.cross_entropy(ref_logits, t, label_smoothing=0.0)
        self.assertTrue(bool(torch.allclose(logits, ref_logits, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(loss, ref_loss, atol=1e-6)))
        s = crit.rah_stats()
        self.assertEqual(s["calls"], 1)
        self.assertEqual(s["batches"], 7)
        self.assertGreater(s["nonunit_fraction_mean"], 0.5)
        self.assertGreater(s["mean_norm_mean"], 0.0)
        # gradient flows into the features and is finite
        f2 = f.clone().requires_grad_(True)
        loss2, _ = crit(f2, t)
        loss2.backward()
        self.assertTrue(bool(torch.isfinite(f2.grad).all()))
        self.assertEqual(crit.rah_stats()["calls"], 2)

    def test_ce_rah_single_sample_equals_parent(self):
        torch.manual_seed(4)
        parent = CE(3, 5, torch.device("cpu"))
        rah = CE(3, 5, torch.device("cpu"), radial_equalize=True)
        rah.head.load_state_dict(parent.head.state_dict())
        f = torch.randn(1, 5)
        t = torch.tensor([1])
        l0, z0 = parent(f, t)
        l1, z1 = rah(f, t)
        self.assertTrue(bool(torch.allclose(l0, l1, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(z0, z1, atol=1e-6)))

    def test_rah_enabled_only_on_h6_ar_with_legacy_off(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg_ar.use_readout_aligned_ce))
        self.assertTrue(rah_enabled(cfg_ar, True))
        self.assertFalse(rah_enabled(cfg_ar, False))
        self.assertFalse(rah_enabled(None, True))
        self.assertFalse(bool(H6InvariantConfig().use_readout_aligned_ce))
        for other in ("C015", "C016", "C019", "QMC-GC", "REF_PROBE"):
            cfg = candidate_h6_config(other)
            self.assertFalse(bool(getattr(cfg, "use_readout_aligned_ce", False)),
                             f"{other} must not enable RAH")
            self.assertFalse(rah_enabled(cfg, True))

    def test_stats_accumulator_is_inert_when_empty(self):
        acc = empty_rah_stats()
        self.assertEqual(summarize_rah_stats(acc)["calls"], 0)
        self.assertEqual(summarize_rah_stats(acc)["mean_norm_mean"], 0.0)
        accumulate_rah_stats(acc, {"batch": 2, "mean_norm": 3.0, "norm_cv": 0.5,
                                   "scale_min": 0.5, "scale_max": 1.5,
                                   "nonunit_fraction": 1.0, "zero_rows": 0})
        s = summarize_rah_stats(acc)
        self.assertEqual(s["calls"], 1)
        self.assertEqual(s["batches"], 2)
        self.assertAlmostEqual(s["mean_norm_mean"], 3.0)
        self.assertAlmostEqual(s["scale_min"], 0.5)
        self.assertAlmostEqual(s["scale_max"], 1.5)


if __name__ == "__main__":
    unittest.main()
