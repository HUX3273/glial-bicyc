"""R330 Stage 0 tests: opt-in TALS recorder has zero side effects when disabled and
writes complete, hash-verified, RNG-invariant bundles when enabled."""
import hashlib
import os
import random
import tempfile
import unittest

import numpy as np
import torch
import torch.nn as nn

from approach.lebt_controller import LEBTSpectralTransport
from approach.tals_recorder import (
    ENV_KEY, REQUIRED_KEYS, _atomic_save, tals_recorder,
)


class _DS:
    def __init__(self, n=4, consume_rng=False):
        self.n = n
        self.consume_rng = consume_rng
        self.transform = "DeterministicIdentity"

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        if self.consume_rng:
            torch.rand(3)
            np.random.rand(3)
            random.random()
        return torch.full((3,), float(i)), int(i) % 2


class _Loader:
    def __init__(self, ds):
        self.dataset = ds


class _Appr:
    def __init__(self, t=1):
        self.model = nn.Linear(3, 3)
        self.old_model = nn.Linear(3, 3)
        self.means = torch.randn(4, 3)
        self.covs = torch.eye(3).unsqueeze(0).repeat(4, 1, 1)
        self.covs_raw = self.covs.clone()
        self.task_offset = [2, 4]
        self.covs_inverted = torch.linalg.inv(self.covs)
        self.val_data_loaders = [_Loader(_DS()) for _ in range(t)]
        self.lambda_bi = 2.95
        self.lambda_cycle = 2.0
        self.lambda_pair = 0.05
        self.alpha = 1.0
        self.beta = 1.0
        self.pair_preserve = True
        self.lebt_active = True
        self.adaptation_strategy = "full"
        self.nepochs = 30
        self.S = 3
        self.is_normalization = True
        self._lebt = None
        if t:
            ctl = type("Ctl", (), {})()
            ctl.U_old = torch.eye(3)
            ctl.U_new = torch.eye(3)
            ctl.P_D = torch.eye(3) * 0.5
            ctl.P_A = torch.eye(3) * 0.6
            ctl.M_D = torch.ones(3) * 0.4
            ctl.M_A = torch.ones(3) * 0.5
            ctl._e_old = torch.tensor([0.5, 0.3, 0.2])
            ctl.version = 1
            ctl.records = [{"old_basis_src": "mahalanobis_predictive_fisher",
                            "old_basis_geometry": "l2_normalized_mahalanobis"}]
            self._lebt = ctl


