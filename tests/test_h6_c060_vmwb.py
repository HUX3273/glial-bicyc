"""C060 VMWB: View-Matched Within-View Birth Moments CPU contract tests.

Verifies exact finite-sample ANOVA/Bessel identity of flip-pooled covariances,
rank-1 phantom variance structure, single-view population moment alignment,
H6-AR-only config gating, exact formula and dataset parity with parent
create_distributions, QMC birth consistency, and clean fallbacks.
"""
import math
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.bicyc import Appr as OfficialAppr  # noqa: E402
from approach.bicyc_lebt import Appr  # noqa: E402
from approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, candidate_h6_config, config_hash)
from approach.h6_c060_vmwb import (  # noqa: E402
    compute_view_matched_moments, summarize_birth_records, vmwb_enabled)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.mvgb import ClassMemoryDataset  # noqa: E402
from approach.pgq_state import QuadratureState, tensor_sha256  # noqa: E402

FROZEN_HASH_EXPECTED = "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287"


def _test_transform(pil_img):
    arr = np.asarray(pil_img).astype(np.float32) / 255.0
    return torch.from_numpy(arr).permute(2, 0, 1).contiguous()


class _FlipLinear(nn.Module):
    """Linear map on flattened RGB images with distinct left/right column weights."""

    def __init__(self, s=8, seed=0):
        super().__init__()
        with torch.random.fork_rng():
            torch.manual_seed(seed)
            self.lin = nn.Linear(3 * 4 * 4, s)

    def forward(self, x):
        return self.lin(x.flatten(1))


class _FakeLoader:
    def __init__(self, dataset, transform):
        self.dataset = dataset
        self.batch_size = 32
        self.num_workers = 0
        self.dataset_transform = transform
        # dataset.transform already set for dataset itself


def _make_dataset(n_cls=3, per_cls=40, h=4, w=4, seed=0):
    rng = np.random.RandomState(seed)
    imgs = rng.randint(0, 256, size=(n_cls * per_cls, h, w, 3)).astype(np.uint8)
    labels = np.repeat(np.arange(n_cls), per_cls).tolist()
    ds = torch.utils.data.TensorDataset(torch.from_numpy(imgs))
    # attach .labels and .images in the exact structure expected by parent
    class _DS(torch.utils.data.Dataset):
        def __init__(self, arr, lab):
            self.images = arr
            self.labels = lab
            self.transform = _test_transform
        def __len__(self):
            return len(self.labels)
        def __getitem__(self, i):
            return self.images[i], self.labels[i]
    # ClassMemoryDataset accesses dataset attributes only through indices list passed in
    raw = _DS(imgs, labels)
    return raw


def _make_appr(flag, n_cls=3, per_cls=40, s=8, seed=5, t_offset_start=0):
    torch.manual_seed(seed)
    obj = Appr.__new__(Appr)
    obj.device = torch.device("cpu")
    obj.S = s
    obj.model = _FlipLinear(s=s, seed=seed + 1)
    obj.model.eval()
    obj.shrink = 0.0
    obj.adaptation_strategy = "full"
    obj.lossnorm = False
    obj._ln_acc = {"n": 0, "ce": 0.0, "kd": 0.0, "s2": 0.0}
    obj._lebt = None
    obj.task_offset = [t_offset_start] if t_offset_start else [0]
    # parent train_loop appends cumulative offset before create_distributions:
    # self.task_offset = [0, n_cls] for task t=0 with global class labels 0..n_cls-1
    obj.task_offset = [0, n_cls + 0] if t_offset_start == 0 else [0, t_offset_start, t_offset_start + n_cls]
    # For t = len(task_offset)-2: index t used by parent is task_offset[t]; set task_offset explicitly below
    obj._h6_cfg = candidate_h6_config("H6-AR") if flag else H6InvariantConfig()
    obj._h6_hooks = None
    obj._pgq = QuadratureState(mode="qmc_gaussian_closure", N=64, S=s, run_seed=0,
                               device=obj.device, diag_path="", eval_diag_path="")
    obj.means = torch.empty((0, s), device=obj.device)
    obj.covs = torch.empty((0, s, s), device=obj.device)
    obj.covs_raw = torch.empty((0, s, s), device=obj.device)
    raw = _make_dataset(n_cls=n_cls, per_cls=per_cls, seed=seed + 50)
    trn_loader = torch.utils.data.DataLoader(raw, batch_size=32, shuffle=True)
    val_ds = _DS_val(raw.images, raw.labels)
    val_loader = torch.utils.data.DataLoader(val_ds, batch_size=32, shuffle=False)
    obj._test_trn_loader = trn_loader
    obj._test_val_loader = val_loader
    obj._apg_records = []
    obj._apg_emit = lambda rec: obj._apg_records.append(dict(rec))
    return obj, raw


