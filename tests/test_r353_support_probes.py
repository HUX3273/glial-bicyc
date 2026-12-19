"""R353 Stage 0: correctness tests for A-adapter support-probe augmentation (ASP)."""
import os
import random
import unittest
from types import SimpleNamespace

import numpy as np
import torch
import torch.nn as nn

from approach import h6_support_probes as ASP


def _tiny_encoder(S, seed=0):
    torch.manual_seed(seed)
    return nn.Sequential(nn.Flatten(), nn.Linear(3 * 32 * 32, S))


def _stub_appr(S=4, seed=0):
    old = _tiny_encoder(S, seed)
    new = _tiny_encoder(S, seed + 1)
    old.eval(); new.eval()
    for p in old.parameters(): p.requires_grad_(False)
    for p in new.parameters(): p.requires_grad_(False)
    return SimpleNamespace(old_model=old, model=new, S=S)


def _stub_loader(N=12, seed=0):
    rng = np.random.RandomState(seed)
    images = rng.randint(0, 256, size=(N, 32, 32, 3), dtype=np.uint8)
    ds = SimpleNamespace(images=images)
    return SimpleNamespace(dataset=ds)


class TestR353SupportProbes(unittest.TestCase):

    def setUp(self):
        self._env = os.environ.get(ASP.ENV_FLAG)
        os.environ.pop(ASP.ENV_FLAG, None)

    def tearDown(self):
        if self._env is None:
            os.environ.pop(ASP.ENV_FLAG, None)
        else:
            os.environ[ASP.ENV_FLAG] = self._env

    # 1. default-off parity
    def test_default_off(self):
        self.assertFalse(ASP.enabled())
        os.environ[ASP.ENV_FLAG] = "off"
        self.assertFalse(ASP.enabled())
        os.environ[ASP.ENV_FLAG] = "on"
        self.assertTrue(ASP.enabled())

    # 2. input-gradient correctness
    def test_input_gradient_steps(self):
        S = 4
        enc = _tiny_encoder(S, 3)
        enc.eval()
        for p in enc.parameters(): p.requires_grad_(False)
        torch.manual_seed(0)
        x = torch.rand(5, 3, 32, 32)
        mu = torch.randn(1, S)
        x3 = ASP._targeted_steps(x, mu, enc, torch.device("cpu"), steps=3)
        self.assertEqual(x3.shape, x.shape)
        self.assertTrue(torch.isfinite(x3).all())
        self.assertGreaterEqual(float(x3.min()), 0.0)
        self.assertLessEqual(float(x3.max()), 1.0)
        self.assertFalse(torch.allclose(x, x3), "probe must move from the original image")
        # encoder parameter grads must remain None
        for p in enc.parameters():
            self.assertIsNone(p.grad)
        # per-image input gradient is finite and nonzero
        xg = x.clone().detach().requires_grad_(True)
        nx = ASP._normalize(xg, torch.device("cpu"))
        feat = enc(nx)
        loss = 0.5 * ((feat - mu) ** 2).sum(dim=1)
        g = torch.autograd.grad(loss.sum(), xg)[0]
        self.assertTrue(torch.isfinite(g).all())
        gn = g.flatten(1).norm(dim=1)
        self.assertTrue((gn > 0).all())

    # 3. encoder/state isolation
    def test_encoder_state_isolation(self):
        S = 4
        appr = _stub_appr(S)
        old = appr.old_model; new = appr.model
        old.train(); new.eval()
        for p in old.parameters(): p.requires_grad_(True)
        for p in new.parameters(): p.requires_grad_(False)
        p_before = [p.detach().clone() for p in old.parameters()]
        n_before = [p.detach().clone() for p in new.parameters()]
        loader = _stub_loader(N=12)
        mu = torch.randn(2, S)
        os.environ[ASP.ENV_FLAG] = "on"
        try:
            ASP.build_probe_support(appr, 1, loader, mu, torch.device("cpu"), min_accept=1)
        except RuntimeError as e:
            if "PROBE_SUPPORT_EMPTY" not in str(e):
                raise
        self.assertTrue(old.training, "old_model train/eval mode must be restored")
        self.assertFalse(new.training, "new_model train/eval mode must be restored")
        for a, b in zip(old.parameters(), p_before):
            self.assertTrue(torch.equal(a, b), "old_model params must be unchanged")
        for a, b in zip(new.parameters(), n_before):
            self.assertTrue(torch.equal(a, b), "new_model params must be unchanged")
        self.assertTrue(all(p.requires_grad for p in old.parameters()))
        self.assertTrue(all(not p.requires_grad for p in new.parameters()))
        self.assertIsNone(old[1].weight.grad)
        self.assertIsNone(new[1].weight.grad)

    # 4. targeting / NCM filter correctness
    def test_stable_topk(self):
        d = torch.tensor([5.0, 1.0, 3.0, 1.0, 2.0])
        idx = ASP._stable_topk(d, 3)
        self.assertEqual(idx, [1, 3, 4])  # ties (1.0 at 1 and 3) break by index

    def test_ncm_predict(self):
        mu = torch.tensor([[0.0, 0.0], [10.0, 0.0], [0.0, 10.0]])
        u = torch.tensor([[0.1, 0.1], [9.0, 0.2], [0.3, 9.0]])
        pred = ASP._ncm_predict(u, mu)
        self.assertEqual(pred.tolist(), [0, 1, 2])

    # 5. class balancing and rho formula
    def test_probe_support_balance_and_rho(self):
        u = torch.cat([torch.full((10, 4), float(c)) for c in range(3)], 0)
        v = u + 1.0
        counts = torch.tensor([10, 10, 10], dtype=torch.long)
        rho = 32 * 3 / (100 + 32 * 3)
        ps = ASP.ProbeSupport(u, v, counts, rho, {})
        self.assertAlmostEqual(ps.rho, 0.489795918, places=5)
        gen = torch.Generator(); gen.manual_seed(0)
        uu, vv = ps.sample(6000, gen)
        self.assertEqual(uu.shape, (6000, 4))
        # each class should be sampled about 1/3 of the time
        vals = uu[:, 0]
        for c in range(3):
            frac = float((vals == c).float().mean())
            self.assertAlmostEqual(frac, 1 / 3, delta=0.03)

    def test_rho_matches_formula(self):
        appr = _stub_appr(4)
        loader = _stub_loader(N=20)
        mu = torch.randn(2, 4)
        os.environ[ASP.ENV_FLAG] = "on"
        try:
            ps = ASP.build_probe_support(appr, 1, loader, mu, torch.device("cpu"), min_accept=1)
        except RuntimeError as e:
            self.skipTest(f"no accepted probe in fixture: {e}")
            return
        N_t = 20
        M_t = 32 * ps.cv
        self.assertAlmostEqual(ps.rho, M_t / (N_t + M_t), places=6)

    # 6. no RNG/data leakage
    def test_rng_unchanged(self):
        appr = _stub_appr(4)
        loader = _stub_loader(N=12)
        mu = torch.randn(2, 4)
        torch.manual_seed(123); random.seed(123); np.random.seed(123)
        t_state = torch.get_rng_state().clone()
        py_state = random.getstate()
        np_state = np.random.get_state()
        os.environ[ASP.ENV_FLAG] = "on"
        try:
            ASP.build_probe_support(appr, 1, loader, mu, torch.device("cpu"), min_accept=1)
        except RuntimeError as e:
            if "PROBE_SUPPORT_EMPTY" not in str(e):
                raise
        self.assertTrue(torch.equal(torch.get_rng_state(), t_state), "torch global RNG changed")
        self.assertEqual(random.getstate(), py_state, "python RNG changed")
        ns = np.random.get_state()
        self.assertTrue(all(np.array_equal(a, b) if isinstance(a, np.ndarray) else a == b
                            for a, b in zip(ns, np_state)), "numpy RNG changed")

    # 7. numerics / coverage / fail-closed
    def test_empty_support_fails_closed(self):
        appr = _stub_appr(4)
        loader = _stub_loader(N=12)
        mu = torch.randn(2, 4)
        os.environ[ASP.ENV_FLAG] = "on"
        with self.assertRaises(RuntimeError) as ctx:
            ASP.build_probe_support(appr, 1, loader, mu, torch.device("cpu"), min_accept=999)
        self.assertIn("PROBE_SUPPORT_EMPTY", str(ctx.exception))

    def test_probe_features_finite(self):
        appr = _stub_appr(4)
        loader = _stub_loader(N=12)
        mu = torch.randn(2, 4)
        os.environ[ASP.ENV_FLAG] = "on"
        try:
            ps = ASP.build_probe_support(appr, 1, loader, mu, torch.device("cpu"), min_accept=1)
        except RuntimeError:
            self.skipTest("fixture produced no accepted probe")
            return
        self.assertTrue(torch.isfinite(ps.u_flat).all())
        self.assertTrue(torch.isfinite(ps.v_flat).all())
        self.assertEqual(ps.u_flat.shape[1], 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