class TestTALSRecorder(unittest.TestCase):
    def setUp(self):
        tals_recorder.reset()

    def tearDown(self):
        os.environ.pop(ENV_KEY, None)
        tals_recorder.reset()

    def test_disabled_is_strict_noop(self):
        os.environ.pop(ENV_KEY, None)
        tals_recorder.reset()
        with tempfile.TemporaryDirectory() as td:
            net = nn.Linear(3, 3)
            tals_recorder.note_backbone(1, net, net, net, {"x": 1})
            tals_recorder.note_pre_adaptation(1, torch.ones(2, 3), torch.eye(3)[None], torch.eye(3)[None], [2])
            tals_recorder.note_transport(1, net, True, {"x": 2})
            out = tals_recorder.write_boundary(1, _Appr(), _Loader(_DS()))
            self.assertIsNone(out)
            self.assertEqual(os.listdir(td), [])

    def test_enabled_capture_required_keys(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ[ENV_KEY] = td
            tals_recorder.reset()
            net = nn.Linear(3, 3)
            appr = _Appr(t=1)
            tals_recorder.note_backbone(1, net, net, net, {"local_C": 2, "S": 3})
            tals_recorder.note_pre_adaptation(1, appr.means, appr.covs, appr.covs_raw, appr.task_offset)
            tals_recorder.note_transport(1, net, True, {"wrapper": "LEBTSpectralTransport(adapter, P_A)"})
            man = tals_recorder.write_boundary(1, appr, _Loader(_DS(consume_rng=True)))
            self.assertTrue(man["complete"], man["errors"])
            have = {n.split(".")[0] for n in man["files"]}
            self.assertTrue(set(REQUIRED_KEYS).issubset(have), sorted(set(REQUIRED_KEYS) - have))
            for name, rec in man["files"].items():
                p = os.path.join(td, "task01", name)
                self.assertTrue(os.path.isfile(p), p)
                self.assertEqual(hashlib.sha256(open(p, "rb").read()).hexdigest(), rec["sha256"])

    def test_task0_transport_placeholder(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ[ENV_KEY] = td
            tals_recorder.reset()
            net = nn.Linear(3, 3)
            appr = _Appr(t=0)
            tals_recorder.note_backbone(0, net, net, net, {"local_C": 2, "S": 3})
            man = tals_recorder.write_boundary(0, appr, _Loader(_DS()))
            self.assertTrue(man["complete"], man["errors"])
            p = os.path.join(td, "task00", "transport_adapter_state.pt")
            self.assertTrue(os.path.isfile(p))
            self.assertTrue(torch.load(p, map_location="cpu")["absent"])

    def test_roundtrip_tensor_hash(self):
        with tempfile.TemporaryDirectory() as td:
            x = torch.arange(12, dtype=torch.float64).reshape(3, 4)
            p = os.path.join(td, "x.pt")
            rec = _atomic_save({"x": x}, p, "torch")
            self.assertEqual(hashlib.sha256(open(p, "rb").read()).hexdigest(), rec["sha256"])
            y = torch.load(p, map_location="cpu")["x"]
            self.assertTrue(torch.equal(x, y))

    def test_rng_and_state_invariance(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ[ENV_KEY] = td
            tals_recorder.reset()
            net = nn.Linear(3, 3)
            appr = _Appr(t=1)
            before = (random.getstate(), np.random.get_state(), torch.get_rng_state(),
                      [p.detach().clone() for p in appr.model.parameters()],
                      [b.detach().clone() for b in appr.model.buffers()])
            tals_recorder.note_backbone(1, net, net, net, {"x": 1})
            tals_recorder.note_pre_adaptation(1, appr.means, appr.covs, appr.covs_raw, appr.task_offset)
            tals_recorder.note_transport(1, net, True, {"x": 2})
            tals_recorder.write_boundary(1, appr, _Loader(_DS(consume_rng=True)))
            after = (random.getstate(), np.random.get_state(), torch.get_rng_state(),
                     [p.detach().clone() for p in appr.model.parameters()],
                     [b.detach().clone() for b in appr.model.buffers()])
            self.assertEqual(before[0], after[0])
            for a, b in zip(before[1], after[1]):
                if isinstance(a, np.ndarray):
                    self.assertTrue(np.array_equal(a, b))
                else:
                    self.assertEqual(a, b)
            self.assertTrue(torch.equal(before[2], after[2]))
            self.assertEqual(len(before[3]), len(after[3]))
            for a, b in zip(before[3], after[3]):
                self.assertTrue(torch.equal(a, b))
            self.assertEqual(len(before[4]), len(after[4]))

    def test_wrapper_reconstruction_matches_live(self):
        torch.manual_seed(7)
        net = nn.Sequential(nn.Linear(4, 4), nn.Tanh())
        P = torch.eye(4) * 0.37
        live = LEBTSpectralTransport(net, P).double().eval()
        x = torch.randn(5, 4, dtype=torch.double)
        with torch.no_grad():
            expected = live(x)
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "bundle.pt")
            _atomic_save({"net": net.state_dict(), "P": P}, p, "torch")
            blob = torch.load(p, map_location="cpu")
            net2 = nn.Sequential(nn.Linear(4, 4), nn.Tanh())
            net2.load_state_dict(blob["net"])
            rebuilt = LEBTSpectralTransport(net2.double(), blob["P"]).double().eval()
            with torch.no_grad():
                got = rebuilt(x)
            self.assertLess(float((got - expected).abs().max()), 1e-7)

    def test_jacobian_autograd_vs_finite_difference(self):
        torch.manual_seed(11)
        net = nn.Sequential(nn.Linear(3, 3), nn.Tanh()).double().eval()
        P = torch.eye(3) * 0.4
        wrap = LEBTSpectralTransport(net, P).double().eval()
        x = torch.randn(2, 3, dtype=torch.double)

        def f(v):
            return wrap(v.unsqueeze(0)).squeeze(0)

        J = torch.autograd.functional.jacobian(f, x)
        eps = 1e-6
        Jfd = torch.zeros_like(J)
        for b in range(x.shape[0]):
            for i in range(x.shape[1]):
                xp = x.clone(); xp[b, i] += eps
                xm = x.clone(); xm[b, i] -= eps
                Jfd[b, :, b, i] = ((f(xp)[b] - f(xm)[b]) / (2 * eps)).double()
        self.assertTrue(torch.isfinite(J).all())
        self.assertLess(float((J - Jfd).abs().max()), 1e-5)


if __name__ == "__main__":
    unittest.main()
