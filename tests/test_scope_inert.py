"""Structural guarantee that the C26/C27 --lebt-scope option is inert at its default.

The P0 formal-budget candidate ran on commit 9bc2dc0 and the P3 one on 201075c. Their
source manifests differ in exactly two files:
    fsccl74/run_h6_reset.py       (adds --lebt-scope)
    src/approach/bicyc_lebt.py    (adds the two scope guards)
Both edits are the C26/C27 path-decomposition option. If "full" could alter control flow,
the two protocols' candidate runs would not be comparable.

This test parses the training module and asserts that `lebt_scope` appears only in
comparisons against "readout" / "train", so the default "full" cannot take either branch.
"""
import ast
import os
import unittest

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "src", "approach", "bicyc_lebt.py")


class ScopeInert(unittest.TestCase):
    def test_lebt_scope_only_guards_against_readout_and_train(self):
        src = open(PATH, encoding="utf-8").read()
        tree = ast.parse(src)

        comparisons = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Compare):
                left = node.left
                is_scope = (isinstance(left, ast.Attribute) and left.attr == "lebt_scope")
                if not is_scope:
                    continue
                for comp in node.comparators:
                    comparisons.append(comp)

        literals = set()
        for comp in comparisons:
            self.assertIsInstance(comp, ast.Constant,
                                  "lebt_scope compared against a non-literal: %s" % ast.dump(comp))
            literals.add(comp.value)

        self.assertEqual(literals, {"readout", "train"},
                         "lebt_scope is compared against unexpected values: %s" % literals)

    def test_default_is_full(self):
        src = open(PATH, encoding="utf-8").read()
        self.assertIn('GLIA_LEBT_SCOPE", "full"', src,
                      "the default of GLIA_LEBT_SCOPE must stay 'full' for the frozen path")


if __name__ == "__main__":
    unittest.main()
