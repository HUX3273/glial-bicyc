"""R341 Stage 0 unit tests for PGQ and matched QMC-GC (no training).

Run on the server:  PYTHONPATH=src python -m unittest tests.test_r341_pgq -v
Tests 1-9 follow research/R341_PERSISTENT_GAUSSIAN_QUADRATURE_STATE.md §5.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import tempfile
import unittest

import numpy as np
import torch

from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import H6InvariantConfig
from approach.pgq_state import (
    DESIGN_COV_FRO_TOL, DESIGN_MEAN_TOL, QuadratureState,
    cloud_shape_stats, derive_quadrature_seed, make_quadrature_design,
    safe_cholesky_pgq, tensor_sha256, validate_quadrature_config,
)


def spd(S=16, seed=0, rank=None):
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(S, rank or S, generator=g) / math.sqrt(S)
    return A @ A.T + 0.05 * torch.eye(S)


def cov_fro(A, B):
    return float((A.detach().float() - B.detach().float()).norm()
                 / max(float(B.detach().float().norm()), 1e-12))


def bures_w2(A, B):
    A = 0.5 * (A.double() + A.double().t())
    B = 0.5 * (B.double() + B.double().t())
    ev, V = torch.linalg.eigh(A)
    Ah = (V * torch.sqrt(ev.clamp_min(0))) @ V.T
    M = 0.5 * (Ah @ B @ Ah + (Ah @ B @ Ah).t())
    evm = torch.linalg.eigvalsh(M).clamp_min(0)
    return float(torch.sqrt((torch.trace(A) + torch.trace(B)
                             - 2.0 * torch.sqrt(evm).sum()).clamp_min(0)))


class TestR341PGQ(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = 64
        cls.N = 10000
        cls.seed = derive_quadrature_seed(0, cls.S)
        cls.Z, cls.meta = make_quadrature_design(cls.N, cls.S, cls.seed)

    # ---- 1. identity test -------------------------------------------------
    def test_1_task0_init_identity_pgq_vs_qmc(self):
        N, S = 1024, 16
        mu = torch.randn(S)
        cov = spd(S, 1)
        a = QuadratureState("persistent", N, S, 0, torch.device("cpu"))
        b = QuadratureState("qmc_gaussian_closure", N, S, 0, torch.device("cpu"))
        ma = a.on_birth(0, mu, cov, 0)
        mb = b.on_birth(0, mu, cov, 0)
        self.assertEqual(ma["cloud_hash"], mb["cloud_hash"])
        self.assertEqual(a.cloud_hashes[0], b.cloud_hashes[0])
        self.assertEqual(int(a.birth_task[0]), 0)
        self.assertEqual(int(b.birth_task[0]), 0)
        Xa = a.clouds[0]
        self.assertEqual(tuple(Xa.shape), (N, S))
        self.assertLess(float((Xa.mean(0) - mu).norm() / max(float(mu.norm()), 1e-12)), 1e-4)
        self.assertLess(cov_fro(torch.cov(Xa.t()), cov), 1e-4)

    # ---- 2. design moment test --------------------------------------------
    def test_2_design_moments_and_seed_derivation(self):
        self.assertEqual(tuple(self.Z.shape), (self.N, self.S))
        self.assertLessEqual(self.meta["mean_absmax"], DESIGN_MEAN_TOL)
        self.assertLessEqual(self.meta["cov_fro_dev"], DESIGN_COV_FRO_TOL)
        Z2, _ = make_quadrature_design(self.N, self.S, self.seed)
        self.assertEqual(tensor_sha256(self.Z), tensor_sha256(Z2))
        self.assertEqual(derive_quadrature_seed(0, 64), derive_quadrature_seed(0, 64))
        self.assertNotEqual(derive_quadrature_seed(0, 64), derive_quadrature_seed(1, 64))
        self.assertNotEqual(derive_quadrature_seed(0, 64), derive_quadrature_seed(0, 32))
        # Seed must not depend on a task/protocol-like argument (the function
        # has no such parameter); derive same seed twice and compare.
        self.assertEqual(derive_quadrature_seed(0, 64), derive_quadrature_seed(0, 64))

    # ---- 3. affine / singular stress --------------------------------------
    def test_3_affine_and_singular_fail_closed(self):
        N, S = 1024, 16
        state = QuadratureState("persistent", N, S, 3, torch.device("cpu"))
        mu = torch.randn(S)
        cov = spd(S, 5)
        X, meta = state.cloud_from_gaussian(mu, cov)
        g = torch.Generator().manual_seed(7)
        W = torch.randn(S, S, generator=g) / math.sqrt(S)
        b = torch.randn(S, generator=g)
        Y = W @ X.t() + b[:, None]
        Y = Y.t()
        self.assertLess(float((Y.mean(0) - (W @ mu + b)).norm()
                              / max(float((W @ mu + b).norm()), 1e-12)), 1e-4)
        self.assertLess(cov_fro(torch.cov(Y.t()), W @ cov @ W.t()), 1e-3)
        # rank-deficient stress: existing safe-Cholesky policy is followed and
        # its jitter/fallback is reported (never silently bypassed).
        cov_sing = torch.eye(S)
        cov_sing[-1, -1] = 0.0
        L, jit, fb = safe_cholesky_pgq(cov_sing)
        self.assertTrue(torch.isfinite(L).all())
        self.assertTrue(jit > 0.0 or fb)
        recon = L @ L.t()
        self.assertLess(float((recon - (cov_sing + jit * torch.eye(S))).abs().max()), 1e-4)
        # non-finite state fails closed
        with self.assertRaises(RuntimeError):
            safe_cholesky_pgq(torch.full((S, S), float("nan")))
        with self.assertRaises(RuntimeError):
            state.cloud_from_gaussian(mu, torch.full((S, S), float("nan")))

    # ---- 4. state-write parity under identity adapter ----------------------
    def test_4_identity_adapter_state_write_parity(self):
        N, S = 1024, 16
        mu = torch.randn(S)
        cov = spd(S, 9)
        a = QuadratureState("persistent", N, S, 0, torch.device("cpu"))
        b = QuadratureState("qmc_gaussian_closure", N, S, 0, torch.device("cpu"))
        a.on_birth(0, mu, cov, 0)
        b.on_birth(0, mu, cov, 0)
        Ya, ma = a.map_class(0, mu, cov, lambda z: z, torch.device("cpu"))
        Yb, mb = b.map_class(0, mu, cov, lambda z: z, torch.device("cpu"))
        self.assertEqual(ma["mapped_hash"], mb["mapped_hash"])
        self.assertLess(float((Ya - Yb).abs().max()), 1e-6)
        self.assertLess(float((Ya.mean(0) - mu).norm() / max(float(mu.norm()), 1e-12)), 1e-4)
        self.assertLess(cov_fro(torch.cov(Ya.t()), cov), 1e-4)

    # ---- 4b. C006 moment-preserving composition residual ------------------
    def test_4b_rank1_skew_residual_preserves_gaussian_moments(self):
        N, S = 1024, 8
        Z, _ = make_quadrature_design(N, S, derive_quadrature_seed(23, S))
        direction = torch.arange(1, S + 1, dtype=torch.float32)
        corrected, effect = QuadratureState._apply_rank1_skew_residual(
            Z, direction, skew=0.6)
        self.assertTrue(effect["applied"])
        self.assertGreater(effect["rms"], 0.0)
        self.assertLess(float(corrected.mean(0).abs().max()), 1e-5)
        self.assertLess(cov_fro(torch.cov(corrected.t()), torch.eye(S)), 2e-4)
        q = direction / direction.norm()
        skew_before = float((Z @ q).pow(3).mean())
        skew_after = float((corrected @ q).pow(3).mean())
        self.assertGreater(skew_after, skew_before)

    def test_4c_h6ar_closure_residual_is_carried_only_when_enabled(self):
        N, S = 1024, 8
        enabled = QuadratureState(
            "qmc_gaussian_closure", N, S, 29, torch.device("cpu"),
            composition_residual_enabled=True)
        control = QuadratureState("qmc_gaussian_closure", N, S, 29, torch.device("cpu"))
        mu = torch.zeros(S)
        cov = spd(S, 31)
        enabled.on_birth(0, mu, cov, 0)
        control.on_birth(0, mu, cov, 0)
        L, _, _ = safe_cholesky_pgq(cov)
        z = enabled.Z.clone()
        z[:, 0] = z[:, 0] + 0.6 * (z[:, 0].square() - 1.0)
        non_gaussian = mu.unsqueeze(0) + z @ L.t()
        update = enabled.update_closure_residual(0, non_gaussian)
        self.assertTrue(update["updated"])
        self.assertIn(0, enabled.closure_residuals)
        self.assertFalse(control.update_closure_residual(0, non_gaussian)["updated"])

        mapped, meta = enabled.map_class(
            0, mu, cov, lambda x: x, torch.device("cpu"))
        baseline, baseline_meta = control.map_class(
            0, mu, cov, lambda x: x, torch.device("cpu"))
        self.assertTrue(meta["composition_residual_applied"])
        self.assertGreater(meta["composition_effect_rms"], 0.0)
        self.assertFalse(baseline_meta.get("composition_residual_applied", False))
        self.assertGreater(float((mapped - baseline).norm()), 0.0)
        self.assertLess(float(mapped.mean(0).norm()), 1e-4)
        self.assertLess(cov_fro(torch.cov(mapped.t()), cov), 2e-4)
        self.assertEqual(control.closure_residuals, {})

    # ---- 5. nonlinear mechanism separation ---------------------------------
    def test_5_nonlinear_two_hop_separation(self):
        N, S = 1024, 16
        torch.manual_seed(11)
        mlp = torch.nn.Sequential(torch.nn.Linear(S, 64), torch.nn.GELU(),
                                  torch.nn.Linear(64, S)).eval()
        A_g = lambda z: mlp(z)
        mu = torch.randn(S)
        cov = spd(S, 13)
        a = QuadratureState("persistent", N, S, 0, torch.device("cpu"))
        b = QuadratureState("qmc_gaussian_closure", N, S, 0, torch.device("cpu"))
        a.on_birth(0, mu, cov, 0)
        b.on_birth(0, mu, cov, 0)
        Ya1, _ = a.map_class(0, mu, cov, A_g, torch.device("cpu"))
        Yb1, _ = b.map_class(0, mu, cov, A_g, torch.device("cpu"))
        self.assertLess(float((Ya1 - Yb1).abs().max()), 1e-6)  # hop 1 identical
        mu1 = Ya1.mean(0)
        cov1 = torch.cov(Ya1.t())
        Ya2, _ = a.map_class(0, mu1, cov1, A_g, torch.device("cpu"))
        Yb2, _ = b.map_class(0, mu1, cov1, A_g, torch.device("cpu"))
        dmu = float((Ya2.mean(0) - Yb2.mean(0)).norm())
        dcov = cov_fro(torch.cov(Ya2.t()), torch.cov(Yb2.t()))
        w2 = bures_w2(torch.cov(Ya2.t()), torch.cov(Yb2.t()))
        sa = cloud_shape_stats(Ya2)
        sb = cloud_shape_stats(Yb2)
        self.assertGreater(dmu, 1e-5)
        self.assertGreater(dcov, 1e-4)
        self.assertGreater(w2, 0.0)
        self.assertGreater(sa["skew_absmean"], sb["skew_absmean"])
        # recorded evidence for the Stage 0 report
        print(json.dumps({"hop2_dmu": dmu, "hop2_cov_fro": dcov, "hop2_bures_w2": w2,
                          "pgq_skew": sa, "qmc_gc_skew": sb,
                          "pgq_hash": tensor_sha256(Ya2), "qmc_hash": tensor_sha256(Yb2)}))

    # ---- 6. no-training-path / no-grad -------------------------------------
    def test_6_no_training_path(self):
        N, S = 256, 8
        state = QuadratureState("persistent", N, S, 0, torch.device("cpu"))
        self.assertFalse(state.Z.requires_grad)
        mlp = torch.nn.Sequential(torch.nn.Linear(S, 16), torch.nn.GELU(),
                                  torch.nn.Linear(16, S)).eval()
        mu, cov = torch.randn(S), spd(S, 2)
        state.on_birth(0, mu, cov, 0)
        self.assertFalse(state.clouds[0].requires_grad)
        Y, _ = state.map_class(0, mu, cov, mlp, torch.device("cpu"))
        self.assertFalse(Y.requires_grad)
        self.assertIsNone(Y.grad_fn)
        self.assertFalse(state.clouds[0].requires_grad)
        self.assertTrue(all(p.grad is None for p in mlp.parameters()))

    # ---- 7. RNG isolation ---------------------------------------------------
    def test_7_rng_isolation(self):
        N, S = 256, 8
        mu1, cov1 = torch.randn(S), spd(S, 4)
        mu2, cov2 = torch.randn(S), spd(S, 5)
        mlp = torch.nn.Sequential(torch.nn.Linear(S, 16), torch.nn.GELU(),
                                  torch.nn.Linear(16, S)).eval()
        py0 = random.getstate()
        np0 = np.random.get_state()
        th0 = torch.get_rng_state()
        cuda0 = torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None
        state = QuadratureState("persistent", N, S, 4, torch.device("cpu"))
        state.on_birth(0, mu1, cov1, 0)
        state.map_class(0, mu2, cov2, mlp, torch.device("cpu"))
        self.assertEqual(py0, random.getstate())
        np1 = np.random.get_state()
        self.assertEqual(np0[0], np1[0])
        self.assertTrue(np.array_equal(np0[1], np1[1]))
        self.assertEqual(np0[2:], np1[2:])
        self.assertTrue(torch.equal(th0, torch.get_rng_state()))
        if cuda0 is not None:
            self.assertEqual([torch.equal(a, b) for a, b in zip(cuda0, torch.cuda.get_rng_state_all())],
                             [True] * len(cuda0))
        self.assertEqual(tensor_sha256(state.Z),
                         tensor_sha256(make_quadrature_design(N, S, derive_quadrature_seed(4, S))[0]))

    # ---- 8. serialization / integrity / fail-closed ------------------------
    def test_8_serialization_and_fail_closed(self):
        N, S = 256, 8
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "pgq.jsonl")
            st = QuadratureState("persistent", N, S, 0, torch.device("cpu"), diag_path=path)
            st.on_birth(0, torch.randn(S), spd(S, 6), 0)
            r1 = st.record_task(0, "birth", {"n_seen": 1})
            st.on_birth(1, torch.randn(S), spd(S, 7), 0)
            r2 = st.record_task(0, "adapt", {"n_seen": 2})
            with open(path, encoding="utf-8") as fh:
                lines = [json.loads(x) for x in fh.read().splitlines()]
            self.assertEqual(len(lines), 2)
            for key in ("quadrature_seed", "N", "S", "dtype", "Z_sha256", "cloud_count",
                        "state_sha256", "class_hashes", "host_rss_mb"):
                self.assertIn(key, lines[0])
            self.assertNotEqual(lines[0]["state_sha256"], lines[1]["state_sha256"])
            self.assertEqual(lines[1]["cloud_count"], 2)
            self.assertEqual(lines[0]["N"], N)
            self.assertEqual(lines[0]["dtype"], "float32")
            with self.assertRaises(RuntimeError):
                st.map_class(999, torch.randn(S), spd(S, 8), lambda z: z, torch.device("cpu"))
        with self.assertRaises(ValueError):
            QuadratureState("bad-mode", N, S, 0, torch.device("cpu"))
        with self.assertRaises(RuntimeError):
            validate_quadrature_config("PGQ", "qmc_gaussian_closure", N, S, "full", "0")
        with self.assertRaises(RuntimeError):
            validate_quadrature_config("PGQ", "persistent", N, S, "full", "")
        with self.assertRaises(RuntimeError):
            validate_quadrature_config("PGQ", "persistent", N, S, "mean", "0")
        with self.assertRaises(RuntimeError):
            validate_quadrature_config("PGQ", "persistent", N, S, "full", "0", "1")
        self.assertIsNone(validate_quadrature_config("legacy", "off", N, S, "full", ""))

    # ---- 9. disabled path / config identity --------------------------------
    def test_9_disabled_path_and_config_identity(self):
        cfg = H6InvariantConfig()
        self.assertEqual(cfg.quadrature_state_mode, "off")
        pgq = candidate_h6_config("PGQ")
        qmc = candidate_h6_config("QMC-GC")
        self.assertEqual(pgq.quadrature_state_mode, "persistent")
        self.assertEqual(qmc.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertFalse(pgq.use_continuous_gate)
        self.assertFalse(pgq.use_drift_refresh)
        self.assertFalse(pgq.use_cov_shrinkage)
        self.assertFalse(pgq.use_angular_transport_target)
        self.assertFalse(pgq.use_posterior_transport)
        self.assertFalse(pgq.disable_apg_routing)
        self.assertEqual(tuple(self.Z.shape), (10000, 64))
        self.assertEqual(H6InvariantConfig().quadrature_state_mode, "off")


if __name__ == "__main__":
    unittest.main(verbosity=2)
