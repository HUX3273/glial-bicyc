#!/usr/bin/env python3
"""Stage 1C async experiment supervision tests (isolated, fake subprocesses)."""
import copy
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import lifecycle as L  # noqa: E402
import experiment_supervisor as ES  # noqa: E402

PROD_LC = pathlib.Path("D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle")


class Stage1CAsyncTests(unittest.TestCase):
    def setUp(self):
        self._saved = {k: getattr(L, k) for k in
                       ("ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER",
                        "EVENTS", "HEARTBEAT", "LIVE", "_SUPERVISOR", "_experiment_command",
                        "_expected_experiment_identity", "_finish_stage10_experiment",
                        "_finish_validation_experiment", "stage10_gate_artifact",
                        "_archive_and_complete_stage10")}
        self._td = tempfile.TemporaryDirectory()
        root = pathlib.Path(self._td.name) / "repo"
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
        L._SUPERVISOR = None
        self.root = root
        self.life = life
        self._procs_to_kill = []

    def tearDown(self):
        try:
            if L._SUPERVISOR is not None:
                L._SUPERVISOR.cancel_all(grace=1.0)
        except Exception:
            pass
        for k, v in self._saved.items():
            setattr(L, k, v)
        self._td.cleanup()

    def _mk_state(self):
        st = {
            "schema": 3, "schema_version": 3, "status": "RUNNING", "controller_state": "IDLE",
            "controller": {"run_id": "run1", "pid": os.getpid()},
            "next_index": 2, "candidates": {}, "current_candidate": None, "accepted": None,
            "pareto_archive": [], "evidence_archive": {},
            "foundation_checkpoint": {"sha": "f" * 40, "candidate_id": "foundation", "vector": {}},
            "best_checkpoint": {"sha": "f" * 40, "search_score": -1e9, "candidate_id": "foundation"},
            "development_parent": {"sha": "f" * 40, "candidate_id": "foundation", "vector": {}},
            "gate_policy_version": "v3_strict", "policy_version": "v3_stage_dependent",
            "lanes": {
                "A": {"lane_id": "A", "enabled": True, "state": "IDLE", "current_candidate": None,
                      "pending_postmortem": None, "evolve_task_id": None, "error": None,
                      "active_experiment_ids": []},
                "B": {"lane_id": "B", "enabled": False, "state": "IDLE", "current_candidate": None,
                      "pending_postmortem": None, "evolve_task_id": None, "error": None,
                      "active_experiment_ids": []},
            },
            "experiments": {}, "controller_error": None, "main_loop_iteration": 0,
        }
        return st

    def _cand(self, cid="C501", lane="A", status="stage10_running"):
        return {"id": cid, "lane_id": lane, "status": status, "stage_status": "10ep_screening",
                "candidate_sha": "a" * 40, "hypothesis": "h", "direction": "D",
                "parent_candidate": "C015", "parent_sha": "b" * 40, "changed_files": [],
                "cells": {}, "verify_attempts": 0}

    def test_static_no_blocking_wait_in_lifecycle(self):
        src = (TOOLS / "lifecycle.py").read_text(encoding="utf-8")
        self.assertNotIn("proc.wait(", src)
        self.assertNotIn("Popen(", src)
        self.assertNotIn("validate_loop(", src)
        self.assertNotIn("run_validation(", src)
        self.assertNotIn("_execute_10ep_measurement(", src)
        for needle in ("experiment_supervisor", "_poll_experiments", "_reconcile_experiment_handles",
                       "_launch_stage10_experiment", "validate_step", "ExperimentSupervisor"):
            self.assertIn(needle, src)
        sup_src = (TOOLS / "experiment_supervisor.py").read_text(encoding="utf-8")
        self.assertIn("proc.wait()", sup_src)  # background watcher thread only
        sup_body = sup_src.split('"""', 2)[-1]  # exclude module docstring
        for forbidden in ("save_state", "live_event", "EVENT_LOG", "record_decision", "state.json"):
            self.assertNotIn(forbidden, sup_body)

    def test_multiple_simulated_experiments_concurrently(self):
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        code = "import time; time.sleep(1.2)"
        t0 = time.time()
        r1 = sup.start({"experiment_id": "E1", "cmd": [sys.executable, "-c", code],
                        "cwd": str(self.root), "log_path": str(self.life / "e1.log")})
        r2 = sup.start({"experiment_id": "E2", "cmd": [sys.executable, "-c", code],
                        "cwd": str(self.root), "log_path": str(self.life / "e2.log")})
        self.assertLess(time.time() - t0, 1.0, "start() must not block the main thread")
        self.assertTrue(sup.is_alive("E1"))
        self.assertTrue(sup.is_alive("E2"))
        # main loop can keep iterating while experiments run
        iters = 0
        t_end = time.time() + 0.6
        while time.time() < t_end:
            iters += 1
            time.sleep(0.05)
        self.assertGreater(iters, 5)
        done = {}
        deadline = time.time() + 6
        while time.time() < deadline and len(done) < 2:
            for ev in sup.poll_events():
                if ev.get("event") == "exited":
                    done[ev["experiment_id"]] = ev
            time.sleep(0.05)
        self.assertEqual(sorted(done.keys()), ["E1", "E2"])
        self.assertTrue(all(ev["rc"] == 0 for ev in done.values()))
        self.assertLess(time.time() - t0, 4.0, "both experiments ran concurrently")

    def test_stop_cancel_latency_and_process_tree(self):
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._SUPERVISOR = sup
        code = "import time; time.sleep(30)"
        rec = sup.start({"experiment_id": "E_LONG", "cmd": [sys.executable, "-c", code],
                         "cwd": str(self.root), "log_path": str(self.life / "long.log")})
        self.assertTrue(sup.is_alive("E_LONG"))
        st = self._mk_state()
        c = self._cand("C510", status="stage10_running")
        st["candidates"]["C510"] = c
        st["lanes"]["A"]["current_candidate"] = "C510"
        st["experiments"]["E_LONG"] = {"experiment_id": "E_LONG", "lane_id": "A", "candidate_id": "C510",
                                       "stage": "10ep", "state": "PROCESS_STARTED", "pid": rec["pid"],
                                       "pgid": rec["pgid"], "deadline_epoch": time.time() + 999}
        c["active_experiment_id"] = "E_LONG"
        t0 = time.time()
        L._cancel_active_experiments_for_stop(st)
        dt = time.time() - t0
        self.assertLess(dt, 5.0, "stop must cancel quickly (not wait for training)")
        self.assertFalse(ES.pid_alive(rec["pid"]))
        self.assertEqual(st["experiments"]["E_LONG"]["state"], "CANCELLED")
        self.assertTrue(st["experiments"]["E_LONG"]["cancel_confirmed_dead"])

    def test_controller_loop_launch_poll_no_duplicate(self):
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: [
            sys.executable, "-c", "import time; time.sleep(0.9)"]
        called = []
        def fake_finish(state, cand, exp_rec, rc, timed_out=False):
            called.append((exp_rec["experiment_id"], rc, timed_out))
            cand["status"] = "stage30_running"
            exp_rec["state"] = "GATE_EVALUATED"
            return exp_rec
        L._finish_stage10_experiment = fake_finish
        st = self._mk_state()
        c = self._cand("C511", status="stage10_running")
        st["candidates"]["C511"] = c
        st["lanes"]["A"]["current_candidate"] = "C511"
        t0 = time.time()
        L._step_lane(st, "A")
        self.assertLess(time.time() - t0, 1.0, "launch step must not block")
        self.assertEqual(len(st["experiments"]), 1)
        eid = c["active_experiment_id"]
        self.assertEqual(st["experiments"][eid]["state"], "PROCESS_STARTED")
        # second step while running must NOT launch another experiment
        L._step_lane(st, "A")
        self.assertEqual(len(st["experiments"]), 1)
        self.assertEqual(c["active_experiment_id"], eid)
        # main loop polls to completion
        deadline = time.time() + 6
        while time.time() < deadline and not called:
            L._poll_experiments(st)
            time.sleep(0.05)
        self.assertEqual(len(called), 1)
        self.assertEqual(called[0][0], eid)
        self.assertEqual(called[0][1], 0)
        self.assertNotIn("active_experiment_id", c)
        self.assertEqual(st["lanes"]["A"]["active_experiment_ids"], [])
        self.assertEqual(st["experiments"][eid]["state"], "GATE_EVALUATED")

    def test_crash_recovery_reattach_no_duplicate(self):
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: [
            sys.executable, "-c", "import time; time.sleep(1.6)"]
        called = []
        def fake_finish(state, cand, exp_rec, rc, timed_out=False):
            called.append((exp_rec["experiment_id"], rc, timed_out))
            cand["status"] = "stage30_running"
            exp_rec["state"] = "GATE_EVALUATED"
            return exp_rec
        L._finish_stage10_experiment = fake_finish
        st = self._mk_state()
        c = self._cand("C512", status="stage10_running")
        st["candidates"]["C512"] = c
        st["lanes"]["A"]["current_candidate"] = "C512"
        L._step_lane(st, "A")
        eid = c["active_experiment_id"]
        pid0 = st["experiments"][eid]["pid"]
        # simulate controller crash + restart: new supervisor has no in-memory proc
        L._SUPERVISOR.cancel_all(grace=0.1) if False else None
        old_sup = L._SUPERVISOR
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st)
        self.assertEqual(st["experiments"][eid]["pid"], pid0)
        self.assertEqual(len(st["experiments"]), 1, "restart must not spawn a duplicate experiment")
        self.assertIn(st["experiments"][eid]["state"], ("RUNNING", "PROCESS_STARTED"))
        self.assertIn("reattached_utc", st["experiments"][eid])
        deadline = time.time() + 8
        while time.time() < deadline and not called:
            L._poll_experiments(st)
            time.sleep(0.05)
        self.assertEqual(len(called), 1)
        self.assertEqual(called[0][0], eid)
        try:
            old_sup.cancel_all(grace=0.1)
        except Exception:
            pass

    def test_crash_recovery_dead_process_result_and_no_result(self):
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: [sys.executable, "-c", "pass"]
        called = []
        def fake_finish(state, cand, exp_rec, rc, timed_out=False):
            called.append((exp_rec["experiment_id"], rc))
            cand["status"] = "stage30_running" if rc == 0 else "stage10_verify_retry"
            exp_rec["state"] = "GATE_EVALUATED" if rc == 0 else "RESULT_INVALID"
            return exp_rec
        L._finish_stage10_experiment = fake_finish
        # (a) dead process + complete result -> consume (rc=0)
        st = self._mk_state()
        c = self._cand("C513", status="stage10_running")
        st["candidates"]["C513"] = c
        st["lanes"]["A"]["current_candidate"] = "C513"
        eid = "EXP-C513-10ep-1-dead"
        c["active_experiment_id"] = eid
        st["experiments"][eid] = {"experiment_id": eid, "lane_id": "A", "candidate_id": "C513",
                                  "stage": "10ep", "state": "PROCESS_STARTED", "pid": 999999,
                                  "deadline_epoch": time.time() + 100}
        L.stage10_gate_artifact = lambda sha, verify_identity=True: {"ok": True, "head": sha, "stage": "10ep"}
        L._reconcile_experiment_handles(st)
        self.assertEqual(called[-1], (eid, 0))
        # (b) dead process + no result -> infra retry (rc=-1), no blind restart
        st2 = self._mk_state()
        c2 = self._cand("C514", status="stage10_running")
        st2["candidates"]["C514"] = c2
        st2["lanes"]["A"]["current_candidate"] = "C514"
        eid2 = "EXP-C514-10ep-1-dead"
        c2["active_experiment_id"] = eid2
        st2["experiments"][eid2] = {"experiment_id": eid2, "lane_id": "A", "candidate_id": "C514",
                                    "stage": "10ep", "state": "PROCESS_STARTED", "pid": 999999,
                                    "deadline_epoch": time.time() + 100}
        L.stage10_gate_artifact = lambda sha, verify_identity=True: None
        L._reconcile_experiment_handles(st2)
        self.assertEqual(called[-1], (eid2, -1))
        self.assertEqual(len(st2["experiments"]), 1)
        self.assertEqual(c2["status"], "stage10_verify_retry")
        # (c) unknown state (no pid) -> QUARANTINED, no restart / no completion call
        st3 = self._mk_state()
        c3 = self._cand("C515", status="stage10_running")
        st3["candidates"]["C515"] = c3
        st3["lanes"]["A"]["current_candidate"] = "C515"
        eid3 = "EXP-C515-10ep-1-nopid"
        c3["active_experiment_id"] = eid3
        st3["experiments"][eid3] = {"experiment_id": eid3, "lane_id": "A", "candidate_id": "C515",
                                    "stage": "10ep", "state": "PROCESS_STARTED", "pid": None,
                                    "deadline_epoch": time.time() + 100}
        before_calls = len(called)
        L._reconcile_experiment_handles(st3)
        self.assertEqual(len(called), before_calls)
        self.assertEqual(st3["experiments"][eid3]["state"], "QUARANTINED")
        self.assertEqual(c3["status"], "experiment_quarantined")

    def test_deadline_timeout_cancels(self):
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: [
            sys.executable, "-c", "import time; time.sleep(20)"]
        called = []
        def fake_finish(state, cand, exp_rec, rc, timed_out=False):
            called.append((exp_rec["experiment_id"], rc, timed_out))
            cand["status"] = "stage10_verify_retry"
            exp_rec["state"] = "RESULT_INVALID"
            return exp_rec
        L._finish_stage10_experiment = fake_finish
        st = self._mk_state()
        c = self._cand("C516", status="stage10_running")
        st["candidates"]["C516"] = c
        st["lanes"]["A"]["current_candidate"] = "C516"
        L._step_lane(st, "A")
        eid = c["active_experiment_id"]
        pid = st["experiments"][eid]["pid"]
        st["experiments"][eid]["deadline_epoch"] = time.time() - 1
        L._poll_experiments(st)
        self.assertEqual(len(called), 1)
        self.assertEqual(called[0][1], 124)
        self.assertTrue(called[0][2])
        self.assertFalse(ES.pid_alive(pid))

    def test_heartbeat_reflects_experiments(self):
        st = self._mk_state()
        eid = "EXP-C520-10ep-1-x"
        st["experiments"][eid] = {"experiment_id": eid, "lane_id": "A", "candidate_id": "C520",
                                  "stage": "10ep", "state": "RUNNING", "pid": 12345,
                                  "started_utc": "t0", "deadline_epoch": time.time() + 100}
        L.write_heartbeat(st)
        hb = json.loads(L.HEARTBEAT.read_text(encoding="utf-8"))
        self.assertIn("experiments", hb)
        self.assertIn(eid, hb["experiments"])
        self.assertEqual(hb["experiments"][eid]["state"], "RUNNING")

    def test_10ep_finish_compat_with_real_fixture(self):
        # Use a real historical 10ep result artifact (read-only copy) to verify the
        # non-blocking completion handler still evaluates the real gate.
        fixtures = sorted(PROD_LC.glob("verify/*/result.json"))
        fixture = None
        for p in fixtures:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if (d.get("ok") and d.get("stage") == "10ep" and d.get("head")
                    and d.get("seeds") == [0] and d.get("gate_policy_version") == "v3_strict"):
                fixture = d
                break
        if fixture is None:
            self.skipTest("no 10ep fixture available")
        sha = fixture["head"]
        arch = []
        def fake_archive(state, cand, res, gi, guard_ok, guard_checks, pre_ev=None):
            arch.append((res, gi))
            cand["status"] = "stage30_running" if gi.get("verdict") == "STAGE_PASSED" else "stage10_failed"
            return cand
        L.stage10_gate_artifact = lambda sha_, verify_identity=True: fixture
        L._archive_and_complete_stage10 = fake_archive
        st = self._mk_state()
        c = self._cand("C521", status="stage10_running")
        c["candidate_sha"] = sha
        st["candidates"]["C521"] = c
        st["lanes"]["A"]["current_candidate"] = "C521"
        exp = {"experiment_id": "EXP-C521-10ep-1", "stage": "10ep", "candidate_id": "C521",
               "candidate_sha": sha, "state": "PROCESS_EXITED", "log_path": str(self.life / "x.log")}
        L._finish_stage10_experiment(st, c, exp, 0, timed_out=False)
        self.assertEqual(len(arch), 1)
        gi = arch[0][1]
        self.assertIn(gi.get("verdict"), ("STAGE_PASSED", "ALGORITHM_GATE_FAILED"))
        self.assertEqual(exp["state"], "GATE_EVALUATED")
        # failure path (rc=2, no artifact) -> classified retry, never algorithm failure
        L.stage10_gate_artifact = lambda sha_, verify_identity=True: None
        st2 = self._mk_state()
        c2 = self._cand("C522", status="stage10_running")
        st2["candidates"]["C522"] = c2
        st2["lanes"]["A"]["current_candidate"] = "C522"
        exp2 = {"experiment_id": "EXP-C522-10ep-1", "stage": "10ep", "candidate_id": "C522",
                "candidate_sha": c2["candidate_sha"], "state": "PROCESS_EXITED",
                "log_path": str(self.life / "y.log")}
        L._finish_stage10_experiment(st2, c2, exp2, 2, timed_out=False)
        self.assertIn(c2["status"], ("stage10_verify_retry", "stage10_paused"))
        self.assertNotEqual(c2.get("stage_status"), "ALGORITHM_GATE_FAILED")

    def test_30ep_200ep_validation_step_and_finish(self):
        # failure classification path for 30ep/200ep via non-blocking step
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: [
            sys.executable, "-c", "import time; time.sleep(0.4)"]
        st = self._mk_state()
        c = self._cand("C530", status="stage30_running")
        c["stage_status"] = "30ep_confirmation"
        st["candidates"]["C530"] = c
        st["lanes"]["A"]["current_candidate"] = "C530"
        t0 = time.time()
        L.validate_step(st, c, "30ep")
        self.assertLess(time.time() - t0, 1.0)
        eid = c["active_experiment_id"]
        self.assertEqual(st["experiments"][eid]["stage"], "30ep")
        # second step must not relaunch while active
        L.validate_step(st, c, "30ep")
        self.assertEqual(c["active_experiment_id"], eid)
        # wait for completion -> rc=0 but no result artifact -> INFRA_RETRYING + backoff, never algorithm fail
        deadline = time.time() + 6
        while time.time() < deadline and c.get("active_experiment_id"):
            L._poll_experiments(st)
            time.sleep(0.05)
        self.assertIsNone(c.get("active_experiment_id"))
        self.assertEqual(st["experiments"][eid]["state"], "INFRA_RETRYING")
        self.assertEqual(c["stage_status"], "EXPERIMENT_INCOMPLETE")
        self.assertGreater(c.get("retry_after_epoch", 0), time.time())
        self.assertEqual(c["status"], "stage30_running")
        # 200ep uses the same async state machine path
        st2 = self._mk_state()
        c2 = self._cand("C531", status="stage200_running")
        st2["candidates"]["C531"] = c2
        st2["lanes"]["A"]["current_candidate"] = "C531"
        L.validate_step(st2, c2, "200ep")
        self.assertIn(c2.get("active_experiment_id"), st2["experiments"])
        self.assertEqual(st2["experiments"][c2["active_experiment_id"]]["stage"], "200ep")


if __name__ == "__main__":
    unittest.main(verbosity=2)
