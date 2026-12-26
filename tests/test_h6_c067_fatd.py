"""Unit tests for C067 (FATD: Frame-Aligned Teacher Distillation).

Verification contract:
  1. the aligned teacher evaluates with batch statistics (BN layers whose
     running stats differ from batch stats -> aligned output differs from the
     eval-mode output; identical stats -> coincide);
  2. all BN buffers and the eval flag are restored bit-identically;
  3. with the flag off the routed path is the exact parent expression
     (structural AST check on the wiring + guard check);
  4. the tracker counts calls, records non-negative offsets, emits records,
     and is inert when disabled;
  5. legacy / non-H6-AR variants keep the flag False.

Run on the server (torch available):
  PYTHONPATH=src python -m unittest tests.test_h6_c067_fatd
"""
import ast
import unittest
from pathlib import Path

import torch
import torch.nn as nn

from approach import h6_c067_fatd as fatd
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.h6_invariant_ops import H6InvariantConfig


def _bn_module():
    return nn.Sequential(
        nn.Conv2d(3, 4, 3, padding=1),
        nn.BatchNorm2d(4),
        nn.Flatten(),
        nn.Linear(4 * 8 * 8, 16),
        nn.BatchNorm1d(16),
    )


class TestCollectAndAlign(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(0)
        self.model = _bn_module().eval()
        # Make the running statistics clearly different from the batch stats.
        for module in self.model.modules():
            if isinstance(module, (nn.BatchNorm1d, nn.BatchNorm2d)):
                module.running_mean.fill_(10.0)
                module.running_var.fill_(100.0)

    def test_collect_bn_state_finds_all_bn_layers(self):
        saved = fatd.collect_bn_state(self.model)
        bn_layers = [m for m in self.model.modules()
                     if isinstance(m, (nn.BatchNorm1d, nn.BatchNorm2d))]
        self.assertEqual(len(saved), len(bn_layers))
        self.assertEqual(len(saved), 2)
        for (module, rm, rv, nb, eps) in saved:
            self.assertIs(module.running_mean is rm, False)  # detached clone
            self.assertTrue(torch.equal(rm, module.running_mean))
            self.assertTrue(torch.equal(rv, module.running_var))
            self.assertTrue(torch.equal(nb, module.num_batches_tracked))

    def test_aligned_output_differs_from_eval_when_stats_differ(self):
        x = torch.randn(2, 3, 8, 8)
        with torch.no_grad():
            z_eval = self.model(x)
        appr = type("A", (), {"old_model": self.model})()
        z_aligned = fatd.teacher_features_aligned(appr, x)
        self.assertIsNotNone(z_aligned)
        self.assertFalse(torch.allclose(z_eval, z_aligned, atol=1e-6))

    def test_aligned_output_equals_eval_when_stats_match(self):
        # Reset running statistics to the actual batch statistics so the two
        # regimes coincide; the aligned forward then equals the eval forward.
        # BN1d statistics must be set from the Linear output of the
        # BN2d-normalized conv output (the real forward path), not the raw
        # conv output.
        x = torch.randn(2, 3, 8, 8)
        with torch.no_grad():
            h = self.model[0](x)                     # conv output
            self.model[1].running_mean.copy_(h.mean(dim=(0, 2, 3)))
            self.model[1].running_var.copy_(h.var(dim=(0, 2, 3), unbiased=False))
            # BN2d now normalizes with running stats == batch stats.
            lin_in = self.model[3](self.model[2](self.model[1](h)))
            self.model[4].running_mean.copy_(lin_in.mean(dim=0))
            self.model[4].running_var.copy_(lin_in.var(dim=0, unbiased=False))
            z_eval = self.model(x)
        appr = type("A", (), {"old_model": self.model})()
        z_aligned = fatd.teacher_features_aligned(appr, x)
        self.assertIsNotNone(z_aligned)
        # With matching statistics the aligned forward equals the eval forward
        # (both normalize with the same per-channel statistics; only floating-
        # point variance-accumulation order can differ).
        self.assertTrue(torch.allclose(z_eval, z_aligned, atol=1e-4, rtol=1e-4))

    def test_buffers_and_flags_restored_bit_identically(self):
        x = torch.randn(2, 3, 8, 8)
        saved_before = fatd.collect_bn_state(self.model)
        flags_before = [m.training for m in self.model.modules()]
        appr = type("A", (), {"old_model": self.model})()
        fatd.teacher_features_aligned(appr, x)
        saved_after = fatd.collect_bn_state(self.model)
        for (m1, rm1, rv1, nb1, eps1), (m2, rm2, rv2, nb2, eps2) in zip(
                saved_before, saved_after):
            self.assertIs(m1, m2)
            self.assertTrue(torch.equal(rm1, rm2))
            self.assertTrue(torch.equal(rv1, rv2))
            self.assertTrue(torch.equal(nb1, nb2))
            self.assertEqual(eps1, eps2)
            self.assertFalse(m2.training)  # eval flag restored
        flags_after = [m.training for m in self.model.modules()]
        self.assertEqual(flags_before, flags_after)

    def test_returns_none_when_no_old_model(self):
        appr = type("A", (), {})()
        self.assertIsNone(fatd.teacher_features_aligned(appr, torch.randn(1, 3, 8, 8)))

    def test_returns_none_when_no_bn_layers(self):
        lin = nn.Sequential(nn.Linear(4, 4))
        appr = type("A", (), {"old_model": lin})()
        self.assertIsNone(fatd.teacher_features_aligned(appr, torch.randn(2, 4)))


class TestFATDTracker(unittest.TestCase):
    def test_should_sample_sequence(self):
        tr = fatd.FATDTracker(enabled=True)
        # calls 0 -> sample before call 1; calls 1..20 -> no; call 21 -> yes.
        self.assertTrue(tr.should_sample())
        for _ in range(19):
            tr.on_distill_batch(0, None, None, sample=False)
            self.assertFalse(tr.should_sample())
        tr.on_distill_batch(0, None, None, sample=False)
        self.assertTrue(tr.should_sample())

    def test_counts_and_offset_recording(self):
        tr = fatd.FATDTracker(enabled=True)
        z_eval = torch.randn(4, 8)
        z_train = torch.randn(4, 8)
        tr.on_distill_batch(5, z_eval, z_train, sample=True)
        self.assertEqual(tr.calls, 1)
        self.assertEqual(tr.restored_ok, 1)
        self.assertGreaterEqual(tr.offset_norm_mean, 0.0)
        # cosine in [-1, 1]
        self.assertGreaterEqual(tr.offset_cos_mean, -1.0)
        self.assertLessEqual(tr.offset_cos_mean, 1.0)

    def test_record_inert_when_disabled(self):
        tr = fatd.FATDTracker(enabled=False)
        appr = type("A", (), {})()
        appr._apg_emit = lambda rec: None
        self.assertIsNone(tr.record(appr, 3))

    def test_record_emits_expected_fields(self):
        tr = fatd.FATDTracker(enabled=True)
        seen = []
        appr = type("A", (), {})()
        appr._apg_emit = lambda rec: seen.append(rec)
        tr.on_distill_batch(2, torch.randn(2, 4), torch.randn(2, 4), sample=True)
        rec = tr.record(appr, 2)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["event"], "h6_c067_fatd")
        self.assertEqual(rec["task"], 2)
        self.assertEqual(rec["fatd_calls"], 1)
        self.assertEqual(rec["fatd_restored_ok"], 1)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0], rec)

    def test_reset_task(self):
        tr = fatd.FATDTracker(enabled=True)
        tr.on_distill_batch(1, torch.randn(2, 4), torch.randn(2, 4), sample=True)
        tr.reset_task()
        self.assertEqual(tr.calls, 0)
        self.assertEqual(tr.restored_ok, 0)
        self.assertEqual(tr.offset_norm_mean, 0.0)


