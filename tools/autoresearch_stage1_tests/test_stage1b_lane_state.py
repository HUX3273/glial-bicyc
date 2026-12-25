#!/usr/bin/env python3
"""Stage 1B lane-state model, migration, error isolation and registry tests.

Runs in isolated temporary directories; the production state.json is only
copied (read-only) into a temp file for migration testing and never modified.
"""
import copy
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
SA_PATH = str(TOOLS / "session_agent.py")
PROD_STATE = pathlib.Path("D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/state.json")

for _n in ("lifecycle", "state_machine", "session_agent", "h6_common", "research_memory"):
    _p = str(TOOLS / (_n + ".py"))
    if _p not in sys.path:
        pass
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import lifecycle as L  # noqa: E402
import state_machine as SM  # noqa: E402
import session_agent as sa  # noqa: E402

sa.C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False


def _patch_lifecycle_to(td):
    """Point lifecycle module globals at an isolated temp root/lifecycle dir."""
    root = pathlib.Path(td) / "repo"
    life = root / "autoresearch-lifecycle"
    for d in (life / "logs", life / "reports", life / "live" / "LIVE", life / "memory"):
        d.mkdir(parents=True, exist_ok=True)
    L.ROOT = root
    L.LIFECYCLE = life
    L.STATE_PATH = life / "state.json"
    L.LOGS = life / "logs"
    L.REPORTS = life / "reports"
    L.LEDGER = life / "LEDGER.md"
    L.EVENTS = life / "events.jsonl"
    L.HEARTBEAT = life / "heartbeat.json"
    L.LIVE = None
    return root, life


