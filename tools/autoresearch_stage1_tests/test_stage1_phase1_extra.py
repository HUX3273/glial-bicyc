#!/usr/bin/env python3
"""Phase 1 1A/1B additional fault injection (disk/atomic/corrupt state)."""
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
sys.path.insert(0, str(TOOLS))

import lifecycle as L  # noqa: E402

_spec = importlib.util.spec_from_file_location("sa_extra", str(TOOLS / "session_agent.py"))
sa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sa)
sa.C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False


def _valid_out(cid="C900"):
    return {
        "candidate_id": cid,
        "status": "IMPLEMENTATION_READY",
        "scientific_hypothesis": "hypothesis text for stage1 queue test",
        "mathematical_derivation": "derivation text for stage1 queue test",
        "mechanism_design": "mechanism design text for stage1 queue test",
        "implementation_summary": "implementation summary for stage1 queue test",
        "verification_plan": "verification plan text for stage1 queue test",
        "research_notes": "research notes text for stage1 queue test",
        "predicted_effects": {"P0": "p0 effect text", "P3": "p3 effect text", "long_horizon": "lh effect text"},
        "falsification_conditions": ["falsified if delta <= 0"],
        "changed_files": ["src/approach/dummy_stage1.py"],
        "knowledge_contribution": {"validated_facts": [], "new_hypotheses": [],
                                   "unresolved_questions": [], "do_not_repeat": []},
    }


