"""C114 PVT: pooled-view consistent training contract tests (CPU only).

Covers:
  V1  the flag exists only on the H6-AR / H6-AR-PVT entries, is off by default
      and honours the GLIA_H6_PVT=0 kill switch; registry alias is exact;
  V2  pool_features returns the exact two-view mean and splits the gradient
      equally (0.5 each) to both views; identical views reduce to the parent;
  V3  pooled_view_stats exact on constructed tensors (chord, pool shift,
      norm ratio, view cosine);
  V4  pooled_old_features equals 0.5 (f_old(x) + f_old(flip x)), is detached
      and its counters are exact; a flip-invariant teacher reduces to parent;
  V5  fail-closed on non-finite / shape-mismatched view features;
  V6  Appr._pvt_pool_features integration: pooled tensor, gradient split,
      activation counters and the h6_c114_pvt telemetry record;
  V7  fail-closed integration: a raising model leaves the input feature
      untouched, records pvt_fail_closed and deactivates the old-teacher pool;
  V8  accumulate exactness across batch and old-teacher calls;
  V9  source wiring: train_backbone pools before routing, bicyc.py and
      bicyc_lebt.py pool the old teacher under the same flag, config enables
      the flag on H6-AR only.
"""
import os
import sys
import unittest
from dataclasses import asdict
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c114_pvt as PVT  # noqa: E402
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.bicyc_apg import Appr as APGAppr  # noqa: E402


