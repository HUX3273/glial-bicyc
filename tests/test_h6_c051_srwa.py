"""C051 SRWA: support-relevance-weighted new->old distillation anchor.

CPU contract tests:
  1. support_relevance_weights: unit mean, bounded range, monotone in old-support
     cosine, exact uniform (1.0) when all support values coincide, fail-closed on
     degenerate inputs, exact device/dtype agreement;
  2. weighted_anchor_loss equals plain MSE when w == 1 and re-allocates dose to
     high-support samples when w varies;
  3. wiring through bicyc_lebt.Appr._distill_routed: flag-off reproduces the
     parent kd bit-for-bit (same L_new2old formula), flag-on uses the weighted
     anchor with mean weight 1 and records SRWA telemetry counters;
  4. config: field default False, H6-AR-only enablement, other variants inert.
"""
import sys
import types
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.h6_c051_srwa import (  # noqa: E402
    support_relevance_weights,
    weighted_anchor_loss,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402


class TestC051Weights(unittest.TestCase):
    def test_uniform_support_gives_exact_unit_weights(self):
        torch.manual_seed(0)
        z = torch.randn(16, 8)
        z[:, 0] = 0.0   # orthogonal to every prototype below -> s = 0 exactly
        m = torch.zeros(3, 8)
        m[:, 0] = 1.0
        w, st = support_relevance_weights(z, m)
        self.assertEqual(tuple(w.shape), (16,))
        self.assertTrue(torch.allclose(w, torch.ones(16), atol=1e-6))
        self.assertAlmostEqual(float(w.mean()), 1.0, places=6)
        self.assertTrue(st["degenerate"])
        self.assertAlmostEqual(st["s_max"], 0.0, places=8)

    def test_weights_are_unit_mean_bounded_and_monotone_in_support(self):
        torch.manual_seed(1)
        m = torch.zeros(4, 8)
        m[0, 0] = 1.0
        m[1, 1] = 1.0
        z = torch.randn(64, 8)
        z[:8, 0] = 5.0        # strongly aligned with prototype 0
        z[8:16, 2] = 5.0      # orthogonal to every prototype
        w, st = support_relevance_weights(z, m)
        self.assertAlmostEqual(float(w.mean()), 1.0, places=6)
        self.assertGreater(float(w.min()), 0.0)
        self.assertLessEqual(float(w.max()), 8.0 + 1e-6)
        self.assertGreater(float(w[:8].mean()), float(w[8:16].mean()))
        self.assertFalse(st["degenerate"])
        self.assertGreater(st["std"], 0.0)
        self.assertGreaterEqual(st["s_min"], 0.0)
        self.assertLessEqual(st["s_max"], 1.0 + 1e-6)

    def test_weights_preserve_dtype_and_device(self):
        z = torch.randn(10, 4, dtype=torch.float64)
        m = torch.randn(2, 4, dtype=torch.float64)
        w, _ = support_relevance_weights(z, m)
        self.assertEqual(w.dtype, torch.float64)
        self.assertEqual(w.device, z.device)

    def test_degenerate_and_malformed_inputs_fail_closed(self):
        self.assertEqual(support_relevance_weights(None, torch.zeros(2, 4)), (None, None))
        self.assertEqual(support_relevance_weights(torch.zeros(4, 4), None), (None, None))
        self.assertEqual(
            support_relevance_weights(torch.zeros(4, 4), torch.zeros(2, 5)), (None, None))
        self.assertEqual(
            support_relevance_weights(torch.zeros(4, 0), torch.zeros(2, 0)), (None, None))
        z = torch.zeros(3, 4)
        z[0, 0] = float("nan")
        self.assertEqual(
            support_relevance_weights(z, torch.zeros(2, 4)), (None, None))

    def test_weighted_anchor_loss_matches_mse_at_unit_weights_and_reallocates(self):
        torch.manual_seed(2)
        z_old = torch.randn(12, 6)
        z_hat = z_old + 0.1 * torch.randn(12, 6)
        h_hat = z_old.clone()
        h_hat[:4] += 2.0     # large residual on the first 4 rows
        ones = torch.ones(12)
        self.assertTrue(torch.allclose(
            weighted_anchor_loss(z_hat, z_old, ones),
            F.mse_loss(z_hat, z_old), atol=1e-6))
        w = ones.clone()
        w[:4] = 2.0
        w[4:] = 0.5           # mean weight stays exactly 1
        self.assertAlmostEqual(float(w.mean()), 1.0, places=6)
        weighted = float(weighted_anchor_loss(h_hat, z_old, w))
        plain = float(F.mse_loss(h_hat, z_old))
        self.assertAlmostEqual(plain, 4 * 4.0 / 12.0, places=6)
        self.assertAlmostEqual(weighted, (2.0 * 4.0 * 4) / 12.0, places=6)
        self.assertGreater(weighted, plain)


class _RoutedDummyCtl:
    """Minimal duck-typed LEBTController for exercising _distill_routed."""

    def __init__(self, dim):
        self.P_A = torch.eye(dim)
        self.P_D = torch.eye(dim)
        self.S = dim
        self.U_new = torch.eye(dim)
        self.U_old = torch.eye(dim)
        self.W_cyc = torch.ones(dim)
        self.W_cyc_new = torch.ones(dim)
        self.ecafr = False
        self.ecafr2 = False
        self.ecafr3 = False
        self.ecafr_drel = False
        self.ecafr_dadd = False
        self.ecafr_crel = False
        self._angular_transport = False
        self._transport_metric = None
        self._posterior_transport = None
        self._ecafr_stats = None
        self.logged = 0

    def _laa_batch(self, t, base_loss, z_old):
        return None

    def ecaf_batch(self, t, base_loss, z_old):
        return None

    def glial_step(self, z_new):
        return None

    def ecaf_engram_loss(self, A_g):
        return None

    def wrap(self, net, which):
        return net

    def log_cycle(self, r_new, r_old):
        self.logged += 1


def _dummy_appr(flag_on, dim=6):
    from approach.bicyc_lebt import Appr

    obj = Appr.__new__(Appr)
    obj._h6_hooks = types.SimpleNamespace(cfg=types.SimpleNamespace(
        use_support_relevance_anchor=bool(flag_on),
        use_angular_scc=False,
        lambda_proto_sep=0.0,
    ))
    obj._lebt = _RoutedDummyCtl(dim)
    obj.old_model = torch.nn.Identity()
    obj.device = torch.device("cpu")
    obj.alpha = 0.0
    obj.tctc_geom = 0.0
    obj.tctc_geom_start = 0
    obj.tctc_geom_end = 10 ** 9
    obj.pair_preserve = False
    obj.lambda_pair = 0.0
    obj.lambda_bi = 2.95
    obj.lambda_cycle = 2.0
    obj.lebt_lambda_task_scales = []
    obj.lebt_frac_mode = "off"
    obj.lebt_frac_kappa = 0.0
    obj.classes_in_tasks = [10]
    obj._bh = types.SimpleNamespace(scale=1.0)
    obj._glia_action = None
    obj._glia40 = None
    obj._spectral = None
    torch.manual_seed(7)
    obj.means = torch.randn(5, dim) * 0.5 + (torch.eye(dim)[:5] * 2.0)
    return obj


class TestC051RoutedWiring(unittest.TestCase):
    def _run(self, flag_on, means_shift=None):
        from approach.bicyc_lebt import Appr

        dim = 6
        obj = _dummy_appr(flag_on, dim)
        if means_shift is not None:
            obj.means = means_shift
        torch.manual_seed(11)
        images = torch.randn(8, dim)          # old_model = Identity -> z_old = images
        features = (images + 0.05 * torch.randn(8, dim)).requires_grad_(True)
        distiller = torch.nn.Linear(dim, dim, bias=False)
        adapter = torch.nn.Linear(dim, dim, bias=False)
        with torch.no_grad():
            torch.nn.init.eye_(distiller.weight)
            torch.nn.init.eye_(adapter.weight)
        total, kd = Appr._distill_routed(
            obj, 5, torch.tensor(0.5), features, distiller, adapter, images)
        return obj, images, features, total, kd

    def test_flag_off_matches_parent_anchor_formula(self):
        obj, images, features, total, kd = self._run(False)
        # D_g = identity (wrap returns the sharing MLP; D_g(x) = x + (D(x)-x) @ I = D(x))
        with torch.no_grad():
            z_old = images
            z_new = features.detach()
            # D and A are identity maps -> z_old_hat = z_new, z_new_hat = z_old
            L_new2old = F.mse_loss(z_new, z_old)
            L_old2new = F.mse_loss(z_old, z_new)
            kd_exp = 2.95 * (L_new2old + L_old2new)
        self.assertAlmostEqual(float(kd), float(kd_exp), places=4)
        self.assertIsNone(getattr(obj, "_c051_acc", None))

    def test_flag_on_uses_weighted_anchor_and_records_telemetry(self):
        obj, images, features, total, kd = self._run(True)
        self.assertIsNotNone(getattr(obj, "_c051_acc", None))
        acc = obj._c051_acc
        self.assertEqual(acc["calls"], 1)
        self.assertEqual(acc["batch_n_last"], 8)
        self.assertGreaterEqual(acc["w_min"], 0.0)
        self.assertLessEqual(acc["w_max"], 4.0 + 1e-6)
        # mean weight is normalised to 1 by construction
        self.assertAlmostEqual(acc["w_mean_sum"], 1.0, places=6)
        # differently from the unweighted parent: recompute explicitly
        with torch.no_grad():
            from approach.h6_c051_srwa import support_relevance_weights
            w, _ = support_relevance_weights(images, obj.means)
            L_new2old = weighted_anchor_loss(features.detach(), images, w)
            L_old2new = F.mse_loss(images, features.detach())
            kd_exp = 2.95 * (L_new2old + L_old2new)
        self.assertAlmostEqual(float(kd), float(kd_exp), places=4)
        plain = 2.95 * (2.0 * F.mse_loss(features.detach(), images))
        self.assertGreater(abs(float(kd) - float(plain)), 0.0)

    def test_flag_on_falls_back_to_parent_mse_without_old_means(self):
        dim = 6
        obj = _dummy_appr(True, dim)
        obj.means = torch.zeros(0, dim)
        from approach.bicyc_lebt import Appr

        torch.manual_seed(5)
        images = torch.randn(6, dim)
        features = (images + 0.02 * torch.randn(6, dim)).requires_grad_(True)
        distiller = torch.nn.Linear(dim, dim, bias=False)
        adapter = torch.nn.Linear(dim, dim, bias=False)
        with torch.no_grad():
            torch.nn.init.eye_(distiller.weight)
            torch.nn.init.eye_(adapter.weight)
        _, kd = Appr._distill_routed(
            obj, 5, torch.tensor(0.0), features, distiller, adapter, images)
        with torch.no_grad():
            kd_exp = 2.95 * (2.0 * F.mse_loss(features.detach(), images))
        self.assertAlmostEqual(float(kd), float(kd_exp), places=4)
        self.assertIsNone(getattr(obj, "_c051_acc", None))


class TestC051Config(unittest.TestCase):
    def test_flag_defaults_false_and_enabled_only_for_h6_ar(self):
        self.assertFalse(H6InvariantConfig().use_support_relevance_anchor)
        self.assertTrue(candidate_h6_config("H6-AR").use_support_relevance_anchor)
        for name in ("QMC-GC", "C015", "QMC-GC-C003"):
            self.assertFalse(candidate_h6_config(name).use_support_relevance_anchor)


if __name__ == "__main__":
    unittest.main()