class Stage1BLaneTests(unittest.TestCase):
    def setUp(self):
        self._saved = {k: getattr(L, k) for k in
                       ("ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER", "EVENTS", "HEARTBEAT", "LIVE")}
        self._td = tempfile.TemporaryDirectory()
        self.root, self.life = _patch_lifecycle_to(self._td.name)

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(L, k, v)
        self._td.cleanup()

    def _real_state_copy(self):
        src = json.loads(PROD_STATE.read_text(encoding="utf-8"))
        dst = pathlib.Path(self._td.name) / "state_copy.json"
        dst.write_text(json.dumps(src, ensure_ascii=False), encoding="utf-8")
        return json.loads(dst.read_text(encoding="utf-8"))

    def test_migration_lossless_idempotent_real_state_copy(self):
        orig = self._real_state_copy()
        keys = ("current_candidate", "pending_postmortem", "evolve_task_id", "postmortem_task_id",
                "postmortem_retry_after", "last_failed_candidate", "worker_wakeup_requested",
                "worker_wakeup_requested_utc")
        orig_vals = {k: copy.deepcopy(orig.get(k)) for k in keys}
        orig_cands = sorted((orig.get("candidates") or {}).keys())
        orig_ev = copy.deepcopy(orig.get("evidence_archive") or {})
        orig_next = orig.get("next_index")
        orig_accepted = copy.deepcopy(orig.get("accepted"))
        orig_pareto = copy.deepcopy(orig.get("pareto_archive"))

        st = L.migrate_state(copy.deepcopy(orig))
        self.assertIn("lanes", st)
        self.assertIn("A", st["lanes"])
        self.assertIn("B", st["lanes"])
        for k in keys:
            self.assertEqual(st["lanes"]["A"].get(k), orig_vals[k], k)
        self.assertTrue(st["lanes"]["A"]["enabled"])
        self.assertFalse(st["lanes"]["B"]["enabled"])
        self.assertEqual(sorted((st.get("candidates") or {}).keys()), orig_cands)
        self.assertTrue(all((c.get("lane_id") == "A") for c in st["candidates"].values()))
        self.assertEqual(st.get("evidence_archive"), orig_ev)
        self.assertEqual(st.get("next_index"), orig_next)
        self.assertEqual(st.get("accepted"), orig_accepted)
        self.assertEqual(st.get("pareto_archive"), orig_pareto)

        canon1 = json.dumps(st, sort_keys=True, ensure_ascii=False, default=str)
        st2 = L.migrate_state(copy.deepcopy(st))
        canon2 = json.dumps(st2, sort_keys=True, ensure_ascii=False, default=str)
        self.assertEqual(canon1, canon2, "migration must be idempotent")

        # fresh state without lanes
        fresh = {"schema": 3, "schema_version": 3, "status": "RUNNING", "candidates": {},
                 "current_candidate": None, "next_index": 1, "pareto_archive": [], "evidence_archive": {},
                 "foundation_checkpoint": {"sha": "x"}, "best_checkpoint": {"sha": "x"},
                 "development_parent": {"sha": "x"}, "gate_policy_version": "v3_strict"}
        fm = L.migrate_state(copy.deepcopy(fresh))
        self.assertIn("lanes", fm)
        self.assertTrue(fm["lanes"]["A"]["enabled"])
        self.assertFalse(fm["lanes"]["B"]["enabled"])

    def test_lane_b_disabled_no_action(self):
        st = L.migrate_state(self._real_state_copy())
        self.assertEqual(L._lane_ids(st), ["A"])
        st["candidates"]["C999"] = {"id": "C999", "lane_id": "B", "status": "new",
                                    "parent_sha": "x", "hypothesis": "h"}
        st["lanes"]["B"]["current_candidate"] = "C999"
        before = copy.deepcopy(st["candidates"]["C999"])
        self.assertFalse(L._step_lane(st, "B"))
        self.assertEqual(st["candidates"]["C999"], before)
        self.assertEqual(L._lane_ids(st, include_disabled=True), ["A", "B"])

    def test_static_no_direct_singleton_writes(self):
        src = (TOOLS / "lifecycle.py").read_text(encoding="utf-8")
        for key in ("current_candidate", "pending_postmortem", "evolve_task_id",
                    "postmortem_task_id", "postmortem_retry_after", "last_failed_candidate",
                    "worker_wakeup_requested", "worker_wakeup_requested_utc"):
            self.assertNotIn('state["%s"] =' % key, src, "direct singleton write remains: " + key)
        self.assertIn("_lane_ids(state)", src)
        self.assertIn("_step_lane(state, _lid)", src)
        self.assertIn("_migrate_lanes(state)", src)

    def test_current_error_per_lane_and_clear_on_new_candidate(self):
        life = self.life
        live = SM.LiveState(life, cfg=L.C.CFG, repo=self.root, publish_enabled=False)
        c1 = {"id": "C101", "lane_id": "A", "status": "stage10_failed", "candidate_sha": "a" * 12,
              "hypothesis": "h1", "direction": "D", "parent_candidate": "C015",
              "stage10_summary": {"gate_verdict": "ALGORITHM_GATE_FAILED", "gate_pass": False},
              "cells": {}}
        c2 = {"id": "C102", "lane_id": "B", "status": "stage10_running", "candidate_sha": "b" * 12,
              "hypothesis": "h2", "direction": "E", "parent_candidate": "C015", "cells": {}}
        st = {"controller": {"run_id": "r1"}, "status": "RUNNING", "current_candidate": "C101",
              "candidates": {"C101": c1, "C102": c2},
              "lanes": {
                  "A": {"lane_id": "A", "enabled": True, "state": "POSTMORTEM",
                        "current_candidate": "C101", "pending_postmortem": "C101",
                        "error": {"candidate_id": "C101", "stage": "10ep", "category": "ALGORITHM_GATE_FAILED",
                                  "message": "C101 failed 10ep coverage", "timestamp": "t0", "evidence_ref": "ev1"}},
                  "B": {"lane_id": "B", "enabled": True, "state": "10EP",
                        "current_candidate": "C102", "pending_postmortem": None, "error": None},
              },
              "evidence_archive": {}}
        live.sync_from_legacy(st)
        cur = live._current
        self.assertEqual(cur["lanes"]["A"]["error"]["candidate_id"], "C101")
        self.assertIsNone(cur["lanes"]["B"]["error"])
        self.assertEqual(cur["current_error"], "C101 failed 10ep coverage")
        # New candidate in lane A clears stale lane-A error; lane B stays unaffected
        live.refresh_candidate({"id": "C103", "lane_id": "A", "status": "new",
                                "candidate_sha": None, "hypothesis": "h3", "direction": "F",
                                "parent_candidate": "C015", "cells": {}}, stage="10ep", error=None)
        self.assertIsNone(live._current["lanes"]["A"]["error"])
        self.assertIsNone(live._current["current_error"])
        # Error in lane B does not touch lane A or top-level mirror
        live.refresh_candidate({"id": "C102", "lane_id": "B", "status": "stage10_failed",
                                "candidate_sha": "b" * 12, "hypothesis": "h2", "direction": "E",
                                "parent_candidate": "C015", "cells": {}}, stage="10ep",
                               error="B coverage failed")
        self.assertEqual(live._current["lanes"]["B"]["error"]["message"], "B coverage failed")
        self.assertIsNone(live._current["lanes"]["A"]["error"])
        self.assertIsNone(live._current["current_error"])
        live.clear_lane_error("B", candidate_id="C102")
        self.assertIsNone(live._current["lanes"]["B"]["error"])

    def test_heartbeat_ledger_dashboard_lanes(self):
        st = L.migrate_state(self._real_state_copy())
        L.write_heartbeat(st)
        hb = json.loads(L.HEARTBEAT.read_text(encoding="utf-8"))
        self.assertIn("lanes", hb)
        self.assertIn("A", hb["lanes"])
        self.assertIn("B", hb["lanes"])
        self.assertIn("main_loop_iteration", hb)
        self.assertEqual(hb["current_candidate"], st["lanes"]["A"].get("current_candidate"))
        L.write_ledger(st)
        led = L.LEDGER.read_text(encoding="utf-8")
        self.assertIn("Lanes:", led)
        live = SM.LiveState(self.life, cfg=L.C.CFG, repo=self.root, publish_enabled=False)
        live.sync_from_legacy(st)
        dash = SM.render_dashboard(live, state=st)
        self.assertIn("## Lanes", dash)
        self.assertIn("controller_error", dash)

    def test_shared_registry_versioned_immutable_and_task_refs(self):
        st = L.migrate_state(self._real_state_copy())
        st["lanes"]["A"]["current_candidate"] = "C900"
        st["candidates"]["C900"] = {
            "id": "C900", "lane_id": "A", "status": "stage10_running", "stage_status": "10ep_screening",
            "candidate_sha": "f" * 40, "hypothesis": "test hypothesis text", "direction": "D",
            "parent_candidate": "C015", "mechanism_design": "core mechanism design text",
            "mathematical_derivation": "derivation", "changed_files": ["src/approach/x.py", "tests/t.py"],
            "falsification_conditions": ["if delta <= 0"], "failure_context": "prev",
            "knowledge_contribution": {"do_not_repeat": ["old direction"]},
        }
        r1 = L.write_shared_research_registry(st)
        self.assertEqual(r1["version"], 1)
        base = pathlib.Path(r1["registry_dir"])
        self.assertTrue((base / "lane_A_1.json").is_file())
        self.assertTrue((base / "lane_B_1.json").is_file())
        meta = json.loads((base / "registry_version.json").read_text(encoding="utf-8"))
        for fname, sha in meta["sha256"].items():
            self.assertEqual(meta["content_fingerprint"], r1["sha256"])
            import hashlib
            self.assertEqual(hashlib.sha256((base / fname).read_bytes()).hexdigest(), sha)
        snap_a = json.loads((base / "lane_A_1.json").read_text(encoding="utf-8"))
        self.assertEqual(snap_a["current_candidate"]["candidate_id"], "C900")
        self.assertEqual(snap_a["current_candidate"]["key_modules"], ["src/approach/x.py"])
        self.assertTrue(snap_a["enabled"])
        snap_b = json.loads((base / "lane_B_1.json").read_text(encoding="utf-8"))
        self.assertFalse(snap_b["enabled"])
        self.assertIsNone(snap_b["current_candidate"])
        # idempotent
        r2 = L.write_shared_research_registry(st)
        self.assertTrue(r2.get("unchanged"))
        self.assertEqual(r2["version"], 1)
        # content change -> new version, old files immutable
        old_bytes = (base / "lane_A_1.json").read_bytes()
        st["candidates"]["C900"]["hypothesis"] = "changed hypothesis text"
        r3 = L.write_shared_research_registry(st)
        self.assertEqual(r3["version"], 2)
        self.assertEqual((base / "lane_A_1.json").read_bytes(), old_bytes)
        self.assertTrue((base / "lane_A_2.json").is_file())
        # prepare_task_refs embeds fixed registry path + sha
        task = {"kind": "candidate", "candidate_id": "C900", "candidate": {"candidate_id": "C900"}}
        L.prepare_task_refs(task, st, lane_id="A")
        self.assertIn("peer_registry", task)
        self.assertEqual(task["peer_registry"]["version"], 2)
        self.assertTrue(pathlib.Path(task["peer_registry"]["path"]).is_file())
        self.assertTrue(st["lanes"]["A"]["worker_wakeup_requested"])

    def test_lane_queue_isolation_and_cli(self):
        life = self.life
        ta = sa.write_task(life, {"kind": "candidate", "candidate_id": "C901"}, kind="candidate",
                           candidate_id="C901", attempt=1, lane_id="A")
        tb = sa.write_task(life, {"kind": "candidate", "candidate_id": "C902"}, kind="candidate",
                           candidate_id="C902", attempt=1, lane_id="B")
        self.assertEqual([r["task_id"] for r in sa.list_tasks(life, lane_id="A")], [ta["task_id"]])
        self.assertEqual([r["task_id"] for r in sa.list_tasks(life, lane_id="B")], [tb["task_id"]])
        c_b = sa.claim_task(life, lane_id="B", agent_session_id="wB")
        self.assertEqual(c_b["task_id"], tb["task_id"])
        c_a = sa.claim_task(life, lane_id="A", agent_session_id="wA")
        self.assertEqual(c_a["task_id"], ta["task_id"])
        self.assertIsNone(sa.claim_task(life, lane_id="A"))
        # legacy task without lane_id is treated as lane A
        tl = sa.write_task(life, {"kind": "candidate", "candidate_id": "C903"}, kind="candidate",
                           candidate_id="C903", attempt=1, lane_id="A")
        p = sa._task_path(life, tl["task_id"])
        rec = json.loads(p.read_text(encoding="utf-8"))
        rec.pop("lane_id", None)
        p.write_text(json.dumps(rec), encoding="utf-8")
        self.assertIn(tl["task_id"], [r["task_id"] for r in sa.list_tasks(life, lane_id="A")])
        self.assertNotIn(tl["task_id"], [r["task_id"] for r in sa.list_tasks(life, lane_id="B")])
        # CLI --lane filter
        root = str(self.root)
        out = subprocess.run([sys.executable, SA_PATH, "list", "--root", root, "--lane", "B"],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        items = json.loads(out.stdout)
        self.assertTrue(all(r.get("lane_id") == "B" for r in items))

    def test_pick_next_from_failure_lane_aware(self):
        st = L.migrate_state(self._real_state_copy())
        prev_next = st["next_index"]
        prev_b = copy.deepcopy(st["lanes"]["B"])
        cand = L.pick_next_from_failure(st, lane_id="A")
        self.assertEqual(cand["lane_id"], "A")
        self.assertEqual(st["lanes"]["A"]["current_candidate"], cand["id"])
        self.assertEqual(st["next_index"], prev_next + 1)
        self.assertEqual(st["lanes"]["B"], prev_b)
        self.assertEqual(st["current_candidate"], cand["id"])  # legacy mirror synced on save


if __name__ == "__main__":
    unittest.main(verbosity=2)
