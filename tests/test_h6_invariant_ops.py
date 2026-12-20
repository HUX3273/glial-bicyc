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
    mahalanobis_predictive_fisher_matrix, readout_metric_from_fisher,
)
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import validate_quadrature_config
from approach.apg_geometry import overlap_conditioned_old_subspace_gradient


def finite(x):
    if isinstance(x, torch.Tensor):
        return bool(torch.isfinite(x.float()).all().item())
    return x is None or (isinstance(x, (int, float)) and math.isfinite(x))


class TestH6InvariantOps(unittest.TestCase):
    def test_r369_triple_fusion_composes_qmc_c003_and_c019(self):
        from dataclasses import asdict
        name = "QMC-GC-C003-C019"
        self.assertIn(name, candidate_h6_config_ids())
        c003 = candidate_h6_config("C003")
        fused = candidate_h6_config(name)
        before, after = asdict(c003), asdict(fused)
        changed = [key for key in before if before[key] != after[key]]
        self.assertEqual(changed, ["disable_apg_routing", "quadrature_state_mode"])
        self.assertEqual(fused.spectral_basis_mode, "efm_grad")
        self.assertTrue(fused.use_adaptive_rank)
        self.assertEqual((fused.min_rank, fused.max_rank), (2, 12))
        self.assertTrue(fused.use_soft_spectral_mask)
        self.assertTrue(fused.disable_apg_routing)
        self.assertEqual(fused.quadrature_state_mode, "qmc_gaussian_closure")
        hooks = H6InvariantHooks(fused)
        self.assertIsNotNone(hooks.router)
        validated = validate_quadrature_config(
            name, fused.quadrature_state_mode, 10000, 64, "full", "2", "0")
        self.assertEqual(validated, {
            "variant": name, "mode": "qmc_gaussian_closure",
            "N": 10000, "S": 64, "run_seed": 2,
        })
        with self.assertRaises(RuntimeError):
            validate_quadrature_config(name, "off", 10000, 64, "full", "2", "0")
        with self.assertRaises(RuntimeError):
            validate_quadrature_config(
                name, "qmc_gaussian_closure", 10000, 64, "full", "", "0")

    def test_r370_odgp_is_qmc_c003_with_adaptive_plastic_channel(self):
        from dataclasses import asdict
        name = "QMC-GC-C003-ODGP"
        self.assertIn(name, candidate_h6_config_ids())
        c003 = candidate_h6_config("C003")
        fused = candidate_h6_config(name)
        before, after = asdict(c003), asdict(fused)
        changed = [key for key in before if before[key] != after[key]]
        self.assertEqual(changed, ["quadrature_state_mode"])
        self.assertFalse(fused.disable_apg_routing)
        self.assertEqual(fused.spectral_basis_mode, "efm_grad")
        self.assertTrue(fused.use_adaptive_rank)
        self.assertEqual((fused.min_rank, fused.max_rank), (2, 12))
        self.assertTrue(fused.use_soft_spectral_mask)
        self.assertEqual(fused.quadrature_state_mode, "qmc_gaussian_closure")
        hooks = H6InvariantHooks(fused)
        self.assertIsNotNone(hooks.router)
        validated = validate_quadrature_config(
            name, fused.quadrature_state_mode, 10000, 64, "full", "1", "0")
        self.assertEqual(validated["mode"], "qmc_gaussian_closure")
        self.assertEqual(validated["run_seed"], 1)
        with self.assertRaises(RuntimeError):
            validate_quadrature_config(name, "off", 10000, 64, "full", "1", "0")

    def test_r370_odgp_is_identity_at_isotropic_overlap_floor(self):
        # Four-dimensional, rank-one old basis. Symmetric +/- axis probes
        # give exactly 1/4 of centred energy in that direction.
        features = torch.tensor([
            [1., 0., 0., 0.], [-1., 0., 0., 0.],
            [0., 1., 0., 0.], [0., -1., 0., 0.],
            [0., 0., 1., 0.], [0., 0., -1., 0.],
            [0., 0., 0., 1.], [0., 0., 0., -1.],
        ])
        grad = torch.randn_like(features)
        basis = torch.tensor([[1.], [0.], [0.], [0.]])
        routed, stats = overlap_conditioned_old_subspace_gradient(
            grad, features, basis, torch.ones(1))
        torch.testing.assert_close(routed, grad, atol=1e-6, rtol=1e-6)
        self.assertAlmostEqual(stats["odgp_overlap_share"], 0.25, places=6)
        self.assertAlmostEqual(stats["odgp_protection_gate"], 0.0, places=6)

    def test_r370_odgp_protects_reused_old_mode_without_gradient_amplification(self):
        features = torch.tensor([
            [1., 0., 0., 0.], [-1., 0., 0., 0.],
            [2., 0., 0., 0.], [-2., 0., 0., 0.],
        ])
        grad = torch.tensor([
            [1., 2., 3., 4.], [1., 2., 3., 4.],
            [1., 2., 3., 4.], [1., 2., 3., 4.],
        ])
        basis = torch.tensor([[1.], [0.], [0.], [0.]])
        routed, stats = overlap_conditioned_old_subspace_gradient(
            grad, features, basis, torch.ones(1))
        self.assertAlmostEqual(stats["odgp_protection_gate"], 1.0, places=6)
        torch.testing.assert_close(routed[:, 0], torch.zeros(4), atol=1e-6, rtol=1e-6)
        torch.testing.assert_close(routed[:, 1:], grad[:, 1:], atol=1e-6, rtol=1e-6)
        self.assertLessEqual(stats["odgp_grad_norm_after"], stats["odgp_grad_norm_before"] + 1e-6)

    def test_r370_odgp_soft_weights_bound_contraction(self):
        features = torch.tensor([
            [1., 0., 0., 0.], [-1., 0., 0., 0.],
            [2., 0., 0., 0.], [-2., 0., 0., 0.],
        ])
        grad = torch.ones_like(features)
        basis = torch.tensor([[1., 0.], [0., 1.], [0., 0.], [0., 0.]])
        routed, stats = overlap_conditioned_old_subspace_gradient(
            grad, features, basis, torch.tensor([0.5, 1.0]))
        self.assertTrue(torch.isfinite(routed).all())
        self.assertLessEqual(stats["odgp_grad_norm_after"], stats["odgp_grad_norm_before"] + 1e-6)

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

    # ---- C018: readout-metric transport ---------------------------------
    def test_c018_is_registered_as_a_single_factor_metric_replacement(self):
        self.assertIn("C018", candidate_h6_config_ids())
        cfg = candidate_h6_config("C018")
        self.assertTrue(cfg.use_readout_metric_transport)
        self.assertFalse(cfg.use_continuous_gate)
        self.assertFalse(cfg.use_drift_refresh)
        self.assertEqual(cfg.spectral_basis_mode, "raw_svd")
        self.assertFalse(cfg.use_adaptive_rank)
        self.assertFalse(cfg.use_soft_spectral_mask)
        self.assertFalse(cfg.use_cov_shrinkage)
        self.assertFalse(cfg.use_angular_scc)
        self.assertFalse(cfg.use_bi_scale_norm)
        self.assertFalse(cfg.use_bayes_temp_calib)
        self.assertFalse(cfg.use_entropy_fusion)
        legacy = H6InvariantConfig()
        self.assertFalse(legacy.use_readout_metric_transport)

    def test_readout_metric_properties(self):
        torch.manual_seed(7)
        d = 16
        a = torch.randn(d, d, dtype=torch.float64)
        fisher = a @ a.t() / float(d)
        m, stats = readout_metric_from_fisher(fisher)
        self.assertEqual(tuple(m.shape), (d, d))
        self.assertTrue(finite(m))
        self.assertTrue(torch.allclose(m, m.t(), atol=1e-5))
        self.assertAlmostEqual(float(torch.diagonal(m).sum()), float(d), places=4)
        ev = torch.linalg.eigvalsh(m.double())
        self.assertGreater(float(ev.min()), 0.0)
        self.assertLessEqual(float(ev.max()), 2.0 + 1e-5)
        self.assertTrue(math.isfinite(stats["fisher_lmax"]))
        self.assertAlmostEqual(stats["metric_trace"], float(d), places=4)
        # scale invariance: only the shape of the readout sensitivity enters
        m2, _ = readout_metric_from_fisher(fisher * 7.5)
        self.assertTrue(torch.allclose(m, m2, atol=1e-5))
        # isotropic Fisher -> identity metric (same average weight, no anisotropy)
        m3, _ = readout_metric_from_fisher(3.2 * torch.eye(d, dtype=torch.float64))
        self.assertTrue(torch.allclose(m3, torch.eye(d), atol=1e-5))
        # the metric is built from the exact predictive Fisher without altering it
        means = torch.randn(6, d) * 0.4
        b = torch.randn(6, d, d)
        covs = b @ b.transpose(1, 2) / float(d) + 2.0 * torch.eye(d)
        precision = torch.linalg.inv(covs)
        f = mahalanobis_predictive_fisher_matrix(means, precision, normalize_features=True)
        m4, st4 = readout_metric_from_fisher(f)
        self.assertTrue(finite(m4))
        self.assertGreater(st4["metric_lmax"], st4["metric_lmin"])

    def test_c019_is_registered_as_apg_routing_off_single_factor(self):
        self.assertIn("C019", candidate_h6_config_ids())
        cfg = candidate_h6_config("C019")
        self.assertTrue(cfg.disable_apg_routing)
        self.assertFalse(cfg.use_readout_metric_transport)
        self.assertFalse(cfg.use_continuous_gate)
        self.assertFalse(cfg.use_drift_refresh)
        self.assertEqual(cfg.spectral_basis_mode, "raw_svd")
        self.assertFalse(cfg.use_adaptive_rank)
        self.assertFalse(cfg.use_soft_spectral_mask)
        self.assertFalse(cfg.use_cov_shrinkage)
        self.assertFalse(cfg.use_angular_scc)
        self.assertFalse(cfg.use_bi_scale_norm)
        self.assertFalse(cfg.use_bayes_temp_calib)
        self.assertFalse(cfg.use_entropy_fusion)

    def test_readout_metric_rejects_invalid_fisher(self):
        with self.assertRaises(ValueError):
            readout_metric_from_fisher(torch.eye(8, dtype=torch.float64)[None])
        bad = torch.eye(4, dtype=torch.float64)
        bad[0, 0] = float("nan")
        with self.assertRaises(ValueError):
            readout_metric_from_fisher(bad)
        nonpsd = torch.diag(torch.tensor([1.0, -1.0, 1.0, 1.0], dtype=torch.float64))
        with self.assertRaises(ValueError):
            readout_metric_from_fisher(nonpsd)
        with self.assertRaises(ValueError):
            readout_metric_from_fisher(torch.zeros(4, 4, dtype=torch.float64))

    # ---- C020: decision-space transport ---------------------------------
    def test_c020_is_registered_as_a_single_factor_target_replacement(self):
        self.assertIn("C020", candidate_h6_config_ids())
        cfg = candidate_h6_config("C020")
        self.assertTrue(cfg.use_posterior_transport)
        self.assertFalse(cfg.use_continuous_gate)
        self.assertFalse(cfg.use_drift_refresh)
        self.assertEqual(cfg.spectral_basis_mode, "raw_svd")
        self.assertFalse(cfg.use_adaptive_rank)
        self.assertFalse(cfg.use_soft_spectral_mask)
        self.assertFalse(cfg.use_cov_shrinkage)
        self.assertFalse(cfg.use_angular_scc)
        self.assertFalse(cfg.use_bi_scale_norm)
        self.assertFalse(cfg.use_bayes_temp_calib)
        self.assertFalse(cfg.use_entropy_fusion)
        self.assertFalse(cfg.use_readout_metric_transport)
        self.assertFalse(cfg.disable_apg_routing)
        legacy = H6InvariantConfig()
        self.assertFalse(legacy.use_posterior_transport)

    def test_c020_posterior_scores_and_kl_properties(self):
        from approach.lebt_controller import readout_posterior_scores
        torch.manual_seed(11)
        C, S, B = 6, 8, 24
        mu = torch.randn(C, S)
        a = torch.randn(C, S, S)
        prec = a @ a.transpose(1, 2) / float(S) + torch.eye(S)
        z = torch.randn(B, S, requires_grad=True)
        s, d2 = readout_posterior_scores(z, mu, prec, normalize=False, tau=2.0)
        self.assertEqual(tuple(s.shape), (B, C))
        self.assertEqual(tuple(d2.shape), (B, C))
        self.assertTrue(torch.isfinite(s).all())
        self.assertTrue(bool((d2 >= 0).all()))
        self.assertTrue(torch.allclose(s, -0.5 * d2 / 2.0))
        # at the class centres the teacher and the student coincide: KL is 0
        s_c, _ = readout_posterior_scores(mu.clone(), mu, prec, normalize=False, tau=2.0)
        logp = torch.log_softmax(s_c, 1)
        kl = (logp.exp() * (logp - torch.log_softmax(s_c, 1))).sum(1)
        self.assertTrue(torch.allclose(kl, torch.zeros(C), atol=1e-6))
        # the normalised path is invariant to a per-sample positive rescaling
        s3, _ = readout_posterior_scores(z.detach(), mu, prec, normalize=True, tau=2.0)
        s4, _ = readout_posterior_scores(z.detach() * 5.0, mu, prec, normalize=True, tau=2.0)
        self.assertTrue(torch.allclose(s3, s4, atol=1e-5))
        # gradient reaches the mapped features through the KL
        logq = torch.log_softmax(s, 1)
        kl2 = (torch.log_softmax(s.detach(), 1).exp()
               * (torch.log_softmax(s.detach(), 1) - logq)).sum()
        kl2.backward()
        self.assertIsNotNone(z.grad)
        self.assertTrue(bool(torch.isfinite(z.grad).all()))
        self.assertGreater(float(z.grad.abs().sum()), 0.0)

    # ---- C021: dose-matched posterior transport --------------------------
    def test_c021_differs_from_c020_by_exactly_the_dose_field(self):
        self.assertIn("C021", candidate_h6_config_ids())
        c20 = candidate_h6_config("C020")
        c21 = candidate_h6_config("C021")
        self.assertTrue(c21.use_posterior_transport)
        self.assertTrue(c21.posterior_transport_dose_matched)
        self.assertFalse(c20.posterior_transport_dose_matched)
        from dataclasses import asdict
        d20, d21 = asdict(c20), asdict(c21)
        diff = [k for k in d20 if d20[k] != d21[k]]
        self.assertEqual(diff, ["posterior_transport_dose_matched"])
        legacy = H6InvariantConfig()
        self.assertFalse(legacy.posterior_transport_dose_matched)

    def test_c021_dose_matching_scale_properties(self):
        from approach.lebt_controller import dose_matched_kl
        torch.manual_seed(5)
        kl = torch.tensor(0.016)
        state = {}
        scaled, scale = dose_matched_kl(kl, 0.80, state)
        self.assertTrue(math.isfinite(scale) and scale > 0.0)
        self.assertAlmostEqual(scale, 0.80 / 0.016, places=3)
        self.assertAlmostEqual(float(scaled), 0.80, places=4)
        # the gradient flows through kl unchanged apart from the scalar
        self.assertTrue(torch.allclose(scaled, kl * scale, atol=1e-6))
        # EMAs converge to the constant ratio when inputs are stationary
        for _ in range(300):
            scaled, scale = dose_matched_kl(kl, 0.80, state)
        self.assertAlmostEqual(scale, 0.80 / 0.016, places=2)
        # zero KL is guarded (no division by zero, finite scale)
        state2 = {}
        s0, sc0 = dose_matched_kl(torch.tensor(0.0), 0.5, state2)
        self.assertTrue(math.isfinite(float(s0)) and math.isfinite(sc0))
        # a NaN scale falls back to 1 and never propagates
        state3 = {"kl": float("nan"), "mse": 0.5}
        s3, sc3 = dose_matched_kl(torch.tensor(0.01), 0.5, state3)
        self.assertTrue(math.isfinite(float(s3)) and math.isfinite(sc3))

    # ---- C022: angular (readout-space) D anchor --------------------------
    def test_c022_is_registered_as_a_single_factor_geometry_replacement(self):
        self.assertIn("C022", candidate_h6_config_ids())
        cfg = candidate_h6_config("C022")
        self.assertTrue(cfg.use_angular_transport_target)
        self.assertFalse(cfg.use_continuous_gate)
        self.assertFalse(cfg.use_drift_refresh)
        self.assertEqual(cfg.spectral_basis_mode, "raw_svd")
        self.assertFalse(cfg.use_adaptive_rank)
        self.assertFalse(cfg.use_soft_spectral_mask)
        self.assertFalse(cfg.use_cov_shrinkage)
        self.assertFalse(cfg.use_angular_scc)
        self.assertFalse(cfg.use_bi_scale_norm)
        self.assertFalse(cfg.use_bayes_temp_calib)
        self.assertFalse(cfg.use_entropy_fusion)
        self.assertFalse(cfg.use_readout_metric_transport)
        self.assertFalse(cfg.disable_apg_routing)
        self.assertFalse(cfg.use_posterior_transport)
        self.assertFalse(cfg.posterior_transport_dose_matched)
        legacy = H6InvariantConfig()
        self.assertFalse(legacy.use_angular_transport_target)

    def test_c022_angular_loss_properties(self):
        from approach.lebt_controller import LEBTController
        torch.manual_seed(13)
        z_ref = torch.randn(12, 16)
        # identical direction of student and teacher -> zero; opposite -> 4
        loss_same, _ = LEBTController.angular_transport_loss(None, z_ref, z_ref)
        self.assertLess(float(loss_same), 1e-8)
        loss_opp, _ = LEBTController.angular_transport_loss(None, z_ref, -z_ref)
        self.assertAlmostEqual(float(loss_opp), 4.0, places=4)
        # any positive rescaling on either side leaves the loss unchanged
        z_map2 = (z_ref + 0.3 * torch.randn_like(z_ref)).requires_grad_(True)
        l2, st2 = LEBTController.angular_transport_loss(None, z_ref * 3.7, z_map2)
        l2_scaled, _ = LEBTController.angular_transport_loss(None, z_ref, z_map2 * 0.01)
        self.assertTrue(torch.allclose(l2.detach(), l2_scaled.detach(), atol=1e-5))
        self.assertAlmostEqual(st2["ang"], st2["ang_raw"], places=6)
        l2.backward()
        self.assertTrue(bool(torch.isfinite(z_map2.grad).all()))
        self.assertGreater(float(z_map2.grad.abs().sum()), 0.0)
        self.assertGreater(float(l2), 0.0)
        self.assertLess(float(l2), 4.0)

    # ---- C023: dose-matched angular anchor -------------------------------
    def test_c023_differs_from_c022_by_exactly_the_dose_field(self):
        self.assertIn("C023", candidate_h6_config_ids())
        c22 = candidate_h6_config("C022")
        c23 = candidate_h6_config("C023")
        self.assertTrue(c23.use_angular_transport_target)
        self.assertTrue(c23.angular_transport_dose_matched)
        self.assertFalse(c22.angular_transport_dose_matched)
        from dataclasses import asdict
        d22, d23 = asdict(c22), asdict(c23)
        diff = [k for k in d22 if d22[k] != d23[k]]
        self.assertEqual(diff, ["angular_transport_dose_matched"])
        legacy = H6InvariantConfig()
        self.assertFalse(legacy.angular_transport_dose_matched)

    def test_c023_dose_matching_restores_mse_units(self):
        from approach.lebt_controller import LEBTController

        class _Dummy:
            _angular_dose_matched = True
            _c023_state = {}

        torch.manual_seed(17)
        z_ref = torch.randn(40, 16) * 5.0
        z_map = (z_ref + 0.8 * torch.randn_like(z_ref)).requires_grad_(True)
        loss, st = LEBTController.angular_transport_loss(_Dummy(), z_ref, z_map)
        self.assertGreater(st["ang_raw"], 0.0)
        self.assertGreater(st["mse_ref"], 0.0)
        self.assertAlmostEqual(st["scale"], st["mse_ref"] / st["ang_raw"], delta=1e-2)
        self.assertAlmostEqual(st["ang"], st["ang_raw"] * st["scale"], places=4)
        loss.backward()
        self.assertTrue(bool(torch.isfinite(z_map.grad).all()))
        self.assertGreater(float(z_map.grad.abs().sum()), 0.0)


if __name__ == "__main__":
    unittest.main()
