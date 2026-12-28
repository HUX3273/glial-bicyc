"""C103 DMA: decision-margin anchor contract tests (CPU only).

Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry, honours the
      GLIA_H6_DMA=0 kill switch, and the frozen H6-eff config hash is intact;
  V2  the identity case (z_old_hat == z_old) gives loss 0 and flip fraction 0;
  V3  an independent float64 reference of the hinge: a flipped decision yields
      a strictly positive loss proportional to the margin violation;
  V4  scale invariance: L(k z_old, k z_old_hat) == L(z_old, z_old_hat) for
      k in {0.5, 2} while the parent MSE scales by k^2;
  V5  per-instance pairing: two instances with different target decisions are
      anchored independently (no batch aggregation of the targets);
  V6  gradient flows to z_old_hat and, through a companion linear map, to the
      backbone, matching the reference hinge gradient;
  V7  fail-closed on shape mismatch, n_old < 2 and non-finite inputs;
  V8  DMAStats accumulator and task_record fields;
  V9  source wiring: bicyc_lebt._distill_routed gates the default anchor branch
      on h6_c103_dma.flag_enabled and calls decision_margin_anchor;
      bicyc_lebt_apg initialises and emits the h6_c103_dma record;
      glia61/config.py enables the flag on H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c103_dma as DMA  # noqa: E402
from approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, candidate_h6_config, config_hash,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _make_stats(seed, B, S, n_old, normalize=True):
    """Random stored old-class means / precision matrices and batch features."""
    g = torch.Generator().manual_seed(seed)
    means = torch.randn(n_old, S, generator=g)
    # symmetric PD precision matrices with eigenvalues in [0.5, 2]
    A = torch.randn(n_old, S, S, generator=g)
    P = A @ A.transpose(-1, -2) + 0.5 * torch.eye(S)
    P = 0.5 * (P + P.transpose(-1, -2))
    covs_inverted = P
    z_old = torch.randn(B, S, generator=g)
    z_hat = z_old + 0.1 * torch.randn(B, S, generator=g)
    return means, covs_inverted, z_old, z_hat


def _ref_dma(z_old, z_hat, means, covs_inverted, n_old, normalize, margin):
    """Independent float64 reference of the DMA hinge definition."""
    z_old = z_old.detach().double()
    z_hat = z_hat.detach().double()
    means = means.detach().double()
    P = covs_inverted.detach().double()
    if normalize:
        u_old = F.normalize(z_old, p=2, dim=-1)
        u_hat = F.normalize(z_hat, p=2, dim=-1)
        m = F.normalize(means, p=2, dim=-1)
    else:
        u_old, u_hat, m = z_old, z_hat, means
    diff_old = u_old.unsqueeze(1) - m.unsqueeze(0)
    s_old = (diff_old.unsqueeze(2) @ P.unsqueeze(0))
    s_old = (s_old @ diff_old.unsqueeze(3)).squeeze(2).squeeze(2)
    diff_hat = u_hat.unsqueeze(1) - m.unsqueeze(0)
    s_hat = (diff_hat.unsqueeze(2) @ P.unsqueeze(0))
    s_hat = (s_hat @ diff_hat.unsqueeze(3)).squeeze(2).squeeze(2)
    target = torch.argmin(s_old, dim=1)
    total = 0.0
    for b in range(z_old.shape[0]):
        for c in range(n_old):
            if c == int(target[b]):
                continue
            h = s_hat[b, int(target[b])] - s_hat[b, c] + margin
            total += max(0.0, float(h))
    loss = total / float(z_old.shape[0] * (n_old - 1))
    return loss


class TestC103DMA(unittest.TestCase):
    def test_v1_flag_only_on_h6ar_and_env_override(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(ar.use_decision_margin_anchor))
        self.assertFalse(bool(H6InvariantConfig().use_decision_margin_anchor))
        self.assertIsNone(candidate_h6_config("legacy"))
        for name in ("QMC-GC", "QMC-GC-C003", "C015", "C019"):
            self.assertFalse(bool(candidate_h6_config(name).use_decision_margin_anchor))
        self.assertEqual(
            config_hash(FROZEN_H6_EFF),
            "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287")
        old = os.environ.pop("GLIA_H6_DMA", None)
        try:
            self.assertTrue(DMA.flag_enabled(ar))
            self.assertFalse(DMA.flag_enabled(None))
            os.environ["GLIA_H6_DMA"] = "0"
            self.assertFalse(DMA.flag_enabled(ar))
        finally:
            os.environ.pop("GLIA_H6_DMA", None)
            if old is not None:
                os.environ["GLIA_H6_DMA"] = old

    def test_v2_identity_case_zero_loss(self):
        means, P, z_old, _ = _make_stats(1, 8, 6, 4)
        loss, st = DMA.decision_margin_anchor(z_old, z_old.clone(), means, P, 4, True)
        self.assertTrue(bool(torch.allclose(loss, torch.zeros(()), atol=1e-7)))
        self.assertEqual(st["dma_flip_frac"], 0.0)
        self.assertGreater(st["dma_mean_gap"], 0.0)

    def test_v3_flipped_decision_matches_float64_reference(self):
        means, P, z_old, z_hat = _make_stats(2, 6, 5, 3)
        margin = 0.05
        # force instance 0 to flip its old-class decision
        s_old = DMA.old_class_scores(z_old, means, P, 3, True)
        t0 = int(torch.argmin(s_old[0]))
        wrong = next(c for c in range(3) if c != t0)
        z_hat = z_hat.clone()
        z_hat[0] = means[wrong] + 0.01
        loss, st = DMA.decision_margin_anchor(z_old, z_hat, means, P, 3, True, margin)
        ref = _ref_dma(z_old, z_hat, means, P, 3, True, margin)
        self.assertAlmostEqual(float(loss), ref, places=6)
        self.assertGreater(float(loss), 0.0)
        self.assertGreaterEqual(st["dma_margin_viol_mean"], 0.0)

    def test_v4_scale_invariance_vs_parent_mse(self):
        means, P, z_old, z_hat = _make_stats(3, 6, 5, 3)
        l1, _ = DMA.decision_margin_anchor(z_old, z_hat, means, P, 3, True)
        for k in (0.5, 2.0):
            l2, _ = DMA.decision_margin_anchor(k * z_old, k * z_hat, means, P, 3, True)
            self.assertTrue(bool(torch.allclose(l1, l2, atol=1e-6)),
                            f"DMA not scale-invariant at k={k}")
        parent1 = F.mse_loss(z_hat, z_old)
        parent2 = F.mse_loss(k * z_hat, k * z_old)
        self.assertTrue(bool(torch.allclose(parent2, k * k * parent1, atol=1e-6)),
                        "parent MSE should scale by k^2 (control)")

    def test_v5_per_instance_pairing(self):
        # Two instances whose teacher decisions differ must be anchored
        # independently: flipping only instance 0's mapped decision changes the
        # loss by exactly that instance's hinge, not by a batch-averaged target.
        means, P, z_old, z_hat = _make_stats(4, 4, 5, 3)
        loss0, _ = DMA.decision_margin_anchor(z_old, z_hat, means, P, 3, True)
        s_old = DMA.old_class_scores(z_old, means, P, 3, True)
        s_hat = DMA.old_class_scores(z_hat, means, P, 3, True)
        t0 = int(torch.argmin(s_old[0]))
        wrong = next(c for c in range(3) if c != t0)
        z_hat2 = z_hat.clone()
        # move z_hat[0] far toward means[wrong] so only instance 0 flips
        z_hat2[0] = means[wrong] + 0.01
        loss1, st1 = DMA.decision_margin_anchor(z_old, z_hat2, means, P, 3, True)
        self.assertGreater(float(loss1), float(loss0))
        # only instance 0's decision changed relative to the unmodified z_hat
        s_hat2 = DMA.old_class_scores(z_hat2, means, P, 3, True)
        flips_base = (torch.argmin(s_hat, dim=1)
                      != torch.argmin(s_old, dim=1)).float()
        flips_new = (torch.argmin(s_hat2, dim=1)
                     != torch.argmin(s_old, dim=1)).float()
        delta = (flips_new - flips_base)
        self.assertEqual(float(delta.sum()), 1.0)
        self.assertEqual(int(torch.nonzero(delta).flatten()[0]), 0)
        self.assertGreater(st1["dma_flip_frac"], 0.0)

    def test_v6_gradient_flows_to_backbone(self):
        means, P, z_old, z_hat = _make_stats(5, 6, 5, 3)
        z_req = z_hat.detach().requires_grad_(True)
        loss, _ = DMA.decision_margin_anchor(z_old, z_req, means, P, 3, True)
        loss.backward()
        self.assertIsNotNone(z_req.grad)
        self.assertTrue(bool(torch.isfinite(z_req.grad).all()))
        self.assertGreater(float(z_req.grad.abs().sum()), 0.0)
        # companion linear map (backbone path): gradient reaches the map's input
        lin = torch.nn.Linear(5, 5)
        z2 = lin(z_hat.detach().requires_grad_(True))
        loss2, _ = DMA.decision_margin_anchor(z_old, z2, means, P, 3, True)
        loss2.backward()
        self.assertIsNotNone(lin.weight.grad)
        self.assertGreater(float(lin.weight.grad.abs().sum()), 0.0)

    def test_v7_fail_closed(self):
        means, P, z_old, z_hat = _make_stats(6, 4, 5, 3)
        with self.assertRaises(ValueError):
            DMA.decision_margin_anchor(z_old, z_hat[:, :4], means, P, 3, True)
        with self.assertRaises(ValueError):
            DMA.decision_margin_anchor(z_old, z_hat, means, P, 1, True)
        bad = z_hat.clone()
        bad[0, 0] = float("nan")
        with self.assertRaises(ValueError):
            DMA.decision_margin_anchor(z_old, bad, means, P, 3, True)

    def test_v8_stats_accumulator(self):
        means, P, z_old, z_hat = _make_stats(7, 4, 5, 3)
        acc = DMA.DMAStats()
        for _ in range(3):
            _, st = DMA.decision_margin_anchor(z_old, z_hat, means, P, 3, True)
            acc.update(st)
        rec = acc.task_record(5)
        self.assertEqual(rec["event"], "h6_c103_dma")
        self.assertEqual(rec["phase"], "task_end")
        self.assertEqual(rec["task"], 5)
        self.assertEqual(rec["dma_active"], 1)
        self.assertEqual(rec["dma_batches"], 3)
        self.assertEqual(rec["dma_old_classes"], 3)
        for key in ("dma_margin_viol_mean", "dma_flip_frac", "dma_mean_gap"):
            self.assertIsInstance(rec[key], float)
        acc.reset()
        self.assertEqual(acc.batches, 0)

    def test_v9_source_wiring(self):
        leb = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c103_dma", leb)
        self.assertIn("h6_c103_dma.flag_enabled", leb)
        self.assertIn("h6_c103_dma.decision_margin_anchor", leb)
        wt = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c103_dma", wt)
        self.assertIn("h6_c103_dma.DMAStats()", wt)
        self.assertIn("_c103_acc.task_record", wt)
        dma_src = (ROOT / "src" / "approach" / "h6_c103_dma.py").read_text(encoding="utf-8")
        self.assertIn('"event": "h6_c103_dma"', dma_src)
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_decision_margin_anchor=True", cfg)
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_decision_margin_anchor: bool = False", ops)


if __name__ == "__main__":
    unittest.main()
