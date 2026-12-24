"""C027 adapter-only two-sided cycle gradient regressions.

The scientific change is in the autograd graph, not in forward arithmetic:
both existing A/D maps must receive their cycle objectives while the current
backbone input remains detached.  These tests use the real BiCyc helper and
assert the routed caller is wired to the same helper.
"""
import copy
import inspect
import types
import unittest

import torch

from approach.bicyc import Appr as BiCycAppr
from approach.bicyc_lebt import Appr as LEBTAppr
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import H6InvariantConfig


class TestH6C027TwoSidedCycle(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(27)
        self.distiller = torch.nn.Linear(3, 3, bias=False)
        self.adapter = torch.nn.Linear(3, 3, bias=False)
        self.z_new = torch.randn(4, 3, requires_grad=True)
        self.z_old = torch.randn(4, 3)

    def holder(self, enabled):
        cfg = types.SimpleNamespace(use_two_sided_adapter_cycle=bool(enabled))
        return types.SimpleNamespace(_h6_cfg=cfg)

    def call_helper(self, holder, distiller=None, adapter=None):
        distiller = self.distiller if distiller is None else distiller
        adapter = self.adapter if adapter is None else adapter
        inner_new = distiller(self.z_new)
        inner_old = adapter(self.z_old)
        return BiCycAppr._cycle_inner_maps(
            holder, distiller, adapter, self.z_new, self.z_old,
            inner_new, inner_old,
        )

    def test_config_scope_default_off_h6_ar_on(self):
        self.assertTrue(candidate_h6_config("H6-AR").use_two_sided_adapter_cycle)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_two_sided_adapter_cycle)
        self.assertFalse(candidate_h6_config("C015").use_two_sided_adapter_cycle)
        self.assertFalse(H6InvariantConfig().use_two_sided_adapter_cycle)
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_parent_detaches_inner_new_map(self):
        holder = self.holder(False)
        cycle_new, _ = self.call_helper(holder)
        loss = self.adapter(cycle_new).square().mean()
        loss.backward()
        self.assertIsNone(self.distiller.weight.grad)
        self.assertIsNotNone(self.adapter.weight.grad)
        self.assertIsNone(self.z_new.grad)
        self.assertFalse(hasattr(holder, "_h6_two_sided_cycle_stats"))

    def test_c027_trains_inner_new_map_without_backbone_cycle_gradient(self):
        holder = self.holder(True)
        cycle_new, _ = self.call_helper(holder)
        loss = self.adapter(cycle_new).square().mean()
        loss.backward()
        self.assertIsNotNone(self.distiller.weight.grad)
        self.assertGreater(float(self.distiller.weight.grad.norm()), 0.0)
        self.assertIsNone(self.z_new.grad)
        stats = holder._h6_two_sided_cycle_stats
        self.assertEqual(stats["forward_new"], 1)
        self.assertEqual(stats["backward_new"], 1)
        self.assertEqual(stats["grad_nonzero_new"], 1)
        self.assertGreater(stats["grad_norm_new_sum"], 0.0)

    def test_parent_detaches_inner_old_map(self):
        holder = self.holder(False)
        _, cycle_old = self.call_helper(holder)
        loss = self.distiller(cycle_old).square().mean()
        loss.backward()
        self.assertIsNone(self.adapter.weight.grad)
        self.assertIsNotNone(self.distiller.weight.grad)

    def test_c027_trains_inner_old_map_and_records_real_backward(self):
        holder = self.holder(True)
        _, cycle_old = self.call_helper(holder)
        loss = self.distiller(cycle_old).square().mean()
        loss.backward()
        self.assertIsNotNone(self.adapter.weight.grad)
        self.assertGreater(float(self.adapter.weight.grad.norm()), 0.0)
        stats = holder._h6_two_sided_cycle_stats
        self.assertEqual(stats["forward_old"], 1)
        self.assertEqual(stats["backward_old"], 1)
        self.assertEqual(stats["grad_nonzero_old"], 1)
        self.assertGreater(stats["grad_norm_old_sum"], 0.0)

    def test_forward_values_match_parent(self):
        distiller_off = copy.deepcopy(self.distiller)
        adapter_off = copy.deepcopy(self.adapter)
        off_new, off_old = self.call_helper(
            self.holder(False), distiller_off, adapter_off)
        on_new, on_old = self.call_helper(self.holder(True))
        self.assertTrue(torch.equal(off_new, on_new))
        self.assertTrue(torch.equal(off_old, on_old))

    def test_real_unrouted_and_routed_consumers_use_helper(self):
        base_source = inspect.getsource(BiCycAppr.distill_bidirectional)
        routed_source = inspect.getsource(LEBTAppr._distill_routed)
        self.assertIn("self._cycle_inner_maps(", base_source)
        self.assertIn("self._cycle_inner_maps(", routed_source)
        self.assertIn("D_g, A_g, z_new, z_old, z_old_hat, z_new_hat", routed_source)

    def test_enabled_helper_fails_closed_without_adapter_grad(self):
        holder = self.holder(True)
        distiller = torch.nn.Linear(3, 3, bias=False)
        adapter = torch.nn.Linear(3, 3, bias=False)
        distiller.weight.requires_grad_(False)
        adapter.weight.requires_grad_(False)
        with self.assertRaisesRegex(RuntimeError, "differentiable adapter maps"):
            self.call_helper(holder, distiller, adapter)


if __name__ == "__main__":
    unittest.main()