class _FlipSensitiveModel(nn.Module):
    """Deterministic linear feature model whose output changes under flip."""

    def __init__(self, dim=6, img=8, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.w = nn.Parameter(0.1 * torch.randn(dim, 3 * img * img, generator=g))

    def forward(self, x):
        return x.reshape(x.shape[0], -1) @ self.w.t()


class _FlipInvariantModel(nn.Module):
    """Deterministic model exactly invariant to horizontal flip."""

    def __init__(self, dim=4, img=8, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        w = torch.randn(dim, 3, img, img, generator=g)
        self.w = nn.Parameter(0.5 * (w + torch.flip(w, dims=(3,))))

    def forward(self, x):
        return torch.einsum("bchw,dchw->bd", x, self.w)


class _RaisingModel(nn.Module):
    def __init__(self, ok_first=True):
        super().__init__()
        self.ok_first = ok_first
        self.calls = 0

    def forward(self, x):
        self.calls += 1
        if self.ok_first and self.calls == 1:
            return torch.zeros((x.shape[0], 4))
        raise FloatingPointError("injected flip failure")


class _FakeTrainer:
    def __init__(self, model, cfg):
        self.model = model
        self._h6_cfg = cfg
        self._pvt_acc = {"task": 0, "batches": 0, "active": 0, "fail": 0, "sums": {}}
        self._pvt_batch_active = False
        self.records = []

    def _apg_emit(self, rec):
        self.records.append(dict(rec))


def _images(bsz=6, img=8, seed=3):
    g = torch.Generator().manual_seed(seed)
    return torch.randn(bsz, 3, img, img, generator=g)


class TestC114PVT(unittest.TestCase):
    def test_flag_config_and_kill_switch(self):
        ar = candidate_h6_config("H6-AR")
        alias = candidate_h6_config("H6-AR-PVT")
        self.assertTrue(bool(ar.use_pooled_view_query_readout))
        self.assertTrue(bool(ar.use_pooled_view_consistent_training))
        self.assertEqual(asdict(ar), asdict(alias))
        self.assertIn("H6-AR-PVT", candidate_h6_config_ids())
        base = H6InvariantConfig()
        self.assertFalse(bool(base.use_pooled_view_query_readout))
        self.assertFalse(bool(base.use_pooled_view_consistent_training))
        self.assertFalse(PVT.flag_enabled(None))
        self.assertFalse(PVT.flag_enabled(base))
        self.assertTrue(PVT.flag_enabled(ar))
        old = os.environ.get("GLIA_H6_PVT")
        os.environ["GLIA_H6_PVT"] = "0"
        try:
            self.assertFalse(PVT.flag_enabled(ar))
            fake = _FakeTrainer(_FlipSensitiveModel(), ar)
            self.assertFalse(bool(APGAppr._pvt_enabled(fake)))
        finally:
            if old is None:
                os.environ.pop("GLIA_H6_PVT", None)
            else:
                os.environ["GLIA_H6_PVT"] = old
        # pgq registry maps the alias to the same quadrature closure mode
        from approach.pgq_state import VARIANT_TO_MODE
        self.assertEqual(VARIANT_TO_MODE.get("H6-AR-PVT"), "qmc_gaussian_closure")

    def test_pool_features_exact_mean_and_gradient_split(self):
        g = torch.Generator().manual_seed(5)
        a = torch.randn(7, 6, generator=g, requires_grad=True)
        b = torch.randn(7, 6, generator=g, requires_grad=True)
        pooled, stats = PVT.pool_features(a, b)
        self.assertTrue(torch.equal(pooled, 0.5 * (a + b)))
        self.assertEqual(set(stats.keys()),
                         {"pvt_view_chord_mean", "pvt_pool_shift_mean",
                          "pvt_pool_norm_ratio_mean", "pvt_view_cosine_mean",
                          "pvt_queries"})
        w = torch.randn(7, 6, generator=g)
        loss = (pooled * w).sum()
        ga, gb = torch.autograd.grad(loss, [a, b])
        self.assertTrue(torch.allclose(ga, 0.5 * w, atol=1e-7))
        self.assertTrue(torch.allclose(gb, 0.5 * w, atol=1e-7))
        # identical views: pooled == view, chord/shift zero
        p2, s2 = PVT.pool_features(a.detach(), a.detach())
        self.assertTrue(torch.equal(p2, a.detach()))
        self.assertAlmostEqual(s2["pvt_view_chord_mean"], 0.0, places=7)
        self.assertAlmostEqual(s2["pvt_pool_shift_mean"], 0.0, places=7)
        self.assertAlmostEqual(s2["pvt_view_cosine_mean"], 1.0, places=6)
        self.assertAlmostEqual(s2["pvt_pool_norm_ratio_mean"], 1.0, places=6)

    def test_pooled_view_stats_analytic(self):
        a = torch.tensor([[3.0, 0.0], [0.0, 2.0]])
        b = torch.tensor([[0.0, 3.0], [0.0, -2.0]])
        p = 0.5 * (a + b)
        st = PVT.pooled_view_stats(a, b, p)
        ua = F.normalize(a, p=2, dim=1)
        ub = F.normalize(b, p=2, dim=1)
        up = F.normalize(p, p=2, dim=1)
        exp_chord = float((ua - ub).norm(dim=1).mean())
        exp_shift = float((up - 0.5 * (ua + ub)).norm(dim=1).mean())
        exp_ratio = float((p.norm(dim=1) / (0.5 * (a.norm(dim=1) + b.norm(dim=1)))).mean())
        exp_cos = float((ua * ub).sum(dim=1).mean())
        self.assertAlmostEqual(st["pvt_view_chord_mean"], exp_chord, places=6)
        self.assertAlmostEqual(st["pvt_pool_shift_mean"], exp_shift, places=6)
        self.assertAlmostEqual(st["pvt_pool_norm_ratio_mean"], exp_ratio, places=6)
        self.assertAlmostEqual(st["pvt_view_cosine_mean"], exp_cos, places=6)
        self.assertEqual(st["pvt_queries"], 2.0)
        self.assertGreater(st["pvt_view_chord_mean"], 0.0)
        self.assertGreater(st["pvt_pool_shift_mean"], 0.0)

    def test_pooled_old_features_exact_and_detached(self):
        model = _FlipSensitiveModel(dim=6, img=8, seed=7)
        images = _images(5, 8, seed=8)
        z_single = model(images).detach()
        z_pool, st = PVT.pooled_old_features(z_single, model, images)
        exp = 0.5 * (model(images) + model(torch.flip(images, dims=(3,)))).detach()
        self.assertTrue(torch.allclose(z_pool, exp, atol=1e-7))
        self.assertFalse(bool(z_pool.requires_grad))
        self.assertEqual(st["pvt_old_calls"], 1.0)
        ua = F.normalize(z_single, p=2, dim=1)
        ub = F.normalize(model(torch.flip(images, dims=(3,))).detach(), p=2, dim=1)
        exp_delta = float(((z_pool - z_single).norm(dim=1)
                           / z_single.norm(dim=1).clamp_min(1e-12)).mean())
        self.assertAlmostEqual(st["pvt_old_pool_delta_mean"], exp_delta, places=6)
        self.assertAlmostEqual(st["pvt_old_view_chord_mean"],
                               float((ua - ub).norm(dim=1).mean()), places=6)
        self.assertGreater(st["pvt_old_view_chord_mean"], 0.0)
        # flip-invariant teacher reduces to the single-view teacher exactly
        inv = _FlipInvariantModel(dim=4, img=8, seed=9)
        imgs2 = _images(5, 8, seed=10)
        z2 = inv(imgs2).detach()
        p2, s2 = PVT.pooled_old_features(z2, inv, imgs2)
        self.assertTrue(torch.allclose(p2, z2, atol=1e-6))
        self.assertAlmostEqual(s2["pvt_old_pool_delta_mean"], 0.0, places=6)
        self.assertAlmostEqual(s2["pvt_old_view_chord_mean"], 0.0, places=6)

    def test_fail_closed_on_bad_inputs(self):
        ok = torch.zeros(3, 4)
        bad = ok.clone()
        bad[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            PVT.pool_features(bad, ok)
        with self.assertRaises(ValueError):
            PVT.pool_features(torch.zeros(3, 4), torch.zeros(4, 4))
        with self.assertRaises(ValueError):
            PVT.pooled_old_features(torch.zeros(3, 4), None, _images(3, 8))
        with self.assertRaises(FloatingPointError):
            PVT.pooled_old_features(torch.zeros(1, 4), _RaisingModel(ok_first=False),
                                    _images(1, 8))

    def test_pvt_pool_features_integration(self):
        ar = candidate_h6_config("H6-AR")
        model = _FlipSensitiveModel(dim=6, img=8, seed=11)
        images = _images(6, 8, seed=12)
        features = model(images)
        fake = _FakeTrainer(model, ar)
        pooled = APGAppr._pvt_pool_features(fake, images, features, 0, 0, 0, 4)
        exp = 0.5 * (model(images) + model(torch.flip(images, dims=(3,))))
        self.assertTrue(torch.allclose(pooled, exp, atol=1e-6))
        self.assertTrue(bool(pooled.requires_grad))
        self.assertTrue(bool(fake._pvt_batch_active))
        # equal gradient split to the two views through the Appr hook
        w = torch.ones_like(pooled)
        g = torch.autograd.grad((pooled * w).sum(), model.w)[0]
        g1 = torch.autograd.grad((model(images) * w).sum() * 0.5, model.w)[0]
        g2 = torch.autograd.grad(
            (model(torch.flip(images, dims=(3,))) * w).sum() * 0.5, model.w)[0]
        self.assertTrue(torch.allclose(g, g1 + g2, atol=1e-7))
        self.assertEqual(fake._pvt_acc["batches"], 1)
        self.assertEqual(fake._pvt_acc["active"], 1)
        self.assertEqual(fake._pvt_acc["fail"], 0)
        self.assertGreater(fake._pvt_acc["sums"]["pvt_view_chord_mean"], 0.0)
        self.assertEqual(len(fake.records), 1)
        rec = fake.records[0]
        self.assertEqual(rec["event"], "h6_c114_pvt")
        self.assertEqual(rec["phase"], "batch")
        self.assertEqual(rec["pvt_active"], 1.0)
        self.assertEqual(rec["task"], 0)
        self.assertGreater(rec["pvt_view_chord_mean"], 0.0)
        self.assertGreater(rec["pvt_pool_shift_mean"], 0.0)

    def test_pvt_pool_features_fail_closed(self):
        ar = candidate_h6_config("H6-AR")
        fake = _FakeTrainer(_RaisingModel(ok_first=False), ar)
        images = _images(4, 8, seed=13)
        features = torch.zeros(4, 4, requires_grad=True)
        out = APGAppr._pvt_pool_features(fake, images, features, 0, 0, 0, 1)
        self.assertIs(out, features)
        self.assertFalse(bool(fake._pvt_batch_active))
        self.assertEqual(fake._pvt_acc["batches"], 1)
        self.assertEqual(fake._pvt_acc["active"], 0)
        self.assertEqual(fake._pvt_acc["fail"], 1)
        self.assertEqual(fake.records, [])

    def test_accumulate_exactness(self):
        owner = _FakeTrainer(None, None)
        b1 = {"pvt_batch": 0.0, "pvt_epoch": 0.0, "pvt_batch_size": 8.0,
              "pvt_active": 1.0, "pvt_fail_closed": 0.0,
              "pvt_view_chord_mean": 0.5, "pvt_pool_shift_mean": 0.1}
        b2 = {"pvt_batch": 1.0, "pvt_epoch": 0.0, "pvt_batch_size": 8.0,
              "pvt_active": 0.0, "pvt_fail_closed": 0.0,
              "pvt_view_chord_mean": 0.0, "pvt_pool_shift_mean": 0.0}
        old = {"pvt_old_view_chord_mean": 0.4, "pvt_old_pool_delta_mean": 0.2,
               "pvt_old_calls": 1.0}
        PVT.accumulate(owner, b1)
        PVT.accumulate(owner, b2)
        PVT.accumulate(owner, old)
        acc = owner._pvt_acc
        self.assertEqual(acc["batches"], 2)
        self.assertEqual(acc["active"], 1)
        self.assertEqual(acc["fail"], 0)
        self.assertAlmostEqual(acc["sums"]["pvt_view_chord_mean"], 0.5)
        self.assertAlmostEqual(acc["sums"]["pvt_old_view_chord_mean"], 0.4)
        self.assertAlmostEqual(acc["sums"]["pvt_old_calls"], 1.0)

    def test_source_wiring(self):
        src = ROOT / "src" / "approach"
        apg_txt = (src / "bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c114_pvt", apg_txt)
        self.assertIn("_pvt_enabled", apg_txt)
        self.assertIn("_pvt_pool_features(", apg_txt)
        self.assertIn('"event": "h6_c114_pvt"', apg_txt)
        # pooling happens before APG routing and before the early-epoch detach
        i_pool = apg_txt.index("features = self._pvt_pool_features")
        i_route = apg_txt.index("self._route_features(features, t, P_np)")
        self.assertLess(i_pool, i_route)
        bicyc_txt = (src / "bicyc.py").read_text(encoding="utf-8")
        self.assertIn("from . import h6_c114_pvt", bicyc_txt)
        self.assertIn("h6_c114_pvt.pooled_old_features", bicyc_txt)
        lebt_txt = (src / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("h6_c114_pvt.pooled_old_features", lebt_txt)
        cfg_txt = (src / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertEqual(cfg_txt.count("use_pooled_view_consistent_training=True"), 1)
        self.assertIn('table["H6-AR-PVT"] = dict(table["H6-AR"])', cfg_txt)
        ops_txt = (src / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_pooled_view_consistent_training: bool = False", ops_txt)
        pgq_txt = (src / "pgq_state.py").read_text(encoding="utf-8")
        self.assertIn('"H6-AR-PVT": "qmc_gaussian_closure"', pgq_txt)
        runner_txt = (ROOT / "fsccl74" / "run_h6_reset.py").read_text(encoding="utf-8")
        self.assertIn('"H6-AR-PVT"', runner_txt)


if __name__ == "__main__":
    unittest.main()