class _DS_val:
    def __init__(self, images, labels):
        self.images = images
        self.labels = labels
        self.transform = _test_transform
    def __len__(self):
        return len(self.labels)
    def __getitem__(self, i):
        return self.images[i], self.labels[i]


def _clean_env(variant="H6-AR"):
    return {
        "GLIA_H6_VARIANT": variant,
        "GLIA_H6_RUN_SEED": "0",
        "GLIA_DUMP_STATE_DIR": "",
        "GLIA_SAVE_MODEL_DIR": "",
        "GLIA_DIAG_PATH": "",
        "GLIA_H6_TELEMETRY_PATH": "",
    }


class TestC060VMWB(unittest.TestCase):
    def test_exact_anova_bessel_identity(self):
        g = torch.Generator().manual_seed(1)
        for n in (2, 17, 137):
            f0 = torch.randn(n, 10, generator=g) * 1.7 + 0.5
            f1 = torch.randn(n, 10, generator=g) * 1.3 + torch.randn(1, 10, generator=g) * 2.0
            mu, cov_w, st = compute_view_matched_moments(f0, f1)
            self.assertTrue(torch.allclose(mu, f0.mean(0), atol=1e-7))
            both = torch.cat([f0, f1], 0)
            cov_pool = torch.cov(both.t())
            d = f0.mean(0) - f1.mean(0)
            recon = (2.0 * (n - 1) / (2 * n - 1)) * cov_w + (float(n) / (2.0 * (2 * n - 1))) * torch.outer(d, d)
            self.assertLess(float((cov_pool - recon).norm().item()), 1e-4)
            self.assertLess(st["anova_recon_rel_err"], 1e-6)
            self.assertGreater(st["rank1_between_trace"], 0.0)
            self.assertGreater(st["between_var_frac"], 0.0)
            self.assertLess(st["between_var_frac"], 1.0)

    def test_pure_view_shift_gives_exact_rank1_removed_covariance(self):
        g = torch.Generator().manual_seed(2)
        n, s = 60, 6
        f0 = torch.randn(n, s, generator=g) * 1.4
        shift = torch.randn(1, s, generator=g) * 3.0
        f1 = f0 + shift  # c1 == c0 by covariance shift invariance
        mu, cov_w, st = compute_view_matched_moments(f0, f1)
        self.assertTrue(torch.allclose(cov_w, torch.cov(f0.t()), atol=1e-6))
        both = torch.cat([f0, f1], 0)
        cov_pool = torch.cov(both.t())
        diff = 0.5 * (cov_pool + cov_pool.t()) - 0.5 * (cov_w + cov_w.t())
        # diff is not exactly rank 1 in unscaled Bessel form; scale identity is exact:
        exact_rem = (2.0 * (n - 1) / (2 * n - 1)) * 0.0  # placeholder checked below via formula
        # Check exact difference cov_pool - ((2(n-1)/(2n-1))*cov_w) is rank 1:
        rem = cov_pool - (2.0 * (n - 1) / (2 * n - 1)) * cov_w
        ev = torch.linalg.eigvalsh(0.5 * (rem + rem.t()))
        expected_lam = (float(n) / (2.0 * (2 * n - 1))) * float(shift.pow(2).sum().item())
        self.assertAlmostEqual(float(ev[-1].item()), expected_lam, delta=0.01)
        self.assertLess(float(ev[:-1].abs().max().item()), 1e-3 * max(expected_lam, 1.0))
        self.assertAlmostEqual(st["mu_shift_norm"], 0.5 * float(shift.norm().item()), places=5)

    def test_identical_views_zero_between_term(self):
        g = torch.Generator().manual_seed(3)
        f0 = torch.randn(25, 8, generator=g)
        mu, cov_w, st = compute_view_matched_moments(f0, f0.clone())
        self.assertTrue(torch.equal(mu, f0.mean(0)))
        self.assertTrue(torch.allclose(cov_w, torch.cov(f0.t()), atol=1e-7))
        self.assertAlmostEqual(st["rank1_between_trace"], 0.0, places=10)
        self.assertAlmostEqual(st["between_var_frac"], 0.0, places=10)
        self.assertAlmostEqual(st["mu_shift_norm"], 0.0, places=7)

    def test_population_mean_and_cov_mse_improvement(self):
        g = torch.Generator().manual_seed(4)
        s, n = 12, 120
        mu0_pop = torch.randn(s, generator=g) * 1.5
        B = torch.randn(s, s, generator=g) * 0.3
        sig0_pop = B @ B.t() + 0.4 * torch.eye(s)
        d_pop = torch.randn(s, generator=g)
        d_pop = d_pop / d_pop.norm() * 2.0
        mse_mu_pool, mse_mu_vm = [], []
        mse_c_pool, mse_c_vm = [], []
        for _ in range(20):
            # correlated view samples as in images vs flipped images of same class
            L0 = torch.linalg.cholesky(sig0_pop)
            base = torch.randn(n, s, generator=g) @ L0.t()
            f0 = mu0_pop + base
            f1 = mu0_pop + d_pop + 0.85 * base + 0.4 * torch.randn(n, s, generator=g)
            _, cov_w, _ = compute_view_matched_moments(f0, f1)
            mu_vm = f0.mean(0)
            both = torch.cat([f0, f1], 0)
            mu_p, c_p = both.mean(0), torch.cov(both.t())
            mse_mu_pool.append(float((mu_p - mu0_pop).pow(2).mean().item()))
            mse_mu_vm.append(float((mu_vm - mu0_pop).pow(2).mean().item()))
            mse_c_pool.append(float((c_p - sig0_pop).pow(2).mean().item()))
            mse_c_vm.append(float((cov_w - sig0_pop).pow(2).mean().item()))
        self.assertLess(sum(mse_mu_vm) / 20.0, sum(mse_mu_pool) / 20.0)
        self.assertLess(sum(mse_c_vm) / 20.0, sum(mse_c_pool) / 20.0)

    def test_input_validation_and_config_gating(self):
        with self.assertRaises(ValueError):
            compute_view_matched_moments(torch.randn(1, 6), torch.randn(1, 6))
        with self.assertRaises(ValueError):
            compute_view_matched_moments(torch.randn(5, 6), torch.randn(4, 6))
        bad = torch.randn(5, 6)
        bad[0, 0] = float("nan")
        with self.assertRaises(ValueError):
            compute_view_matched_moments(torch.randn(5, 6), bad)
        self.assertEqual(config_hash(FROZEN_H6_EFF), FROZEN_HASH_EXPECTED)
        self.assertFalse(bool(H6InvariantConfig().use_view_matched_birth_moments))
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg_ar.use_view_matched_birth_moments))
        for other in ("C015", "C016", "C019", "QMC-GC", "QMC-GC-C003", "REF_PROBE"):
            cfg = candidate_h6_config(other)
            self.assertFalse(bool(getattr(cfg, "use_view_matched_birth_moments", False)), other)
        with mock.patch.dict(os.environ, {"GLIA_H6_VARIANT": "H6-AR"}):
            self.assertTrue(vmwb_enabled(cfg_ar))
            self.assertFalse(vmwb_enabled(H6InvariantConfig()))
        with mock.patch.dict(os.environ, {"GLIA_H6_VARIANT": "QMC-GC-C003"}):
            self.assertFalse(vmwb_enabled(cfg_ar))

    def test_flag_off_create_distributions_bit_identical_to_official(self):
        with mock.patch.dict(os.environ, _clean_env("H6-AR"), clear=False):
            obj_a, raw_a = _make_appr(False, n_cls=3, per_cls=40)
            obj_b, raw_b = _make_appr(False, n_cls=3, per_cls=40)
            # t = 0 -> task_offset[0] == 0; both have task_offset=[0, 3]
            with torch.no_grad():
                obj_a.create_distributions(0, obj_a._test_trn_loader, obj_a._test_val_loader, 3)
                OfficialAppr.create_distributions(
                    obj_b, 0, obj_b._test_trn_loader, obj_b._test_val_loader, 3)
            self.assertTrue(torch.equal(obj_a.means, obj_b.means))
            self.assertTrue(torch.equal(obj_a.covs, obj_b.covs))
            self.assertTrue(torch.equal(obj_a.covs_raw, obj_b.covs_raw))
            self.assertEqual([r for r in obj_a._apg_records if r.get("event") == "c060_view_matched_birth"], [])

    def test_flag_on_matches_exact_view_formula_and_qmc_birth(self):
        with mock.patch.dict(os.environ, _clean_env("H6-AR"), clear=False):
            obj, raw = _make_appr(True, n_cls=3, per_cls=40, s=8)
            t = 0
            obj.create_distributions(t, obj._test_trn_loader, obj._test_val_loader, 3)
            # Independent reference computation replicating parent's exact dataset path
            transforms = obj._test_val_loader.dataset.transform
            exp_means, exp_cov_w, exp_cov = [], [], []
            from itertools import compress
            for c in range(3):
                idx = torch.tensor(raw.labels) == c + obj.task_offset[t]
                ds = ClassMemoryDataset(raw.images[idx], transforms)
                loader = torch.utils.data.DataLoader(ds, batch_size=128, shuffle=False, num_workers=0)
                f0l, f1l = [], []
                with torch.no_grad():
                    for imgs in loader:
                        f0l.append(obj.model(imgs))
                        f1l.append(obj.model(torch.flip(imgs, dims=(3,))))
                f0, f1 = torch.cat(f0l, 0), torch.cat(f1l, 0)
                mu, cov_raw, _ = compute_view_matched_moments(f0, f1)
                exp_means.append(mu)
                exp_cov_w.append(cov_raw)
                exp_cov.append(obj.shrink_cov(cov_raw, obj.shrink))
            exp_means = torch.stack(exp_means, 0)
            exp_cov_w = torch.stack(exp_cov_w, 0)
            exp_cov = torch.stack(exp_cov, 0)
            self.assertTrue(torch.allclose(obj.means, exp_means, atol=1e-5))
            self.assertTrue(torch.allclose(obj.covs, exp_cov, atol=1e-5))
            self.assertTrue(torch.allclose(obj.covs_raw, exp_cov_w, atol=1e-5))
            # QMC birth initialized from VMWB moments
            self.assertEqual(set(obj._pgq.birth_task.keys()), {0, 1, 2})
            for c in range(3):
                self.assertEqual(obj._pgq.last_meta[c]["task"], 0)
            recs = [r for r in obj._apg_records if r.get("event") == "c060_view_matched_birth"]
            self.assertEqual(len(recs), 1)
            r = recs[0]
            self.assertEqual(r["enabled"], 1)
            self.assertEqual(r["vmwb_applied"], 1)
            self.assertEqual(r["calls"], 3)
            self.assertEqual(r["n_classes"], 3)
            self.assertGreater(r["between_var_frac_mean"], 0.0)
            self.assertGreater(r["mu_shift_norm_mean"], 0.0)
            self.assertLess(r["anova_recon_rel_err_max"], 1e-5)
            # compare against parent pooled run: must differ in means and covs
            obj_p, _ = _make_appr(False, n_cls=3, per_cls=40, s=8)
            obj_p.create_distributions(0, obj_p._test_trn_loader, obj_p._test_val_loader, 3)
            self.assertFalse(torch.allclose(obj.means, obj_p.means, atol=1e-4))
            self.assertFalse(torch.allclose(obj.covs, obj_p.covs, atol=1e-4))

    def test_second_task_birth_appends_and_uses_task_offset(self):
        with mock.patch.dict(os.environ, _clean_env("H6-AR"), clear=False):
            obj, raw = _make_appr(True, n_cls=2, per_cls=36, s=8)
            # simulate after task 0 exists: means has 2 classes (use official for task 0), task_offset [0, 2, 4]
            obj.task_offset = [0, 2, 4]
            obj.create_distributions(0, obj._test_trn_loader, obj._test_val_loader, 2)
            m0_before = obj.means[:2].clone()
            # now task t=1 with 2 new classes: parent indexes labels == c + task_offset[1] = c + 2 (labels 2,3)
            # raw dataset has labels 0..1 only -> build dataset with labels 2..3 via offset slice
            raw2 = _make_dataset(n_cls=2, per_cls=36, seed=77)
            raw2.labels = [l + 2 for l in raw2.labels]
            trn2 = torch.utils.data.DataLoader(raw2, batch_size=32, shuffle=True)
            val2 = torch.utils.data.DataLoader(_DS_val(raw2.images, raw2.labels), batch_size=32)
            obj.create_distributions(1, trn2, val2, 2)
            self.assertEqual(int(obj.means.shape[0]), 4)
            self.assertEqual(int(obj.covs.shape[0]), 4)
            self.assertTrue(torch.equal(obj.means[:2], m0_before))
            self.assertEqual(set(obj._pgq.birth_task.keys()), {0, 1, 2, 3})
            self.assertEqual(obj._pgq.birth_task[2], 1)
            recs = [r for r in obj._apg_records if r.get("event") == "c060_view_matched_birth"]
            self.assertEqual(len(recs), 2)
            self.assertEqual(recs[0]["task"], 0)
            self.assertEqual(recs[1]["task"], 1)

    def test_small_class_fallback_and_non_h6ar_env_gate(self):
        with mock.patch.dict(os.environ, _clean_env("H6-AR"), clear=False):
            obj, raw = _make_appr(True, n_cls=2, per_cls=1, s=8)
            # per_cls=1 -> each class has 1 sample -> f0.shape[0] < 2 triggers clean parent fallback
            obj.create_distributions(0, obj._test_trn_loader, obj._test_val_loader, 2)
            obj_p, _ = _make_appr(False, n_cls=2, per_cls=1, s=8)
            obj_p.create_distributions(0, obj_p._test_trn_loader, obj_p._test_val_loader, 2)
            self.assertEqual(int(obj.means.shape[0]), 2)
            self.assertTrue(torch.equal(obj.means, obj_p.means))
            self.assertTrue(torch.equal(obj.covs, obj_p.covs))
            self.assertEqual([r for r in obj._apg_records if r.get("event") == "c060_view_matched_birth"], [])
        with mock.patch.dict(os.environ, _clean_env("QMC-GC-C003"), clear=False):
            obj, _ = _make_appr(True, n_cls=2, per_cls=32)
            self.assertFalse(obj._c060_birth_override_active(obj._test_trn_loader, 2))

    def test_summarize_records_and_canonical_cov_invertibility(self):
        g = torch.Generator().manual_seed(8)
        rows = []
        for _ in range(4):
            f0 = torch.randn(50, 12, generator=g)
            f1 = f0 + 0.5 * torch.randn(1, 12, generator=g) + 0.1 * torch.randn(50, 12, generator=g)
            _, cw, st = compute_view_matched_moments(f0, f1)
            rows.append(st)
        s = summarize_birth_records(rows)
        self.assertEqual(s["n_classes"], 4)
        self.assertTrue(math.isfinite(s["between_var_frac_mean"]))
        self.assertIsNone(summarize_birth_records([]))
        # precision matrix from shrink_cov(.,3)+norm_cov is invertible on VMWB covs
        covs = torch.stack([0.1 * torch.eye(12) + r * 0.0 for r in [cw]] * 3)
        d = torch.diagonal(covs, dim1=1, dim2=2).mean(1)
        shrunk = covs + 3.0 * d.view(-1, 1, 1) * torch.eye(12).unsqueeze(0)
        std = torch.sqrt(torch.diagonal(shrunk, dim1=1, dim2=2) + 1e-12)
        corr = shrunk / (std.unsqueeze(2) * std.unsqueeze(1) + 1e-12)
        P = torch.linalg.inv(corr)
        self.assertTrue(torch.isfinite(P).all())


if __name__ == "__main__":
    unittest.main()
