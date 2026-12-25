"""C038 RACE: Residual-Augmented Closure for Gaussian transport (CPU tests).

Covers the C038 Verification Contract (items 1-10): residual sign/collection,
zero-residual identity, mean formula, retained-trace-preserving PSD
augmentation, zero/low-rank/degenerate fail-closed behaviour, map_class parity
and RNG isolation, state-write contract for both adapt paths, dispatch /
legacy isolation, compact finite JSONL telemetry and source-level integration
checks.  These are engineering tests, not formal Gate promotion.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import pgq_state  # noqa: E402
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.pgq_state import (  # noqa: E402
    QuadratureState, aggregate_race, apply_race_moments,
    collect_boundary_residual, compute_residual_closure, tensor_sha256,
)

REQUIRED_COUNTERS = [
    "c038_race_applied_count",
    "c038_race_nonzero_count",
    "c038_race_mean_changed_count",
    "c038_race_cov_changed_count",
    "c038_race_finite_after_count",
    "c038_race_zero_skip_count",
    "c038_race_residual_trace_to_qmc_mean",
    "c038_race_augmented_trace_to_qmc_mean",
    "c038_race_mean_shift_absmax",
    "c038_race_svd_eig_min",
    "c038_race_svd_eig_max",
    "c038_race_boundary_residual_norm",
    "c038_race_boundary_samples",
]


def spd(S, seed=0):
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(S, S, generator=g) / math.sqrt(S)
    cov = A @ A.t() + 0.25 * torch.eye(S)
    return 0.5 * (cov + cov.t())


def _zero_sum_orthonormal(M, D):
    """(M, D) matrix with orthonormal zero-sum columns (Helmert basis)."""
    cols = []
    for k in range(1, D + 1):
        v = torch.zeros(M, dtype=torch.float64)
        v[:k] = 1.0
        v[k] = -float(k)
        cols.append(v / math.sqrt(float(k * (k + 1))))
    return torch.stack(cols, dim=1)


def ordered_residual_from_cov(eigs, M):
    """Return float64 R (M, D) with zero mean and sample cov diag(eigs)."""
    eigs = torch.as_tensor(eigs, dtype=torch.float64)
    D = int(eigs.numel())
    if M - 1 < D:
        raise ValueError("M-1 must be >= D")
    H = _zero_sum_orthonormal(M, D)
    Z = H * math.sqrt(float(M - 1))
    return Z * torch.sqrt(eigs.clamp_min(0.0)).unsqueeze(0)


def _np_rng_equal(a, b):
    return (a[0] == b[0] and np.array_equal(a[1], b[1])
            and a[2:] == b[2:])


def _parent_shrink_cov(cov, alpha1=1.0, alpha2=0.0):
    diag_mean = torch.mean(torch.diagonal(cov))
    I = torch.eye(cov.shape[0], device=cov.device)
    mask = I == 0.0
    off_diag_mean = (torch.mean(cov[mask]) if mask.any()
                     else torch.tensor(0.0, device=cov.device))
    return cov + (alpha1 * diag_mean * I) + (alpha2 * off_diag_mean * (1 - I)) + 1e-8 * I


class _RecordingAdapter(torch.nn.Module):
    def __init__(self, S):
        super().__init__()
        self.fc1 = torch.nn.Linear(S, S)
        self.act = torch.nn.Tanh()
        self.fc2 = torch.nn.Linear(S, S)
        self.seen_training = []
        self.seen_samples = 0

    def forward(self, x):
        self.seen_training.append(bool(self.training))
        self.seen_samples += int(x.shape[0])
        return self.fc2(self.act(self.fc1(x)))


class _TinyMLP(torch.nn.Module):
    def __init__(self, S):
        super().__init__()
        self.fc1 = torch.nn.Linear(S, S)
        self.act = torch.nn.Tanh()
        self.fc2 = torch.nn.Linear(S, S)

    def forward(self, x):
        return self.fc2(self.act(self.fc1(x)))


class _ComposedModel(torch.nn.Module):
    def __init__(self, old_model, adapter):
        super().__init__()
        self.old_model = old_model
        self.adapter = adapter

    def forward(self, x):
        return self.adapter(self.old_model(x))


class _FakeHooks:
    def __init__(self, cfg):
        self.cfg = cfg
        self.telemetry = None
        self.enabled = False
        self.shrink_calls = 0

    def shrink_covs(self, old_covs, transform_matrix, hop_counts, sample_counts):
        if self.cfg is None or not self.cfg.use_cov_shrinkage:
            return None
        self.shrink_calls += 1
        return old_covs * 0.5


class _FakeCtl:
    shadow_enabled = False
    ecafr = False
    ecafr2 = False
    ecafr3 = False
    ecafr_aeng = False
    ecafr2_dist = False
    ecafr3_pair = False
    P_A = None
    P_D = None
    version = 0

    def __init__(self, mix=0.5):
        self.mix = float(mix)

    def wrap(self, net, which):
        mix = self.mix
        return lambda z: z + mix * (net(z) - z)

    def ecaf_engram_loss(self, A_g):
        return None

    def probe(self, *args, **kwargs):
        return None


class _FakeAppr:
    """Minimal fake appr that drives the real _adapt_* methods with nepochs=0."""

    def __init__(self, S, n_old, n_samples, race_flag=True, strategy="full",
                 shrink=0.1, use_cov_shrinkage=False, routed=False,
                 diag_path="", seed=0, zero_residual=False):
        self.device = torch.device("cpu")
        self.S = int(S)
        self.N = 32
        self.nepochs = 0
        self.adaptation_strategy = strategy
        self.alpha = 0.0
        self.beta = 1.0
        self.shrink = float(shrink)
        self.adapter_module = None
        self._r346_capsule_stage = None
        self._seed = int(seed)
        self._built_adapters = []
        g = torch.Generator().manual_seed(seed + 11)
        self.old_model = torch.nn.Linear(S, S)
        with torch.no_grad():
            for p in self.old_model.parameters():
                p.copy_(torch.randn(p.shape, generator=g) * 0.5)
        self.old_model.eval()
        fixed_adapter = self._make_adapter(seed + 2000)
        if zero_residual:
            self.model = _ComposedModel(self.old_model, fixed_adapter).eval()
        else:
            self.model = torch.nn.Linear(S, S)
            with torch.no_grad():
                for p in self.model.parameters():
                    p.copy_(torch.randn(p.shape, generator=g) * 0.5)
            self.model.eval()
        self._fixed_adapter_state = {
            k: v.detach().clone() for k, v in fixed_adapter.state_dict().items()}
        self.means = torch.randn(n_old, S, generator=g)
        A = torch.randn(n_old, S, S, generator=g) / math.sqrt(S)
        covs = A @ A.transpose(1, 2) + 0.25 * torch.eye(S).unsqueeze(0)
        self.covs = 0.5 * (covs + covs.transpose(1, 2))
        self.covs_raw = torch.full_like(self.covs, 7.0)
        self._h6_class_hops = torch.zeros(64)
        self._h6_class_samples = torch.full((64,), float(self.N))
        self._h6_hooks = _FakeHooks(H6InvariantConfig(
            use_amap_residual_closure=race_flag,
            use_cov_shrinkage=use_cov_shrinkage,
            quadrature_state_mode="qmc_gaussian_closure"))
        self._pgq = QuadratureState(
            "qmc_gaussian_closure", self.N, S, 0, torch.device("cpu"),
            diag_path=diag_path)
        X = torch.randn(n_samples, S, generator=g)
        y = torch.arange(n_samples) % max(int(n_old), 1)
        self.dataset = torch.utils.data.TensorDataset(X, y)
        self._lebt = _FakeCtl() if routed else None

    def _make_adapter(self, seed):
        g = torch.Generator().manual_seed(seed)
        m = _TinyMLP(self.S)
        with torch.no_grad():
            for p in m.parameters():
                p.copy_(torch.randn(p.shape, generator=g) * 0.5)
        return m

    def _build_mlp(self):
        m = self._make_adapter(self._seed + 2000)
        m.load_state_dict(self._fixed_adapter_state, strict=True)
        self._built_adapters.append(m)
        return m

    def get_adapter_optimizer(self, params):
        return None, None

    def _h6_affine_support_teacher(self, trn_loader, old_means):
        return None

    def shrink_cov(self, cov, alpha1=1.0, alpha2=0.0):
        return _parent_shrink_cov(cov, alpha1, alpha2)


def _loader_for(fake, shuffle=False, drop_last=False):
    return torch.utils.data.DataLoader(
        fake.dataset, batch_size=4, num_workers=0,
        shuffle=shuffle, drop_last=drop_last)


def _expected_race(fake, adapter, A_g_fn, r_bar, Sigma_aug, zero_skip):
    """Reference moments for every old class (no state mutation)."""
    mu_list, cov_list, sig_q_list, mu_q_list = [], [], [], []
    for c in range(fake.means.size(0)):
        X, _ = fake._pgq.cloud_from_gaussian(fake._init_means[c], fake._init_covs[c])
        with torch.no_grad():
            Y = A_g_fn(X).detach().float()
        mu_Q = Y.mean(0)
        Sigma_Q = torch.cov(Y.t())
        if zero_skip:
            mu_star = mu_Q
            Sigma_race = Sigma_Q
        else:
            mu_star, Sigma_race, _ = apply_race_moments(
                mu_Q, Sigma_Q, r_bar, Sigma_aug, mean_gain=0.25, gamma=0.05)
        cov_new = _parent_shrink_cov(Sigma_race, fake.shrink)
        if fake.adaptation_strategy == "diag":
            cov_new = torch.diag(torch.diag(cov_new))
        mu_list.append(mu_star)
        cov_list.append(cov_new)
        sig_q_list.append(Sigma_Q)
        mu_q_list.append(mu_Q)
    return mu_list, cov_list, sig_q_list, mu_q_list


def _is_compact_scalar(v):
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return True
    if isinstance(v, (int, float)):
        return math.isfinite(float(v))
    return False


class TestC038Race(unittest.TestCase):
    # ---- 1. zero-residual identity ----------------------------------------
    def test_01_residual_zero_identity(self):
        R = torch.zeros(16, 6)
        res = compute_residual_closure(R, top_k=8, beta=0.5)
        self.assertEqual(res["stats"]["c038_race_zero_skip"], 1)
        self.assertEqual(float(res["Sigma_aug"].abs().max()), 0.0)
        self.assertTrue(bool((res["weights"] == 1).all()))
        self.assertEqual(float(res["r_bar"].abs().max()), 0.0)
        self.assertFalse(res["r_bar"].requires_grad)
        self.assertFalse(res["Sigma_aug"].requires_grad)
        mu_Q = torch.linspace(-1.0, 1.0, 6)
        Sigma_Q = spd(6, 3)
        mu_s, Sig_s, stats = apply_race_moments(
            mu_Q, Sigma_Q, res["r_bar"], res["Sigma_aug"])
        self.assertTrue(torch.allclose(mu_s, mu_Q, atol=1e-7, rtol=1e-7))
        self.assertTrue(torch.allclose(Sig_s, Sigma_Q, atol=1e-7, rtol=1e-7))
        self.assertEqual(stats["c038_race_mean_changed"], 0)
        self.assertEqual(stats["c038_race_cov_changed"], 0)
        self.assertFalse(mu_s.requires_grad)
        self.assertFalse(Sig_s.requires_grad)
        # no_grad even if inputs require grad
        Rg = R.clone().requires_grad_(True)
        res_g = compute_residual_closure(Rg)
        self.assertFalse(res_g["r_bar"].requires_grad)
        self.assertFalse(res_g["Sigma_aug"].requires_grad)

    # ---- 2. mean formula --------------------------------------------------
    def test_02_residual_mean_formula(self):
        torch.manual_seed(0)
        M, D = 24, 5
        base = torch.randn(M, D, dtype=torch.float64)
        base = base - base.mean(dim=0, keepdim=True)
        offset = torch.tensor([0.4, -0.2, 0.1, 0.3, -0.5], dtype=torch.float64)
        R = base + offset
        res = compute_residual_closure(R)
        r_bar = R.mean(dim=0)
        self.assertTrue(torch.allclose(res["r_bar"], r_bar, atol=1e-12))
        mu_Q = torch.tensor([1.0, 2.0, -1.0, 0.5, 0.25])
        Sigma_Q = spd(D, 7)
        mu_Q0 = mu_Q.clone()
        Sigma_Q0 = Sigma_Q.clone()
        mu_s, Sig_s, stats = apply_race_moments(
            mu_Q, Sigma_Q, res["r_bar"], res["Sigma_aug"],
            mean_gain=0.25, gamma=0.05)
        expected = mu_Q + 0.25 * r_bar.to(dtype=torch.float32)
        self.assertTrue(torch.allclose(mu_s, expected, atol=1e-6, rtol=1e-6))
        # bounded mean movement
        self.assertLessEqual(
            float((mu_s - mu_Q).norm()), 0.25 * float(r_bar.norm()) + 1e-5)
        self.assertAlmostEqual(
            stats["c038_race_mean_shift"], 0.25 * float(r_bar.norm()), places=4)
        # not an A(mu) or adapter(X).mean surrogate
        A_mu = mu_Q + torch.tensor([9.0, -9.0, 0.0, 0.0, 0.0])
        self.assertFalse(torch.allclose(mu_s, A_mu, atol=1e-2))
        # no cloud translation: inputs are not mutated
        self.assertTrue(torch.equal(mu_Q, mu_Q0))
        self.assertTrue(torch.equal(Sigma_Q, Sigma_Q0))

    # ---- 3. trace-preserving PSD augmentation -----------------------------
    def test_03_trace_preserving_augmentation(self):
        v = torch.tensor([10.0, 5.0, 2.0, 1.0, 1.0, 1.0, 1.0, 1.0],
                         dtype=torch.float64)
        R = ordered_residual_from_cov(v, M=12)
        res = compute_residual_closure(R, top_k=8, beta=0.5)
        stats = res["stats"]
        self.assertAlmostEqual(stats["c038_race_residual_trace"], 22.0, places=5)
        self.assertAlmostEqual(stats["c038_race_augmented_trace"], 22.0, places=5)
        self.assertEqual(stats["c038_race_zero_skip"], 0)
        self.assertEqual(stats["c038_race_svd_rank"], 8)
        ev, U = torch.linalg.eigh(res["Sigma_R"])
        ev = ev.flip(0)
        U = U.flip(1)
        vv = ev[:8].clamp_min(0.0)
        bar = vv.mean()
        a = (1.0 + 0.5 * (vv / bar - 1.0)).clamp_min(0.0)
        w = a * (bar * 8.0 / (a * vv).sum())
        self.assertTrue(torch.allclose(res["weights"], w, atol=1e-10))
        self.assertTrue(bool((res["weights"] >= 0).all()))
        self.assertAlmostEqual(float((w * vv).sum()), float(vv.sum()), places=6)
        U_r = U[:, :8]
        expected_aug = (U_r * (w * vv).unsqueeze(0)) @ U_r.t()
        self.assertTrue(torch.allclose(res["Sigma_aug"], expected_aug, atol=1e-8))
        self.assertGreaterEqual(
            float(torch.linalg.eigvalsh(res["Sigma_aug"]).min()), -1e-7)
        Sigma_Q = spd(8, 11)
        _, Sig_race, _ = apply_race_moments(
            torch.zeros(8), Sigma_Q, res["r_bar"], res["Sigma_aug"])
        diff = 0.5 * ((Sig_race - Sigma_Q) + (Sig_race - Sigma_Q).t())
        self.assertGreaterEqual(float(torch.linalg.eigvalsh(diff).min()), -1e-7)
        self.assertAlmostEqual(float(torch.diagonal(diff).sum()), 0.05 * 22.0, places=4)
        # uniform retained energy -> w=1, Sigma_aug = U_r diag(v) U_r^T = Sigma_R
        c = 0.7
        R_uni = ordered_residual_from_cov(torch.full((8,), c, dtype=torch.float64), M=12)
        res_uni = compute_residual_closure(R_uni, top_k=8, beta=0.5)
        self.assertTrue(torch.allclose(
            res_uni["weights"], torch.ones(8, dtype=torch.float64), atol=1e-10))
        self.assertTrue(torch.allclose(res_uni["Sigma_aug"], res_uni["Sigma_R"], atol=1e-10))
        self.assertAlmostEqual(res_uni["stats"]["c038_race_residual_trace"], 8 * c, places=6)
        # single nonzero direction in D=1: trace = 1
        R_one = ordered_residual_from_cov(torch.tensor([1.0], dtype=torch.float64), M=4)
        res_one = compute_residual_closure(R_one, top_k=8, beta=0.5)
        self.assertAlmostEqual(res_one["stats"]["c038_race_residual_trace"], 1.0, places=6)
        self.assertAlmostEqual(res_one["stats"]["c038_race_augmented_trace"], 1.0, places=6)
        # low-rank in D=8: v=[1,0,...,0], top-k cap 8
        R_low = ordered_residual_from_cov(
            torch.tensor([1.0, 0, 0, 0, 0, 0, 0, 0], dtype=torch.float64), M=12)
        res_low = compute_residual_closure(R_low, top_k=8, beta=0.5)
        self.assertAlmostEqual(res_low["stats"]["c038_race_residual_trace"], 1.0, places=6)
        self.assertAlmostEqual(res_low["stats"]["c038_race_augmented_trace"], 1.0, places=6)
        self.assertTrue(torch.isfinite(res_low["Sigma_aug"]).all())
        self.assertGreaterEqual(
            float(torch.linalg.eigvalsh(res_low["Sigma_aug"]).min()), -1e-7)
        # top-8 rank cap on D=12: retained trace excludes the tail
        v12 = torch.arange(12, 0, -1, dtype=torch.float64)
        R12 = ordered_residual_from_cov(v12, M=16)
        res12 = compute_residual_closure(R12, top_k=8, beta=0.5)
        self.assertEqual(res12["stats"]["c038_race_svd_rank"], 8)
        self.assertAlmostEqual(res12["stats"]["c038_race_residual_trace"], 68.0, places=4)
        self.assertAlmostEqual(res12["stats"]["c038_race_augmented_trace"], 68.0, places=4)
        self.assertAlmostEqual(res12["stats"]["c038_race_residual_trace_full"], 78.0, places=4)
        self.assertAlmostEqual(res12["stats"]["c038_race_residual_tail_trace"], 10.0, places=4)

    # ---- 4. zero energy and degenerate inputs -----------------------------
    def test_04_zero_energy_and_degenerate(self):
        R_const = torch.full((10, 4), 0.75)
        res = compute_residual_closure(R_const)
        self.assertEqual(res["stats"]["c038_race_zero_skip"], 1)
        self.assertEqual(float(res["Sigma_aug"].abs().max()), 0.0)
        self.assertAlmostEqual(res["stats"]["c038_race_residual_trace"], 0.0, places=12)
        mu_Q = torch.tensor([1.0, -2.0, 0.5, 0.0])
        Sigma_Q = spd(4, 5)
        Sigma_Q = 0.5 * (Sigma_Q + Sigma_Q.t())
        mu_s, Sig_s, stats = apply_race_moments(
            mu_Q, Sigma_Q, res["r_bar"], res["Sigma_aug"])
        self.assertTrue(torch.equal(Sig_s, Sigma_Q))
        self.assertTrue(torch.allclose(
            mu_s - mu_Q, torch.full((4,), 0.25 * 0.75), atol=1e-6, rtol=0))
        self.assertEqual(stats["c038_race_mean_changed"], 1)
        self.assertEqual(stats["c038_race_cov_changed"], 0)
        # one-direction and mixed energy do not NaN
        for eigs in ([3.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                     [5.0, 0.0, 0.0, 0.0]):
            R = ordered_residual_from_cov(torch.tensor(eigs, dtype=torch.float64), M=12)
            out = compute_residual_closure(R, top_k=8, beta=0.5)
            self.assertTrue(torch.isfinite(out["Sigma_aug"]).all())
            self.assertTrue(math.isfinite(out["stats"]["c038_race_augmented_trace"]))
        # nonfinite inputs raise
        bad = torch.ones(6, 4)
        bad[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            compute_residual_closure(bad)
        bad[0, 0] = float("inf")
        with self.assertRaises(FloatingPointError):
            compute_residual_closure(bad)
        with self.assertRaises(ValueError):
            compute_residual_closure(torch.zeros(1, 4))
        with self.assertRaises(ValueError):
            compute_residual_closure(torch.zeros(4))
        with self.assertRaises(ValueError):
            compute_residual_closure(torch.randn(6, 4), top_k=0)
        with self.assertRaises(ValueError):
            compute_residual_closure(torch.randn(6, 4), beta=-0.1)
        # apply_race_moments fail-closed
        with self.assertRaises(ValueError):
            apply_race_moments(mu_Q, Sigma_Q, torch.zeros(3), res["Sigma_aug"])
        with self.assertRaises(FloatingPointError):
            apply_race_moments(mu_Q, Sigma_Q, torch.full((4,), float("nan")),
                               res["Sigma_aug"])
        # material negative eigenvalue raises; tiny roundoff is clamped
        R_small = torch.randn(8, 2)
        neg_eigs = torch.tensor([-1.0, 0.0], dtype=torch.float64)
        with mock.patch.object(torch.linalg, "eigh",
                               return_value=(neg_eigs, torch.eye(2, dtype=torch.float64))):
            with self.assertRaises(FloatingPointError):
                compute_residual_closure(R_small)
        tiny_eigs = torch.tensor([1.0, -1e-12], dtype=torch.float64)
        with mock.patch.object(torch.linalg, "eigh",
                               return_value=(tiny_eigs, torch.eye(2, dtype=torch.float64))):
            out = compute_residual_closure(R_small)
            self.assertTrue(torch.isfinite(out["Sigma_aug"]).all())

    # ---- 5. target residual collection ------------------------------------
    def test_05_target_residual_collection(self):
        D = 4
        g = torch.Generator().manual_seed(0)
        old_model = torch.nn.Linear(D, D)
        model = torch.nn.Linear(D, D)
        with torch.no_grad():
            for p in old_model.parameters():
                p.copy_(torch.randn(p.shape, generator=g) * 0.5)
            for p in model.parameters():
                p.copy_(torch.randn(p.shape, generator=g) * 0.5)
        old_model.eval()
        model.eval()
        adapter = _RecordingAdapter(D)
        adapter.eval()
        X = torch.randn(10, D, generator=g)
        y = torch.arange(10) % 3
        ds = torch.utils.data.TensorDataset(X, y)
        # input loader is shuffled + drop_last; collection must ignore both
        loader = torch.utils.data.DataLoader(ds, batch_size=4, shuffle=True, drop_last=True)
        appr = types.SimpleNamespace(
            device=torch.device("cpu"), S=D, old_model=old_model, model=model)
        with torch.no_grad():
            exp = adapter(old_model(X)) - model(X)
        adapter.seen_training.clear()
        adapter.seen_samples = 0
        R, stats = collect_boundary_residual(appr, adapter, loader)
        self.assertEqual(tuple(R.shape), (10, D))
        self.assertTrue(torch.allclose(R, exp.float(), atol=1e-6, rtol=1e-6))
        self.assertEqual(stats["c038_race_boundary_samples"], 10)
        self.assertAlmostEqual(
            stats["c038_race_boundary_residual_norm"], float(exp.float().norm()), places=5)
        self.assertAlmostEqual(
            stats["c038_race_boundary_residual_rms"],
            float(exp.float().pow(2).mean().sqrt()), places=5)
        self.assertAlmostEqual(
            stats["c038_race_boundary_residual_absmean"],
            float(exp.float().abs().mean()), places=5)
        self.assertFalse(R.requires_grad)
        self.assertEqual(adapter.seen_samples, 10)
        self.assertEqual(len(adapter.seen_training), 3)
        self.assertTrue(all(flag is False for flag in adapter.seen_training))
        self.assertTrue(all(p.grad is None for p in adapter.parameters()))
        # training-mode adapter and missing old_model fail closed
        adapter.train()
        with self.assertRaises(RuntimeError):
            collect_boundary_residual(appr, adapter, loader)
        adapter.eval()
        appr_no_old = types.SimpleNamespace(
            device=torch.device("cpu"), S=D, old_model=None, model=model)
        with self.assertRaises(RuntimeError):
            collect_boundary_residual(appr_no_old, adapter, loader)

    # ---- 6. map_class parity and RNG isolation ----------------------------
    def test_06_map_class_parity_no_grad(self):
        S = 6
        state_a = QuadratureState("qmc_gaussian_closure", 32, S, 0, torch.device("cpu"))
        state_b = QuadratureState("qmc_gaussian_closure", 32, S, 0, torch.device("cpu"))
        z_hash = tensor_sha256(state_a.Z)
        mu = torch.linspace(-1.0, 1.0, S)
        cov = spd(S, 2)
        torch.manual_seed(5)
        A = torch.nn.Sequential(
            torch.nn.Linear(S, 8), torch.nn.Tanh(), torch.nn.Linear(8, S)).eval()
        for p in A.parameters():
            p.requires_grad_(True)
        R = torch.randn(12, S)
        random.seed(123)
        np.random.seed(123)
        torch.manual_seed(123)
        py_state = random.getstate()
        np_state = np.random.get_state()
        th_state = torch.get_rng_state()
        Y_a, meta_a = state_a.map_class(0, mu, cov, A, torch.device("cpu"))
        res = compute_residual_closure(R)
        mu_s, Sig_s, _ = apply_race_moments(
            Y_a.mean(0), torch.cov(Y_a.t()), res["r_bar"], res["Sigma_aug"])
        self.assertTrue(torch.isfinite(mu_s).all() and torch.isfinite(Sig_s).all())
        self.assertEqual(random.getstate(), py_state)
        self.assertTrue(_np_rng_equal(np.random.get_state(), np_state))
        self.assertTrue(torch.equal(torch.get_rng_state(), th_state))
        Y_b, meta_b = state_b.map_class(0, mu, cov, A, torch.device("cpu"))
        self.assertTrue(torch.equal(Y_a, Y_b))
        self.assertEqual(meta_a["mapped_hash"], meta_b["mapped_hash"])
        self.assertEqual(meta_a["input_hash"], meta_b["input_hash"])
        self.assertEqual(tensor_sha256(state_a.Z), z_hash)
        self.assertTrue(torch.equal(state_a.Z, state_b.Z))
        self.assertFalse(Y_a.requires_grad)
        self.assertTrue(all(p.grad is None for p in A.parameters()))
        self.assertEqual(state_a.cloud_hashes[0], meta_a["mapped_hash"])
        # original Y is returned (float32 detached) and unchanged by RACE helpers
        self.assertEqual(Y_a.dtype, torch.float32)
        self.assertFalse(Y_a.is_leaf and Y_a.requires_grad)

    # ---- 7. state-write contract ------------------------------------------
    def test_07_state_write_contract(self):
        from approach.bicyc_lebt import Appr

        S, n_old, M = 4, 2, 8
        old_env = os.environ.get("GLIA_H6_VARIANT")
        os.environ["GLIA_H6_VARIANT"] = "H6-AR"
        try:
            # --- unrouted path, full strategy ---
            fake = _FakeAppr(S, n_old, M, race_flag=True, strategy="full",
                             shrink=0.1, seed=3)
            fake._init_means = fake.means.clone()
            fake._init_covs = fake.covs.clone()
            loader = _loader_for(fake)
            # Build the actual adapter the same way _adapt_* will; expected
            # residual is computed with the same adapter instance.
            adapter = fake._make_adapter(fake._seed + 2000)
            adapter.load_state_dict(fake._fixed_adapter_state, strict=True)
            adapter.eval()
            R, bstats = collect_boundary_residual(fake, adapter, loader)
            res = compute_residual_closure(R, top_k=8, beta=0.5)
            self.assertEqual(res["stats"]["c038_race_zero_skip"], 0)
            Appr._adapt_unrouted_quadrature(fake, 1, loader, None)
            used_adapter = fake._built_adapters[-1]
            mu_exp, cov_exp, sig_q_exp, mu_q_exp = _expected_race(
                fake, used_adapter, lambda z: used_adapter(z),
                res["r_bar"], res["Sigma_aug"], False)
            for c in range(n_old):
                self.assertTrue(torch.allclose(fake.means[c], mu_exp[c], atol=1e-5, rtol=1e-5))
                self.assertTrue(torch.allclose(fake.covs[c], cov_exp[c], atol=1e-5, rtol=1e-5))
                self.assertTrue(torch.allclose(
                    fake.means[c] - mu_q_exp[c],
                    0.25 * res["r_bar"].to(dtype=torch.float32), atol=1e-5, rtol=1e-5))
            # pre-onset: covs_raw must not be written
            self.assertTrue(torch.equal(fake.covs_raw, torch.full_like(fake.covs, 7.0)))

            # --- unrouted path, diag strategy ---
            fake_d = _FakeAppr(S, n_old, M, race_flag=True, strategy="diag",
                               shrink=0.1, seed=4)
            fake_d._init_means = fake_d.means.clone()
            fake_d._init_covs = fake_d.covs.clone()
            loader_d = _loader_for(fake_d)
            ad_d = fake_d._make_adapter(fake_d._seed + 2000)
            ad_d.load_state_dict(fake_d._fixed_adapter_state, strict=True)
            ad_d.eval()
            R_d, _ = collect_boundary_residual(fake_d, ad_d, loader_d)
            res_d = compute_residual_closure(R_d, top_k=8, beta=0.5)
            Appr._adapt_unrouted_quadrature(fake_d, 1, loader_d, None)
            mu_d, cov_d, _, _ = _expected_race(
                fake_d, fake_d._built_adapters[-1], lambda z: fake_d._built_adapters[-1](z),
                res_d["r_bar"], res_d["Sigma_aug"], False)
            for c in range(n_old):
                self.assertTrue(torch.allclose(fake_d.means[c], mu_d[c], atol=1e-5, rtol=1e-5))
                self.assertTrue(torch.allclose(fake_d.covs[c], cov_d[c], atol=1e-5, rtol=1e-5))
                off_diag = fake_d.covs[c] - torch.diag(torch.diag(fake_d.covs[c]))
                self.assertEqual(float(off_diag.abs().max()), 0.0)

            # --- routed path: covs_raw = Sigma_Q, raw adapter residual vs A_g ---
            fake_r = _FakeAppr(S, n_old, M, race_flag=True, strategy="full",
                               shrink=0.1, use_cov_shrinkage=True, routed=True,
                               seed=5)
            fake_r._init_means = fake_r.means.clone()
            fake_r._init_covs = fake_r.covs.clone()
            loader_r = _loader_for(fake_r)
            ad_r = fake_r._make_adapter(fake_r._seed + 2000)
            ad_r.load_state_dict(fake_r._fixed_adapter_state, strict=True)
            ad_r.eval()
            R_r, _ = collect_boundary_residual(fake_r, ad_r, loader_r)
            res_r = compute_residual_closure(R_r, top_k=8, beta=0.5)
            Appr._adapt_routed(fake_r, 1, loader_r, None)
            used_r = fake_r._built_adapters[-1]
            ctl = fake_r._lebt
            A_g_fn = lambda z: z + ctl.mix * (used_r(z) - z)
            mu_r, cov_r, sig_q_r, _ = _expected_race(
                fake_r, used_r, A_g_fn, res_r["r_bar"], res_r["Sigma_aug"], False)
            for c in range(n_old):
                # C004 hooks shrink active (0.5) is applied after RACE cov_new
                self.assertTrue(torch.allclose(fake_r.means[c], mu_r[c], atol=1e-5, rtol=1e-5))
                self.assertTrue(torch.allclose(
                    fake_r.covs[c], 0.5 * cov_r[c], atol=1e-5, rtol=1e-5))
                self.assertTrue(torch.allclose(
                    fake_r.covs_raw[c], sig_q_r[c], atol=1e-5, rtol=1e-5))
            self.assertEqual(fake_r._h6_hooks.shrink_calls, n_old)

            # --- zero residual: exact parent state on both paths ---
            for routed in (False, True):
                z_on = _FakeAppr(S, n_old, M, race_flag=True, strategy="full",
                                 shrink=0.1, routed=routed, seed=6, zero_residual=True)
                z_off = _FakeAppr(S, n_old, M, race_flag=False, strategy="full",
                                  shrink=0.1, routed=routed, seed=6, zero_residual=True)
                z_on._init_means = z_on.means.clone()
                z_on._init_covs = z_on.covs.clone()
                z_off._init_means = z_off.means.clone()
                z_off._init_covs = z_off.covs.clone()
                l_on = _loader_for(z_on)
                l_off = _loader_for(z_off)
                if routed:
                    Appr._adapt_routed(z_on, 1, l_on, None)
                    Appr._adapt_routed(z_off, 1, l_off, None)
                else:
                    Appr._adapt_unrouted_quadrature(z_on, 1, l_on, None)
                    Appr._adapt_unrouted_quadrature(z_off, 1, l_off, None)
                self.assertTrue(torch.equal(z_on.means, z_off.means))
                self.assertTrue(torch.equal(z_on.covs, z_off.covs))
                self.assertTrue(torch.equal(z_on.covs_raw, z_off.covs_raw))
                if routed:
                    # covs_raw equals the parent Sigma_Q (not a sentinel)
                    self.assertFalse(torch.equal(z_on.covs_raw, z_on.covs))
                else:
                    self.assertTrue(torch.equal(z_on.covs_raw, torch.full_like(z_on.covs, 7.0)))

            # --- off path: no RACE helper calls / no allocations ---
            for routed in (False, True):
                off = _FakeAppr(S, n_old, M, race_flag=False, strategy="full",
                                shrink=0.1, routed=routed, seed=7)
                off._init_means = off.means.clone()
                off._init_covs = off.covs.clone()
                l_off = _loader_for(off)
                with mock.patch.object(pgq_state, "collect_boundary_residual",
                                       side_effect=AssertionError("RACE called off path")), \
                        mock.patch.object(pgq_state, "compute_residual_closure",
                                          side_effect=AssertionError("RACE called off path")), \
                        mock.patch.object(pgq_state, "apply_race_moments",
                                          side_effect=AssertionError("RACE called off path")):
                    if routed:
                        Appr._adapt_routed(off, 1, l_off, None)
                    else:
                        Appr._adapt_unrouted_quadrature(off, 1, l_off, None)
                self.assertFalse(torch.equal(off.means, off._init_means))
        finally:
            if old_env is None:
                os.environ.pop("GLIA_H6_VARIANT", None)
            else:
                os.environ["GLIA_H6_VARIANT"] = old_env

    # ---- 8. dispatch and legacy isolation ---------------------------------
    def test_08_dispatch_and_legacy_isolation(self):
        from approach.bicyc_lebt import _c038_race_enabled

        self.assertFalse(H6InvariantConfig().use_amap_residual_closure)
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(ar.use_amap_residual_closure)
        # inherited C015 fields unchanged
        self.assertEqual(ar.spectral_basis_mode, "whitened_centers_fisher")
        self.assertAlmostEqual(ar.fisher_reg_rel, 0.05)
        self.assertAlmostEqual(ar.fisher_cover, 0.90)
        self.assertTrue(ar.use_adaptive_rank)
        self.assertEqual((ar.min_rank, ar.max_rank), (2, 12))
        self.assertTrue(ar.use_soft_spectral_mask)
        self.assertEqual(ar.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertTrue(ar.use_amap_separability_apg)
        self.assertAlmostEqual(ar.amap_separability_scale, 1.0)
        self.assertTrue(ar.use_apg_support_refresh)
        self.assertFalse(ar.use_continuous_gate)
        self.assertFalse(ar.use_drift_refresh)
        # fields not enabled in the base H6-AR entry stay at their defaults
        self.assertFalse(ar.use_cov_shrinkage)
        self.assertFalse(ar.use_angular_scc)
        self.assertFalse(ar.use_bi_scale_norm)
        self.assertFalse(ar.use_adaptive_old_k)
        self.assertFalse(ar.use_bayes_temp_calib)
        self.assertFalse(ar.use_entropy_fusion)
        # other variants stay off
        for vid in candidate_h6_config_ids():
            if vid in ("legacy", "H6-AR"):
                continue
            cfg = candidate_h6_config(vid)
            self.assertFalse(cfg.use_amap_residual_closure, vid)
        self.assertIsNone(candidate_h6_config("legacy"))
        # runtime gate requires both env variant and cfg flag
        old_env = os.environ.get("GLIA_H6_VARIANT")
        try:
            on_appr = types.SimpleNamespace(
                _h6_hooks=types.SimpleNamespace(cfg=candidate_h6_config("H6-AR")))
            off_appr = types.SimpleNamespace(
                _h6_hooks=types.SimpleNamespace(cfg=H6InvariantConfig()))
            os.environ["GLIA_H6_VARIANT"] = "H6-AR"
            self.assertTrue(_c038_race_enabled(on_appr))
            self.assertFalse(_c038_race_enabled(off_appr))
            self.assertFalse(_c038_race_enabled(types.SimpleNamespace()))
            os.environ["GLIA_H6_VARIANT"] = "C015"
            self.assertFalse(_c038_race_enabled(on_appr))
        finally:
            if old_env is None:
                os.environ.pop("GLIA_H6_VARIANT", None)
            else:
                os.environ["GLIA_H6_VARIANT"] = old_env

    # ---- 9. compact finite JSONL telemetry --------------------------------
    def test_09_telemetry_finite(self):
        from approach.bicyc_lebt import Appr

        S, n_old, M = 4, 2, 8
        old_env = os.environ.get("GLIA_H6_VARIANT")
        os.environ["GLIA_H6_VARIANT"] = "H6-AR"
        try:
            with tempfile.TemporaryDirectory() as td:
                diag_path = os.path.join(td, "pgq_s0.jsonl")
                fake = _FakeAppr(S, n_old, M, race_flag=True, strategy="full",
                                 shrink=0.1, seed=8, diag_path=diag_path)
                fake._init_means = fake.means.clone()
                fake._init_covs = fake.covs.clone()
                loader = _loader_for(fake)
                Appr._adapt_unrouted_quadrature(fake, 1, loader, None)
                with open(diag_path, encoding="utf-8") as fh:
                    lines = [json.loads(line) for line in fh if line.strip()]
                adapt = [r for r in lines if r.get("phase") == "adapt"]
                self.assertEqual(len(adapt), 1)
                rec = adapt[0]
                for key in REQUIRED_COUNTERS:
                    self.assertIn(key, rec)
                    self.assertTrue(math.isfinite(float(rec[key])), key)
                self.assertEqual(rec["c038_race_applied_count"], n_old)
                self.assertEqual(rec["c038_race_finite_after_count"],
                                 rec["c038_race_applied_count"])
                self.assertEqual(rec["c038_race_nonzero_count"], n_old)
                self.assertEqual(rec["c038_race_zero_skip_count"], 0)
                self.assertGreaterEqual(rec["c038_race_mean_changed_count"], 1)
                self.assertGreaterEqual(rec["c038_race_cov_changed_count"], 1)
                self.assertEqual(rec["c038_race_boundary_samples"], M)
                self.assertGreater(rec["c038_race_boundary_residual_norm"], 0.0)
                self.assertGreater(rec["c038_race_residual_trace_to_qmc_mean"], 0.0)
                self.assertAlmostEqual(
                    rec["c038_race_augmented_trace_to_qmc_mean"],
                    0.05 * rec["c038_race_residual_trace_to_qmc_mean"], places=6)
                per_class = rec["c038_race_per_class"]
                self.assertEqual(len(per_class), n_old)
                for i, pc in enumerate(per_class):
                    self.assertEqual(pc["c038_race_class"], i)
                    self.assertEqual(pc["c038_race_applied"], 1)
                    self.assertEqual(pc["c038_race_finite_after"], 1)
                    for k, v in pc.items():
                        if k == "c038_race_per_class":
                            self.fail("nested per-class list is not compact")
                        self.assertTrue(_is_compact_scalar(v), f"{k}={v!r}")
                blob = json.dumps(rec)
                self.assertLess(len(blob), 50000)
                self.assertNotIn("residual_matrix", blob)
                self.assertNotIn("target_matrix", blob)
                # zero residual boundary -> zero-skip counters
                diag_zero = os.path.join(td, "pgq_zero.jsonl")
                zf = _FakeAppr(S, n_old, M, race_flag=True, strategy="full",
                               shrink=0.1, seed=9, diag_path=diag_zero,
                               zero_residual=True)
                zf._init_means = zf.means.clone()
                zf._init_covs = zf.covs.clone()
                Appr._adapt_unrouted_quadrature(zf, 1, _loader_for(zf), None)
                with open(diag_zero, encoding="utf-8") as fh:
                    rec_z = [json.loads(x) for x in fh if x.strip()][0]
                self.assertEqual(rec_z["c038_race_zero_skip_count"], n_old)
                self.assertEqual(rec_z["c038_race_nonzero_count"], 0)
                self.assertEqual(rec_z["c038_race_mean_changed_count"], 0)
                self.assertEqual(rec_z["c038_race_cov_changed_count"], 0)
                self.assertEqual(rec_z["c038_race_finite_after_count"],
                                 rec_z["c038_race_applied_count"])
                self.assertEqual(rec_z["c038_race_boundary_residual_norm"], 0.0)
                for key in REQUIRED_COUNTERS:
                    self.assertTrue(math.isfinite(float(rec_z[key])), key)
        finally:
            if old_env is None:
                os.environ.pop("GLIA_H6_VARIANT", None)
            else:
                os.environ["GLIA_H6_VARIANT"] = old_env

    # ---- 10. integration and protected-source checks ----------------------
    def test_10_integration_and_source_checks(self):
        import approach.bicyc_lebt as bl
        import approach.bicyc_lebt_apg as bla
        import approach.h6_invariant_ops  # noqa: F401
        import approach.pgq_state  # noqa: F401
        from approach.glia61 import config as cfg_mod  # noqa: F401

        self.assertTrue(callable(bl._c038_race_enabled))
        self.assertTrue(callable(bla.Appr))
        for name in ("collect_boundary_residual", "compute_residual_closure",
                     "apply_race_moments", "aggregate_race"):
            self.assertTrue(callable(getattr(pgq_state, name)), name)
        # official eval wrapper and runner remain untouched by RACE
        runner = (ROOT / "fsccl74" / "run_h6_reset.py").read_text(encoding="utf-8")
        self.assertIn("def patch_eval_official", runner)
        self.assertIn('"H6-AR"', runner)
        self.assertNotIn("use_amap_residual_closure", runner)
        self.assertNotIn("c038_race", runner)
        apg_src = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(
            encoding="utf-8")
        self.assertNotIn("use_amap_residual_closure", apg_src)
        self.assertNotIn("c038_race", apg_src)
        # base covs_inverted normalization wiring intact
        bicyc_src = (ROOT / "src" / "approach" / "bicyc.py").read_text(encoding="utf-8")
        self.assertIn("if self.is_normalization:", bicyc_src)
        self.assertIn("covs = self.norm_cov(covs)", bicyc_src)
        self.assertIn("self.covs_inverted = torch.linalg.inv(covs)", bicyc_src)
        # RACE helpers are called only from the two adapt methods
        lebt_src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertEqual(lebt_src.count("pgq_state.collect_boundary_residual"), 2)
        self.assertEqual(lebt_src.count("pgq_state.compute_residual_closure"), 2)
        self.assertEqual(lebt_src.count("pgq_state.apply_race_moments"), 2)
        self.assertEqual(lebt_src.count("pgq_state.aggregate_race"), 2)
        # map_class is untouched (no RACE reference inside pgq_state class)
        pgq_src = (ROOT / "src" / "approach" / "pgq_state.py").read_text(encoding="utf-8")
        self.assertIn("def map_class(self, c: int", pgq_src)
        self.assertNotIn("c038_race", pgq_src.split("class QuadratureState")[1]
                         .split("def collect_boundary_residual")[0])


if __name__ == "__main__":
    unittest.main()
