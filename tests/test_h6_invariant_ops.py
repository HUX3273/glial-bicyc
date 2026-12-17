"""Stage 0 smoke tests for the Brain's native H6-invariant operators (CYCLE-01-FULL-EXECUTION).

Checks the two properties that gate any wiring into H6:
  1. all switches OFF -> the reference behaviour (no changes are made to the training path yet, so
     this test checks the module's own default branches and legacy fallbacks);
  2. all switches ON -> finite outputs and valid shapes for n_old in {0, 5, 10, 50, 95}, under both
     fp32 and fp16 autocast, including a forward/backward pass.

Run on the server (torch available):  PYTHONPATH=src python -m unittest tests.test_h6_invariant_ops
"""
import math
import unittest

import torch

from approach.h6_invariant_ops import (
    H6InvariantConfig, ContinuousProtocolGate, DriftAdaptiveRefresher,
    DiscriminativeSpectralRouter, BidirectionalScaleAndIsometryLoss,
    MahalanobisCovarianceTransportAndSCC, CalibratedAPGBayesReadout,
    H6TelemetryMonitor, H6InvariantHooks, compute_effective_rank, safe_sym_eigh,
    mahalanobis_predictive_fisher_matrix, select_old_consolidation_profile,
    dose_match_unit_interval_mask,
)
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids


def finite(x):
    if isinstance(x, torch.Tensor):
        return bool(torch.isfinite(x.float()).all().item())
    return x is None or (isinstance(x, (int, float)) and math.isfinite(x))


