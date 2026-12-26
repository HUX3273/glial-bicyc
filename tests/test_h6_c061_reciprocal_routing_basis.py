"""C061: reciprocal LEBT routing basis for the old->new transport map A_g.

Parent H6-AR gates the new->old map D_g in the consolidated old-space
discriminative basis U_old (P_D = U_old M_D U_old^T, M_D from ca_old) and the
old->new map A_g in the unsupervised new-space co-activation basis U_new
(P_A = U_new M_A U_new^T, M_A = floor_A + (1-floor_A) ca_new).  C061 gates A_g
in the SAME consolidated basis (U_new := U_old, so ca_new == ca_old and
M_A = floor_A + (1-floor_A) ca_old), restoring spectral reciprocity between the
two transport maps.  CPU tests cover config wiring, the reciprocal identity,
spectral bounds, the P_A >= P_D ordering, parent parity when off, and the
telemetry contract.
"""
import sys
import types
import unittest
from pathlib import Path

import torch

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


def _fixture(seed=7, n_old=12, s=16, n_new=10, n_samples=96):
    g = torch.Generator().manual_seed(seed)
    means = torch.randn(n_old, s, generator=g) * 1.5
    covs = []
    for _ in range(n_old):
        a = torch.randn(s, s, generator=g) / (s ** 0.5)
        covs.append(a @ a.t() + 0.2 * torch.eye(s))
    covs_raw = torch.stack(covs, 0)
    # Current-task features: two clusters with a different orientation from means.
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
        use_reciprocal_routing_basis=flag,
    )


def _build(flag):
    means, covs_raw, loader = _fixture()
    cfg = _make_cfg(flag)
    hooks = H6InvariantHooks(cfg)
    appr = _FakeAppr(means, covs_raw, hooks)
    ctl = LEBTController(appr, S=16, k_act=4, n_collect=64, tau=0.5,
                         floor_A=0.15, floor_D=0.15, bridge_D=0.55,
                         ca_width=0.7, ov_width=1.0)
    ok = ctl.build(5, appr, loader)
    return ok, ctl, appr, loader


