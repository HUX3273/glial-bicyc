# -*- coding: utf-8 -*-
"""Unit tests for C139 EBPC (empirical-Bayes held-out prototype correction)."""
import math
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from approach import h6_c139_ebpc as EB  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _FakeCfg:
    use_ebpc_newborn_prototype_correction = True


class _OffCfg:
    use_ebpc_newborn_prototype_correction = False


class _TinyModel(torch.nn.Module):
    def __init__(self, dim=8):
        super().__init__()
        torch.manual_seed(3)
        self.lin = torch.nn.Linear(3 * 4 * 4, dim)

    def forward(self, x):
        return self.lin(x.reshape(x.shape[0], -1))


class TestFlag(unittest.TestCase):
    def test_flag_enabled(self):
        old = os.environ.pop(EB.ENV_FLAG, None)
        try:
            self.assertTrue(EB.flag_enabled(_FakeCfg()))
            self.assertFalse(EB.flag_enabled(_OffCfg()))
            self.assertFalse(EB.flag_enabled(None))
            os.environ[EB.ENV_FLAG] = "0"
            self.assertFalse(EB.flag_enabled(_FakeCfg()))
            os.environ[EB.ENV_FLAG] = "1"
            self.assertTrue(EB.flag_enabled(_FakeCfg()))
        finally:
            if old is None:
                os.environ.pop(EB.ENV_FLAG, None)
            else:
                os.environ[EB.ENV_FLAG] = old

    def test_h6_ar_config_enables_flag(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(cfg, "use_ebpc_newborn_prototype_correction", False)))
        base = H6InvariantConfig()
        self.assertFalse(bool(base.use_ebpc_newborn_prototype_correction))


class TestValCollect(unittest.TestCase):
    def test_two_view_sums_and_counts(self):
        model = _TinyModel(8)
        model.eval()
        torch.manual_seed(11)
        images = torch.randn(6, 3, 4, 4)
        targets = torch.tensor([5, 5, 6, 7, 7, 7])  # global labels, offset 5
        loader = [(images, targets)]
        sums, counts = EB.collect_val_two_view_means(
            model, loader, torch.device("cpu"), 3, 5, 8)
        self.assertEqual(tuple(sums.shape), (3, 8))
        self.assertEqual([float(c) for c in counts], [4.0, 2.0, 6.0])
        with torch.no_grad():
            z = model(images).detach().float().cpu()
            zf = model(torch.flip(images, dims=(3,))).detach().float().cpu()
        ref = (z[0] + z[1] + zf[0] + zf[1]).double()
        self.assertTrue(torch.allclose(sums[0], ref, atol=1e-4))
        # out-of-range labels are ignored, not counted
        loader2 = [(images, torch.tensor([5, 99, 6, 7, 7, 7]))]
        _, counts2 = EB.collect_val_two_view_means(
            model, loader2, torch.device("cpu"), 3, 5, 8)
        self.assertEqual([float(c) for c in counts2], [2.0, 2.0, 6.0])


