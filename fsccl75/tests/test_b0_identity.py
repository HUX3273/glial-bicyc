from __future__ import annotations

import ast
import hashlib
import subprocess
import unittest
from pathlib import Path

from approach.bicyc import Appr as B0Appr
from approach.bicyc_iusm_b0 import Appr as B0IUSMAppr

ROOT = Path(__file__).resolve().parents[2]
BICYC = ROOT / "src" / "approach" / "bicyc.py"
NEW = ROOT / "src" / "approach" / "bicyc_iusm_b0.py"


class B0IdentityTest(unittest.TestCase):
    def test_official_bicyc_is_byte_identical(self):
        self.assertEqual(
            hashlib.sha256(BICYC.read_bytes()).hexdigest(),
            "55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2")
        self.assertEqual(
            subprocess.check_output(
                ["git", "hash-object", str(BICYC)], cwd=ROOT, text=True).strip(),
            "b6b82e4308066d209fd40670d145b8052a4cec49")
        self.assertEqual(
            subprocess.check_output(
                ["git", "diff", "--quiet",
                 "989ebd3a969c9f5d9394de8e67151cc3b4d04f82",
                 "--", "src/approach/bicyc.py"],
                cwd=ROOT, text=True, stderr=subprocess.STDOUT),
            "")

    def test_new_module_has_only_two_lifecycle_hooks(self):
        tree = ast.parse(NEW.read_text(encoding="utf-8"))
        cls = next(n for n in tree.body
                   if isinstance(n, ast.ClassDef) and n.name == "Appr")
        methods = {n.name for n in cls.body
                   if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.assertEqual(methods, {"__init__", "get_optimizer", "train_backbone"})

    def test_new_module_imports_b0_not_h6(self):
        tree = ast.parse(NEW.read_text(encoding="utf-8"))
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                imports.append((node.module, [a.name for a in node.names]))
            elif isinstance(node, ast.Import):
                imports.extend((a.name, []) for a in node.names)
        self.assertTrue(any(module == "approach.bicyc" and names == ["Appr"]
                            for module, names in imports))
        self.assertFalse(any(module and "bicyc_lebt" in module
                             for module, _ in imports))

    def test_b0_eval_and_train_loop_are_not_overridden(self):
        self.assertIs(B0IUSMAppr.eval, B0Appr.eval)
        self.assertIs(B0IUSMAppr.train_loop, B0Appr.train_loop)
        self.assertIsNot(B0IUSMAppr.get_optimizer, B0Appr.get_optimizer)
        self.assertIsNot(B0IUSMAppr.train_backbone, B0Appr.train_backbone)


if __name__ == "__main__":
    unittest.main()