class TestC061ReciprocalRoutingBasis(unittest.TestCase):
    def test_flag_is_h6ar_only_and_frozen_base_is_untouched(self):
        self.assertFalse(H6InvariantConfig().use_reciprocal_routing_basis)
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(ar.use_reciprocal_routing_basis)
        for name in ("legacy", "", "QMC-GC-C003", "C015", "C018", "C020"):
            cfg = candidate_h6_config(name)
            if cfg is not None:
                self.assertFalse(getattr(cfg, "use_reciprocal_routing_basis", False), name)
        # The frozen H6_eff base (and its registered hash) is untouched.
        self.assertNotIn("use_reciprocal_routing_basis", " ".join(sorted(FROZEN_H6_EFF)))
        self.assertEqual(config_hash(FROZEN_H6_EFF), FROZEN_BASE_HASH)

    def test_reciprocal_identity_holds_when_enabled(self):
        ok, ctl, _appr, _loader = _build(True)
        self.assertTrue(ok)
        rec = ctl.records[-1]
        self.assertTrue(rec["c061_reciprocal_basis"])
        self.assertTrue(rec["c061_reciprocal_applied"])
        # U_new is the old-space discriminative basis; ca_new == ca_old exactly.
        self.assertTrue(bool(torch.equal(ctl.U_new, ctl.U_old)))
        self.assertAlmostEqual(rec["c061_ca_new_minus_ca_old_max"], 0.0, places=7)
        self.assertAlmostEqual(rec["c061_pa_minus_reciprocal_max"], 0.0, places=5)
        self.assertLess(float((ctl.M_A - (ctl.floor_A + (1.0 - ctl.floor_A) * ctl.ca)).abs().max()),
                        1e-6)
        # P_A = floor_A I + (1-floor_A) U_old diag(ca_old) U_old^T is symmetric PSD
        # with spectrum inside [floor_A, 1].
        eye = torch.eye(ctl.S)
        expected = ctl.floor_A * eye + (1.0 - ctl.floor_A) * ((ctl.U_old * ctl.ca) @ ctl.U_old.t())
        self.assertLess(float((ctl.P_A - expected).abs().max()), 1e-5)
        self.assertLess(float((ctl.P_A - ctl.P_A.t()).abs().max()), 1e-6)
        ev = torch.linalg.eigvalsh(ctl.P_A.double())
        self.assertGreaterEqual(float(ev.min()), ctl.floor_A - 1e-5)
        self.assertLessEqual(float(ev.max()), 1.0 + 1e-5)

    def test_parent_basis_is_different_and_off_is_inert(self):
        ok_off, ctl_off, _a, loader = _build(False)
        ok_on, ctl_on, _b, _l = _build(True)
        self.assertTrue(ok_off and ok_on)
        rec_off = ctl_off.records[-1]
        self.assertFalse(rec_off["c061_reciprocal_basis"])
        self.assertFalse(rec_off["c061_reciprocal_applied"])
        self.assertIsNone(rec_off["c061_parent_basis_overlap"])
        # Parent: U_new is the hypergraph co-activation basis, not U_old.
        self.assertFalse(bool(torch.equal(ctl_off.U_new, ctl_off.U_old)))
        self.assertGreater(float((ctl_off.P_A - ctl_on.P_A).abs().max()), 1e-6)
        # Off path reproduces the parent formula P_A = floor_A I + (1-floor_A)
        # U_new diag(ca_new) U_new^T exactly.
        eye = torch.eye(ctl_off.S)
        parent = ctl_off.floor_A * eye + (1.0 - ctl_off.floor_A) * (
            (ctl_off.U_new * ctl_off.ca_new) @ ctl_off.U_new.t())
        self.assertLess(float((ctl_off.P_A - parent).abs().max()), 1e-5)
        # Off path telemetry is inert: ca_new differs from ca_old in general.
        self.assertFalse(bool(torch.equal(ctl_off.ca_new, ctl_off.ca)))
        # The reciprocal overlap diagnostic is a proper cosine-like number.
        ov = ctl_on.records[-1]["c061_parent_basis_overlap"]
        self.assertTrue(0.0 <= float(ov) <= 1.0 + 1e-6)

    def test_pa_dominates_pd_in_the_shared_basis(self):
        ok, ctl, _appr, _loader = _build(True)
        self.assertTrue(ok)
        # M_A - M_D = (1-floor_A) ca_old - [(1-floor_D) core + bridge_D bridge]
        #           = 0.30 * ca_old * ov_old >= 0 for the frozen constants.
        diff = ctl.M_A - ctl.M_D
        self.assertGreaterEqual(float(diff.min()), -1e-6)
        ev = torch.linalg.eigvalsh((ctl.P_A - ctl.P_D).double())
        self.assertGreaterEqual(float(ev.min()), -1e-5)
        self.assertGreaterEqual(float(ctl.P_A.trace()), float(ctl.P_D.trace()) - 1e-5)

    def test_glial_diag_exposes_c061_telemetry(self):
        ok, ctl, appr, _loader = _build(True)
        self.assertTrue(ok)
        rec = ctl.glial_diag(5)
        self.assertTrue(rec["c061_reciprocal_basis"])
        self.assertTrue(rec["c061_reciprocal_applied"])
        self.assertIsNotNone(rec["c061_parent_basis_overlap"])
        self.assertLess(float(rec["c061_ca_new_minus_ca_old_max"]), 1e-7)
        self.assertLess(float(rec["c061_pa_minus_reciprocal_max"]), 1e-5)
        self.assertIsNotNone(rec["M_A_mean"])
        self.assertIsNotNone(rec["P_A_trace"])


if __name__ == "__main__":
    unittest.main()
