"""C076 VMMP: view-matched two-component mixture prototypes.

CPU contract tests (no GPU, no training).  Covers:
  V1  flag exists only on H6-AR (VMMP true, TTFC false) and env override;
  V2  compute_view_moments exact per-view mean/cov/raw and diag/shrink;
  V3  append/snapshot view state ordering and fallback from pooled state;
  V4  build_view_precisions exact parent shrink/sym/norm/inv pipeline;
  V5  two_view_mixture_dist exact matched-view score, parent reduction,
      view-swap symmetry and decision-change counting;
  V6  transport_view_moments exact component-wise transport with a
      deterministic cloud, no RNG consumption, identity/linear maps;
  V7  eval integration through bicyc.Appr.eval on a flip-sensitive model:
      VMMP ON equals manual matched-view argmin, flag-off equals parent
      single-view argmin, counters accumulate, env kill switch works;
  V8  source wiring across bicyc.py, bicyc_lebt.py, bicyc_lebt_apg.py and
      config enablement on H6-AR only.
"""
import os
import sys
import types
import unittest
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c076_vmmp as VMMP  # noqa: E402
from approach.glia61.config import (candidate_h6_config,  # noqa: E402
                                    candidate_h6_config_ids)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _shrink_cov(cov, alpha1=1.0, alpha2=0.0):
    if alpha2 == -1.0:
        return cov + alpha1 * torch.eye(cov.shape[0], device=cov.device)
    diag_mean = torch.mean(torch.diagonal(cov))
    eye = torch.eye(cov.shape[0], device=cov.device)
    mask = eye == 0.0
    off = torch.mean(cov[mask]) if mask.any() else torch.tensor(0.0, device=cov.device)
    return cov + alpha1 * diag_mean * eye + alpha2 * off * (1 - eye) + 1e-8 * eye


def _sym(cov):
    return 0.5 * (cov + cov.t())


def _norm_cov(covs):
    diag = torch.diagonal(covs, dim1=1, dim2=2)
    std = torch.sqrt(diag + 1e-12)
    return covs / (std.unsqueeze(2) @ std.unsqueeze(1) + 1e-12)


def _parent_precision(cov):
    c = _sym(_shrink_cov(cov, 3))
    std = torch.sqrt(torch.diagonal(c) + 1e-12)
    c = c / (std.unsqueeze(1) * std.unsqueeze(0) + 1e-12)
    return torch.linalg.inv(c)


def _spd(dim, seed):
    g = torch.Generator().manual_seed(int(seed))
    a = torch.randn(dim, dim, generator=g)
    return a @ a.T / dim + 0.5 * torch.eye(dim)


def _parent_dist(z, means, precs, normalize=True):
    if normalize:
        diff = (F.normalize(z, p=2, dim=-1).unsqueeze(1)
                - F.normalize(means, p=2, dim=-1).unsqueeze(0))
    else:
        diff = z.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ precs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)


