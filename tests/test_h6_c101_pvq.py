"""C101 PVQ: pooled-view query readout contract tests (CPU only).

Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry and honours
      the GLIA_H6_PVQ=0 kill switch;
  V2  pooled_two_view_dist equals the exact parent quadratic form evaluated
      on the pooled raw query feature, in both normalised and unnormalised
      paths, and returns the exact TTFC score alongside;
  V3  the exact algebraic identity
      0.5(q(u+)+q(u-)) = q((u++u-)/2) + 0.25 (u+-u-)^T P (u+-u-)
      holds for the unnormalised quadratic form;
  V4  identical views make PVQ and TTFC bit-identical to the parent readout;
  V5  pooled_view_stats exact on constructed tensors (convention gap, chord);
  V6  changed-decision count/frac exact against manual argmin comparison;
  V7  eval integration through bicyc.Appr.eval: PVQ ON with the H6-AR config
      returns the manual pooled-distance accuracy and populates the PVQ
      counters; the TTFC accumulators stay populated; the kill switch restores
      the parent single-view accuracy; a flip-invariant model makes PVQ ==
      parent bit-identical;
  V8  source wiring: bicyc.Appr.eval gates on h6_c101_pvq.flag_enabled and
      calls pooled_two_view_dist; bicyc_lebt_apg emits the h6_c101_pvq record;
      glia61/config.py enables the flag on H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c101_pvq as PVQ  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _FlipSensitiveModel(nn.Module):
    """Deterministic model whose features change under horizontal flip."""

    def __init__(self, dim=6, img=8, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.w = nn.Parameter(torch.randn(dim, 3 * img * img, generator=g),
                              requires_grad=False)

    def forward(self, x):
        return x.reshape(x.shape[0], -1) @ self.w.t()


class _FlipInvariantModel(nn.Module):
    """Deterministic model invariant to horizontal flip (symmetric weights)."""

    def __init__(self, dim=4, img=8, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        w = torch.randn(dim, 3, img, img, generator=g)
        self.w = nn.Parameter(0.5 * (w + torch.flip(w, dims=(3,))),
                              requires_grad=False)

    def forward(self, x):
        return torch.einsum("bchw,dchw->bd", x, self.w)


def _parent_precision(dim, seed):
    g = torch.Generator().manual_seed(int(seed))
    a = torch.randn(dim, dim, generator=g)
    cov = a @ a.T / dim + 0.4 * torch.eye(dim)
    eye = torch.eye(dim)
    c = cov + 3.0 * torch.mean(torch.diagonal(cov)) * eye + 1e-8 * eye
    std = torch.sqrt(torch.diagonal(c) + 1e-12)
    c = c / (std.unsqueeze(1) * std.unsqueeze(0) + 1e-12)
    return torch.linalg.inv(c)


def _parent_dist(features, means, precs, normalize=True):
    if normalize:
        diff = (F.normalize(features, p=2, dim=-1).unsqueeze(1)
                - F.normalize(means, p=2, dim=-1).unsqueeze(0))
    else:
        diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ precs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)


class _DummyReadout:
    """Minimal carrier for bicyc.Appr.eval (bayes branch)."""

    def __init__(self, model, means, precs, normalize=True, hooks_cfg=None):
        self.device = torch.device("cpu")
        self.model = model
        self.means = means.detach().clone()
        self.covs_inverted = precs.detach().clone()
        self.classifier = "bayes"
        self.is_normalization = bool(normalize)
        self.classes_in_tasks = [int(means.shape[0])]
        self.task_offset = [0]

        class _H:
            pass
        self._h6_hooks = _H()
        self._h6_hooks.cfg = hooks_cfg


class TestC101PVQ(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(ar.use_pooled_view_query_readout))
        self.assertFalse(bool(H6InvariantConfig().use_pooled_view_query_readout))
        self.assertIsNone(candidate_h6_config("legacy"))
        # other registered variants keep the flag off
        for name in ("QMC-GC", "QMC-GC-C003", "C015"):
            self.assertFalse(bool(candidate_h6_config(name).use_pooled_view_query_readout))

    def test_flag_enabled_respects_env_override(self):
        cfg = candidate_h6_config("H6-AR")
        old = os.environ.pop("GLIA_H6_PVQ", None)
        try:
            self.assertTrue(PVQ.flag_enabled(cfg))
            self.assertFalse(PVQ.flag_enabled(None))
            self.assertFalse(PVQ.flag_enabled(H6InvariantConfig()))
            os.environ["GLIA_H6_PVQ"] = "0"
            self.assertFalse(PVQ.flag_enabled(cfg))
        finally:
            os.environ.pop("GLIA_H6_PVQ", None)
            if old is not None:
                os.environ["GLIA_H6_PVQ"] = old

    def test_pooled_two_view_dist_exact_normalised(self):
        g = torch.Generator().manual_seed(3)
        dim, n, nb = 6, 5, 7
        z_pos = torch.randn(nb, dim, generator=g)
        z_neg = torch.randn(nb, dim, generator=g)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 10 + c) for c in range(n)])
        d_pvq, d_ttfc, st = PVQ.pooled_two_view_dist(
            z_pos, z_neg, means, precs, True)
        ref_pool = _parent_dist(0.5 * (z_pos + z_neg), means, precs, normalize=True)
        ref_pos = _parent_dist(z_pos, means, precs, normalize=True)
        ref_neg = _parent_dist(z_neg, means, precs, normalize=True)
        self.assertTrue(bool(torch.allclose(d_pvq, ref_pool, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(d_ttfc, 0.5 * (ref_pos + ref_neg), atol=1e-6)))
        self.assertEqual(st["pvq_queries"], nb)
        self.assertGreater(st["pvq_pool_shift_mean"], 0.0)

    def test_pooled_two_view_dist_exact_unnormalised(self):
        g = torch.Generator().manual_seed(4)
        dim, n, nb = 5, 4, 6
        z_pos = torch.randn(nb, dim, generator=g)
        z_neg = torch.randn(nb, dim, generator=g)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 20 + c) for c in range(n)])
        d_pvq, d_ttfc, _ = PVQ.pooled_two_view_dist(
            z_pos, z_neg, means, precs, False)
        ref_pool = _parent_dist(0.5 * (z_pos + z_neg), means, precs, normalize=False)
        ref_pos = _parent_dist(z_pos, means, precs, normalize=False)
        ref_neg = _parent_dist(z_neg, means, precs, normalize=False)
        self.assertTrue(bool(torch.allclose(d_pvq, ref_pool, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(d_ttfc, 0.5 * (ref_pos + ref_neg), atol=1e-6)))

    def test_exact_chord_algebra(self):
        # 0.5(q(a)+q(b)) = q((a+b)/2) + 0.25 (a-b)^T P (a-b) for the quadratic
        # form without normalisation (linear terms cancel).
        g = torch.Generator().manual_seed(5)
        dim, n, nb = 6, 3, 8
        a = torch.randn(nb, dim, generator=g)
        b = torch.randn(nb, dim, generator=g)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 30 + c) for c in range(n)])
        d_pvq, d_ttfc, _ = PVQ.pooled_two_view_dist(a, b, means, precs, False)
        delta = a - b
        chord = torch.einsum("bd,cde,be->bc", delta, precs, delta)
        self.assertTrue(bool(torch.allclose(d_ttfc, d_pvq + 0.25 * chord, atol=1e-5)))

    def test_identical_views_reduce_to_parent(self):
        g = torch.Generator().manual_seed(6)
        dim, n, nb = 6, 5, 9
        z = torch.randn(nb, dim, generator=g)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 40 + c) for c in range(n)])
        d_pvq, d_ttfc, st = PVQ.pooled_two_view_dist(z, z.clone(), means, precs, True)
        ref = _parent_dist(z, means, precs, normalize=True)
        self.assertTrue(bool(torch.equal(torch.argmin(d_pvq, dim=1),
                                         torch.argmin(ref, dim=1))))
        self.assertTrue(bool(torch.allclose(d_pvq, ref, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(d_ttfc, ref, atol=1e-6)))
        self.assertAlmostEqual(st["pvq_pool_shift_mean"], 0.0, places=6)
        self.assertEqual(st["pvq_changed_count"], 0.0)

    def test_pooled_view_stats_exact(self):
        # uneven view norms make averaging-then-normalising differ from
        # normalising-then-averaging (nonzero convention gap)
        c = 2 ** 0.5 / 2.0
        z_pos = torch.tensor([[1.0, 0.0], [2.0, 0.0]])
        z_neg = torch.tensor([[3.0 * c, 3.0 * c], [4.0 * c, 4.0 * c]])
        z_pool = 0.5 * (z_pos + z_neg)
        st = PVQ.pooled_view_stats(z_pos, z_neg, z_pool)
        self.assertEqual(st["pvq_queries"], 2)
        ua = F.normalize(z_pos, p=2, dim=1)
        ub = F.normalize(z_neg, p=2, dim=1)
        up = F.normalize(z_pool, p=2, dim=1)
        self.assertAlmostEqual(st["pvq_flip_dist_mean"],
                               float((ua - ub).norm(dim=1).mean()), places=5)
        self.assertAlmostEqual(st["pvq_pool_shift_mean"],
                               float((up - 0.5 * (ua + ub)).norm(dim=1).mean()), places=5)
        self.assertGreater(st["pvq_pool_shift_mean"], 0.0)
        empty = PVQ.pooled_view_stats(None, None, None)
        self.assertEqual(empty["pvq_queries"], 0)

    def test_changed_decision_count_exact(self):
        g = torch.Generator().manual_seed(7)
        dim, n, nb = 4, 3, 10
        z_pos = torch.randn(nb, dim, generator=g)
        z_neg = torch.randn(nb, dim, generator=g)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 50 + c) for c in range(n)])
        d_pvq, d_ttfc, st = PVQ.pooled_two_view_dist(
            z_pos, z_neg, means, precs, True)
        changed = (torch.argmin(d_pvq, dim=1) != torch.argmin(d_ttfc, dim=1))
        self.assertEqual(st["pvq_changed_count"], float(changed.sum()))
        self.assertAlmostEqual(st["pvq_changed_frac"], float(changed.float().mean()), places=7)

    def _loader(self, n_images=12, img=8, seed=7):
        g = torch.Generator().manual_seed(seed)
        images = torch.randn(n_images, 3, img, img, generator=g)
        targets = torch.arange(n_images) % 4
        return [(images, targets)]

    def test_eval_integration_pooled_readout(self):
        try:
            import torchmetrics  # noqa: F401
        except ModuleNotFoundError:
            self.skipTest("torchmetrics unavailable in this environment")
        from approach import bicyc as bicyc_mod
        dim, n = 6, 4
        model = _FlipSensitiveModel(dim=dim, img=8, seed=11)
        g = torch.Generator().manual_seed(12)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 60 + c) for c in range(n)])
        loader = self._loader()
        images, targets = loader[0]

        z_pos = model(images)
        z_neg = model(torch.flip(images, dims=(3,)))
        d_pos = _parent_dist(z_pos, means, precs, normalize=True)
        d_pool = _parent_dist(0.5 * (z_pos + z_neg), means, precs, normalize=True)
        d_two = 0.5 * (d_pos + _parent_dist(z_neg, means, precs, normalize=True))
        exp_parent = float((torch.argmin(d_pos, dim=1) == targets).float().mean())
        exp_pool = float((torch.argmin(d_pool, dim=1) == targets).float().mean())
        self.assertFalse(bool(torch.allclose(d_pool, d_two)))

        # base config: PVQ off, TTFC off -> parent single-view readout
        dummy = _DummyReadout(model, means, precs, normalize=True,
                              hooks_cfg=H6InvariantConfig())
        _, _, acc_off = bicyc_mod.Appr.eval(dummy, 0, loader)
        self.assertAlmostEqual(float(acc_off), exp_parent, places=6)

        # H6-AR config carries both TTFC and PVQ; PVQ takes precedence
        dummy_pvq = _DummyReadout(model, means, precs, normalize=True,
                                  hooks_cfg=candidate_h6_config("H6-AR"))
        _, _, acc_pvq = bicyc_mod.Appr.eval(dummy_pvq, 0, loader)
        self.assertAlmostEqual(float(acc_pvq), exp_pool, places=6)
        self.assertGreaterEqual(float(getattr(dummy_pvq, "_pvq_eval_queries", 0.0)),
                                float(images.shape[0]))
        self.assertGreaterEqual(float(getattr(dummy_pvq, "_pvq_eval_changed", 0.0)), 0.0)
        # C074 TTFC accumulators remain populated for the existing telemetry
        self.assertGreaterEqual(float(getattr(dummy_pvq, "_ttfc_eval_queries", 0.0)),
                                float(images.shape[0]))

        # kill switch -> parent single-view path even with the H6-AR config
        old = os.environ.pop("GLIA_H6_TTFC", None)  # keep TTFC default (on but bypassed)
        os.environ["GLIA_H6_PVQ"] = "0"
        try:
            dummy_kill = _DummyReadout(model, means, precs, normalize=True,
                                       hooks_cfg=candidate_h6_config("H6-AR"))
            _, _, acc_kill = bicyc_mod.Appr.eval(dummy_kill, 0, loader)
            # with PVQ disabled in H6-AR, TTFC is still enabled -> two-view avg
            exp_two = float((torch.argmin(d_two, dim=1) == targets).float().mean())
            self.assertAlmostEqual(float(acc_kill), exp_two, places=6)
            self.assertEqual(float(getattr(dummy_kill, "_pvq_eval_queries", 0.0)), 0.0)
        finally:
            os.environ.pop("GLIA_H6_PVQ", None)
            if old is not None:
                os.environ["GLIA_H6_TTFC"] = old

    def test_eval_integration_flip_invariant_identity(self):
        try:
            import torchmetrics  # noqa: F401
        except ModuleNotFoundError:
            self.skipTest("torchmetrics unavailable in this environment")
        from approach import bicyc as bicyc_mod
        dim, n = 4, 4
        model = _FlipInvariantModel(dim=dim, img=8, seed=21)
        g = torch.Generator().manual_seed(22)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 70 + c) for c in range(n)])
        loader = self._loader(seed=23)
        d1 = _DummyReadout(model, means, precs, normalize=True,
                           hooks_cfg=H6InvariantConfig())
        d2 = _DummyReadout(model, means, precs, normalize=True,
                           hooks_cfg=candidate_h6_config("H6-AR"))
        _, _, a1 = bicyc_mod.Appr.eval(d1, 0, loader)
        _, _, a2 = bicyc_mod.Appr.eval(d2, 0, loader)
        self.assertAlmostEqual(float(a1), float(a2), places=7)
        self.assertAlmostEqual(float(getattr(d2, "_pvq_eval_changed", 0.0)), 0.0, places=6)

    def test_source_wiring(self):
        src = (ROOT / "src" / "approach")
        bicyc_txt = (src / "bicyc.py").read_text(encoding="utf-8")
        self.assertIn("from . import h6_c101_pvq", bicyc_txt)
        self.assertIn("h6_c101_pvq.flag_enabled(_ttfc_cfg)", bicyc_txt)
        self.assertIn("h6_c101_pvq.pooled_two_view_dist", bicyc_txt)
        apg_txt = (src / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c101_pvq", apg_txt)
        self.assertIn('"event": "h6_c101_pvq"', apg_txt)
        cfg_txt = (src / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertEqual(cfg_txt.count("use_pooled_view_query_readout=True"), 1)
        ops_txt = (src / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_pooled_view_query_readout: bool = False", ops_txt)


if __name__ == "__main__":
    unittest.main()
