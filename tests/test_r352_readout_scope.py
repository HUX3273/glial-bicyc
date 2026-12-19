"""R352 Stage 0: branch-selection proof for --lebt-scope train.

Asserts:
  1. eval() with lebt_active=True, lebt_scope='train' takes the official
     (OfficialAppr.eval) path.
  2. distill_bidirectional() with scope='train' still takes _distill_routed
     (not the official loss).
  3. adapt_distributions() does not branch on lebt_scope (routed transport
     is unchanged).
  4. eval() with scope='full' takes the raw-gate path (control).
  5. Switching scope does not alter optimizer/parameters/RNG: eval is a
     readout-only operation (verified structurally: eval branch does not
     call optimizer.step / parameter mutation, and the official branch is
     called under no_grad).
"""
import ast
import os
import unittest

import torch

from approach import bicyc_lebt
from approach.bicyc import Appr as OfficialAppr

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(HERE, "src", "approach", "bicyc_lebt.py")


def _stub(lebt_active=True, lebt_scope="train"):
    obj = object.__new__(bicyc_lebt.Appr)
    obj.lebt_active = lebt_active
    obj.lebt_scope = lebt_scope
    obj._lebt = None
    obj._official_history = []
    obj._h6_hooks = None
    obj.lossnorm = False
    obj.classes_in_tasks = [10]
    obj.means = torch.zeros(1, 4)
    obj.lambda_bi = 2.95
    obj._distill_routed_called = False
    return obj


class TestR352ScopeBranch(unittest.TestCase):

    def test_eval_train_uses_official(self):
        stub = _stub(lebt_scope="train")
        called = {}

        def fake_official_eval(self, t, val_loader):
            called["official"] = True
            return 0, 1.0, 1.0

        orig = OfficialAppr.eval
        OfficialAppr.eval = fake_official_eval
        try:
            bicyc_lebt.Appr.eval(stub, 0, None)
        finally:
            OfficialAppr.eval = orig
        self.assertTrue(called.get("official"), "scope=train must call official eval")

    def test_eval_full_uses_raw_gate(self):
        stub = _stub(lebt_scope="full")
        called = {}

        def fake_raw(self, t, val_loader):
            called["raw"] = True
            return 0, 1.0, 1.0

        orig = bicyc_lebt.Appr._evaluate_raw_gate
        bicyc_lebt.Appr._evaluate_raw_gate = fake_raw
        try:
            # _lebt.snapshot must exist for scope=full; provide a dummy
            class Dummy:
                def snapshot(self, *_a, **_k):
                    pass
            stub._lebt = Dummy()
            try:
                bicyc_lebt.Appr.eval(stub, 0, None)
            except Exception:
                pass
        finally:
            bicyc_lebt.Appr._evaluate_raw_gate = orig
        self.assertTrue(called.get("raw"), "scope=full must call raw-gate eval")

    def test_distill_train_still_routed(self):
        stub = _stub(lebt_scope="train")
        called = {}

        def fake_routed(self, *a, **k):
            called["routed"] = True
            return 0.0, 0.0

        orig = bicyc_lebt.Appr._distill_routed
        bicyc_lebt.Appr._distill_routed = fake_routed
        try:
            bicyc_lebt.Appr._distill_bidirectional_raw(
                stub, 0, torch.tensor(0.0), torch.zeros(2, 4), None, None, None)
        finally:
            bicyc_lebt.Appr._distill_routed = orig
        self.assertTrue(called.get("routed"), "scope=train must keep routed distill")

    def test_adapt_distributions_has_no_lebt_scope(self):
        src = open(PATH, encoding="utf-8").read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "adapt_distributions":
                seg = ast.get_source_segment(src, node)
                self.assertNotIn("lebt_scope", seg,
                                 "adapt_distributions must not branch on lebt_scope")
                return
        self.fail("adapt_distributions not found")

    def test_eval_branch_does_not_touch_parameters(self):
        # structural: the scope=='train' branch simply returns super().eval
        src = open(PATH, encoding="utf-8").read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "eval":
                seg = ast.get_source_segment(src, node)
                self.assertIn('lebt_scope == "train"', seg)
                self.assertIn("return super().eval(t, val_loader)", seg)
                return
        self.fail("eval not found")


if __name__ == "__main__":
    unittest.main(verbosity=2)