class TestApplyEBPC(unittest.TestCase):
    def _setup(self, n_old=2, n_new=2, dim=8, seed=0):
        g = torch.Generator().manual_seed(seed)
        n = n_old + n_new
        means = torch.randn(n, dim, generator=g)
        covs = torch.eye(dim).unsqueeze(0).repeat(n, 1, 1) * 0.1
        return means, covs

    def test_exact_identity_when_gap_zero(self):
        means, covs = self._setup()
        m0 = means.clone()
        # val mean identical to train mean direction (different norm is fine)
        sums = torch.zeros(2, 8, dtype=torch.float64)
        counts = torch.zeros(2, dtype=torch.float64)
        for k in range(2):
            sums[k] = means[2 + k].double() * 7.0
            counts[k] = 7.0
        st = EB.apply_ebpc(means, covs, 2, 2, sums, counts, 1000.0, task=1)
        self.assertEqual(st["ebpc_tau_sq"], 0.0)
        self.assertEqual(st["ebpc_w_max"], 0.0)
        self.assertEqual(st["ebpc_applied"], 0)
        self.assertTrue(torch.allclose(means, m0, atol=0.0))

    def test_correction_moves_toward_heldout_and_preserves_norm(self):
        means, covs = self._setup(seed=5)
        m0 = means.clone()
        dim = 8
        # build held-out means rotated ~0.35 rad away from the train direction
        sums = torch.zeros(2, dim, dtype=torch.float64)
        counts = torch.full((2,), 100.0, dtype=torch.float64)
        for k in range(2):
            mu = means[2 + k]
            u = mu / mu.norm()
            perp = torch.zeros(dim)
            perp[0] = 1.0
            perp = perp - (perp @ u) * u
            perp = perp / perp.norm()
            m_val = math.cos(0.35) * u + math.sin(0.35) * perp
            sums[k] = (m_val * 3.0).double()
        st = EB.apply_ebpc(means, covs, 2, 2, sums, counts, 1000.0, task=1)
        self.assertEqual(st["ebpc_active"], 1.0)
        self.assertGreater(st["ebpc_gap_sq_max"], 0.1)
        self.assertGreater(st["ebpc_tau_sq"], 0.0)
        self.assertGreater(st["ebpc_w_max"], 0.5)
        self.assertEqual(st["ebpc_applied"], 1)
        self.assertEqual(st["ebpc_updated_classes"], 2.0)
        # old rows untouched
        self.assertTrue(torch.equal(means[:2], m0[:2]))
        # newborn norms preserved, direction moved toward the held-out direction
        for k in range(2):
            new = means[2 + k]
            self.assertAlmostEqual(float(new.norm()), float(m0[2 + k].norm()), places=5)
            cos_old = float((m0[2 + k] / m0[2 + k].norm()) @ (sums[k].float() / sums[k].float().norm()))
            cos_new = float((new / new.norm()) @ (sums[k].float() / sums[k].float().norm()))
            self.assertGreater(cos_new, cos_old)
        self.assertGreater(st["ebpc_angle_move_max"], 0.0)
        self.assertGreater(st["ebpc_cos_gain_sum"], 0.0)

    def test_scale_invariance(self):
        means, covs = self._setup(seed=7)
        dim = 8
        sums = torch.zeros(2, dim, dtype=torch.float64)
        counts = torch.full((2,), 100.0, dtype=torch.float64)
        for k in range(2):
            mu = means[2 + k]
            u = mu / mu.norm()
            perp = torch.zeros(dim)
            perp[1] = 1.0
            perp = perp - (perp @ u) * u
            perp = perp / perp.norm()
            sums[k] = ((math.cos(0.2) * u + math.sin(0.2) * perp) * 2.0).double()
        st_a = EB.apply_ebpc(means.clone(), covs.clone(), 2, 2, sums, counts, 1000.0)
        s = 5.0
        st_b = EB.apply_ebpc(means.clone() * s, covs.clone() * (s * s), 2, 2,
                             sums * s, counts, 1000.0)
        self.assertAlmostEqual(st_a["ebpc_w_max"], st_b["ebpc_w_max"], places=5)
        self.assertAlmostEqual(st_a["ebpc_tau_sq"], st_b["ebpc_tau_sq"], places=5)

    def test_fail_closed_on_degenerate_rows(self):
        means, covs = self._setup(seed=9)
        means[2] = torch.zeros(8)
        m0 = means.clone()
        sums = torch.zeros(2, 8, dtype=torch.float64)
        counts = torch.tensor([100.0, 100.0], dtype=torch.float64)
        sums[1] = means[3].double() * 2.0
        st = EB.apply_ebpc(means, covs, 2, 2, sums, counts, 1000.0)
        self.assertEqual(st["ebpc_fallback_classes"], 1.0)
        self.assertTrue(torch.equal(means[2], m0[2]))
        self.assertTrue(torch.equal(means[3], m0[3]))

    def test_missing_val_samples_is_noop(self):
        means, covs = self._setup(seed=10)
        m0 = means.clone()
        sums = torch.zeros(2, 8, dtype=torch.float64)
        counts = torch.zeros(2, dtype=torch.float64)
        st = EB.apply_ebpc(means, covs, 2, 2, sums, counts, 1000.0)
        self.assertEqual(st["ebpc_applied"], 0)
        self.assertTrue(torch.equal(means, m0))

    def test_telemetry_record(self):
        st = {"ebpc_active": 1.0, "ebpc_w_mean": 0.25}
        rec = EB.telemetry_record(st, task=4)
        self.assertEqual(rec["event"], "h6_c139_ebpc")
        self.assertEqual(rec["task"], 4)
        self.assertEqual(rec["ebpc_active"], 1.0)
        self.assertEqual(rec["ebpc_w_mean"], 0.25)


class TestWiring(unittest.TestCase):
    def test_bicyc_lebt_wiring_present(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c139_ebpc", src)
        self.assertIn("h6_c139_ebpc.collect_val_two_view_means", src)
        self.assertIn("h6_c139_ebpc.apply_ebpc", src)
        self.assertIn("h6_c139_ebpc.telemetry_record", src)


if __name__ == "__main__":
    unittest.main()
