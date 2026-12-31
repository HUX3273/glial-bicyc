"""C132 VSP: held-out validation-split estimation of newborn prototypes.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_validation_split_prototypes),
      honours GLIA_H6_VSP=0, default/None/legacy are False;
  T2  replace_newborn_prototypes: the last n_new rows of means / covs /
      covs_raw are replaced by the two-view pooled statistics of the *val*
      split (computed against an independent reference forward), the old rows
      are untouched, shrink_cov / diag processing matches the parent, and the
      result is deterministic and RNG-free (torch RNG state unchanged);
  T3  telemetry record: vsp_active/vsp_classes/vsp_samples/vsp_fallback and
      gap statistics are numeric, gap_cos == cos(train_proto, val_proto),
      noise_cos from the paired split-half val means;
  T4  fail-closed fallbacks: missing val images/labels or < 2 val images for a
      class leave the parent training-split prototype in place;
  T5  source wiring: flag, H6-AR config entry, create_distributions hook
      before the PGQ birth block, event name.
"""
import os
import sys
import unittest
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c132_vsp as V  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _TinyNet(nn.Module):
    """Asymmetric tiny conv net so f(x) and f(flip x) differ."""

    def __init__(self, S=8, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.conv = nn.Conv2d(3, 4, 3, padding=1)
        with torch.no_grad():
            self.conv.weight.copy_(torch.randn(self.conv.weight.shape, generator=g) * 0.3)
            self.conv.bias.copy_(torch.randn(self.conv.bias.shape, generator=g) * 0.1)
        self.fc = nn.Linear(4 * 8 * 8, S)
        with torch.no_grad():
            self.fc.weight.copy_(torch.randn(self.fc.weight.shape, generator=g) * 0.05)
            self.fc.bias.copy_(torch.randn(self.fc.bias.shape, generator=g) * 0.02)

    def forward(self, x):
        h = torch.relu(self.conv(x))
        return self.fc(h.reshape(h.shape[0], -1))


class _Ds:
    def __init__(self, images, labels, transform):
        self.images = images
        self.labels = labels
        self.transform = transform


class _ValLoader:
    def __init__(self, dataset):
        self.dataset = dataset


class _FakeAppr:
    def __init__(self, S=8, n_old=2, n_new=2, shrink=0.0, strategy="full"):
        self.device = torch.device("cpu")
        self.model = _TinyNet(S)
        self.shrink = shrink
        self.adaptation_strategy = strategy
        self.task_offset = [0, n_old]
        self.means = torch.randn(n_old + n_new, S, generator=torch.Generator().manual_seed(5))
        self.covs = torch.eye(S).repeat(n_old + n_new, 1, 1)
        self.covs_raw = torch.eye(S).repeat(n_old + n_new, 1, 1) * 2.0

    @staticmethod
    def shrink_cov(cov, alpha1=1.0, alpha2=0.0):
        diag_mean = torch.mean(torch.diagonal(cov))
        return cov + alpha1 * diag_mean * torch.eye(cov.shape[0]) + 1e-8 * torch.eye(cov.shape[0])


def _transform(img):
    arr = np.asarray(img).astype(np.float32) / 255.0
    return torch.from_numpy(arr).permute(2, 0, 1)


def _make_split(n_new=2, n_old=2, per_class=12, seed=0):
    rng = np.random.RandomState(seed)
    imgs = [rng.randint(0, 255, size=(8, 8, 3), dtype=np.uint8) for _ in range((n_old + n_new) * per_class)]
    labels = []
    for c in range(n_old + n_new):
        labels.extend([c] * per_class)
    return _Ds(np.asarray(imgs), labels, _transform)


class TestC132VSP(unittest.TestCase):

    def test_t1_flag_h6ar_only(self):
        self.assertFalse(H6InvariantConfig().use_validation_split_prototypes)
        self.assertTrue(candidate_h6_config("H6-AR").use_validation_split_prototypes)
        self.assertFalse(candidate_h6_config("C015").use_validation_split_prototypes)
        self.assertFalse(candidate_h6_config("QMC-GC").use_validation_split_prototypes)
        cfg = H6InvariantConfig(use_validation_split_prototypes=True)
        self.assertTrue(V.flag_enabled(cfg))
        self.assertFalse(V.flag_enabled(None))
        old = os.environ.get(V.ENV_FLAG)
        try:
            os.environ[V.ENV_FLAG] = "0"
            self.assertFalse(V.flag_enabled(cfg))
        finally:
            if old is None:
                os.environ.pop(V.ENV_FLAG, None)
            else:
                os.environ[V.ENV_FLAG] = old
        self.assertTrue(V.flag_enabled(cfg))

    def test_t2_replaces_only_newborn_rows_with_val_stats(self):
        appr = _FakeAppr(S=8, n_old=2, n_new=2, shrink=0.0)
        ds = _make_split(n_new=2, n_old=2, per_class=10, seed=1)
        old_means = appr.means[:2].clone()
        old_covs = appr.covs[:2].clone()
        old_covs_raw = appr.covs_raw[:2].clone()
        train_proto = appr.means[2:4].clone()
        rng_before = torch.get_rng_state().clone()
        rec = V.replace_newborn_prototypes(appr, 1, _ValLoader(ds), 2)
        self.assertTrue(torch.equal(rng_before, torch.get_rng_state()))
        self.assertEqual(rec["vsp_classes"], 2.0)
        self.assertEqual(rec["vsp_fallback"], 0.0)
        self.assertEqual(rec["vsp_samples"], 20.0)
        # old rows untouched
        self.assertTrue(torch.equal(appr.means[:2], old_means))
        self.assertTrue(torch.equal(appr.covs[:2], old_covs))
        self.assertTrue(torch.equal(appr.covs_raw[:2], old_covs_raw))
        # newborn rows equal the two-view pooled val statistics
        appr.model.eval()
        with torch.no_grad():
            for c in range(2):
                g = 2 + c
                idx = [i for i, y in enumerate(ds.labels) if y == g]
                batch = torch.stack([_transform(ds.images[i]) for i in idx], dim=0)
                feats = torch.cat([appr.model(batch), appr.model(torch.flip(batch, dims=(3,)))], dim=0)
                mu = feats.mean(0)
                cov_raw = torch.cov(feats.t())
                cov = appr.shrink_cov(cov_raw, appr.shrink)
                self.assertTrue(torch.allclose(appr.means[2 + c], mu, atol=1e-6, rtol=0))
                self.assertTrue(torch.allclose(appr.covs_raw[2 + c], cov_raw, atol=1e-6, rtol=0))
                self.assertTrue(torch.allclose(appr.covs[2 + c], cov, atol=1e-6, rtol=0))
        self.assertFalse(torch.allclose(appr.means[2:4], train_proto, atol=1e-5))
        # deterministic: second call reproduces the same state
        m1 = appr.means.clone()
        V.replace_newborn_prototypes(appr, 1, _ValLoader(ds), 2)
        self.assertTrue(torch.allclose(appr.means, m1, atol=1e-7, rtol=0))

    def test_t3_telemetry_gap_statistics(self):
        appr = _FakeAppr(S=8, n_old=1, n_new=2, shrink=0.0)
        ds = _make_split(n_new=2, n_old=1, per_class=8, seed=3)
        train_proto = appr.means[1:3].clone()
        rec = V.replace_newborn_prototypes(appr, 1, _ValLoader(ds), 2)
        self.assertEqual(rec["event"], "h6_c132_vsp")
        self.assertEqual(rec["vsp_active"], 1)
        for k in ("vsp_gap_cos_mean", "vsp_gap_cos_min", "vsp_gap_rel_mean", "vsp_noise_cos_mean"):
            v = float(rec[k])
            self.assertTrue(np.isfinite(v))
        self.assertGreaterEqual(rec["vsp_gap_cos_mean"], rec["vsp_gap_cos_min"])
        self.assertLessEqual(rec["vsp_gap_cos_mean"], 1.0 + 1e-6)
        self.assertGreaterEqual(rec["vsp_gap_rel_mean"], 0.0)
        self.assertLessEqual(rec["vsp_noise_cos_mean"], 1.0 + 1e-6)
        # gap_cos equals the cosine of the stored train prototype and the new val prototype
        cos_list = []
        for c in range(2):
            a = train_proto[c]
            b = appr.means[1 + c]
            cos_list.append(float(torch.dot(a / a.norm(), b / b.norm())))
        self.assertAlmostEqual(rec["vsp_gap_cos_mean"], float(np.mean(cos_list)), places=5)
        self.assertAlmostEqual(rec["vsp_gap_cos_min"], float(np.min(cos_list)), places=5)

    def test_t4_fail_closed_fallbacks(self):
        appr = _FakeAppr(S=8, n_old=1, n_new=2, shrink=0.0)
        before = appr.means.clone()
        rec = V.replace_newborn_prototypes(appr, 1, _ValLoader(_Ds(None, [], _transform)), 2)
        self.assertEqual(rec["vsp_classes"], 0.0)
        self.assertEqual(rec["vsp_fallback"], 2.0)
        self.assertTrue(torch.equal(appr.means, before))
        # no val samples for class 1 -> only one class replaced
        ds = _make_split(n_new=2, n_old=1, per_class=6, seed=4)
        labels = list(ds.labels)
        drop = [i for i, y in enumerate(labels) if y == 2]
        keep = [i for i in range(len(labels)) if i not in set(drop)]
        ds2 = _Ds(ds.images[keep], [labels[i] for i in keep], _transform)
        rec2 = V.replace_newborn_prototypes(appr, 1, _ValLoader(ds2), 2)
        self.assertEqual(rec2["vsp_classes"], 1.0)
        self.assertEqual(rec2["vsp_fallback"], 1.0)
        self.assertTrue(torch.equal(appr.means[2], before[2]))
        # diag strategy keeps covs diagonal
        appr_d = _FakeAppr(S=8, n_old=1, n_new=1, shrink=0.0, strategy="diag")
        rec3 = V.replace_newborn_prototypes(appr_d, 1, _ValLoader(_make_split(n_new=1, n_old=1, per_class=6, seed=6)), 1)
        self.assertEqual(rec3["vsp_classes"], 1.0)
        off = appr_d.covs[1] - torch.diag(torch.diag(appr_d.covs[1]))
        self.assertTrue(torch.allclose(off, torch.zeros_like(off), atol=1e-7))

    def test_t5_source_wiring(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c132_vsp", src)
        self.assertIn("h6_c132_vsp.replace_newborn_prototypes(", src)
        i_super = src.index("out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)")
        i_hook = src.index("h6_c132_vsp.replace_newborn_prototypes(")
        i_pgq = src.index("_pgq.on_birth(c, self.means[c], self.covs[c], int(t))")
        self.assertLess(i_super, i_hook)
        self.assertLess(i_hook, i_pgq)
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_validation_split_prototypes=True", cfg)
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_validation_split_prototypes: bool = False", ops)
        self.assertIn('"event": "h6_c132_vsp"', (ROOT / "src" / "approach" / "h6_c132_vsp.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
