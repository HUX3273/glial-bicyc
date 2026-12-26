"""C062: angular (unit-sphere) class-centre routing basis U_old.

The canonical H6-AR readout compares L2-normalised features to L2-normalised
stored class means (is_normalization=True -> F.normalize(features) -
F.normalize(self.means)), while the LEBT old-space routing basis U_old is the
eigenbasis of the raw Euclidean class-mean scatter S_b, which weights classes
by squared mean norm.  C062 normalises each stored class centre before
centring, building U_old in the readout's own unit-sphere geometry.  CPU tests
cover config wiring, exact unit-sphere scatter identity, per-class positive
rescale invariance (the defining property of the change), parent parity when
off, spectral bounds of P_D and the telemetry contract.
"""
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, candidate_h6_config, config_hash,
)
from approach.h6_invariant_ops import H6InvariantConfig, H6InvariantHooks  # noqa: E402
from approach.lebt_controller import LEBTController  # noqa: E402

FROZEN_BASE_HASH = "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287"


class _IdentityModel(torch.nn.Module):
    def forward(self, x):
        return x


class _FakeDataset(torch.utils.data.Dataset):
    def __init__(self, n, s, seed=0):
        g = torch.Generator().manual_seed(seed)
        self.x = torch.randn(n, s, generator=g)
        self.y = torch.zeros(n, dtype=torch.long)

    def __len__(self):
        return int(self.x.shape[0])

    def __getitem__(self, i):
        return self.x[i], self.y[i]


class _FakeAppr:
    def __init__(self, means, covs_raw, hooks, device="cpu"):
        self.means = means
        self.covs = covs_raw.clone()
        self.covs_raw = covs_raw
        self._h6_hooks = hooks
        self.model = _IdentityModel()
        self.device = device
        self.nepochs = 10
        self.classifier = "bayes"
        self.is_normalization = True
        self._old_energy = 0.0


def _fixture(seed=11, n_old=24, s=16, n_samples=96):
    g = torch.Generator().manual_seed(seed)
    # Heterogeneous class-mean norms (the observable C062 removes).
    base = torch.randn(n_old, s, generator=g)
    scales = torch.exp(0.9 * torch.randn(n_old, generator=g))
    means = base * scales.unsqueeze(1)
    covs = []
    for _ in range(n_old):
        a = torch.randn(s, s, generator=g) / (s ** 0.5)
        covs.append(a @ a.t() + 0.2 * torch.eye(s))
    covs_raw = torch.stack(covs, 0)
    ds = _FakeDataset(n_samples, s, seed=seed + 1)
    loader = torch.utils.data.DataLoader(ds, batch_size=32, shuffle=False, drop_last=False)
    return means, covs_raw, loader


def _make_cfg(flag):
    return H6InvariantConfig(
        spectral_basis_mode="whitened_centers_fisher",
        fisher_reg_rel=0.05, fisher_cover=0.90,
        use_adaptive_rank=True, min_rank=2, max_rank=12,
        use_soft_spectral_mask=True,
        quadrature_state_mode="qmc_gaussian_closure",
        use_amap_separability_apg=True, amap_separability_scale=1.0,
        use_apg_support_refresh=True,
        use_normalized_center_basis=flag,
    )


def _build(flag, means_override=None):
    means, covs_raw, loader = _fixture()
    if means_override is not None:
        means = means_override
    cfg = _make_cfg(flag)
    hooks = H6InvariantHooks(cfg)
    appr = _FakeAppr(means, covs_raw, hooks)
    ctl = LEBTController(appr, S=16, k_act=4, n_collect=64, tau=0.5,
                         floor_A=0.15, floor_D=0.15, bridge_D=0.55,
                         ca_width=0.7, ov_width=1.0)
    ok = ctl.build(5, appr, loader)
    return ok, ctl, appr, loader, means


def _scatter_basis(centres):
    zc = centres - centres.mean(0, keepdim=True)
    sb = (zc.t() @ zc) / max(1, centres.shape[0])
    sb = 0.5 * (sb + sb.t())
    return torch.linalg.eigh(sb)[1].flip(1)


def _eigvec_alignment(U, V):
    """Mean over columns of U of the max |cosine| against columns of V."""
    return float((U.t() @ V).abs().max(dim=0).values.mean())


