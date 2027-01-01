# -*- coding: utf-8 -*-
"""Unit tests for C140 VGR (validation-gated boundary refit)."""
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from approach import h6_c140_vgr as VG  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _FakeCfg:
    use_val_gated_refit_early_stop = True


class _OffCfg:
    use_val_gated_refit_early_stop = False


class _Scale(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.a = torch.nn.Parameter(torch.tensor(0.0))

    def forward(self, z):
        return z * self.a


def _const_model(val):
    m = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(48, 4, bias=False))
    with torch.no_grad():
        m[1].weight.fill_(1.0 / 48.0)  # mean over the 48 inputs = filled value
    return m


def _old_model():
    m = torch.nn.Sequential(torch.nn.Flatten(), torch.nn.Linear(48, 4, bias=True))
    with torch.no_grad():
        m[1].weight.zero_()
        m[1].bias.fill_(1.0)
    return m


class _DS(torch.utils.data.Dataset):
    def __init__(self, val, n=8):
        self.x = torch.full((n, 3, 4, 4), float(val))
        self.y = torch.zeros(n, dtype=torch.long)

    def __len__(self):
        return self.x.shape[0]

    def __getitem__(self, i):
        return self.x[i], self.y[i]


class TestFlag(unittest.TestCase):
    def test_flag_enabled(self):
        old = os.environ.pop(VG.ENV_FLAG, None)
        try:
            self.assertTrue(VG.flag_enabled(_FakeCfg()))
            self.assertFalse(VG.flag_enabled(_OffCfg()))
            self.assertFalse(VG.flag_enabled(None))
            os.environ[VG.ENV_FLAG] = "0"
            self.assertFalse(VG.flag_enabled(_FakeCfg()))
        finally:
            if old is None:
                os.environ.pop(VG.ENV_FLAG, None)
            else:
                os.environ[VG.ENV_FLAG] = old

    def test_h6_ar_config_enables_flag(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(cfg, "use_val_gated_refit_early_stop", False)))
        self.assertFalse(bool(H6InvariantConfig().use_val_gated_refit_early_stop))


class TestHelpers(unittest.TestCase):
    def test_static_batches_deterministic_and_rng_free(self):
        ds = _DS(2.0, n=40)
        state0 = torch.get_rng_state().clone()
        batches = VG.make_static_batches(ds, batch_size=8, max_items=16)
        state1 = torch.get_rng_state().clone()
        self.assertTrue(torch.equal(state0, state1))
        self.assertEqual(sum(b.shape[0] for b in batches), 16)
        batches2 = VG.make_static_batches(ds, batch_size=8, max_items=16)
        self.assertEqual(len(batches), len(batches2))
        for a, b in zip(batches, batches2):
            self.assertTrue(torch.equal(a, b))

    def test_pair_mse_value(self):
        old = _old_model()
        model = _const_model(2.0)
        scale = _Scale()
        with torch.no_grad():
            scale.a.fill_(1.5)
        batches = VG.make_static_batches(_DS(2.5, n=4), batch_size=2)
        mse = VG.pair_mse(scale, old, model, batches, torch.device("cpu"))
        # old -> 1.0, scaled -> 1.5, target -> mean(2.5) = 2.5 -> err^2 = 1.0
        self.assertAlmostEqual(mse, 1.0, places=6)


