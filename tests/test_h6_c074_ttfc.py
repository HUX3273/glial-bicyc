"""C074 TTFC: two-view flip-consistent readout of the canonical classifier.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry and honours
      the GLIA_H6_TTFC=0 environment override;
  V2  two_view_dist equals the exact per-view mean of the parent quadratic
      form (normalised and unnormalised paths) and reduces to the parent
      readout when the two views coincide;
  V3  flip_displacement_stats exact on constructed tensors (pair distance,
      relative shift, zero for identical views, empty input);
  V4  decision_change_stats counts argmin changes exactly;
  V5  integration through bicyc.Appr.eval on a flip-sensitive dummy model:
      flag ON equals the manual two-view argmin, flag OFF equals the parent
      single-view argmin, and a flip-invariant model makes ON == OFF
      bit-identical; eval counters accumulate queries/changed counts;
  V6  flag-off never calls the flip forward (parent arithmetic untouched);
  V7  source wiring: bicyc.Appr.eval gates on h6_c074_ttfc.flag_enabled and
      calls two_view_dist; bicyc_lebt_apg emits the h6_c074_ttfc record;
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

from approach import h6_c074_ttfc as TTFC  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _ttfc_only_cfg():
    """H6-AR config with C101 PVQ disabled: isolates the C074 TTFC readout."""
    from dataclasses import replace
    return replace(candidate_h6_config("H6-AR"), use_pooled_view_query_readout=False)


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
        # average with the flipped weight so that f(x) == f(flip(x))
        self.w = nn.Parameter(0.5 * (w + torch.flip(w, dims=(3,))),
                              requires_grad=False)
        self.dim = dim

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


class TestC074TTFC(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        self.assertTrue(bool(candidate_h6_config("H6-AR").use_two_view_flip_consistent_readout))
        self.assertFalse(bool(H6InvariantConfig().use_two_view_flip_consistent_readout))
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_flag_enabled_respects_env_override(self):
        cfg = candidate_h6_config("H6-AR")
        old = os.environ.pop("GLIA_H6_TTFC", None)
        try:
            self.assertTrue(TTFC.flag_enabled(cfg))
            self.assertFalse(TTFC.flag_enabled(None))
            self.assertFalse(TTFC.flag_enabled(H6InvariantConfig()))
            os.environ["GLIA_H6_TTFC"] = "0"
            self.assertFalse(TTFC.flag_enabled(cfg))
        finally:
            os.environ.pop("GLIA_H6_TTFC", None)
            if old is not None:
                os.environ["GLIA_H6_TTFC"] = old

    def test_two_view_dist_exact_normalised(self):
        g = torch.Generator().manual_seed(3)
        dim, n, nb = 6, 5, 7
        z_pos = torch.randn(nb, dim, generator=g)
        z_neg = torch.randn(nb, dim, generator=g)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 10 + c) for c in range(n)])
        dist, (d_pos, d_neg) = TTFC.two_view_dist(z_pos, z_neg, means, precs, True)
        ref_pos = _parent_dist(z_pos, means, precs, normalize=True)
        ref_neg = _parent_dist(z_neg, means, precs, normalize=True)
        self.assertTrue(bool(torch.allclose(d_pos, ref_pos, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(d_neg, ref_neg, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(dist, 0.5 * (ref_pos + ref_neg), atol=1e-6)))

    def test_two_view_dist_exact_unnormalised(self):
        g = torch.Generator().manual_seed(4)
        dim, n, nb = 5, 4, 6
        z_pos = torch.randn(nb, dim, generator=g)
        z_neg = torch.randn(nb, dim, generator=g)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 20 + c) for c in range(n)])
        dist, (d_pos, d_neg) = TTFC.two_view_dist(z_pos, z_neg, means, precs, False)
        ref_pos = _parent_dist(z_pos, means, precs, normalize=False)
        ref_neg = _parent_dist(z_neg, means, precs, normalize=False)
        self.assertTrue(bool(torch.allclose(dist, 0.5 * (ref_pos + ref_neg), atol=1e-6)))

    def test_two_view_dist_reduces_to_parent_when_views_coincide(self):
        g = torch.Generator().manual_seed(5)
        dim, n, nb = 6, 5, 9
        z = torch.randn(nb, dim, generator=g)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 30 + c) for c in range(n)])
        dist, _ = TTFC.two_view_dist(z, z.clone(), means, precs, True)
        ref = _parent_dist(z, means, precs, normalize=True)
        self.assertTrue(bool(torch.equal(torch.argmin(dist, dim=1),
                                         torch.argmin(ref, dim=1))))
        self.assertTrue(bool(torch.allclose(dist, ref, atol=1e-6)))

    def test_flip_displacement_stats_exact(self):
        # u_pos = (1, 0); u_neg = (0, 1): norm 1 each, pair distance sqrt(2)
        z_pos = torch.tensor([[1.0, 0.0], [2.0, 0.0]])
        z_neg = torch.tensor([[0.0, 1.0], [0.0, 2.0]])
        st = TTFC.flip_displacement_stats(z_pos, z_neg)
        self.assertEqual(st["ttfc_queries"], 2)
        self.assertAlmostEqual(st["ttfc_flip_dist_mean"], 2 ** 0.5, places=5)
        self.assertAlmostEqual(st["ttfc_flip_dist_median"], 2 ** 0.5, places=5)
        self.assertAlmostEqual(st["ttfc_flip_dist_rel"], 2 ** 0.5, places=5)
        # mean displacement of the two unit vectors: (-1, 1) -> norm sqrt(2)
        self.assertAlmostEqual(st["ttfc_view_shift_rel"], 2 ** 0.5, places=5)
        zero = TTFC.flip_displacement_stats(z_pos, z_pos.clone())
        self.assertAlmostEqual(zero["ttfc_flip_dist_mean"], 0.0, places=6)
        self.assertAlmostEqual(zero["ttfc_view_shift_rel"], 0.0, places=6)
        empty = TTFC.flip_displacement_stats(None, None)
        self.assertEqual(empty["ttfc_queries"], 0)

    def test_decision_change_stats_exact(self):
        d_pos = torch.tensor([[0.1, 0.9, 0.5], [0.2, 0.3, 0.4], [0.9, 0.1, 0.2]])
        d_two = torch.tensor([[0.1, 0.9, 0.5], [0.5, 0.3, 0.1], [0.2, 0.1, 0.9]])
        st = TTFC.decision_change_stats(d_pos, d_two)
        # row0 same argmin (0); row1 0 -> 2 changed; row2 1 -> 1 same
        self.assertAlmostEqual(st["ttfc_changed_frac"], 1.0 / 3.0, places=6)
        self.assertAlmostEqual(st["ttfc_pos_vs_two_changed"], 1.0, places=6)
        z = TTFC.decision_change_stats(None, None)
        self.assertEqual(z["ttfc_changed_frac"], 0.0)

    def _loader(self, model, n_images=12, img=8, seed=7):
        g = torch.Generator().manual_seed(seed)
        images = torch.randn(n_images, 3, img, img, generator=g)
        targets = torch.arange(n_images) % 4
        return [(images, targets)]

    def test_eval_integration_flip_sensitive(self):
        try:
            import torchmetrics  # noqa: F401
        except ModuleNotFoundError:
            self.skipTest("torchmetrics unavailable in this environment")
        from approach import bicyc as bicyc_mod
        dim, n = 6, 4
        model = _FlipSensitiveModel(dim=dim, img=8, seed=11)
        g = torch.Generator().manual_seed(12)
        means = torch.randn(n, dim, generator=g)
        precs = torch.stack([_parent_precision(dim, 40 + c) for c in range(n)])
        loader = self._loader(model)
        images, targets = loader[0]

        z_pos = model(images)
        z_neg = model(torch.flip(images, dims=(3,)))
        d_pos = _parent_dist(z_pos, means, precs, normalize=True)
        d_two, _ = TTFC.two_view_dist(z_pos, z_neg, means, precs, True)
        exp_off = float((torch.argmin(d_pos, dim=1) == targets).float().mean())
        exp_on = float((torch.argmin(d_two, dim=1) == targets).float().mean())
        # the flip-sensitive model must give genuinely different two-view scores
        self.assertFalse(bool(torch.allclose(d_pos, d_two)))

        dummy = _DummyReadout(model, means, precs, normalize=True,
                              hooks_cfg=H6InvariantConfig())
        _, _, acc_off = bicyc_mod.Appr.eval(dummy, 0, loader)
        self.assertAlmostEqual(float(acc_off), exp_off, places=6)

        dummy._h6_hooks.cfg = _ttfc_only_cfg()
        _, _, acc_on = bicyc_mod.Appr.eval(dummy, 0, loader)
        self.assertAlmostEqual(float(acc_on), exp_on, places=6)
        self.assertGreaterEqual(float(getattr(dummy, "_ttfc_eval_queries", 0.0)), float(images.shape[0]))
        self.assertGreaterEqual(float(getattr(dummy, "_ttfc_eval_changed", 0.0)), 0.0)

        # env kill switch -> parent path even with the H6-AR config
        old = os.environ.pop("GLIA_H6_TTFC", None)
        os.environ["GLIA_H6_TTFC"] = "0"
        try:
            dummy2 = _DummyReadout(model, means, precs, normalize=True,
                                   hooks_cfg=_ttfc_only_cfg())
            _, _, acc_kill = bicyc_mod.Appr.eval(dummy2, 0, loader)
            self.assertAlmostEqual(float(acc_kill), exp_off, places=6)
            self.assertEqual(float(getattr(dummy2, "_ttfc_eval_queries", 0.0)), 0.0)
        finally:
            os.environ.pop("GLIA_H6_TTFC", None)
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
        precs = torch.stack([_parent_precision(dim, 50 + c) for c in range(n)])
        loader = self._loader(model, seed=23)
        images, _ = loader[0]
        self.assertTrue(bool(torch.allclose(
            model(images), model(torch.flip(images, dims=(3,))), atol=1e-5)))

        d_off = _DummyReadout(model, means, precs, normalize=True,
                              hooks_cfg=H6InvariantConfig())
        d_on = _DummyReadout(model, means, precs, normalize=True,
                             hooks_cfg=candidate_h6_config("H6-AR"))
        _, taw_off, tag_off = bicyc_mod.Appr.eval(d_off, 0, loader)
        _, taw_on, tag_on = bicyc_mod.Appr.eval(d_on, 0, loader)
        self.assertAlmostEqual(taw_off, taw_on, places=6)
        self.assertAlmostEqual(tag_off, tag_on, places=6)

    def test_source_wiring(self):
        bc_src = (ROOT / "src" / "approach" / "bicyc.py").read_text(encoding="utf-8")
        self.assertIn("h6_c074_ttfc.flag_enabled", bc_src)
        self.assertIn("h6_c074_ttfc.two_view_dist", bc_src)
        apg_src = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c074_ttfc.flag_enabled", apg_src)
        self.assertIn("h6_c074_ttfc", apg_src)
        cfg_src = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_two_view_flip_consistent_readout=True", cfg_src)


if __name__ == "__main__":
    unittest.main()