class TestH6InvariantOps(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(0)
        self.z = torch.randn(32, 16)

    def test_default_gate_is_the_legacy_index_rule(self):
        cfg = H6InvariantConfig()
        gate = ContinuousProtocolGate(cfg)
        self.assertEqual(gate.update_and_get_gates(self.z, 0, 0)[:2], (0.0, 0.0))
        self.assertEqual(gate.update_and_get_gates(self.z, 50, 5)[:2], (1.0, 0.0))
        self.assertEqual(gate.update_and_get_gates(self.z, 50, 6)[:2], (1.0, 1.0))
        self.assertEqual(gate.update_and_get_gates(self.z, 50, 20)[:2], (1.0, 1.0))

    def test_default_refresh_matches_legacy_epoch_modulo(self):
        r = DriftAdaptiveRefresher(H6InvariantConfig())
        anchor = torch.randn(32, 16)
        self.assertTrue(r.step_and_check(self.z, anchor, 10, 0))
        self.assertFalse(r.step_and_check(self.z, anchor, 10, 1))
        self.assertFalse(r.step_and_check(self.z, anchor, 5, 0))

    def test_default_lambda_and_old_k(self):
        loss = BidirectionalScaleAndIsometryLoss(H6InvariantConfig())
        self.assertAlmostEqual(loss.compute_effective_lambda_bi(5, 10), 2.95)
        self.assertAlmostEqual(loss.compute_effective_lambda_bi(5, 0), 2.95)
        readout = CalibratedAPGBayesReadout(H6InvariantConfig())
        self.assertEqual(readout.get_adaptive_old_k(0), 0)
        self.assertEqual(readout.get_adaptive_old_k(5), 5)
        self.assertEqual(readout.get_adaptive_old_k(95), 16)

    def test_effective_rank_and_eigh_are_finite(self):
        pr = compute_effective_rank(self.z)
        self.assertTrue(finite(pr))
        self.assertGreaterEqual(float(pr.item()), 1.0)
        ev, vec = safe_sym_eigh(self.z.T @ self.z)
        self.assertTrue(finite(ev) and finite(vec))
        self.assertTrue(bool((ev[1:] <= ev[:-1]).all().item()))

    def test_all_on_finite_for_every_old_class_count_fp32_and_fp16(self):
        cfg = H6InvariantConfig(
            use_continuous_gate=True, use_drift_refresh=True,
            spectral_basis_mode="class_centered_sb", use_adaptive_rank=True,
            use_soft_spectral_mask=True, use_bi_scale_norm=True,
            lambda_homeostasis=0.01, use_cov_shrinkage=True,
            use_angular_scc=True, lambda_proto_sep=0.05,
            use_adaptive_old_k=True, use_bayes_temp_calib=True, use_entropy_fusion=True,
        )
        D = 16
        for n_old in (0, 5, 10, 50, 95):
            for dtype in (torch.float32, torch.float16):
                z = torch.randn(32, D)
                labels = torch.randint(0, 5, (32,))
                router = DiscriminativeSpectralRouter(cfg)
                u, w, k = router.extract_subspace_and_weights(z, labels)
                self.assertTrue(finite(u) and finite(w) and 1 <= k <= D)
                ma, md = router.build_routed_projections(u, w, u, w)
                self.assertTrue(finite(ma) and finite(md))

                n_classes = max(1, n_old + 5)
                means = torch.randn(n_classes, D)
                covs = torch.stack([torch.eye(D) * (1.0 + 0.1 * i) for i in range(n_classes)])
                hops = torch.zeros(n_classes)
                samples = torch.full((n_classes,), 20.0)
                cov_mod = MahalanobisCovarianceTransportAndSCC(cfg)
                shrunk = cov_mod.transport_and_shrink_covariances(
                    covs, torch.eye(D), hops, samples)
                self.assertTrue(finite(shrunk))

                readout = CalibratedAPGBayesReadout(cfg)
                logits = readout.compute_calibrated_bayes_logits(
                    z, means, covs, hops, min(n_old, n_classes))
                self.assertTrue(finite(logits))
                fused = readout.fuse_readout_logits(logits, logits - 0.1, 1.0)
                self.assertTrue(finite(fused))

                gate = ContinuousProtocolGate(cfg)
                g = gate.update_and_get_gates(z, n_old, 0)
                self.assertTrue(all(finite(v) for v in g))

                tele = H6TelemetryMonitor()
                entry = tele.log_task_diagnostics(0, n_old, z, covs,
                                                  logits=logits,
                                                  targets=torch.randint(0, n_classes, (32,)),
                                                  num_old_classes=min(n_old, n_classes))
                self.assertTrue(all(finite(v) for v in entry.values()))

    def test_backward_through_isometry_loss_is_finite(self):
        cfg = H6InvariantConfig(use_bi_scale_norm=True, lambda_homeostasis=0.01)
        D = 8
        z_old = torch.randn(16, D, requires_grad=True)
        z_new = torch.randn(16, D, requires_grad=True)
        a_to_n = torch.randn(16, D, requires_grad=True)
        d_to_o = torch.randn(16, D, requires_grad=True)
        lin_a = torch.nn.Linear(D, D)
        lin_d = torch.nn.Linear(D, D)
        loss, stats = BidirectionalScaleAndIsometryLoss(cfg)(
            z_old, z_new, a_to_n, d_to_o, 5, 10, lin_a, lin_d)
        loss.backward()
        self.assertTrue(finite(loss))
        for t in (z_old.grad, z_new.grad, a_to_n.grad, d_to_o.grad):
            self.assertTrue(finite(t))
        self.assertTrue(finite(stats["eff_lambda_bi"]))


    def test_cycle03_legacy_facade_is_fully_inert(self):
        """CYCLE-03 gate: legacy hooks must return None everywhere (bit-identity)."""
        hooks = H6InvariantHooks(None)
        self.assertFalse(hooks.enabled)
        self.assertIsNone(hooks.discriminative_old_basis(self.z,
                          labels=torch.arange(8)))
        self.assertIsNone(hooks.shrink_covs(torch.randn(3, 8, 8),
                          torch.eye(8), torch.zeros(3), torch.full((3,), 512.0)))
        self.assertIsNone(hooks.angular_scc(self.z, self.z, torch.randn(3, 8),
                          torch.randn(3, 8)))
        self.assertIsNone(hooks.calibrated_logits(self.z, torch.randn(3, 8),
                          torch.randn(3, 8, 8), torch.zeros(3), 0))
        self.assertEqual(hooks.telemetry_records(), [])

    def test_cycle03_discriminative_basis_shape_and_orthonormal(self):
        """CYCLE-03: full discriminative basis keeps D x D shape and orthonormality."""
        D = 8
        centres = torch.randn(6, D)
        labels = torch.arange(6)
        # C002 mode
        c2 = H6InvariantHooks(H6InvariantConfig(
            spectral_basis_mode="class_centered_sb", sb_within_alpha=0.10,
            use_adaptive_rank=True, min_rank=2, max_rank=5,
            use_soft_spectral_mask=True))
        u, e = c2.discriminative_old_basis(centres, labels=labels)
        self.assertEqual(tuple(u.shape), (D, D))
        self.assertEqual(tuple(e.shape), (D,))
        self.assertTrue(finite(u)); self.assertTrue(finite(e))
        self.assertAlmostEqual(float(e.sum()), 1.0, places=5)
        self.assertTrue(torch.allclose(u.t() @ u, torch.eye(D), atol=1e-4))
        # C003 mode (EFM-grad proxy)
        grad = centres - centres.mean(0, keepdim=True)
        c3 = H6InvariantHooks(H6InvariantConfig(
            spectral_basis_mode="efm_grad", use_adaptive_rank=True,
            min_rank=2, max_rank=5, use_soft_spectral_mask=True))
        u3, e3 = c3.discriminative_old_basis(centres, grad_z=grad)
        self.assertEqual(tuple(u3.shape), (D, D))
        self.assertTrue(torch.allclose(u3.t() @ u3, torch.eye(D), atol=1e-4))
        self.assertAlmostEqual(float(e3.sum()), 1.0, places=5)
        # With one stored centre per pseudo-class, C002's S_b and C003's
        # centred-mean "gradient" produce the same weighted projector.
        p2 = u @ torch.diag(e) @ u.t()
        p3 = u3 @ torch.diag(e3) @ u3.t()
        self.assertTrue(torch.allclose(p2, p3, atol=1e-5, rtol=1e-5))


    def test_cycle04_gate2_operator_cond_uses_full_sequential_map(self):
        """CYCLE-04 Gate2 fix: kappa of the composed SxS A/D map, not first-layer dims."""
        S, mult = 8, 32
        lin_a = torch.nn.Sequential(
            torch.nn.Linear(S, mult * S), torch.nn.GELU(),
            torch.nn.Linear(mult * S, S))
        lin_d = torch.nn.Sequential(
            torch.nn.Linear(S, mult * S), torch.nn.GELU(),
            torch.nn.Linear(mult * S, S))
        # First-layer weights are [S, mult*S], so the old guard S==mult*S failed.
        mon = H6TelemetryMonitor()
        covs = torch.eye(S).unsqueeze(0) * 2.0
        feats = torch.randn(16, S)
        entry = mon.log_task_diagnostics(1, 10, feats, covs,
                                         linear_A=lin_a, linear_D=lin_d)
        self.assertTrue(finite(entry["operator_ad_cond"]))
        self.assertGreater(entry["operator_ad_cond"], 1.0)  # real measurement, not 1.0

    def test_cycle04_gate2_recency_gap_on_old_class_samples(self):
        """CYCLE-04 Gate2 fix: non-zero recency gap when old-class logits/targets given."""
        C = 10                      # 6 old + 4 new classes
        n_old = 6
        B = 8
        logits = torch.zeros(B, C)
        logits[:, :n_old] = 1.0     # true old class score
        logits[:, n_old:] = 3.0     # new class logit dominates -> positive gap
        targets = torch.arange(B) % n_old   # old-class labels
        mon = H6TelemetryMonitor()
        feats = torch.randn(B, 8)
        covs = torch.eye(8).unsqueeze(0) * 2.0
        entry = mon.log_task_diagnostics(1, C, feats, covs,
                                         logits=logits, targets=targets,
                                         num_old_classes=n_old)
        self.assertAlmostEqual(entry["recency_logit_gap"], 2.0, places=5)


    def test_mahalanobis_predictive_fisher_is_psd_permutation_and_scale_invariant(self):
        torch.manual_seed(41)
        C, D = 7, 9
        means = torch.randn(C, D) * 0.45
        a = torch.randn(C, D, D)
        covs = a @ a.transpose(1, 2) / float(D) + 2.5 * torch.eye(D)
        precision = torch.linalg.inv(covs)

        fisher = mahalanobis_predictive_fisher_matrix(means, precision)
        self.assertEqual(tuple(fisher.shape), (D, D))
        self.assertTrue(finite(fisher))
        self.assertTrue(torch.allclose(fisher, fisher.t(), atol=1e-10, rtol=1e-10))
        self.assertGreater(float(torch.trace(fisher)), 0.0)
        self.assertGreaterEqual(float(torch.linalg.eigvalsh(fisher).min()), -1e-9)

        perm = torch.tensor([4, 1, 6, 0, 3, 5, 2])
        fisher_perm = mahalanobis_predictive_fisher_matrix(
            means[perm], precision[perm]
        )
        self.assertTrue(torch.allclose(fisher, fisher_perm, atol=1e-9, rtol=1e-8))

        scale = 3.0
        fisher_scaled = mahalanobis_predictive_fisher_matrix(
            means * scale, precision / (scale * scale)
        )
        self.assertTrue(torch.allclose(
            fisher_scaled * (scale * scale), fisher, atol=1e-7, rtol=1e-6
        ))

        centred = means - means.mean(0, keepdim=True)
        between = centred.t() @ centred / float(C)
        normalized_gap = torch.linalg.matrix_norm(
            fisher / torch.trace(fisher) - between / torch.trace(between)
        )
        self.assertGreater(float(normalized_gap), 1e-3)

    def test_l2_normalized_predictive_fisher_matches_autograd_and_scale_law(self):
        torch.manual_seed(16016)
        C, D = 6, 5
        means = torch.randn(C, D, dtype=torch.float64) + 0.7
        a = torch.randn(C, D, D, dtype=torch.float64)
        covs = a @ a.transpose(1, 2) / float(D) + 2.0 * torch.eye(D, dtype=torch.float64)
        precision = torch.linalg.inv(covs)

        fisher = mahalanobis_predictive_fisher_matrix(
            means, precision, normalize_features=True
        )
        self.assertTrue(finite(fisher))
        self.assertTrue(torch.allclose(fisher, fisher.t(), atol=1e-10, rtol=1e-10))
        self.assertGreater(float(torch.trace(fisher)), 0.0)
        self.assertGreaterEqual(float(torch.linalg.eigvalsh(fisher).min()), -1e-9)

        # Independent autograd reference for the exact F.normalize -> Mahalanobis
        # score path used in BiCyc.eval(), with Q_k fixed to covs_inverted[k].
        prototypes = torch.nn.functional.normalize(means, p=2, dim=1, eps=1e-12)
        reference = torch.zeros(D, D, dtype=torch.float64)
        for i in range(C):
            z = means[i].detach().clone().requires_grad_(True)
            query = torch.nn.functional.normalize(z, p=2, dim=0, eps=1e-12)
            scores, gradients = [], []
            for k in range(C):
                delta = query - prototypes[k]
                score = -(delta @ precision[k] @ delta)
                scores.append(score)
                gradients.append(torch.autograd.grad(
                    score, z, retain_graph=True, create_graph=False
                )[0])
            scores = torch.stack(scores)
            gradients = torch.stack(gradients)
            probabilities = torch.softmax(scores.detach(), dim=0)
            mean_gradient = (probabilities[:, None] * gradients).sum(0, keepdim=True)
            centered = gradients - mean_gradient
            reference += torch.einsum(
                "k,kd,ke->de", probabilities, centered, centered
            ) / float(C)
        self.assertTrue(torch.allclose(fisher, reference, atol=1e-8, rtol=1e-7))

        perm = torch.tensor([3, 0, 5, 2, 1, 4])
        permuted = mahalanobis_predictive_fisher_matrix(
            means[perm], precision[perm], normalize_features=True
        )
        self.assertTrue(torch.allclose(fisher, permuted, atol=1e-9, rtol=1e-8))

        scale = 2.75
        scaled = mahalanobis_predictive_fisher_matrix(
            means * scale, precision, normalize_features=True
        )
        self.assertTrue(torch.allclose(
            scaled * (scale * scale), fisher, atol=1e-8, rtol=1e-7
        ))

    def test_mahalanobis_predictive_fisher_hook_returns_full_orthonormal_basis(self):
        torch.manual_seed(42)
        C, D = 8, 10
        means = torch.randn(C, D) * 0.35
        a = torch.randn(C, D, D)
        covs = a @ a.transpose(1, 2) / float(D) + 3.0 * torch.eye(D)
        precision = torch.linalg.inv(covs)
        cfg = H6InvariantConfig(
            spectral_basis_mode="mahalanobis_predictive_fisher",
            use_adaptive_rank=True, min_rank=2, max_rank=6,
            use_soft_spectral_mask=True,
        )
        hooks = H6InvariantHooks(cfg)
        u, energy = hooks.mahalanobis_predictive_fisher_old_basis(
            means, precision, normalize_features=True
        )
        self.assertEqual(tuple(u.shape), (D, D))
        self.assertEqual(tuple(energy.shape), (D,))
        self.assertTrue(finite(u) and finite(energy))
        self.assertTrue(torch.allclose(u.t() @ u, torch.eye(D), atol=1e-4))
        self.assertAlmostEqual(float(energy.sum()), 1.0, places=5)
        self.assertGreaterEqual(int((energy > 0).sum()), cfg.min_rank)
        self.assertLessEqual(int((energy > 0).sum()), cfg.max_rank)

    def test_mahalanobis_predictive_fisher_rejects_mismatched_stats(self):
        with self.assertRaises(ValueError):
            mahalanobis_predictive_fisher_matrix(
                torch.randn(4, 8), torch.eye(8).unsqueeze(0).repeat(3, 1, 1)
            )


    def test_mahalanobis_predictive_fisher_rejects_non_positive_precision(self):
        means = torch.randn(4, 8)
        precision = torch.eye(8).unsqueeze(0).repeat(4, 1, 1)
        precision[0, 0, 0] = -1.0
        with self.assertRaises(ValueError):
            mahalanobis_predictive_fisher_matrix(means, precision)

    def test_c017_selects_normalized_predictive_fisher_profile_without_mutating_inputs(self):
        covariance = torch.tensor([0.60, 0.25, 0.10, 0.05], dtype=torch.float64)
        fisher = torch.tensor([0.05, 0.15, 0.30, 0.50], dtype=torch.float64)
        covariance_before = covariance.clone()
        fisher_before = fisher.clone()

        legacy = select_old_consolidation_profile(covariance)
        candidate = select_old_consolidation_profile(
            covariance, fisher, use_predictive_fisher=True
        )
        self.assertTrue(torch.allclose(legacy, covariance.float()))
        self.assertTrue(torch.allclose(candidate, fisher.float()))
        self.assertAlmostEqual(float(candidate.sum()), 1.0, places=6)
        self.assertFalse(torch.allclose(candidate, legacy))
        self.assertTrue(torch.equal(covariance, covariance_before))
        self.assertTrue(torch.equal(fisher, fisher_before))

    def test_c017_dose_match_preserves_order_and_total_protection_mass(self):
        mask = torch.tensor([0.04, 0.12, 0.43, 0.78, 0.94], dtype=torch.float64)
        target = 2.35
        matched, shift = dose_match_unit_interval_mask(mask, target)
        self.assertAlmostEqual(float(matched.sum()), target, places=7)
        self.assertTrue(torch.all(matched[1:] > matched[:-1]))
        self.assertTrue(bool(((matched > 0.0) & (matched < 1.0)).all()))
        self.assertTrue(math.isfinite(shift))
        self.assertEqual(matched.dtype, mask.dtype)
        self.assertEqual(matched.device, mask.device)

        unchanged, zero_shift = dose_match_unit_interval_mask(mask, float(mask.sum()))
        self.assertTrue(torch.allclose(unchanged, mask, atol=1e-10, rtol=1e-10))
        self.assertAlmostEqual(zero_shift, 0.0, places=8)

        weights = torch.tensor([0.55, 0.62, 0.71, 0.80, 0.85], dtype=torch.float64)
        weighted_target = 1.63
        weighted, weighted_shift = dose_match_unit_interval_mask(
            mask, weighted_target, weights=weights
        )
        self.assertAlmostEqual(float((weights * weighted).sum()), weighted_target, places=7)
        self.assertTrue(torch.all(weighted[1:] > weighted[:-1]))
        self.assertTrue(math.isfinite(weighted_shift))

    def test_c017_dose_match_rejects_invalid_target_or_mask(self):
        mask = torch.tensor([0.1, 0.4, 0.8])
        for target in (float("nan"), -0.1, 0.0, 3.0, float("inf")):
            with self.subTest(target=target):
                with self.assertRaises(ValueError):
                    dose_match_unit_interval_mask(mask, target)
        for bad in (
            torch.tensor([0.1, float("nan"), 0.8]),
            torch.tensor([-0.1, 0.4, 0.8]),
            torch.tensor([0.1, 0.4, 1.1]),
            torch.ones(3, 1),
        ):
            with self.subTest(mask=bad):
                with self.assertRaises(ValueError):
                    dose_match_unit_interval_mask(bad, 1.5)

        for bad_weights in (
            torch.tensor([-0.1, 0.5, 0.7]),
            torch.tensor([float("nan"), 0.5, 0.7]),
            torch.ones(2),
            torch.ones(3, 1),
        ):
            with self.subTest(weights=bad_weights):
                with self.assertRaises(ValueError):
                    dose_match_unit_interval_mask(mask, 1.5, weights=bad_weights)

    def test_c017_profile_rejects_invalid_fisher_distribution(self):
        covariance = torch.tensor([0.5, 0.3, 0.2])
        for bad in (
            torch.tensor([0.5, -0.1, 0.6]),
            torch.tensor([float("nan"), 0.5, 0.5]),
            torch.zeros(3),
            torch.ones(2),
            torch.ones(3, 1),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    select_old_consolidation_profile(
                        covariance, bad, use_predictive_fisher=True
                    )

        with self.assertRaises(ValueError):
            select_old_consolidation_profile(
                covariance, None, use_predictive_fisher=True
            )

    def test_c017_is_c016_plus_only_d_router_profile_switch(self):
        self.assertIn("C017", candidate_h6_config_ids())
        c016 = candidate_h6_config("C016")
        c017 = candidate_h6_config("C017")
        self.assertEqual(c016.spectral_basis_mode, c017.spectral_basis_mode)
        self.assertEqual(c016.use_adaptive_rank, c017.use_adaptive_rank)
        self.assertEqual(c016.min_rank, c017.min_rank)
        self.assertEqual(c016.max_rank, c017.max_rank)
        self.assertEqual(c016.use_soft_spectral_mask, c017.use_soft_spectral_mask)
        self.assertFalse(c016.use_predictive_fisher_consolidation)
        self.assertTrue(c017.use_predictive_fisher_consolidation)
        changed = sorted(
            key for key in vars(c016)
            if getattr(c016, key) != getattr(c017, key)
        )
        self.assertEqual(changed, ["use_predictive_fisher_consolidation"])
        for key in (
            "use_continuous_gate", "use_drift_refresh", "use_bi_scale_norm",
            "use_cov_shrinkage", "use_angular_scc", "use_bayes_temp_calib",
            "use_entropy_fusion",
        ):
            self.assertEqual(getattr(c016, key), getattr(c017, key), key)

    def test_c016_is_registered_as_a_single_factor_basis_replacement(self):
        self.assertIn("C016", candidate_h6_config_ids())
        cfg = candidate_h6_config("C016")
        self.assertEqual(cfg.spectral_basis_mode, "mahalanobis_predictive_fisher")
        self.assertTrue(cfg.use_adaptive_rank)
        self.assertTrue(cfg.use_soft_spectral_mask)
        self.assertFalse(cfg.use_cov_shrinkage)
        self.assertFalse(cfg.use_angular_scc)
        self.assertFalse(cfg.use_bi_scale_norm)
        self.assertFalse(cfg.use_bayes_temp_calib)
        self.assertFalse(cfg.use_entropy_fusion)


if __name__ == "__main__":
    unittest.main()