class TestRefitGate(unittest.TestCase):
    def _make(self, total_epochs=10):
        adapter = _Scale()
        old = _old_model()
        model = _const_model(2.0)  # val optimum at a = 2.0
        val_batches = VG.make_static_batches(_DS(2.0, n=4), batch_size=2)
        gate = VG.RefitGate(adapter, adapter, old, model, val_batches,
                            torch.device("cpu"), total_epochs, task=0)
        return adapter, gate

    def test_no_stop_when_val_monotone(self):
        adapter, gate = self._make(total_epochs=6)
        seq = [1.0, 1.5, 1.8, 1.9, 1.95, 1.98]
        for e, a in enumerate(seq):
            with torch.no_grad():
                adapter.a.fill_(a)
            rec = gate.observe(e, (a - 2.5) ** 2)
            self.assertFalse(rec["stop"])
        st = gate.stats()
        self.assertEqual(st["vgr_stopped_early"], 0.0)
        self.assertEqual(st["vgr_epochs_run"], 6.0)
        self.assertEqual(st["vgr_applied"], 0.0)
        self.assertAlmostEqual(float(adapter.a), 1.98, places=5)

    def test_stop_and_restore_best_on_overfit_gap(self):
        # val optimum at a = 2.0 (epoch 2); afterwards val worsens while the
        # training loss keeps improving -> positive gap triggers the stop.
        adapter, gate = self._make(total_epochs=10)
        seq = [1.0, 1.5, 2.0, 2.4, 2.45]
        stopped_at = None
        for e, a in enumerate(seq):
            with torch.no_grad():
                adapter.a.fill_(a)
            rec = gate.observe(e, (a - 2.5) ** 2)
            if rec["stop"]:
                stopped_at = e
                break
        self.assertEqual(stopped_at, 4)
        st = gate.stats()
        self.assertEqual(st["vgr_stopped_early"], 1.0)
        self.assertEqual(st["vgr_applied"], 1.0)
        self.assertEqual(st["vgr_best_epoch"], 2.0)
        self.assertEqual(st["vgr_epochs_run"], 5.0)
        self.assertAlmostEqual(float(adapter.a), 2.0, places=5)
        self.assertGreater(st["vgr_gap_max"], VG.GAP_TOL)
        self.assertLess(st["vgr_best_val_mse"], st["vgr_final_val_mse"])

    def test_no_stop_on_last_epoch_short_budget(self):
        # total_epochs = 5 mirrors the 10ep refit budget: even with a gap the
        # rule can never fire before the last epoch, so the 10ep parent
        # schedule is preserved exactly.
        adapter, gate = self._make(total_epochs=5)
        seq = [1.0, 1.5, 2.0, 2.4, 2.45]
        for e, a in enumerate(seq):
            with torch.no_grad():
                adapter.a.fill_(a)
            rec = gate.observe(e, (a - 2.5) ** 2)
            self.assertFalse(rec["stop"])
        st = gate.stats()
        self.assertEqual(st["vgr_stopped_early"], 0.0)
        self.assertEqual(st["vgr_epochs_run"], 5.0)
        self.assertAlmostEqual(float(adapter.a), 2.45, places=5)

    def test_no_gap_no_stop(self):
        # training loss equals held-out loss -> gap == 0 -> never stops
        adapter, gate = self._make(total_epochs=10)
        for e, a in enumerate([1.0, 1.5, 2.0, 2.4, 2.45, 2.6]):
            with torch.no_grad():
                adapter.a.fill_(a)
            rec = gate.observe(e, (a - 2.0) ** 2)
            self.assertFalse(rec["stop"])
        self.assertEqual(gate.stats()["vgr_stopped_early"], 0.0)

    def test_telemetry_record(self):
        rec = VG.telemetry_record({"vgr_active": 1.0, "vgr_applied": 1.0}, 3, "refit_routed")
        self.assertEqual(rec["event"], "h6_c140_vgr")
        self.assertEqual(rec["task"], 3)
        self.assertEqual(rec["phase"], "refit_routed")


class TestWiring(unittest.TestCase):
    def test_bicyc_lebt_wiring_present(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c140_vgr", src)
        self.assertEqual(src.count("h6_c140_vgr.RefitGate("), 2)
        self.assertEqual(src.count("h6_c140_vgr.telemetry_record"), 2)
        self.assertIn("h6_c140_vgr.make_static_batches", src)


if __name__ == "__main__":
    unittest.main()
