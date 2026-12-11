import ast
import math
import unittest
from pathlib import Path

import torch

from approach.bicyc_lebt_apg import (
    apply_h6_teacher_alignment,
    build_h6_teacher_ema_decay,
    fit_h6_teacher_alignment,
    update_h6_teacher_ema_state,
)


class H6TeacherEMA1BTests(unittest.TestCase):
    def test_horizon_normalization(self):
        for tasks in (10, 20):
            decay = build_h6_teacher_ema_decay(tasks)
            self.assertAlmostEqual(decay ** (tasks - 2), math.exp(-1.0), places=12)

    def test_ema_updates_float_parameters_and_copies_integer_buffers(self):
        teacher = torch.nn.BatchNorm1d(3)
        source = torch.nn.BatchNorm1d(3)
        with torch.no_grad():
            teacher.weight.fill_(0.0)
            source.weight.fill_(2.0)
            teacher.running_mean.fill_(0.0)
            source.running_mean.fill_(4.0)
            teacher.num_batches_tracked.fill_(1)
            source.num_batches_tracked.fill_(9)
        update_h6_teacher_ema_state(teacher, source, 0.75)
        self.assertTrue(torch.allclose(teacher.weight, torch.full((3,), 0.5)))
        self.assertTrue(torch.allclose(teacher.running_mean, torch.full((3,), 1.0)))
        self.assertEqual(int(teacher.num_batches_tracked), 9)

    def test_similarity_procrustes_recovers_rotation_scale_and_translation(self):
        torch.manual_seed(13)
        source = torch.randn(512, 16, dtype=torch.float64)
        q, _ = torch.linalg.qr(torch.randn(16, 16, dtype=torch.float64))
        scale = 1.7
        shift = torch.linspace(-0.8, 0.8, 16, dtype=torch.float64)
        target = scale * source.matmul(q) + shift
        alignment = fit_h6_teacher_alignment(source, target)
        aligned = apply_h6_teacher_alignment(source.float(), alignment)
        self.assertTrue(torch.allclose(aligned, target.float(), atol=2e-5, rtol=2e-5))
        self.assertAlmostEqual(alignment["scale"], scale, places=5)
        self.assertLess(alignment["relative_rmse"], 1e-5)
        self.assertLess(alignment["orthogonality_error"], 1e-5)

    def test_alignment_preserves_pairwise_geometry_up_to_global_scale(self):
        torch.manual_seed(29)
        source = torch.randn(128, 12)
        q, _ = torch.linalg.qr(torch.randn(12, 12))
        target = 0.7 * source.matmul(q) + 2.0
        alignment = fit_h6_teacher_alignment(source, target)
        aligned = apply_h6_teacher_alignment(source, alignment)
        self.assertLess(float((aligned - target).abs().max()), 2e-5)
        d0 = torch.cdist(source.double(), source.double())
        d1 = torch.cdist(aligned.double(), aligned.double())
        self.assertTrue(torch.allclose(d0 * alignment["scale"], d1, atol=2e-4, rtol=2e-4))

    def test_alignment_rejects_nonfinite_features(self):
        source = torch.randn(8, 4)
        target = torch.randn(8, 4)
        source[0, 0] = float("nan")
        with self.assertRaises(ValueError):
            fit_h6_teacher_alignment(source, target)

    def test_alignment_rejects_shape_mismatch(self):
        with self.assertRaises(ValueError):
            fit_h6_teacher_alignment(torch.randn(8, 4), torch.randn(8, 5))

    def test_prototype_adapter_path_stays_on_previous_student(self):
        source = Path("src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        node = next(
            (n for n in ast.walk(tree)
             if isinstance(n, ast.FunctionDef) and n.name == "_adapt_routed"),
            None,
        )
        self.assertIsNotNone(node)
        adaptation = ast.get_source_segment(source, node)
        self.assertIsNotNone(adaptation)
        self.assertIn("z_old = self.old_model(images)", adaptation)
        self.assertNotIn("_h6_get_kd_features", adaptation)

    def test_routed_kd_uses_aligned_teacher_accessor(self):
        source = Path("src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        start = source.index("    def _distill_routed(")
        end = source.index("    def _adapt_routed(", start)
        distillation = source[start:end]
        self.assertIn("_h6_get_kd_features", distillation)

if __name__ == "__main__":
    unittest.main()
