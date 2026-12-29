"""C117 AMOC: A-map optimizer-state continuity across the task/boundary split.

CPU contract tests (no GPU, no training).  Covers:
  V1  flag exists on the H6-AR config only, defaults off, honours GLIA_H6_C117=0;
  V2  capture_module_momentum snapshots every adapter parameter's momentum buffer
      with exact shapes/values and finite joint norm;
  V3  restore_module_momentum installs buffers into a fresh SGD optimizer and is
      exactly equivalent to never stopping the optimizer (one-step parity);
  V4  restore fails closed (restored_buffers == 0, state untouched) on missing /
      mismatched / non-finite buffers;
  V5  snapshot/update norm and telemetry record fields (all numeric, event prefix
      h6_c117 -> diag_counts);
  V6  source wiring: bicyc_apg captures, both bicyc_lebt refit loops restore,
      H6-AR config enables the flag and the dataclass default is False.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c117_amoc as AMOC  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _mlp(dim=5, hidden=11, seed=0):
    torch.manual_seed(int(seed))
    return nn.Sequential(
        nn.Linear(dim, hidden), nn.GELU(), nn.Linear(hidden, dim),
    )


def _opt(module):
    return torch.optim.SGD(module.parameters(), lr=0.01, weight_decay=5e-4,
                           momentum=0.9)


def _batch(seed=0, n=12, dim=5):
    g = torch.Generator().manual_seed(int(seed))
    return torch.randn(n, dim, generator=g), torch.randn(n, dim, generator=g)


class TestC117AMOC(unittest.TestCase):
    def test_v1_flag_config(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg_ar.use_amap_momentum_continuity))
        self.assertFalse(bool(candidate_h6_config("C015").use_amap_momentum_continuity))
        self.assertFalse(bool(H6InvariantConfig().use_amap_momentum_continuity))
        old = os.environ.get(AMOC.ENV_FLAG)
        try:
            os.environ.pop(AMOC.ENV_FLAG, None)
            self.assertTrue(AMOC.flag_enabled(cfg_ar))
            os.environ[AMOC.ENV_FLAG] = "0"
            self.assertFalse(AMOC.flag_enabled(cfg_ar))
            self.assertFalse(AMOC.flag_enabled(None))
            os.environ[AMOC.ENV_FLAG] = "1"
            self.assertTrue(AMOC.flag_enabled(cfg_ar))
            self.assertFalse(AMOC.flag_enabled(H6InvariantConfig()))
        finally:
            if old is None:
                os.environ.pop(AMOC.ENV_FLAG, None)
            else:
                os.environ[AMOC.ENV_FLAG] = old

    def test_v2_capture_snapshot(self):
        net = _mlp(seed=1)
        opt = _opt(net)
        x, y = _batch(seed=2)
        for _ in range(3):
            opt.zero_grad()
            loss = (net(x) - y).pow(2).mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
        saved = AMOC.capture_module_momentum(opt, net)
        self.assertIsNotNone(saved)
        self.assertEqual(saved["param_count"], len(list(net.parameters())))
        self.assertEqual(len(saved["buffers"]), saved["param_count"])
        ref_norm = 0.0
        for p, buf in zip(net.parameters(), saved["buffers"]):
            self.assertEqual(tuple(buf.shape), tuple(p.shape))
            ref = opt.state[p]["momentum_buffer"].detach().cpu().float()
            self.assertTrue(torch.allclose(buf, ref, atol=1e-6))
            self.assertTrue(bool(torch.isfinite(buf).all()))
            self.assertGreater(float(buf.abs().sum()), 0.0)
            ref_norm += float(ref.pow(2).sum())
        self.assertAlmostEqual(saved["momentum_norm"], ref_norm ** 0.5, places=4)
        self.assertGreater(saved["momentum_norm"], 0.0)

    def test_v3_restore_equals_uninterrupted_sgd(self):
        net = _mlp(seed=3)
        opt = _opt(net)
        x1, y1 = _batch(seed=4)
        x2, y2 = _batch(seed=5)
        for _ in range(4):
            opt.zero_grad()
            (net(x1) - y1).pow(2).mean().backward()
            opt.step()
        saved = AMOC.capture_module_momentum(opt, net)
        before = [p.detach().clone() for p in net.parameters()]
        # reference: keep the same optimizer running
        opt.zero_grad()
        (net(x1) - y1).pow(2).mean().backward()
        opt.step()
        ref_params = [p.detach().clone() for p in net.parameters()]

        # warm-start: fresh module at the captured weights, fresh optimizer
        net2 = _mlp(seed=3)
        with torch.no_grad():
            for p2, p0 in zip(net2.parameters(), before):
                p2.copy_(p0)
        opt2 = _opt(net2)
        info = AMOC.restore_module_momentum(opt2, net2, saved)
        self.assertEqual(info["restored_buffers"], len(before))
        self.assertGreater(info["momentum_norm"], 0.0)
        self.assertGreater(info["param_norm"], 0.0)
        self.assertAlmostEqual(
            info["predicted_offset_norm"],
            0.01 * 0.9 * info["momentum_norm"] / 0.1, places=8)
        opt2.zero_grad()
        (net2(x1) - y1).pow(2).mean().backward()
        opt2.step()
        for p2, pref in zip(net2.parameters(), ref_params):
            self.assertTrue(torch.allclose(p2.detach(), pref, atol=1e-6),
                            msg="warm-started SGD step diverged from uninterrupted SGD")

        # cold-start control must differ once a non-zero buffer exists
        net3 = _mlp(seed=3)
        with torch.no_grad():
            for p3, p0 in zip(net3.parameters(), before):
                p3.copy_(p0)
        opt3 = _opt(net3)
        opt3.zero_grad()
        (net3(x1) - y1).pow(2).mean().backward()
        opt3.step()
        diff = max(float((a.detach() - b.detach()).abs().max())
                   for a, b in zip(net3.parameters(), ref_params))
        self.assertGreater(diff, 1e-6)

    def test_v4_fail_closed(self):
        net = _mlp(seed=6)
        opt = _opt(net)
        for bad in (None, {}, {"buffers": [torch.zeros(1)]},
                    {"buffers": [torch.tensor([float("nan")])] * 4}):
            info = AMOC.restore_module_momentum(opt, net, bad)
            self.assertEqual(info["restored_buffers"], 0)
            for p in net.parameters():
                self.assertNotIn("momentum_buffer", opt.state.get(p, {}))
        # shape mismatch on one parameter -> whole restore fails closed
        good = AMOC.capture_module_momentum(opt, net)
        self.assertIsNone(good)  # no optimizer step yet -> no buffers
        opt.zero_grad()
        (net(torch.zeros(2, 5)) - torch.zeros(2, 5)).pow(2).mean().backward()
        opt.step()
        saved = AMOC.capture_module_momentum(opt, net)
        self.assertIsNotNone(saved)
        saved_bad = dict(saved)
        mod_bufs = list(saved["buffers"])
        mod_bufs[0] = torch.zeros(3, 3)
        saved_bad["buffers"] = mod_bufs
        opt2 = _opt(net)
        info = AMOC.restore_module_momentum(opt2, net, saved_bad)
        self.assertEqual(info["restored_buffers"], 0)

    def test_v5_update_norm_and_telemetry(self):
        net = _mlp(seed=7)
        before = AMOC.snapshot_module_params(net)
        self.assertEqual(AMOC.module_update_norm(net, before), 0.0)
        with torch.no_grad():
            for p in net.parameters():
                p.add_(1.0)
        norm = AMOC.module_update_norm(net, before)
        exp = sum(float(torch.full_like(p, 1.0).pow(2).sum()) for p in net.parameters()) ** 0.5
        self.assertAlmostEqual(norm, exp, places=4)
        info = {"restored_buffers": 4, "param_count": 4, "momentum_norm": 0.25,
                "param_norm": 3.0, "predicted_offset_norm": 0.025}
        rec = AMOC.telemetry_record(info, task=3, epochs=5, steps=45, update_norm=0.4)
        self.assertEqual(rec["event"], "h6_c117_amoc")
        self.assertEqual(rec["c117_active"], 1)
        self.assertEqual(rec["c117_restored_buffers"], 4)
        self.assertEqual(rec["c117_refit_steps"], 45)
        for k, v in rec.items():
            if k in ("event", "phase"):
                continue
            self.assertIsInstance(v, (int, float), msg=k)

    def test_v6_source_wiring(self):
        apg_src = (ROOT / "src" / "approach" / "bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c117_amoc.capture_module_momentum", apg_src)
        self.assertIn("h6_c117_amoc.flag_enabled", apg_src)
        lebt_src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertEqual(lebt_src.count("h6_c117_amoc.restore_module_momentum"), 2)
        self.assertEqual(lebt_src.count("h6_c117_amoc.telemetry_record"), 2)
        cfg_src = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_amap_momentum_continuity=True", cfg_src)
        ops_src = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_amap_momentum_continuity: bool = False", ops_src)


if __name__ == "__main__":
    unittest.main()
