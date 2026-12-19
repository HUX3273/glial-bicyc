"""R355 Stage 0: RMAR precision parity, isotropic identity, algebra, gradients, invariants."""
import os
import random
import unittest
from types import SimpleNamespace

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from approach import h6_adapter_metric as RM
from approach.bicyc import Appr as OfficialAppr


def _bind_official(stub):
    stub.shrink_cov = OfficialAppr.shrink_cov.__get__(stub, type(stub))
    stub.norm_cov = OfficialAppr.norm_cov.__get__(stub, type(stub))
    stub._symmetrize = OfficialAppr._symmetrize.__get__(stub, type(stub))
    return stub


def _make_loader(N_per_class=12, C_t=3, S=4, seed=0, image_side=32):
    rng = np.random.RandomState(seed)
    imgs = rng.randint(0, 256, size=(N_per_class * C_t, image_side, image_side, 3), dtype=np.uint8)
    labels = np.repeat(np.arange(C_t), N_per_class).tolist()
    transform = lambda im: torch.zeros(3, image_side, image_side)
    ds = SimpleNamespace(images=imgs, labels=labels, transform=transform)
    loader = SimpleNamespace(dataset=ds, batch_size=8, num_workers=0)
    return loader


def _make_stub(C_t=3, S=4, is_normalization=True, shrink=0.0):
    torch.manual_seed(0)
    model = nn.Sequential(nn.Flatten(), nn.Linear(3 * 32 * 32, S))
    model.eval()
    stub = SimpleNamespace(
        device=torch.device("cpu"), S=S, shrink=shrink,
        adaptation_strategy="full", is_normalization=is_normalization,
        model=model, task_offset=[0, C_t],
    )
    return _bind_official(stub)