class TestC062NormalizedCenterBasis(unittest.TestCase):
    def test_flag_is_h6ar_only_and_frozen_base_is_untouched(self):
        self.assertFalse(H6InvariantConfig().use_normalized_center_basis)
        self.assertTrue(candidate_h6_config("H6-AR").use_normalized_center_basis)
        for name in ("legacy", "", "QMC-GC-C003", "C015", "C018", "C020"):
            cfg = candidate_h6_config(name)
            if cfg is not None:
                self.assertFalse(getattr(cfg, "use_normalized_center_basis", False), name)
        self.assertNotIn("use_normalized_center_basis", " ".join(sorted(FROZEN_H6_EFF)))
        self.assertEqual(config_hash(FROZEN_H6_EFF), FROZEN_BASE_HASH)

    def test_normalized_basis_is_the_unit_sphere_scatter_eigenbasis(self):
        ok, ctl, _appr, _loader, means = _build(True)
        self.assertTrue(ok)
        rec = ctl.records[-1]
        self.assertTrue(rec["c062_normalized_center_basis"])
        self.assertEqual(rec["old_basis_geometry"], "normalized_center_scatter")
        # U_old is an orthonormal eigenbasis of the scatter of L2-normalised centres.
        expected = _scatter_basis(F.normalize(means, p=2, dim=-1, eps=1e-8))
        self.assertGreaterEqual(_eigvec_alignment(ctl.U_old, expected), 1.0 - 1e-4)
        self.assertLess(float((ctl.U_old.t() @ ctl.U_old - torch.eye(16)).abs().max()), 1e-4)
        # Energy profile is a soft-masked normalised spectrum over at most max_rank modes.
        e = ctl._e_old
        self.assertAlmostEqual(float(e.sum()), 1.0, places=5)
        self.assertGreaterEqual(int((e > 0).sum()), 2)
        self.assertLessEqual(int((e > 0).sum()), 12)
        self.assertGreater(float(e[0]), 0.0)
        # Telemetry values are finite and in range.
        self.assertIsNotNone(rec["c062_mean_norm_cv"])
        self.assertGreater(float(rec["c062_mean_norm_cv"]), 0.05)
        self.assertGreaterEqual(float(rec["c062_norm_vs_raw_basis_overlap"]), 0.0)
        self.assertLessEqual(float(rec["c062_norm_vs_raw_basis_overlap"]), 1.0 + 1e-6)

    def test_per_class_positive_rescale_invariance(self):
        # Defining property: per-class positive rescaling of the stored class means
        # must not change the angular routing basis (the raw Euclidean S_b basis is
        # NOT invariant to it).
        ok1, ctl1, _a, _l, means = _build(True)
        g = torch.Generator().manual_seed(23)
        s = torch.exp(1.1 * torch.randn(means.shape[0], generator=g))
        ok2, ctl2, _b, _m, _ = _build(True, means_override=means * s.unsqueeze(1))
        self.assertTrue(ok1 and ok2)
        self.assertGreaterEqual(_eigvec_alignment(ctl1.U_old, ctl2.U_old), 1.0 - 1e-4)
        # The parent raw-scatter basis changes under the same rescaling.
        ok3, ctl3, _c, _n, _ = _build(False)
        ok4, ctl4, _d, _o, _ = _build(False, means_override=means * s.unsqueeze(1))
        self.assertTrue(ok3 and ok4)
        self.assertLess(_eigvec_alignment(ctl3.U_old, ctl4.U_old), 1.0 - 1e-4)

    def test_parent_raw_scatter_parity_when_off(self):
        ok_off, ctl_off, _a, loader, means = _build(False)
        ok_on, ctl_on, _b, _l, _m = _build(True)
        self.assertTrue(ok_off and ok_on)
        rec_off = ctl_off.records[-1]
        self.assertFalse(rec_off["c062_normalized_center_basis"])
        self.assertIsNone(rec_off["c062_mean_norm_cv"])
        self.assertIsNone(rec_off["c062_norm_vs_raw_basis_overlap"])
        self.assertEqual(rec_off["old_basis_geometry"], "whitened_centers_fisher")
        # Flag off reproduces the parent raw Euclidean class-centre eigenbasis.
        raw_expected = _scatter_basis(means)
        self.assertGreaterEqual(_eigvec_alignment(ctl_off.U_old, raw_expected), 1.0 - 1e-4)
        # The two bases differ on the heterogeneous-norm fixture.
        self.assertLess(_eigvec_alignment(ctl_off.U_old, ctl_on.U_old), 1.0 - 1e-4)
        self.assertGreater(float((ctl_off.P_D - ctl_on.P_D).abs().max()), 1e-4)

    def test_pd_spectrum_bounds_hold_on_both_paths(self):
        for flag in (False, True):
            ok, ctl, _a, _l, _m = _build(flag)
            self.assertTrue(ok)
            ev = torch.linalg.eigvalsh(ctl.P_D.double())
            self.assertGreaterEqual(float(ev.min()), 0.15 - 1e-5)
            self.assertLessEqual(float(ev.max()), 1.0 + 1e-5)
            self.assertLess(float((ctl.P_D - ctl.P_D.t()).abs().max()), 1e-6)
            self.assertGreaterEqual(float(ctl.M_D.min()), 0.15 - 1e-6)
            self.assertLessEqual(float(ctl.M_D.max()), 1.0 + 1e-6)

    def test_glial_diag_exposes_c062_telemetry(self):
        ok, ctl, _a, _l, _m = _build(True)
        self.assertTrue(ok)
        rec = ctl.glial_diag(5)
        self.assertTrue(rec["c062_normalized_center_basis"])
        self.assertIsNotNone(rec["c062_mean_norm_cv"])
        self.assertIsNotNone(rec["c062_norm_vs_raw_basis_overlap"])
        self.assertEqual(rec["old_basis_geometry"], "normalized_center_scatter")
        self.assertIsNotNone(rec["P_D_trace"])


if __name__ == "__main__":
    unittest.main()
