#!/usr/bin/env python3
"""Hermetic tests for manual-research verification anchors and strict-order guard."""
import json
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import manual_anchors as MA  # noqa: E402
import session_agent as SA  # noqa: E402

SCC_REQ = """## **2. 新算法 C101：Symmetric Conflict-Component Removal**
分支：`candidate/H6-AR-SymmetricConflict`
最新提交：`57dd9d829f077b90cc83b89af66510c5b863b66c`
新增 `src/approach/h6_symmetric_conflict.py` 与 `tests/test_h6_symmetric_conflict.py`，
独立配置 `H6-AR-SCC`，逐 batch `h6_symmetric_conflict` 遥测。
如果 C101 也失败，我们就应当停止围绕共享梯度方向做小修小补。"""


def _bundle(files, text):
    return {"variants": [
        {"candidate_id": "C103", "changed_files": files, "scientific_hypothesis": text,
         "implementation_summary": text, "research_notes": text},
        {"candidate_id": "C104", "changed_files": [], "scientific_hypothesis": text + " (B)",
         "implementation_summary": text, "research_notes": text},
    ], "analysis_summary": text}


class ManualAnchorsTests(unittest.TestCase):
    def test_extract_anchors_from_brain_scc_text(self):
        a = MA.extract_anchors(SCC_REQ)
        self.assertEqual(a["source_branch"], "candidate/H6-AR-SymmetricConflict")
        self.assertEqual(a["source_commit"], "57dd9d829f077b90cc83b89af66510c5b863b66c")
        self.assertEqual(a["required_config"], "H6-AR-SCC")
        self.assertEqual(a["required_telemetry"], "h6_symmetric_conflict")
        self.assertIn("src/approach/h6_symmetric_conflict.py", a["required_files"])
        self.assertIn("tests/test_h6_symmetric_conflict.py", a["required_files"])

    def test_no_anchors_is_noop(self):
        self.assertEqual(MA.extract_anchors("please study long-horizon acquisition"), {})
        rec = {"task": {"manual_research": {"verification_anchors": {}}}}
        ok, errs = MA.validate_manual_anchors(rec, _bundle([], "anything"))
        self.assertTrue(ok, errs)

    def test_compliant_bundle_accepted(self):
        a = MA.extract_anchors(SCC_REQ)
        rec = {"task": {"manual_research": {"verification_anchors": a}}}
        files = a["required_files"]
        text = " ".join([a["source_branch"], a["source_commit"], a["required_config"], a["required_telemetry"]])
        ok, errs = MA.validate_manual_anchors(rec, _bundle(files, text))
        self.assertTrue(ok, errs)

    def test_substituted_auto_c101_or_fallback_bundle_rejected(self):
        """Reproduces the 2026-12-29 C103 DMA/C104 UAC compliance gap."""
        a = MA.extract_anchors(SCC_REQ)
        rec = {"task": {"manual_research": {"verification_anchors": a}}, "kind": "evolve"}
        bad = _bundle(["src/approach/h6_c103_dma.py", "src/approach/h6_c104_uac.py"],
                      "auto C101 PVQ failed so we applied the fallback to CE/KD objectives")
        ok, errs = MA.validate_manual_anchors(rec, bad)
        self.assertFalse(ok)
        self.assertEqual(len(errs), 6)
        self.assertTrue(all("MANUAL_ANCHOR_MISSING" in e for e in errs))
        # Also enforced through the real submit-time validator.
        ok2, errs2 = SA._validate_for_task(rec, bad)
        self.assertFalse(ok2)
        self.assertTrue(any("MANUAL_ANCHOR_MISSING" in e for e in errs2))

    def test_priority_note_forbids_auto_substitution(self):
        note = MA.priority_note()
        self.assertIn("DIFFERENT algorithm", note)
        self.assertIn("MUST NOT be treated as evidence", note)
        self.assertIn("Implement and verify the exact manual target FIRST", note)
        self.assertIn("MANUAL_ANCHOR_MISSING", note)


if __name__ == "__main__":
    unittest.main(verbosity=2)