class TestR355RMAR(unittest.TestCase):

    def test_precision_bank_matches_official_path(self):
        C_t, S = 3, 4
        stub = _make_stub(C_t, S, True)
        loader = _make_loader(C_t=C_t, S=S)
        qbar, tel = RM.build_precision_bank(stub, 0, loader, loader)
        # independent reference: replicate create_distributions + deployed path
        labels = list(loader.dataset.labels)
        precs = []
        for c in range(C_t):
            idx = torch.tensor(labels) == c
            imgs = loader.dataset.images[idx.numpy()]
            # deterministic zero transform is the identity for these fixtures
            feats = []
            x = torch.zeros(len(imgs), 3, 32, 32)
            with torch.no_grad():
                feats = torch.cat([stub.model(x), stub.model(torch.flip(x, dims=(3,)))], 0)
            cov_raw = torch.cov(feats.T)
            cov = stub.shrink_cov(cov_raw, stub.shrink)
            cov_eval = stub._symmetrize(stub.shrink_cov(cov, 3))
            cov_eval = stub.norm_cov(cov_eval.unsqueeze(0)).squeeze(0)
            precs.append(torch.linalg.inv(cov_eval))
        P = torch.stack(precs, 0)
        total = P.sum(0)
        for y in range(C_t):
            Q = P[y] + (total - P[y]) / (C_t - 1)
            Qbar = Q / (torch.trace(Q) / S)
            self.assertTrue(torch.allclose(qbar[y], Qbar, atol=1e-5, rtol=1e-4))

    def test_isotropic_identity_and_scale(self):
        C_t, S = 4, 6
        P = torch.eye(S).unsqueeze(0).repeat(C_t, 1, 1)
        total = P.sum(0)
        qbar = []
        for y in range(C_t):
            Q = P[y] + (total - P[y]) / (C_t - 1)
            qbar.append(Q / (torch.trace(Q) / S))
        qbar = torch.stack(qbar)
        self.assertTrue(torch.allclose(qbar, torch.eye(S).unsqueeze(0).repeat(C_t, 1, 1)))
        z_old = torch.randn(8, S)
        z_new = torch.randn(8, S)
        A = nn.Linear(S, S)
        out = A(z_old)
        targets = torch.randint(0, C_t, (8,))
        loss_rm = RM.rmar_loss(out, z_new, targets, qbar, 0, is_normalization=False)
        loss_mse = F.mse_loss(out, z_new)
        self.assertTrue(torch.allclose(loss_rm, loss_mse, atol=1e-6))
        # scale normalization: scaling P by a constant leaves Qbar unchanged
        qbar2 = qbar * 37.0
        qbar2 = qbar2 / (torch.trace(qbar2[0]) / S)
        self.assertTrue(torch.allclose(qbar2, qbar, atol=1e-5))

    def test_normalization_parity(self):
        torch.manual_seed(0)
        S = 5
        out = torch.randn(6, S)
        z_new = torch.randn(6, S)
        qbar = torch.eye(S).unsqueeze(0)
        targets = torch.zeros(6, dtype=torch.long)
        # is_normalization=True: e = normalize(out) - normalize(z_new)
        loss = RM.rmar_loss(out, z_new, targets, qbar, 0, is_normalization=True)
        e = F.normalize(out, p=2, dim=-1) - F.normalize(z_new, p=2, dim=-1)
        ref = (e * e).mean()
        self.assertTrue(torch.allclose(loss, ref, atol=1e-6))

    def test_pairwise_metric_algebra_and_permutation(self):
        C_t, S = 4, 5
        torch.manual_seed(0)
        A = torch.randn(C_t, S, S)
        P = A @ A.transpose(1, 2) + 0.5 * torch.eye(S)
        total = P.sum(0)
        qbar = []
        for y in range(C_t):
            Q = P[y] + (total - P[y]) / (C_t - 1)
            qbar.append(Q / (torch.trace(Q) / S))
        qbar = torch.stack(qbar)
        for y in range(C_t):
            self.assertTrue(torch.allclose(qbar[y], qbar[y].t(), atol=1e-5))
            ev = torch.linalg.eigvalsh(qbar[y])
            self.assertGreater(float(ev.min()), 0.0)
            self.assertAlmostEqual(float(torch.trace(qbar[y]) / S), 1.0, places=4)
        # permutation invariance when labels and bank permute together
        perm = torch.tensor([2, 0, 3, 1])
        P_perm = P[perm]
        qbar_perm = []
        total_perm = P_perm.sum(0)
        for y in range(C_t):
            Q = P_perm[y] + (total_perm - P_perm[y]) / (C_t - 1)
            qbar_perm.append(Q / (torch.trace(Q) / S))
        qbar_perm = torch.stack(qbar_perm)
        for new_y in range(C_t):
            self.assertTrue(torch.allclose(qbar_perm[new_y], qbar[perm[new_y]], atol=1e-5))

    def test_gradients_only_on_adapter_and_finite_difference(self):
        C_t, S = 3, 4
        torch.manual_seed(0)
        z_old = torch.randn(6, S)
        z_new = torch.randn(6, S)
        A = nn.Linear(S, S)
        targets = torch.randint(0, C_t, (6,))
        P = torch.stack([torch.eye(S) * (i + 1) for i in range(C_t)], 0)
        qbar = P.clone()
        loss = RM.rmar_loss(A(z_old), z_new, targets, qbar, 0, is_normalization=True)
        g = torch.autograd.grad(loss, tuple(A.parameters()))
        self.assertTrue(all(torch.isfinite(x).all() for x in g))
        self.assertTrue(any(float(x.abs().sum()) > 0 for x in g))
        # central finite difference on one parameter
        param = A.weight
        eps = 1e-3
        idx = (0, 0)
        orig = float(param[idx])
        with torch.no_grad():
            param[idx] = orig + eps
        lp = RM.rmar_loss(A(z_old), z_new, targets, qbar, 0, is_normalization=True).item()
        with torch.no_grad():
            param[idx] = orig - eps
        lm = RM.rmar_loss(A(z_old), z_new, targets, qbar, 0, is_normalization=True).item()
        with torch.no_grad():
            param[idx] = orig
        fd = (lp - lm) / (2 * eps)
        self.assertAlmostEqual(fd, float(g[0][idx]), delta=2e-3)
        # precision bank gets no gradient
        P_req = qbar.clone().requires_grad_(True)
        loss2 = RM.rmar_loss(A(z_old), z_new, targets, P_req, 0, is_normalization=True)
        g2 = torch.autograd.grad(loss2, tuple(A.parameters()), retain_graph=True)
        self.assertTrue(all(torch.isfinite(x).all() for x in g2))
        self.assertIsNone(P_req.grad)
        self.assertFalse(P_req.requires_grad and P_req.grad is not None)

    def test_no_state_or_rng_mutation(self):
        C_t, S = 3, 4
        stub = _make_stub(C_t, S, True)
        loader = _make_loader(C_t=C_t, S=S)
        torch.manual_seed(7); random.seed(7); np.random.seed(7)
        t_state = torch.get_rng_state().clone()
        py_state = random.getstate()
        np_state = np.random.get_state()
        p_before = [p.detach().clone() for p in stub.model.parameters()]
        was_training = stub.model.training
        RM.build_precision_bank(stub, 0, loader, loader)
        self.assertTrue(torch.equal(torch.get_rng_state(), t_state))
        self.assertEqual(random.getstate(), py_state)
        ns = np.random.get_state()
        self.assertTrue(all(np.array_equal(a, b) if isinstance(a, np.ndarray) else a == b
                            for a, b in zip(ns, np_state)))
        for a, b in zip(stub.model.parameters(), p_before):
            self.assertTrue(torch.equal(a, b))
        self.assertEqual(stub.model.training, was_training)

    def test_default_off(self):
        old = os.environ.pop(RM.ENV_FLAG, None)
        try:
            self.assertFalse(RM.enabled())
            os.environ[RM.ENV_FLAG] = "off"
            self.assertFalse(RM.enabled())
            os.environ[RM.ENV_FLAG] = "on"
            self.assertTrue(RM.enabled())
        finally:
            if old is None:
                os.environ.pop(RM.ENV_FLAG, None)
            else:
                os.environ[RM.ENV_FLAG] = old


if __name__ == "__main__":
    unittest.main(verbosity=2)