class TestWiringAndConfig(unittest.TestCase):
    def test_h6_ar_flag_on_and_others_off(self):
        self.assertIn("H6-AR", candidate_h6_config_ids())
        h6ar = candidate_h6_config("H6-AR")
        self.assertTrue(h6ar.use_frame_aligned_teacher)
        for vid in ("legacy", "C015", "C003", "QMC-GC"):
            if vid == "legacy":
                cfg = H6InvariantConfig()
                self.assertFalse(cfg.use_frame_aligned_teacher)
            else:
                cfg = candidate_h6_config(vid)
                self.assertFalse(cfg.use_frame_aligned_teacher)

    def test_routed_wiring_has_guard_and_fallback(self):
        # Structural AST check: the wiring must be flag-gated with the exact
        # parent fallback `z_old = self.old_model(images)`.
        root = Path(__file__).resolve().parents[1] / "src" / "approach" / "bicyc_lebt.py"
        tree = ast.parse(root.read_text(encoding="utf-8"), filename=str(root))
        found_guard = False
        found_fallback = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and node.value == "_c067_fatd":
                found_guard = True
            if (isinstance(node, ast.Assign)
                    and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id == "z_old"
                    and isinstance(node.value, ast.Call)
                    and isinstance(node.value.func, ast.Attribute)
                    and node.value.func.attr == "old_model"):
                found_fallback = True
        self.assertTrue(found_guard, "wiring guard _c067_fatd missing")
        self.assertTrue(found_fallback, "parent fallback z_old = self.old_model(images) missing")

    def test_tracker_constructed_in_apg_init(self):
        root = (Path(__file__).resolve().parents[1] / "src" / "approach"
                / "bicyc_lebt_apg.py")
        text = root.read_text(encoding="utf-8")
        self.assertIn("_c067_fatd", text)
        self.assertIn("FATDTracker", text)
        self.assertIn("use_frame_aligned_teacher", text)


if __name__ == "__main__":
    unittest.main()
