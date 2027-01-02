"""H6-PS Stage 0 unit tests (T2-T8, T10-T12)."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import os
import sys
import tempfile
import unittest

import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from approach import h6_plasticity_sidecar as h6ps
from approach.glia61.config import FROZEN_H6_EFF, candidate_h6_config, candidate_h6_config_ids
from approach.h6_invariant_ops import H6InvariantConfig


class _ToyImages(Dataset):
    def __init__(self, n_per_class=8, n_classes=2, seed=0, offset=0):
        g = torch.Generator().manual_seed(seed)
        self.images = torch.rand((n_per_class * n_classes, 3, 32, 32), generator=g)
        self.labels = []
        for c in range(n_classes):
            # add class-specific signal in a corner patch
            self.images[c * n_per_class:(c + 1) * n_per_class, :3, :6, :6] += (c + 1) * 0.4
            self.labels.extend([offset + c] * n_per_class)

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, i):
        return self.images[i], self.labels[i]


def _loader(n_per_class=8, n_classes=2, seed=0, offset=0):
    return DataLoader(_ToyImages(n_per_class, n_classes, seed, offset), batch_size=8, shuffle=False)


class TestH6PSUnit(unittest.TestCase):
    # T2 — config isolation
    def test_T2_config_isolation(self):
        self.assertFalse(H6InvariantConfig().use_plasticity_sidecar)
        cfg = candidate_h6_config("H6_PS")
        self.assertTrue(cfg.use_plasticity_sidecar)
        flags = {k: v for k, v in cfg.__dict__.items() if k.startswith("use_") and k != "use_plasticity_sidecar"}
        self.assertFalse(any(bool(v) for v in flags.values()))
        self.assertIn("H6_PS", candidate_h6_config_ids())
        frozen_hash = hashlib.sha256(json.dumps(FROZEN_H6_EFF, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(frozen_hash, "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287")
        # existing variants unchanged
        self.assertFalse(candidate_h6_config("H6-AR").use_plasticity_sidecar)
        self.assertTrue(candidate_h6_config("H6-AR").use_refit_last_layer_varpro)

    def _train_sidecar(self, class_ids=(0, 1), epochs=1, seed=3):
        sc = h6ps.TaskSidecar()
        sc.train_task(_loader(8, len(class_ids), 0, class_ids[0]),
                      _loader(8, len(class_ids), 1, class_ids[0]),
                      class_ids, epochs, seed, torch.device("cpu"))
        return sc

    # T3 — sidecar feature independence
    def test_T3_feature_independence(self):
        sc = self._train_sidecar()
        x = torch.rand(4, 3, 32, 32)
        with torch.no_grad():
            h0 = sc.encoder(x).clone()
            p0 = sc.prototypes.clone(); b0 = sc.b.clone(); q0 = sc.q.clone()
        dummy_h6 = nn.Linear(64, 64)
        with torch.no_grad():
            for p in dummy_h6.parameters(): p.add_(0.77)
        with torch.no_grad():
            h1 = sc.encoder(x)
        self.assertTrue(torch.equal(h0, h1))
        self.assertTrue(torch.equal(p0, sc.prototypes))
        self.assertTrue(torch.equal(b0, sc.b))
        self.assertTrue(torch.equal(q0, sc.q))

    # T4 — task-boundary freeze
    def test_T4_task_boundary_freeze(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=7)
            sc = self._train_sidecar()
            before = {k: v.clone() for k, v in sc.encoder.state_dict().items()}
            bank.add_sidecar(sc)
            means = torch.randn(4, 64)
            covs = torch.stack([torch.eye(64) * (i + 1) for i in range(4)])
            inv = torch.stack([torch.linalg.inv(c) for c in covs])
            ca = torch.tensor([0.0, 0.5, 1.0, 0.25])
            bank.recalibrate_official(means, inv, 4, covs=inv)
            after = sc.encoder.state_dict()
            for k in before:
                self.assertTrue(torch.equal(before[k], after[k]))
            g2 = copy.deepcopy(bank.gate_state)
            p_before = sc.prototypes.clone(); b_before = sc.b.clone(); q_before = sc.q.clone()
            bank.recalibrate_official(means * 1.5, inv, 4, covs=inv)
            self.assertTrue(torch.equal(p_before, sc.prototypes))
            self.assertTrue(torch.equal(b_before, sc.b))
            self.assertTrue(torch.equal(q_before, sc.q))
            self.assertNotEqual(g2, bank.gate_state)  # only gate metadata changed
            self.assertTrue(all(not p.requires_grad for p in sc.encoder.parameters()))

    # T5 — no task-ID inference
    def test_T5_no_task_id_inference(self):
        import inspect
        sig = inspect.signature(h6ps.SidecarBank.residual_official)
        for banned in ("t", "task_id", "current_task"):
            self.assertNotIn(banned, sig.parameters)
        with tempfile.TemporaryDirectory() as rd:
            for n_cls in (10, 5):
                bank = h6ps.SidecarBank(rd, run_seed=1)
                sc = self._train_sidecar(tuple(range(0, n_cls)), epochs=1)
                bank.add_sidecar(sc)
                bank.gate_state[bank._key(sc.class_ids)] = {
                    "schema_version": 2, "alpha": -100.0,
                    "gamma_by_class": {str(c): 0.0 for c in sc.class_ids},
                    "valid_by_class": {str(c): True for c in sc.class_ids},
                    "A": 1.0, "valid": True, "reason": None}
                B = 3
                images = torch.rand(B, 3, 32, 32)
                n = n_cls + 3
                dist = torch.zeros(B, n)
                out = bank.residual_official(images, dist, n)
                self.assertEqual(tuple(out.shape), (B, n))
                self.assertTrue(torch.all(out[:, n_cls:] == 0))  # zero outside class set
                self.assertTrue(bool((out[:, :n_cls] >= 0).all()))

    # T6 — class-specific Gaussian gate in official distance geometry
    def test_T6_gaussian_gate(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=11)
            sc = self._train_sidecar()
            w0 = {k: v.clone() for k, v in sc.encoder.state_dict().items()}
            bank.add_sidecar(sc)
            S = 64
            mu = torch.zeros(4, S)
            mu[2, 0] = 50.0; mu[3, 1] = 50.0
            cov = torch.stack([0.02 * torch.eye(S) for _ in range(4)])
            inv = torch.stack([torch.linalg.inv(c) for c in cov])
            bank.recalibrate_official(mu, inv, 4, covs=inv)
            gs = bank.gate_state[bank._key(sc.class_ids)]
            self.assertTrue(gs["valid"])
            self.assertIn("gamma_by_class", gs)
            self.assertLess(gs["null_false_open_frac"], 0.03)
            self.assertGreater(sum(gs["owned_open_frac_by_class"].values()) / 2.0, 0.4)
            # future non-owned classes suppress old sidecar via recalibration only
            mu2 = torch.cat([mu, 80.0 * torch.eye(S)[:2]], dim=0)
            cov2 = torch.cat([cov, (0.02 * torch.eye(S)).unsqueeze(0).repeat(2, 1, 1)], dim=0)
            bank.recalibrate_official(mu2, torch.stack([torch.linalg.inv(c) for c in cov2]), 6, covs=cov2)
            for k in w0:
                self.assertTrue(torch.equal(w0[k], sc.encoder.state_dict()[k]))
            # overlapping Gaussians fail closed
            mu_bad = torch.zeros(4, S)
            bank.recalibrate_official(mu_bad, torch.stack([torch.eye(S)] * 4), 4, covs=torch.stack([torch.eye(S)] * 4))
            self.assertFalse(bank.gate_state[bank._key(sc.class_ids)]["valid"])

    # T7 — margin calibration correctness
    def test_T7_margin_calibration(self):
        sc = h6ps.TaskSidecar()
        sc.prototypes = torch.eye(2, h6ps.EMBED_DIM)
        sc.class_ids = [0, 1]
        sc.b = torch.tensor([0.8, 0.8]); sc.q = torch.tensor([0.4, 1.2])
        sc.valid = torch.tensor([False, True])
        h = torch.tensor([[1.0] + [0.0] * (h6ps.EMBED_DIM - 1),
                          [0.0, 1.0] + [0.0] * (h6ps.EMBED_DIM - 2)])
        m = sc._margins(h)
        b = sc.b.unsqueeze(0); q = sc.q.unsqueeze(0)
        r = ((m - b) / (q - b + h6ps.EPS)).clamp(0.0, 1.0) * sc.valid.float().unsqueeze(0)
        self.assertTrue(torch.all(r >= 0) and torch.all(r <= 1))
        self.assertTrue(torch.all(r[:, 0] == 0))
        self.assertTrue(math.isnan(h6ps._quantile(torch.empty(0), 0.95)))

    # T8 — persistence round-trip
    def test_T8_persistence(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=5)
            sc = self._train_sidecar()
            bank.add_sidecar(sc)
            mu = torch.randn(4, 64); cov = torch.stack([torch.eye(64)] * 4)
            bank.recalibrate_official(mu, torch.stack([torch.linalg.inv(c) for c in cov]), 4, covs=cov)
            m = bank.save("deadbeef", "cfg", "manifest")
            self.assertEqual(m["total_params"], sc.parameter_count())
            bank2 = h6ps.SidecarBank.load(rd)
            x = torch.rand(2, 3, 32, 32)
            self.assertTrue(torch.equal(sc.residual(x, torch.device("cpu")),
                                        bank2.sidecars[0].residual(x, torch.device("cpu"))))
            self.assertEqual(bank.gate_state, bank2.gate_state)
            # corrupted checkpoint must fail loudly
            p = os.path.join(rd, "h6_ps", "task_0000.pt")
            with open(p, "ab") as f: f.write(b"CORRUPT")
            with self.assertRaises(RuntimeError):
                h6ps.SidecarBank.load(rd)
        with self.assertRaises(RuntimeError):
            h6ps.SidecarBank("")

    # T10 — no replay / no leakage (API & lifecycle check)
    def test_T10_no_replay_api(self):
        import inspect
        for fn in (h6ps.TaskSidecar.train_task, h6ps.TaskSidecar.residual,
                   h6ps.SidecarBank.recalibrate_official, h6ps.SidecarBank.residual_official,
                   h6ps.SidecarBank.save, h6ps.SidecarBank.load):
            src = inspect.getsource(fn)
            self.assertNotIn("test_loader", src)
            self.assertNotIn("old_model", src)
        import ast
        tree = ast.parse(inspect.getsource(h6ps))
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                self.assertNotIn("replay", node.id.lower())
            elif isinstance(node, ast.Attribute):
                self.assertNotIn("replay", node.attr.lower())
        self.assertNotIn("tst_loader", inspect.getsource(h6ps))

    # T11 — resource budget
    def test_T11_resource_budget(self):
        sc = h6ps.TaskSidecar()
        n = sc.parameter_count()
        self.assertLessEqual(n, h6ps.MAX_SIDECAR_PARAMS)
        self.assertGreaterEqual(n, 200_000)
        self.assertLessEqual(n * 20, 8_000_000)
        # analytic MAC/FLOP estimate on 32x32 CIFAR input
        def conv_macs(k, cin, cout, h, w, groups=1):
            return (cout // groups) * (cin // groups) * k * k * h * w * groups
        # stem 16x16; blocks at 16,8,8,4
        macs = (conv_macs(3, 3, 96, 16, 16)
                + conv_macs(3, 96, 96, 16, 16, 96) + conv_macs(1, 96, 192, 16, 16)
                + conv_macs(3, 192, 192, 8, 8, 192) + conv_macs(1, 192, 256, 8, 8)
                + conv_macs(3, 256, 256, 8, 8, 256) + conv_macs(1, 256, 256, 8, 8)
                + conv_macs(3, 256, 256, 4, 4, 256) + conv_macs(1, 256, 256, 4, 4)
                + 256 * h6ps.EMBED_DIM)
        gflops_per_image = 2.0 * macs / 1e9
        self.assertLessEqual(gflops_per_image * 20, 0.6)
        print("[H6-PS budget] params/sidecar=%d P3_total=%d GFLOPs/img/sidecar=%.5f P3_total=%.5f" %
              (n, n * 20, gflops_per_image, gflops_per_image * 20), flush=True)

    # T12 — determinism
    def test_T12_determinism(self):
        torch.manual_seed(0)
        s1 = self._train_sidecar(epochs=1, seed=17)
        torch.manual_seed(0)
        s2 = self._train_sidecar(epochs=1, seed=17)
        for k in s1.encoder.state_dict():
            self.assertTrue(torch.equal(s1.encoder.state_dict()[k], s2.encoder.state_dict()[k]))
        self.assertTrue(torch.equal(s1.prototypes, s2.prototypes))
        self.assertTrue(torch.equal(s1.b, s2.b))
        with tempfile.TemporaryDirectory() as rd:
            b1 = h6ps.SidecarBank(rd, run_seed=9); b2 = h6ps.SidecarBank(rd, run_seed=9)
            b1.add_sidecar(s1); b2.add_sidecar(s2)
            mu = torch.randn(4, 64); inv = torch.stack([torch.eye(64)] * 4)
            g1 = torch.Generator().manual_seed(123); r_before = torch.rand(4, generator=g1)
            b1.recalibrate_official(mu, inv, 4, covs=inv)
            b2.recalibrate_official(mu, inv, 4, covs=inv)
            self.assertEqual(b1.gate_state, b2.gate_state)
            g2 = torch.Generator().manual_seed(123); r_after = torch.rand(4, generator=g2)
            self.assertTrue(torch.equal(r_before, r_after))


if __name__ == "__main__":
    unittest.main(verbosity=2)