class TestC076VMMP(unittest.TestCase):
    def test_config_flags_only_on_h6_ar(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg.use_two_view_mixture_prototypes))
        # TTFC remains present in the H6-AR table as the inherited fallback;
        # the VMMP branch precedes it whenever view state is present.
        self.assertTrue(bool(cfg.use_two_view_flip_consistent_readout))
        self.assertFalse(bool(H6InvariantConfig().use_two_view_mixture_prototypes))
        self.assertIsNone(candidate_h6_config("legacy"))
        for name in candidate_h6_config_ids():
            if name in ("legacy", "H6-AR"):
                continue
            cfg = candidate_h6_config(name)
            if cfg is not None:
                self.assertFalse(bool(cfg.use_two_view_mixture_prototypes), name)

    def test_flag_enabled_respects_env_override(self):
        cfg = candidate_h6_config("H6-AR")
        old = os.environ.pop("GLIA_H6_VMMP", None)
        try:
            self.assertTrue(VMMP.flag_enabled(cfg))
            self.assertFalse(VMMP.flag_enabled(None))
            self.assertFalse(VMMP.flag_enabled(H6InvariantConfig()))
            os.environ["GLIA_H6_VMMP"] = "0"
            self.assertFalse(VMMP.flag_enabled(cfg))
        finally:
            os.environ.pop("GLIA_H6_VMMP", None)
            if old is not None:
                os.environ["GLIA_H6_VMMP"] = old

    def test_compute_view_moments_exact(self):
        g = torch.Generator().manual_seed(7)
        F0 = torch.randn(9, 5, generator=g)
        F1 = torch.randn(9, 5, generator=g) * 1.5 + 0.4
        means, covs, covs_raw = VMMP.compute_view_moments(
            F0, F1, _shrink_cov, shrink=0.0, diag=False)
        self.assertEqual(tuple(means.shape), (2, 5))
        self.assertEqual(tuple(covs.shape), (2, 5, 5))
        self.assertTrue(torch.allclose(means[0], F0.mean(0)))
        self.assertTrue(torch.allclose(means[1], F1.mean(0)))
        self.assertTrue(torch.allclose(covs_raw[0], torch.cov(F0.T)))
        self.assertTrue(torch.allclose(covs_raw[1], torch.cov(F1.T)))
        self.assertTrue(torch.allclose(covs[0], torch.cov(F0.T) + 1e-8 * torch.eye(5)))
        # shrink + diag path
        means2, covs2, _ = VMMP.compute_view_moments(
            F0, F1, _shrink_cov, shrink=0.3, diag=True)
        self.assertEqual(tuple(means2.shape), (2, 5))
        for s in range(2):
            self.assertTrue(torch.allclose(
                covs2[s], torch.diag(torch.diag(covs2[s]))))
        with self.assertRaises(Exception):
            VMMP.compute_view_moments(F0[:1], F1[:1], _shrink_cov)

    def test_append_and_snapshot_view_state(self):
        g = torch.Generator().manual_seed(8)
        vm = torch.randn(2, 2, 4, generator=g)
        vc = torch.stack([_spd(4, 100 + i) for i in range(4)]).reshape(2, 2, 4, 4)
        nm = torch.randn(3, 2, 4, generator=g)
        nc = torch.stack([_spd(4, 200 + i) for i in range(6)]).reshape(3, 2, 4, 4)
        em, ec = VMMP.append_view_state(None, None, vm, vc)
        self.assertTrue(torch.equal(em, vm))
        self.assertTrue(torch.equal(ec, vc))
        am, ac = VMMP.append_view_state(em, ec, nm, nc)
        self.assertEqual(tuple(am.shape), (5, 2, 4))
        self.assertEqual(tuple(ac.shape), (5, 2, 4, 4))
        self.assertTrue(torch.equal(am[:2], vm))
        self.assertTrue(torch.equal(am[2:], nm))
        old_m = torch.randn(3, 4, generator=g)
        old_c = torch.stack([_spd(4, 300 + i) for i in range(3)])
        sm, sc = VMMP.snapshot_old_views(old_m, old_c, am, ac)
        self.assertTrue(torch.equal(sm, am[:3]))
        self.assertTrue(torch.equal(sc, ac[:3]))
        fm, fc = VMMP.snapshot_old_views(old_m, old_c, None, None)
        self.assertEqual(tuple(fm.shape), (3, 2, 4))
        self.assertTrue(torch.equal(fm[:, 0, :], old_m))
        self.assertTrue(torch.equal(fm[:, 1, :], old_m))
        self.assertEqual(tuple(fc.shape), (3, 2, 4, 4))
        self.assertTrue(torch.equal(fc[:, 1], old_c))

    def test_build_view_precisions_exact(self):
        dim, C = 5, 3
        vc = torch.stack([_spd(dim, 400 + i) for i in range(C * 2)]).reshape(C, 2, dim, dim)
        p = VMMP.build_view_precisions(vc, _shrink_cov, _sym, _norm_cov, True)
        self.assertEqual(tuple(p.shape), (C, 2, dim, dim))
        for c in range(C):
            for s in range(2):
                ref = _parent_precision(vc[c, s])
                self.assertTrue(torch.allclose(p[c, s], ref, atol=1e-5))
                ev = torch.linalg.eigvalsh(0.5 * (p[c, s] + p[c, s].t()))
                self.assertGreater(float(ev.min()), 0.0)
        p_raw = VMMP.build_view_precisions(vc, _shrink_cov, _sym, _norm_cov, False)
        for c in range(C):
            ref = torch.linalg.inv(_sym(_shrink_cov(vc[c, 0], 3)))
            self.assertTrue(torch.allclose(p_raw[c, 0], ref, atol=1e-5))

    def test_two_view_mixture_dist_exact_and_symmetry(self):
        g = torch.Generator().manual_seed(9)
        C, dim, nb = 4, 6, 7
        z_pos = torch.randn(nb, dim, generator=g)
        z_neg = torch.randn(nb, dim, generator=g)
        vm = torch.randn(C, 2, dim, generator=g)
        vp = torch.stack([_spd(dim, 500 + i) for i in range(C * 2)]).reshape(C, 2, dim, dim)
        dist, (d_pos, d_neg) = VMMP.two_view_mixture_dist(z_pos, z_neg, vm, vp, True)
        ref_pos = _parent_dist(z_pos, vm[:, 0], vp[:, 0], True)
        ref_neg = _parent_dist(z_neg, vm[:, 1], vp[:, 1], True)
        self.assertTrue(torch.allclose(d_pos, ref_pos, atol=1e-6))
        self.assertTrue(torch.allclose(d_neg, ref_neg, atol=1e-6))
        self.assertTrue(torch.allclose(dist, 0.5 * (ref_pos + ref_neg), atol=1e-6))
        # unnormalised path
        dist2, _ = VMMP.two_view_mixture_dist(z_pos, z_neg, vm, vp, False)
        ref2 = 0.5 * (_parent_dist(z_pos, vm[:, 0], vp[:, 0], False)
                      + _parent_dist(z_neg, vm[:, 1], vp[:, 1], False))
        self.assertTrue(torch.allclose(dist2, ref2, atol=1e-6))
        # view-swap symmetry
        vm_sw = torch.stack([vm[:, 1], vm[:, 0]], dim=1)
        vp_sw = torch.stack([vp[:, 1], vp[:, 0]], dim=1)
        dist_sw, _ = VMMP.two_view_mixture_dist(z_neg, z_pos, vm_sw, vp_sw, True)
        self.assertTrue(torch.allclose(dist, dist_sw, atol=1e-6))
        # degenerate equal components and identical views reduce to parent
        m0 = vm[:, 0]
        p0 = vp[:, 0]
        vm_eq = torch.stack([m0, m0], dim=1)
        vp_eq = torch.stack([p0, p0], dim=1)
        dist_eq, _ = VMMP.two_view_mixture_dist(z_pos, z_pos.clone(), vm_eq, vp_eq, True)
        ref_eq = _parent_dist(z_pos, m0, p0, True)
        self.assertTrue(torch.allclose(dist_eq, ref_eq, atol=1e-6))
        # decision change counting
        a = torch.tensor([[0.1, 0.9], [0.2, 0.8]])
        b = torch.tensor([[0.9, 0.1], [0.2, 0.8]])
        st = VMMP.decision_change_stats(a, b)
        self.assertEqual(st["changed"], 1.0)
        self.assertAlmostEqual(st["changed_frac"], 0.5)
        self.assertEqual(VMMP.decision_change_stats(None, None)["changed"], 0.0)

    def test_transport_view_moments_exact_no_rng(self):
        g = torch.Generator().manual_seed(10)
        C, dim = 2, 4
        vm = torch.randn(C, 2, dim, generator=g)
        vc = torch.stack([_spd(dim, 600 + i) for i in range(C * 2)]).reshape(C, 2, dim, dim)
        eps = torch.randn(4, dim, generator=g)

        def cloud_fn(mu, cov):
            return mu.unsqueeze(0) + eps, {"mode": "test"}

        def A_identity(x):
            return x

        rng_before = torch.get_rng_state().clone()
        nm, nc = VMMP.transport_view_moments(
            vm, vc, A_identity, cloud_fn, _shrink_cov, shrink=0.0, diag=False)
        self.assertTrue(torch.equal(torch.get_rng_state(), rng_before))
        for c in range(C):
            for s in range(2):
                Y = vm[c, s].unsqueeze(0) + eps
                self.assertTrue(torch.allclose(nm[c, s], Y.mean(0), atol=1e-6))
                ref_cov = _shrink_cov(torch.cov(Y.t()), 0.0)
                self.assertTrue(torch.allclose(nc[c, s], ref_cov, atol=1e-6))
        # linear map check
        W = torch.randn(dim, dim, generator=g)
        b = torch.randn(dim, generator=g)

        def A_linear(x):
            return x @ W.t() + b

        nm2, nc2 = VMMP.transport_view_moments(
            vm, vc, A_linear, cloud_fn, _shrink_cov, shrink=0.1, diag=True)
        for c in range(C):
            for s in range(2):
                Y = (vm[c, s].unsqueeze(0) + eps) @ W.t() + b
                self.assertTrue(torch.allclose(nm2[c, s], Y.mean(0), atol=1e-6))
                ref = _shrink_cov(torch.cov(Y.t()), 0.1)
                self.assertTrue(torch.allclose(nc2[c, s], torch.diag(torch.diag(ref)), atol=1e-6))
        with self.assertRaises(Exception):
            VMMP.transport_view_moments(vm[:, 0], vc, A_identity, cloud_fn, _shrink_cov)

    def test_eval_integration_and_kill_switch(self):
        try:
            import torchmetrics  # noqa: F401
        except ModuleNotFoundError:
            self.skipTest("torchmetrics unavailable in this environment")
        from approach import bicyc as bicyc_mod

        class _FlipModel(nn.Module):
            def __init__(self):
                super().__init__()
                g = torch.Generator().manual_seed(31)
                self.w = nn.Parameter(
                    torch.randn(6, 3 * 8 * 8, generator=g), requires_grad=False)

            def forward(self, x):
                return x.reshape(x.shape[0], -1) @ self.w.t()

        class _Dummy:
            def __init__(self, model, means, precs, vm, vp, cfg):
                self.device = torch.device("cpu")
                self.model = model
                self.means = means.detach().clone()
                self.covs_inverted = precs.detach().clone()
                self._vmmp_means = vm.detach().clone()
                self._vmmp_prec = vp.detach().clone()
                self.classifier = "bayes"
                self.is_normalization = True
                self.classes_in_tasks = [int(means.shape[0])]
                self.task_offset = [0]
                self._h6_hooks = types.SimpleNamespace(cfg=cfg)

        torch.manual_seed(32)
        model = _FlipModel()
        dim, C, nb = 6, 4, 10
        g = torch.Generator().manual_seed(33)
        images = torch.randn(nb, 3, 8, 8, generator=g)
        targets = torch.arange(nb) % C
        loader = [(images, targets)]
        means = torch.randn(C, dim, generator=g)
        precs = torch.stack([_parent_precision(_spd(dim, 700 + c)) for c in range(C)])
        vm = torch.randn(C, 2, dim, generator=g)
        vc = torch.stack([_spd(dim, 800 + i) for i in range(C * 2)]).reshape(C, 2, dim, dim)
        vp = VMMP.build_view_precisions(vc, _shrink_cov, _sym, _norm_cov, True)

        z_pos = model(images)
        z_neg = model(torch.flip(images, dims=(3,)))
        d_vmmp, _ = VMMP.two_view_mixture_dist(z_pos, z_neg, vm, vp, True)
        d_parent = _parent_dist(z_pos, means, precs, True)
        exp_vmmp = float((torch.argmin(d_vmmp, dim=1) == targets).float().mean())
        exp_parent = float((torch.argmin(d_parent, dim=1) == targets).float().mean())
        self.assertFalse(bool(torch.allclose(d_vmmp, d_parent)))

        cfg_on = H6InvariantConfig(use_two_view_mixture_prototypes=True)
        dummy_on = _Dummy(model, means, precs, vm, vp, cfg_on)
        _, _, acc_on = bicyc_mod.Appr.eval(dummy_on, 0, loader)
        self.assertAlmostEqual(float(acc_on), exp_vmmp, places=6)
        self.assertGreaterEqual(float(getattr(dummy_on, "_vmmp_eval_queries", 0.0)), nb)

        old = os.environ.pop("GLIA_H6_VMMP", None)
        os.environ["GLIA_H6_VMMP"] = "0"
        try:
            dummy_kill = _Dummy(model, means, precs, vm, vp, cfg_on)
            _, _, acc_kill = bicyc_mod.Appr.eval(dummy_kill, 0, loader)
            self.assertAlmostEqual(float(acc_kill), exp_parent, places=6)
            self.assertEqual(float(getattr(dummy_kill, "_vmmp_eval_queries", 0.0)), 0.0)
        finally:
            os.environ.pop("GLIA_H6_VMMP", None)
            if old is not None:
                os.environ["GLIA_H6_VMMP"] = old

        # flag off -> parent single-view path even if auxiliary state exists
        dummy_off = _Dummy(model, means, precs, vm, vp, H6InvariantConfig())
        _, _, acc_off = bicyc_mod.Appr.eval(dummy_off, 0, loader)
        self.assertAlmostEqual(float(acc_off), exp_parent, places=6)
        self.assertEqual(float(getattr(dummy_off, "_vmmp_eval_queries", 0.0)), 0.0)

    def test_source_wiring(self):
        bc = (ROOT / "src" / "approach" / "bicyc.py").read_text(encoding="utf-8")
        self.assertIn("h6_c076_vmmp.flag_enabled", bc)
        self.assertIn("compute_view_moments", bc)
        self.assertIn("build_view_precisions", bc)
        self.assertIn("two_view_mixture_dist", bc)
        self.assertIn("_vmmp_eval_queries", bc)
        lb = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("transport_view_moments", lb)
        self.assertIn("snapshot_old_views", lb)
        lba = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c076_vmmp.flag_enabled", lba)
        self.assertIn('"event": "h6_c076_vmmp"', lba)
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_two_view_mixture_prototypes=True", cfg)
        self.assertIn("use_two_view_flip_consistent_readout=True", cfg)


if __name__ == "__main__":
    unittest.main()
