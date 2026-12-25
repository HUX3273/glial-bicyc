"""Verification contract for C044: Polyak-Ruppert EMA of the transport adapter."""
from __future__ import annotations

import inspect
import unittest
from types import SimpleNamespace

import torch
import torch.nn.functional as F

from approach.bicyc_lebt import Appr as LEBTAppr
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import (
    ema_relative_distance,
    install_ema_state,
    snapshot_ema_state,
    update_ema_state,
)


class _ScalarModule(torch.nn.Module):
    def __init__(self, value: float):
        super().__init__()
        self.w = torch.nn.Parameter(torch.tensor([float(value)]))


class TestC044EmaTransportAdapter(unittest.TestCase):
    def test_config_enabled_only_for_h6_ar(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_ema_transport_adapter)
        self.assertAlmostEqual(float(cfg.transport_adapter_ema_decay), 0.95)
        self.assertFalse(candidate_h6_config("QMC-GC").use_ema_transport_adapter)
        self.assertFalse(candidate_h6_config("PGQ").use_ema_transport_adapter)

    def test_ema_update_matches_closed_form(self):
        m = _ScalarModule(0.0)
        ema = snapshot_ema_state(m)
        with torch.no_grad():
            m.w.fill_(2.0)
        update_ema_state(ema, m, 0.75)
        self.assertAlmostEqual(float(ema["w"]), 0.5, places=6)
        with torch.no_grad():
            m.w.fill_(6.0)
        update_ema_state(ema, m, 0.75)
        values = []
        # 0.75 * 0.5 + 0.25 * 6 = 1.875
        self.assertAlmostEqual(float(ema["w"]), 1.875, places=6)
        self.assertEqual(float(m.w), 6.0)

    def test_update_rejects_invalid_decay(self):
        m = _ScalarModule(1.0)
        ema = snapshot_ema_state(m)
        with self.assertRaises(ValueError):
            update_ema_state(ema, m, -0.1)
        with self.assertRaises(ValueError):
            update_ema_state(ema, m, 1.0)

    def test_install_and_distance(self):
        torch.manual_seed(3)
        m = torch.nn.Sequential(torch.nn.Linear(4, 8), torch.nn.GELU(),
                                torch.nn.Linear(8, 4))
        ema = snapshot_ema_state(m)
        with torch.no_grad():
            for p in m.parameters():
                p.add_(0.5)
        d_before = ema_relative_distance(m, ema)
        self.assertGreater(d_before["param_rel_distance"], 0.1)
        self.assertGreater(d_before["max_tensor_rel_distance"], 0.1)
        # One EMA update moves halfway between the two states for beta=0.5.
        update_ema_state(ema, m, 0.5)
        install_ema_state(m, ema)
        for k, v in m.state_dict().items():
            self.assertTrue(torch.equal(v, ema[k]))
        d_after = ema_relative_distance(m, ema)
        self.assertEqual(d_after["param_rel_distance"], 0.0)

    def test_ema_reduces_noisy_quadratic_iterate_error(self):
        # Constant-learning-rate SGD on a deterministic noisy quadratic: the
        # last iterate oscillates in the noise ball while its tail average is
        # close to the optimum.
        torch.manual_seed(0)
        m = _ScalarModule(0.0)
        opt = torch.optim.SGD(m.parameters(), lr=0.9)
        ema = snapshot_ema_state(m)
        noises = [0.6, -0.6] * 30
        for noise in noises:
            opt.zero_grad()
            loss = (m.w - (1.0 + noise)).pow(2).sum()
            loss.backward()
            opt.step()
            update_ema_state(ema, m, 0.8)
        last_loss = float((m.w - 1.0).pow(2).sum())
        ema_loss = float((ema["w"] - 1.0).pow(2).sum())
        self.assertGreater(last_loss, 1.0)
        self.assertLess(ema_loss, 0.1 * last_loss)

    def test_install_helper_emits_telemetry_and_installs_weights(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        obj.S = 4
        obj.multiplier = 2
        adapter = obj._build_mlp()
        ema = snapshot_ema_state(adapter)
        with torch.no_grad():
            for p in adapter.parameters():
                p.add_(0.25)
        pre_ema = {k: v.clone() for k, v in ema.items()}
        records = []
        obj._apg_emit = records.append
        obj._c044_install_ema_adapter(adapter, ema, 12, 3, "routed", 0.95)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c044_ema_transport_adapter")
        self.assertEqual(rec["phase"], "routed")
        self.assertEqual(rec["task"], 3)
        self.assertEqual(rec["active"], 1)
        self.assertEqual(rec["ema_steps"], 12)
        self.assertAlmostEqual(rec["ema_decay"], 0.95)
        self.assertEqual(rec["c044_boundaries_active"], 1)
        self.assertEqual(rec["c044_total_ema_steps"], 12)
        self.assertGreater(rec["param_rel_distance"], 0.05)
        self.assertLessEqual(rec["max_tensor_rel_distance"], 1.0)
        self.assertEqual(obj._c044_last_ema_stats, rec)
        for k, v in adapter.state_dict().items():
            self.assertTrue(torch.equal(v, pre_ema[k]))
        # A zero-step fit fails safe without modifying the adapter.
        before = {k: v.clone() for k, v in adapter.state_dict().items()}
        obj._c044_install_ema_adapter(adapter, ema, 0, 4, "routed", 0.95)
        self.assertEqual(records[1]["active"], 0)
        for k, v in adapter.state_dict().items():
            self.assertTrue(torch.equal(v, before[k]))

    def test_flag_resolution(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        obj._h6_cfg = SimpleNamespace(use_ema_transport_adapter=True,
                                      transport_adapter_ema_decay=0.95)
        self.assertTrue(obj._c044_ema_enabled())
        self.assertAlmostEqual(obj._c044_ema_decay(), 0.95)
        obj._h6_cfg = SimpleNamespace(use_ema_transport_adapter=False,
                                      transport_adapter_ema_decay=0.95)
        self.assertFalse(obj._c044_ema_enabled())

    def test_both_adaptation_paths_integrate_ema(self):
        src_unrouted = inspect.getsource(LEBTAppr._adapt_unrouted_quadrature)
        src_routed = inspect.getsource(LEBTAppr._adapt_routed)
        for src, phase in ((src_unrouted, "unrouted"), (src_routed, "routed")):
            self.assertIn("_c044_ema_enabled", src)
            self.assertIn("snapshot_ema_state", src)
            self.assertIn("update_ema_state", src)
            self.assertIn("_c044_install_ema_adapter", src)
            self.assertIn(f'"{phase}"', src)

    def test_added_helpers_have_no_forbidden_tokens(self):
        sources = [
            inspect.getsource(snapshot_ema_state),
            inspect.getsource(update_ema_state),
            inspect.getsource(install_ema_state),
            inspect.getsource(ema_relative_distance),
            inspect.getsource(LEBTAppr._c044_ema_enabled),
            inspect.getsource(LEBTAppr._c044_install_ema_adapter),
        ]
        joined = "\n".join(sources)
        for token in ("task_id", "task_position", "old_images", "exemplar_memory",
                      "TinyImageNet", "num_tasks == 10", '== "P0"', '== "P3"'):
            self.assertNotIn(token, joined)


if __name__ == "__main__":
    unittest.main()
