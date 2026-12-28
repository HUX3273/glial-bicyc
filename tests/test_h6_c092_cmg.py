"""C092 CMG: old-prototype competition margin on current-task features.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry and honours
      the GLIA_H6_C092=0 environment override;
  V2  update_running accumulates detached per-class sums/counts exactly;
  V3  running_directions returns unit-norm centroids and a validity mask;
  V4  competition_margin_loss arithmetic: d_old is the exact normalized
      Mahalanobis distance, d_own uses the mean old precision, hinge is
      relu(d_own - d_min), loss is the valid-sample mean, and stats match;
  V5  gradient flows to features only on violating samples and is zero when
      the margin already holds (d_own < d_min everywhere);
  V6  integration through the Appr._c092_competition_margin hook: inert when
      flag off or LEBT inactive, active with flag on (loss > 0, counters
      accumulate, running centroids reset on task change);
  V7  source wiring: bicyc_apg.train_backbone calls the hook, bicyc_lebt_apg
      emits the h6_c092_cmg record, glia61/config.py enables the flag on
      H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c092_cmg as CMG  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _Hooks:
    def __init__(self, cfg):
        self.cfg = cfg


class _Dummy:
    """Minimal carrier for Appr._c092_competition_margin."""

    def __init__(self, cfg, S, n_old, n_new):
        self._h6_hooks = _Hooks(cfg)
        self.lebt_active = True
        g = torch.Generator().manual_seed(3)
        self.S = int(S)
        self.means = torch.randn(n_old, S, generator=g)
        a = torch.randn(n_old, S, S, generator=g)
        cov = a @ a.transpose(-1, -2) / S + 0.5 * torch.eye(S)
        self.covs_inverted = torch.linalg.inv(cov)
        self.classes_in_tasks = [n_new]


class TestC092CMG(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        h6 = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(h6, "use_competition_margin", False)))
        for name in ("legacy", "C001", "C015", "QMC-GC-C003", "PGQ"):
            cfg = candidate_h6_config(name)
            if cfg is None:
                continue
            self.assertFalse(bool(getattr(cfg, "use_competition_margin", False)),
                             f"flag leaked to {name}")
        self.assertFalse(H6InvariantConfig().use_competition_margin)

    def test_flag_enabled_respects_env_override(self):
        h6 = candidate_h6_config("H6-AR")
        old = os.environ.pop(CMG.ENV_FLAG, None)
        try:
            self.assertTrue(CMG.flag_enabled(h6))
            os.environ[CMG.ENV_FLAG] = "0"
            self.assertFalse(CMG.flag_enabled(h6))
        finally:
            os.environ.pop(CMG.ENV_FLAG, None)
            if old is not None:
                os.environ[CMG.ENV_FLAG] = old
        self.assertFalse(CMG.flag_enabled(H6InvariantConfig()))

    def test_update_running_and_directions(self):
        n_new, S = 3, 4
        run_sum = torch.zeros(n_new, S)
        run_cnt = torch.zeros(n_new)
        z = torch.tensor([[1.0, 0.0, 0.0, 0.0],
                          [0.0, 1.0, 0.0, 0.0],
                          [1.0, 1.0, 0.0, 0.0],
                          [0.0, 0.0, 2.0, 0.0]])
        y = torch.tensor([0, 1, 0, 2])
        CMG.update_running(run_sum, run_cnt, z, y, n_new)
        self.assertAlmostEqual(float(run_cnt[0]), 2.0)
        self.assertAlmostEqual(float(run_cnt[1]), 1.0)
        self.assertAlmostEqual(float(run_cnt[2]), 1.0)
        self.assertTrue(bool(torch.allclose(run_sum[0], torch.tensor([2.0, 1.0, 0.0, 0.0]))))
        m, valid = CMG.running_directions(run_sum, run_cnt)
        self.assertTrue(bool(valid.all()))
        self.assertTrue(bool(torch.allclose(m[0], F.normalize(torch.tensor([2.0, 1.0, 0.0, 0.0]), dim=0))))
        self.assertTrue(bool(torch.allclose(m.norm(dim=-1), torch.ones(n_new), atol=1e-5)))
        # unseen class -> invalid
        run_cnt2 = torch.tensor([2.0, 0.0, 1.0])
        _, valid2 = CMG.running_directions(run_sum, run_cnt2)
        self.assertFalse(bool(valid2[1]))

    def test_margin_loss_exact(self):
        S, n_old, n_new, B = 4, 2, 2, 5
        g = torch.Generator().manual_seed(7)
        old_means = torch.randn(n_old, S, generator=g)
        a = torch.randn(n_old, S, S, generator=g)
        cov = a @ a.transpose(-1, -2) / S + 0.5 * torch.eye(S)
        old_prec = torch.linalg.inv(cov)
        z = torch.randn(B, S, generator=g)
        y = torch.tensor([0, 1, 0, 1, 0])
        run_sum = torch.zeros(n_new, S)
        run_cnt = torch.zeros(n_new)
        CMG.update_running(run_sum, run_cnt, z, y, n_new)

        loss, st = CMG.competition_margin_loss(z, y, old_means, old_prec, run_sum, run_cnt)
        self.assertIsNotNone(loss)
        # manual reference
        u = F.normalize(z, p=2, dim=-1)
        m_old = F.normalize(old_means, p=2, dim=-1)
        d_old = torch.stack([
            ((u - m_old[c]) @ old_prec[c] * (u - m_old[c])).sum(-1)
            for c in range(n_old)], dim=1)
        d_min = d_old.min(dim=1).values
        m_run = F.normalize(run_sum / run_cnt.clamp_min(1).unsqueeze(1), p=2, dim=-1)
        P_bar = old_prec.mean(0)
        own = m_run[y]
        d_own = ((u - own) @ P_bar * (u - own)).sum(-1)
        hinge = torch.relu(d_own - d_min)
        ref = float(hinge.mean())
        self.assertAlmostEqual(float(loss), ref, places=5)
        self.assertAlmostEqual(st["c092_cmg_samples"], float(B))
        self.assertAlmostEqual(st["c092_cmg_violations"], float((hinge > 0).sum()))
        self.assertAlmostEqual(st["c092_cmg_hinge_sum"], float(hinge.sum()), places=4)
        self.assertAlmostEqual(st["c092_cmg_d_own_sum"], float(d_own.sum()), places=4)
        self.assertAlmostEqual(st["c092_cmg_d_old_min_sum"], float(d_min.sum()), places=4)

    def test_margin_gradient_only_on_violations(self):
        S, n_old, n_new, B = 4, 1, 1, 3
        # one old prototype far away -> margin already satisfied, zero hinge
        old_means = torch.tensor([[0.0, 0.0, 10.0, 0.0]])
        old_prec = torch.eye(S).unsqueeze(0)
        z = torch.tensor([[1.0, 0.0, 0.0, 0.0],
                          [0.9, 0.1, 0.0, 0.0],
                          [0.8, 0.2, 0.0, 0.0]], requires_grad=True)
        y = torch.zeros(B, dtype=torch.long)
        run_sum = torch.zeros(n_new, S)
        run_cnt = torch.zeros(n_new)
        CMG.update_running(run_sum, run_cnt, z.detach(), y, n_new)
        # force running centroid to the batch direction so d_own is tiny
        loss, st = CMG.competition_margin_loss(z, y, old_means, old_prec, run_sum, run_cnt)
        self.assertAlmostEqual(float(loss.detach()), 0.0, places=6)
        loss.backward()
        self.assertIsNotNone(z.grad)
        self.assertAlmostEqual(float(z.grad.abs().max()), 0.0, places=8)

        # now put an old prototype exactly on one sample direction while the
        # class samples split two ways -> the running centroid sits between them
        # and the old prototype is closer to sample 0 than its own centroid.
        z2 = torch.tensor([[1.0, 0.0, 0.0, 0.0],
                           [0.0, 1.0, 0.0, 0.0]], requires_grad=True)
        y2 = torch.zeros(2, dtype=torch.long)
        old_means2 = torch.tensor([[1.0, 0.0, 0.0, 0.0]])
        run_sum2 = torch.zeros(n_new, S)
        run_cnt2 = torch.zeros(n_new)
        CMG.update_running(run_sum2, run_cnt2, z2.detach(), y2, n_new)
        loss2, st2 = CMG.competition_margin_loss(z2, y2, old_means2, old_prec, run_sum2, run_cnt2)
        self.assertGreater(float(loss2), 0.0)
        loss2.backward()
        self.assertGreater(float(z2.grad.abs().sum()), 0.0)
        # a small descent step reduces the loss
        with torch.no_grad():
            z3 = z2.detach() - 0.1 * z2.grad
        run_sum3 = torch.zeros(n_new, S)
        run_cnt3 = torch.zeros(n_new)
        CMG.update_running(run_sum3, run_cnt3, z2.detach(), y2, n_new)
        loss3, _ = CMG.competition_margin_loss(z3, y2, old_means2, old_prec, run_sum3, run_cnt3)
        self.assertLess(float(loss3), float(loss2))

    def test_hook_integration(self):
        from approach.bicyc_lebt_apg import Appr as FusionAppr
        S, n_old, n_new, B = 8, 4, 2, 6
        cfg_on = candidate_h6_config("H6-AR")
        cfg_off = H6InvariantConfig()
        g = torch.Generator().manual_seed(17)
        z = torch.randn(B, S, generator=g)
        y = torch.tensor([0, 1, 0, 1, 0, 1])

        d_off = _Dummy(cfg_off, S, n_old, n_new)
        loss, st = FusionAppr._c092_competition_margin(d_off, 5, z, y)
        self.assertIsNone(loss)
        self.assertIsNone(st)

        d_inact = _Dummy(cfg_on, S, n_old, n_new)
        d_inact.lebt_active = False
        loss, st = FusionAppr._c092_competition_margin(d_inact, 5, z, y)
        self.assertIsNone(loss)

        d_on = _Dummy(cfg_on, S, n_old, n_new)
        loss, st = FusionAppr._c092_competition_margin(d_on, 5, z, y)
        self.assertIsNotNone(loss)
        self.assertGreater(float(loss), 0.0)
        self.assertEqual(d_on._c092_task, 5)
        self.assertAlmostEqual(d_on._c092_stats["c092_cmg_batches"], 1.0)
        self.assertAlmostEqual(d_on._c092_stats["c092_cmg_samples"], float(B))
        # second call same task accumulates
        loss2, _ = FusionAppr._c092_competition_margin(d_on, 5, z, y)
        self.assertAlmostEqual(d_on._c092_stats["c092_cmg_batches"], 2.0)
        # task change resets the running state and counters
        loss3, _ = FusionAppr._c092_competition_margin(d_on, 6, z, y)
        self.assertAlmostEqual(d_on._c092_stats["c092_cmg_batches"], 1.0)
        self.assertEqual(d_on._c092_task, 6)

    def test_source_wiring(self):
        apg_src = (ROOT / "src" / "approach" / "bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn("_c092_competition_margin", apg_src)
        lebt_apg_src = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c092_cmg", lebt_apg_src)
        self.assertIn("h6_c092_cmg", lebt_apg_src)
        cfg_src = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_competition_margin=True", cfg_src)
        ops_src = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_competition_margin: bool = False", ops_src)


if __name__ == "__main__":
    unittest.main()
