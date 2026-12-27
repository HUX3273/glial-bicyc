#!/usr/bin/env python3
"""Manual research entry tests (hermetic: temporary lifecycle dirs only)."""
import copy
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_common as C  # noqa: E402
import lifecycle as L  # noqa: E402
import session_agent as SA  # noqa: E402

PY = sys.executable
CLI = str(TOOLS / "manual_research.py")
REQS = "Prioritize state-space geometry over readout tweaks; explain why P0 t7/t9 may improve."


def _state(life):
    return {
        "schema": 3, "schema_version": 3, "status": "RUNNING", "controller_state": "IDLE",
        "controller": {"run_id": "manual_test_run", "pid": os.getpid()},
        "next_index": 310, "candidates": {}, "current_candidate": None, "accepted": None,
        "pareto_archive": [], "evidence_archive": {}, "experiments": {},
        "gate_policy_version": "v3_strict", "policy_version": "v3_stage_dependent",
        "lanes": {
            "A": {"lane_id": "A", "enabled": True, "state": "IDLE", "current_candidate": None,
                  "pending_postmortem": None, "evolve_task_id": None, "error": None,
                  "active_experiment_ids": [], "last_failed_candidate": None},
            "B": {"lane_id": "B", "enabled": False, "state": "IDLE", "current_candidate": None,
                  "pending_postmortem": None, "evolve_task_id": None, "error": None,
                  "active_experiment_ids": [], "last_failed_candidate": None},
        },
    }


def _mk_cand(cid, status="agent_waiting", parent="a" * 40):
    return {
        "id": cid, "lane_id": "A", "status": status, "stage_status": "agent_task_queued",
        "parent_sha": parent, "parent_candidate": "C299", "branch": "ar/%s-10ep" % cid,
        "agent_attempts": 1, "hypothesis": "test hypothesis " + cid,
        "direction": "D/test", "trials": [], "trials_seen": [], "launch_attempts": 0,
        "infra_retry_count": 0, "failure_context": "",
    }