class Stage1ExtraFaultTests(unittest.TestCase):
    def setUp(self):
        self._saved = {k: getattr(L, k) for k in
                       ("ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER", "EVENTS", "HEARTBEAT", "LIVE")}
        self._td = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._td.name) / "repo"
        self.life = self.root / "autoresearch-lifecycle"
        for d in (self.life / "logs", self.life / "reports", self.life / "live" / "LIVE",
                  self.life / "memory", self.life / "agents" / "tasks"):
            d.mkdir(parents=True, exist_ok=True)
        L.ROOT = self.root
        L.LIFECYCLE = self.life
        L.STATE_PATH = self.life / "state.json"
        L.LOGS = self.life / "logs"
        L.REPORTS = self.life / "reports"
        L.LEDGER = self.life / "LEDGER.md"
        L.EVENTS = self.life / "events.jsonl"
        L.HEARTBEAT = self.life / "heartbeat.json"
        L.LIVE = None
        self.tdir = self.life / "agents" / "tasks"

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(L, k, v)
        self._td.cleanup()

    def test_disk_write_failure_no_partial_task_or_temp(self):
        orig = os.fsync
        def bad(fd): raise OSError("simulated disk full on fsync")
        os.fsync = bad
        try:
            with self.assertRaises(OSError):
                sa.write_task(str(self.life), {"kind": "candidate", "candidate_id": "C901"},
                              kind="candidate", candidate_id="C901", attempt=1)
        finally:
            os.fsync = orig
        files = [p.name for p in self.tdir.iterdir()]
        self.assertEqual([f for f in files if f.endswith(".json")], [])
        self.assertEqual([f for f in files if ".tmp" in f], [])
        # recovery afterwards works normally
        rec = sa.write_task(str(self.life), {"kind": "candidate", "candidate_id": "C901"},
                            kind="candidate", candidate_id="C901", attempt=1)
        self.assertEqual(sa.read_task(str(self.life), rec["task_id"])["status"], "pending")

    def test_atomic_replace_failure_preserves_existing_task(self):
        rec = sa.write_task(str(self.life), {"kind": "candidate", "candidate_id": "C902"},
                            kind="candidate", candidate_id="C902", attempt=1)
        tp = sa._task_path(str(self.life), rec["task_id"])
        before = tp.read_bytes()
        orig = os.replace
        def bad(src, dst): raise OSError("simulated atomic replace failure")
        os.replace = bad
        try:
            with self.assertRaises(OSError):
                sa.claim_task(str(self.life), task_id=rec["task_id"], agent_session_id="w")
        finally:
            os.replace = orig
        self.assertEqual(tp.read_bytes(), before, "failed replace must leave original task untouched")
        self.assertEqual([p.name for p in self.tdir.iterdir() if ".tmp" in p.name], [])
        # after restore, claim works
        c = sa.claim_task(str(self.life), task_id=rec["task_id"], agent_session_id="w")
        self.assertIsNotNone(c)

    def test_corrupt_task_json_quarantined_and_idempotent(self):
        good = sa.write_task(str(self.life), {"kind": "candidate", "candidate_id": "C903"},
                             kind="candidate", candidate_id="C903", attempt=1)
        bad_p = self.tdir / "task_corrupt_test.json"
        bad_p.write_text("{not-json-at-all", encoding="utf-8")
        acts = sa.recover_task_state(str(self.life))
        self.assertTrue(any(a.get("action") == "task_corrupt_quarantined" for a in acts), acts)
        self.assertFalse(bad_p.exists())
        qfiles = list((self.tdir / ".quarantine").iterdir())
        self.assertTrue(any(p.name.startswith("task_corrupt_test.corrupt.") for p in qfiles))
        self.assertIsNotNone(sa.read_task(str(self.life), good["task_id"]))
        audit = (self.tdir / "locks_audit.jsonl").read_text(encoding="utf-8")
        self.assertIn("task_corrupt_quarantined", audit)
        # idempotent
        acts2 = sa.recover_task_state(str(self.life))
        self.assertFalse(any(a.get("action") == "task_corrupt_quarantined" for a in acts2))
        # claim path also triggers corrupt recovery
        bad2 = self.tdir / "task_corrupt_claim.json"
        bad2.write_text("{broken", encoding="utf-8")
        sa.claim_task(str(self.life), lane_id="A", agent_session_id="w")
        self.assertFalse(bad2.exists())

    def test_state_json_corruption_backup_and_fail_closed(self):
        st = {
            "schema": 3, "schema_version": 3, "status": "RUNNING", "current_candidate": "C900",
            "next_index": 901, "candidates": {}, "pareto_archive": [], "evidence_archive": {},
            "lanes": {"A": {"lane_id": "A", "enabled": True, "current_candidate": "C900"},
                      "B": {"lane_id": "B", "enabled": False, "current_candidate": None}},
            "controller": {"run_id": "r1"},
            "foundation_checkpoint": {"sha": "f" * 40, "candidate_id": "foundation", "vector": {}},
            "best_checkpoint": {"sha": "f" * 40, "candidate_id": "foundation", "vector": {}},
            "development_parent": {"sha": "f" * 40, "candidate_id": "foundation", "vector": {}},
            "accepted": None,
        }
        L.save_state(st)
        self.assertTrue(L.STATE_PATH.is_file())
        bak = L.STATE_PATH.with_name("state.json.bak")
        self.assertTrue(bak.is_file())
        L.STATE_PATH.write_text("{corrupted-json", encoding="utf-8")
        rec = L.load_state()
        self.assertEqual(rec["next_index"], 901)
        self.assertEqual((rec.get("lanes") or {}).get("A", {}).get("current_candidate"), "C900")
        # both corrupt -> fail closed (raise, never silently fresh-init)
        bak.write_text("{also-bad", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            L.load_state()

    def test_revived_old_generation_worker_cannot_submit_or_renew(self):
        life = str(self.life)
        rec = sa.write_task(life, {"kind": "candidate", "candidate_id": "C904"},
                            kind="candidate", candidate_id="C904", attempt=1)
        tid = rec["task_id"]
        c1 = sa.claim_task(life, task_id=tid, agent_session_id="old_worker")
        with sa._cross_process_lock(sa._lock_path(life), purpose="test_expire"):
            r = sa.read_task(life, tid)
            r["lease_expires_epoch"] = time.time() - 5
            sa._write_task_locked(life, r)
        sa.reclaim_stale(life)
        c2 = sa.claim_task(life, task_id=tid, agent_session_id="new_worker")
        self.assertEqual(c2["generation"], 3)
        # old worker revives
        ok, errs = sa.submit_output(life, tid, _valid_out(), claim_token=c1["claim_token"], generation=1)
        self.assertFalse(ok)
        self.assertFalse(sa.renew_lease(life, tid, c1["claim_token"], 60))
        self.assertFalse(sa.renew_lease(life, tid, c2["claim_token"], 60, generation=1))
        self.assertFalse(sa._out_path(life, tid).exists())
        # current worker submits fine
        ok2, _ = sa.submit_output(life, tid, _valid_out(), claim_token=c2["claim_token"],
                                  generation=c2["generation"])
        self.assertTrue(ok2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