class TestManualResearch(unittest.TestCase):

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._td.name) / "repo"
        self.life = self.root / "autoresearch-lifecycle"
        for d in (self.life / "agents" / "tasks", self.life / "logs", self.life / "reports",
                  self.life / "memory", self.life / "live" / "LIVE"):
            d.mkdir(parents=True, exist_ok=True)
        self._saved = {k: getattr(L, k) for k in
                       ("ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER",
                        "EVENTS", "HEARTBEAT", "LIVE")}
        self._saved_cfg = copy.deepcopy(C.CFG.get("dual_algorithm"))
        self._saved_infra = copy.deepcopy(C.CFG.get("infra_policy"))
        self._saved_fn = {
            "pcb": L.prepare_candidate_branch,
            "shib": L.sync_harness_into_branch,
            "hs": L._harness_snapshot,
            "save": L.save_state,
            "live": L.live_event,
            "log": L.log_event,
        }
        L.ROOT = C.ROOT = self.root
        L.LIFECYCLE = self.life
        L.STATE_PATH = self.life / "state.json"
        L.LOGS = self.life / "logs"
        L.REPORTS = self.life / "reports"
        L.LEDGER = self.life / "LEDGER.md"
        L.EVENTS = self.life / "events.jsonl"
        L.HEARTBEAT = self.life / "heartbeat.json"
        L.LIVE = None
        L.prepare_candidate_branch = lambda *a, **k: None
        L.sync_harness_into_branch = lambda *a, **k: None
        L._harness_snapshot = lambda *a, **k: None
        L.save_state = lambda st: C.write_json_atomic(L.STATE_PATH, st)
        L.live_event = lambda *a, **k: None
        L.log_event = lambda *a, **k: None
        C.CFG["dual_algorithm"] = dict(self._saved_cfg or {}, enabled=True, algorithm_count=2)
        C.CFG["infra_policy"] = dict(self._saved_infra or {}, worker_worktree_isolation=False)

    def tearDown(self):
        for k, v in self._saved_fn.items():
            setattr(L, k, v)
        L.C.ROOT = self._saved["ROOT"]
        C.CFG["dual_algorithm"] = self._saved_cfg
        C.CFG["infra_policy"] = self._saved_infra
        for k, v in self._saved.items():
            setattr(L, k, v)
        self._td.cleanup()

    def _cli(self, *args):
        p = subprocess.run([PY, CLI] + [str(a) for a in args] + ["--root", str(self.root)],
                           capture_output=True, text=True, timeout=60)
        try:
            return p.returncode, json.loads(p.stdout)
        except Exception:
            return p.returncode, {"_raw": p.stdout, "_err": p.stderr}

    def _write_req(self, status="requested", **kw):
        req = {
            "schema": 1, "request_id": "MR-TEST-0001", "status": status,
            "created_utc": "2026-12-27T10:00:00Z", "title": "Manual geometry focus",
            "requirements": REQS, "requested_by": "user", "auto_resume": True,
            "hold_auto": False, "task_id": None, "candidate_ids": [],
        }
        req.update(kw)
        L.write_manual_request(req)
        return req

    def test_01_cli_start_status_cancel(self):
        rc, out = self._cli("start", "--requirements", REQS, "--title", "Geometry focus")
        self.assertEqual(rc, 0, out)
        rid = out["request_id"]
        self.assertEqual(out["status"], "requested")
        self.assertTrue(pathlib.Path(out["archive"]).is_file())
        self.assertEqual(out["requirements_sha256"], L.read_manual_request()["requirements_sha256"])
        rc, stt = self._cli("status")
        self.assertEqual(rc, 0)
        self.assertEqual(stt["request"]["request_id"], rid)
        rc, cancelled = self._cli("cancel")
        self.assertEqual(rc, 0, cancelled)
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(L.read_manual_request()["status"], "cancelled")

    def test_02_pending_attach_fencing_and_generation(self):
        rec = SA.write_task(str(self.life), {
            "kind": "candidate", "candidate_id": "C900", "algorithm_count": 1,
            "worktree_isolation": False,
        }, candidate_id="C900", lane_id="A")
        tid = rec["task_id"]
        payload = L._manual_payload_for_task({"request_id": "MR-1", "requirements": REQS})
        self.assertTrue(SA.attach_manual_research_to_pending(str(self.life), tid, payload))
        after = SA.read_task(str(self.life), tid)
        self.assertEqual(after["generation"], rec["generation"])
        self.assertEqual(after["task"]["manual_research"]["requirements"], REQS)
        self.assertEqual(after["task"]["user_requirements"], REQS)
        self.assertEqual(after["manual_research_request_id"], "MR-1")
        # Already attached -> idempotent refuse
        self.assertFalse(SA.attach_manual_research_to_pending(str(self.life), tid, payload))
        claim = SA.claim_task(str(self.life), task_id=tid, agent_session_id="w1")
        self.assertIsNotNone(claim)
        # Claimed task cannot be modified
        other = dict(payload, request_id="MR-2", requirements="Another requirement text")
        self.assertFalse(SA.attach_manual_research_to_pending(str(self.life), tid, other))

    def test_03_manual_dispatch_attach_to_existing_pending_and_hold(self):
        st = _state(self.life)
        f = _mk_cand("C299", status="stage10_failed")
        f["candidate_sha"] = "b" * 40
        f["postmortem_stage"] = "10ep"
        f["postmortem_verdict"] = "ALGORITHM_GATE_FAILED"
        c300 = _mk_cand("C300")
        c300["sibling_candidate_id"] = "C301"
        c300["sibling_role"] = "A"
        c301 = _mk_cand("C301")
        c301["sibling_candidate_id"] = "C300"
        c301["sibling_role"] = "B"
        st["candidates"].update({"C299": f, "C300": c300, "C301": c301})
        st["lanes"]["A"].update({"current_candidate": "C300", "pending_postmortem": "C299",
                                 "last_failed_candidate": "C299"})
        self._write_req(auto_resume=False)

        # Handler waits when there is no pending Worker task.
        L._maybe_handle_manual_research(st)
        self.assertEqual(st["manual_research"]["status"], "waiting_for_slot")

        # Dispatch an evolve task with manual requirements injected.
        L.maybe_run_evolve(st, lane_id="A")
        tid = st["lanes"]["A"]["evolve_task_id"]
        self.assertTrue(tid)
        trec = SA.read_task(str(self.life), tid)
        self.assertEqual(trec["task"]["manual_research"]["requirements"], REQS)
        self.assertTrue(trec["task"]["manual_research"]["binding"])
        self.assertEqual(trec["task"]["user_requirements"], REQS)
        self.assertEqual(trec["task"]["variant_candidates"], ["C300", "C301"])
        self.assertEqual(L.read_manual_request()["status"], "dispatched")
        self.assertEqual(st["manual_research"]["status"], "dispatched")

        # Landing both candidates marks the manual round completed and holds auto mode.
        c300["candidate_sha"] = "c" * 40
        c301["candidate_sha"] = "d" * 40
        L._maybe_handle_manual_research(st)
        self.assertEqual(L.read_manual_request()["status"], "completed")
        self.assertTrue(st["manual_research"]["hold_auto"])
        self.assertFalse(st["manual_research"]["active"])

        # Auto evolve dispatch is blocked while holding manual mode.
        f2 = _mk_cand("C302", status="stage10_failed")
        f2["candidate_sha"] = "e" * 40
        c303 = _mk_cand("C303")
        st["candidates"].update({"C302": f2, "C303": c303})
        st["lanes"]["A"].update({"current_candidate": "C303", "pending_postmortem": "C302",
                                 "last_failed_candidate": "C302", "evolve_task_id": None})
        L.maybe_run_evolve(st, lane_id="A")
        self.assertIsNone(st["lanes"]["A"]["evolve_task_id"])

        # Resuming auto mode via request file clears the hold and lets next task dispatch.
        req = L.read_manual_request()
        req["hold_auto"] = False
        L.write_manual_request(req)
        L._maybe_handle_manual_research(st)
        self.assertFalse(st["manual_research"].get("hold_auto"))
        L.maybe_run_evolve(st, lane_id="A")
        tid2 = st["lanes"]["A"]["evolve_task_id"]
        self.assertTrue(tid2)
        self.assertNotIn("manual_research", SA.read_task(str(self.life), tid2)["task"])

    def test_04_attach_requirements_to_existing_pending_task(self):
        st = _state(self.life)
        rec = SA.write_task(str(self.life), {"kind": "candidate", "candidate_id": "C900",
                                             "algorithm_count": 1}, candidate_id="C900", lane_id="A")
        st["lanes"]["A"]["current_candidate"] = "C900"
        st["candidates"]["C900"] = _mk_cand("C900")
        st["candidates"]["C900"]["agent_task_id"] = rec["task_id"]
        self._write_req()
        L._maybe_handle_manual_research(st)
        self.assertEqual(L.read_manual_request()["status"], "dispatched")
        self.assertEqual(L.read_manual_request()["task_id"], rec["task_id"])
        self.assertEqual(st["manual_research"]["candidate_ids"], ["C900"])
        trec = SA.read_task(str(self.life), rec["task_id"])
        self.assertEqual(trec["task"]["manual_research"]["requirements"], REQS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
