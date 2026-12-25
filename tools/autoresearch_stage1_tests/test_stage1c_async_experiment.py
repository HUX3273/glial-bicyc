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
                        "_archive_and_complete_stage10", "_resource_scheduler")}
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
        for p in getattr(self, "_procs_to_kill", []):
            try:
                if p.poll() is None:
                    p.kill()
            except Exception:
                pass
        for k, v in self._saved.items():
            setattr(L, k, v)
        for _attempt in range(10):
            try:
                self._td.cleanup()
                break
            except PermissionError:
                time.sleep(0.2)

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
        # no result artifact exists for this attached process -> must NOT be accepted as rc=0
        self.assertEqual(called[0][1], -1)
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


    # ------------------------------------------------------------------
    # Stage 1C-R: reattach completion, cancel fail-closed, PID identity,
    # spawn crash window
    # ------------------------------------------------------------------
    def _spawn_sleep(self, seconds=20):
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(%s)" % seconds],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._procs_to_kill.append(p)
        return p, p.pid, ES.process_start_epoch(p.pid)

    def _install_10ep_fixture(self):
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
        # Historical fixtures predate experiment_identity_hash; enrich with the
        # identity computed from the current harness so the real identity check
        # in stage10_gate_artifact(verify_identity=True) can be exercised.
        ident, man = L._expected_experiment_identity(sha, "10ep", fixture["variant"],
                                                     fixture["seeds"])
        fixture = dict(fixture)
        fixture["manifest_sha256"] = man.get("manifest_sha256")
        fixture["experiment_identity_hash"] = ident.get("identity_hash")
        dst = self.life / "verify" / sha[:12] / "result.json"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(json.dumps(fixture), encoding="utf-8")
        return fixture, sha

    def test_reattach_normal_completion_consumes_verified_result(self):
        fixture, sha = self._install_10ep_fixture()
        arch = []

        def fake_archive(state, cand, res, gi, guard_ok, guard_checks, pre_ev=None):
            arch.append((res, gi))
            cand["status"] = ("stage30_running" if gi.get("verdict") == "STAGE_PASSED"
                              else "stage10_failed")
            return cand

        L._archive_and_complete_stage10 = fake_archive
        L._experiment_command = lambda cand, stage, policy_hint=None: [
            sys.executable, "-c", "import time; time.sleep(1.2)"]
        st = self._mk_state()
        c = self._cand("C540", status="stage10_running")
        c["candidate_sha"] = sha
        st["candidates"]["C540"] = c
        st["lanes"]["A"]["current_candidate"] = "C540"
        L._step_lane(st, "A")
        eid = c["active_experiment_id"]
        self.assertEqual(st["experiments"][eid]["state"], "PROCESS_STARTED")
        # simulate Controller restart while experiment still runs
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st)
        self.assertEqual(st["experiments"][eid]["state"], "RUNNING")
        self.assertIn("reattached_utc", st["experiments"][eid])
        deadline = time.time() + 12
        while time.time() < deadline and not arch:
            L._poll_experiments(st)
            time.sleep(0.05)
        self.assertEqual(len(arch), 1, "attached normal completion with valid result must be consumed")
        gi = arch[0][1]
        self.assertIn(gi.get("verdict"), ("STAGE_PASSED", "ALGORITHM_GATE_FAILED"))
        rec = st["experiments"][eid]
        self.assertEqual(rec["rc"], 0)
        self.assertEqual(rec["rc_source"], "attached_result_identity_verification")
        self.assertEqual(rec["attached_exit_verification"], "verified_10ep_artifact")
        self.assertEqual(rec["state"], "GATE_EVALUATED")
        self.assertIn(c["status"], ("stage30_running", "stage10_failed"))

        # negative 1: attached process exits without any result artifact -> rc=-1, infra retry
        L._experiment_command = lambda cand, stage, policy_hint=None: [
            sys.executable, "-c", "import time; time.sleep(0.7)"]
        st2 = self._mk_state()
        c2 = self._cand("C541", status="stage10_running")
        st2["candidates"]["C541"] = c2
        st2["lanes"]["A"]["current_candidate"] = "C541"
        L._step_lane(st2, "A")
        eid2 = c2["active_experiment_id"]
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st2)
        deadline = time.time() + 10
        while time.time() < deadline and st2["experiments"][eid2]["state"] in ("RUNNING", "PROCESS_STARTED"):
            L._poll_experiments(st2)
            time.sleep(0.05)
        rec2 = st2["experiments"][eid2]
        self.assertEqual(rec2["rc"], -1)
        self.assertEqual(rec2["attached_exit_verification"], "missing_or_invalid_10ep_artifact")
        self.assertIn(c2["status"], ("stage10_verify_retry", "stage10_paused"))
        self.assertNotEqual(c2.get("stage_status"), "ALGORITHM_GATE_FAILED")
        self.assertEqual(len(arch), 1)

        # negative 2: result file exists but candidate/head identity mismatches -> never rc=0
        L._experiment_command = lambda cand, stage, policy_hint=None: [
            sys.executable, "-c", "import time; time.sleep(0.6)"]
        st3 = self._mk_state()
        c3 = self._cand("C542", status="stage10_running")
        c3["candidate_sha"] = "c" * 40
        st3["candidates"]["C542"] = c3
        st3["lanes"]["A"]["current_candidate"] = "C542"
        bad_dir = self.life / "verify" / ("c" * 12)
        bad_dir.mkdir(parents=True, exist_ok=True)
        (bad_dir / "result.json").write_text(json.dumps(fixture), encoding="utf-8")
        L._step_lane(st3, "A")
        eid3 = c3["active_experiment_id"]
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st3)
        deadline = time.time() + 10
        while time.time() < deadline and st3["experiments"][eid3]["state"] in ("RUNNING", "PROCESS_STARTED"):
            L._poll_experiments(st3)
            time.sleep(0.05)
        rec3 = st3["experiments"][eid3]
        self.assertEqual(rec3["rc"], -1)
        self.assertEqual(rec3["attached_exit_verification"], "missing_or_invalid_10ep_artifact")
        self.assertNotEqual(c3.get("stage_status"), "ALGORITHM_GATE_FAILED")
        self.assertEqual(len(arch), 1)

    def test_validation_result_identity_requires_manifest_and_hash(self):
        st = self._mk_state()
        cand = self._cand("C545", status="stage30_running")
        cand["candidate_sha"] = "d" * 40
        st["candidates"]["C545"] = cand
        L._expected_experiment_identity = lambda sha, stage, variant, seeds: (
            {"identity_hash": "ident-ok"}, {"manifest_sha256": "man-ok"})
        res_dir = self.life / "validation" / "C545" / "30ep"
        res_dir.mkdir(parents=True, exist_ok=True)
        good = {"ok": True, "candidate_sha": "d" * 40, "stage": "30ep", "variant": "H6-AR",
                "seeds": [0], "manifest_sha256": "man-ok",
                "experiment_identity_hash": "ident-ok"}
        (res_dir / "result.json").write_text(json.dumps(good), encoding="utf-8")
        self.assertEqual(L._attached_exit_rc(cand, "30ep"), (0, "verified_validation_artifact"))
        bad = dict(good)
        bad["experiment_identity_hash"] = "wrong"
        (res_dir / "result.json").write_text(json.dumps(bad), encoding="utf-8")
        self.assertEqual(L._attached_exit_rc(cand, "30ep")[0], -1)
        bad2 = dict(good)
        bad2["manifest_sha256"] = "wrong"
        (res_dir / "result.json").write_text(json.dumps(bad2), encoding="utf-8")
        self.assertEqual(L._attached_exit_rc(cand, "30ep")[0], -1)
        bad3 = dict(good)
        bad3["candidate_sha"] = "e" * 40
        (res_dir / "result.json").write_text(json.dumps(bad3), encoding="utf-8")
        self.assertEqual(L._attached_exit_rc(cand, "30ep")[0], -1)

    def test_timeout_cancel_unconfirmed_quarantines_keeps_active(self):
        p, pid, start = self._spawn_sleep(30)
        st = self._mk_state()
        c = self._cand("C550", status="stage10_running")
        st["candidates"]["C550"] = c
        st["lanes"]["A"]["current_candidate"] = "C550"
        eid = "EXP-C550-10ep-1-unconfirmed"
        st["experiments"][eid] = {
            "experiment_id": eid, "lane_id": "A", "candidate_id": "C550",
            "candidate_sha": c["candidate_sha"], "stage": "10ep",
            "state": "PROCESS_STARTED", "pid": pid, "pgid": pid,
            "process_start_epoch": start, "deadline_epoch": time.time() - 1}
        c["active_experiment_id"] = eid
        st["lanes"]["A"]["active_experiment_ids"] = [eid]
        called = []
        releases = []

        class SpySched:
            def release(self, **kw):
                releases.append(kw)

        L._resource_scheduler = lambda: SpySched()
        L._finish_stage10_experiment = lambda *a, **k: called.append(1)
        # supervisor has no Popen handle/pid knowledge -> cancel cannot confirm -> False
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._poll_experiments(st)
        rec = st["experiments"][eid]
        self.assertEqual(rec["state"], "QUARANTINED")
        self.assertEqual(rec["quarantine_reason"], "timeout_cancel_unconfirmed")
        self.assertFalse(rec["timeout_confirmed_dead"])
        self.assertEqual(c["status"], "experiment_quarantined")
        self.assertEqual(c.get("active_experiment_id"), eid)
        self.assertEqual(st["lanes"]["A"]["active_experiment_ids"], [eid])
        self.assertEqual(called, [])
        self.assertEqual(releases, [])
        self.assertTrue(ES.pid_alive(pid))

    def test_stop_cancel_unconfirmed_quarantines_keeps_active(self):
        p, pid, start = self._spawn_sleep(30)
        st = self._mk_state()
        c = self._cand("C551", status="stage10_running")
        st["candidates"]["C551"] = c
        eid = "EXP-C551-10ep-1-stop-unconfirmed"
        st["experiments"][eid] = {
            "experiment_id": eid, "lane_id": "A", "candidate_id": "C551",
            "candidate_sha": c["candidate_sha"], "stage": "10ep",
            "state": "PROCESS_STARTED", "pid": pid, "pgid": pid,
            "process_start_epoch": None,  # identity unverifiable -> cancel must fail closed
            "deadline_epoch": time.time() + 100}
        c["active_experiment_id"] = eid
        st["lanes"]["A"]["active_experiment_ids"] = [eid]
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        sup._pids[eid] = pid
        L._SUPERVISOR = sup
        L._cancel_active_experiments_for_stop(st)
        rec = st["experiments"][eid]
        self.assertEqual(rec["state"], "QUARANTINED")
        self.assertEqual(rec["quarantine_reason"], "stop_cancel_unconfirmed")
        self.assertFalse(rec["cancel_confirmed_dead"])
        self.assertEqual(c["status"], "experiment_quarantined")
        self.assertEqual(c.get("active_experiment_id"), eid)
        self.assertEqual(st["lanes"]["A"]["active_experiment_ids"], [eid])
        self.assertTrue(ES.pid_alive(pid))

    def test_pid_identity_reuse_fenced_on_attach_and_cancel(self):
        p, pid, start = self._spawn_sleep(30)
        wrong_start = (start or 0.0) + 1000.0
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        res = sup.attach({"experiment_id": "E_WRONG", "pid": pid,
                          "process_start_epoch": wrong_start})
        self.assertFalse(res["ok"])
        self.assertIn("alive_mismatch", res["reason"])
        sup._pids["E_WRONG"] = pid
        self.assertTrue(sup.cancel("E_WRONG", grace=1.0, expected_start_epoch=wrong_start))
        self.assertTrue(ES.pid_alive(pid), "reused/unrelated pid must never be killed")

        st = self._mk_state()
        c = self._cand("C552", status="stage10_running")
        st["candidates"]["C552"] = c
        eid = "EXP-C552-10ep-1-reuse"
        st["experiments"][eid] = {
            "experiment_id": eid, "lane_id": "A", "candidate_id": "C552",
            "candidate_sha": c["candidate_sha"], "stage": "10ep",
            "state": "PROCESS_STARTED", "pid": pid, "pgid": pid,
            "process_start_epoch": wrong_start, "deadline_epoch": time.time() + 100}
        c["active_experiment_id"] = eid
        called = []

        def fake_finish(state, cand, exp_rec, rc, timed_out=False):
            called.append((exp_rec["experiment_id"], rc))
            cand["status"] = "stage10_verify_retry"
            exp_rec["state"] = "INFRA_RETRYING"
            return exp_rec

        L._finish_stage10_experiment = fake_finish
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st)
        rec = st["experiments"][eid]
        self.assertTrue(rec.get("pid_reused_detected"))
        self.assertNotEqual(rec.get("state"), "RUNNING")
        self.assertNotIn("reattached_utc", rec)
        self.assertEqual(called[-1], (eid, -1))
        self.assertTrue(ES.pid_alive(pid), "reconcile must not kill unrelated live pid")

        # correct identity still attaches and cancel kills the real process
        st2 = self._mk_state()
        c2 = self._cand("C553", status="stage10_running")
        st2["candidates"]["C553"] = c2
        eid2 = "EXP-C553-10ep-1-match"
        st2["experiments"][eid2] = {
            "experiment_id": eid2, "lane_id": "A", "candidate_id": "C553",
            "candidate_sha": c2["candidate_sha"], "stage": "10ep",
            "state": "PROCESS_STARTED", "pid": pid, "pgid": pid,
            "process_start_epoch": start, "deadline_epoch": time.time() + 100}
        c2["active_experiment_id"] = eid2
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st2)
        self.assertEqual(st2["experiments"][eid2]["state"], "RUNNING")
        self.assertIn("reattached_utc", st2["experiments"][eid2])
        self.assertTrue(L._SUPERVISOR.cancel(eid2, grace=2.0, expected_start_epoch=start))
        self.assertFalse(ES.pid_alive(pid))

    def test_spawn_crash_window_intent_and_fact_recovery(self):
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: [
            sys.executable, "-c", "import time; time.sleep(5)"]
        st = self._mk_state()
        c = self._cand("C560", status="stage10_running")
        st["candidates"]["C560"] = c
        st["lanes"]["A"]["current_candidate"] = "C560"
        calls = {"n": 0, "hit": False}
        orig_save = L.save_state

        def crash_after_spawn_save(state):
            calls["n"] += 1
            for _r in (state.get("experiments") or {}).values():
                if _r.get("state") == "PROCESS_STARTED" and _r.get("pid"):
                    calls["hit"] = True
                    raise RuntimeError("simulated crash after spawn before state commit")
            return orig_save(state)

        L.save_state = crash_after_spawn_save
        try:
            with self.assertRaises(RuntimeError):
                L._start_experiment(st, c, "10ep", policy_hint="v3_strict", attempt=1)
        finally:
            L.save_state = orig_save
        self.assertTrue(calls["hit"], "crash must trigger on post-spawn state save")
        disk = json.loads(L.STATE_PATH.read_text(encoding="utf-8"))
        eids = list((disk.get("experiments") or {}).keys())
        self.assertEqual(len(eids), 1)
        eid = eids[0]
        drec = disk["experiments"][eid]
        self.assertIn(drec["state"], ("CREATED", "RESOURCE_GRANTED"))
        self.assertIsNone(drec.get("pid"))
        self.assertEqual(disk["candidates"]["C560"].get("active_experiment_id"), eid)
        fact_p = self.life / "experiments" / (eid + ".handle.json")
        fact = json.loads(fact_p.read_text(encoding="utf-8"))
        self.assertEqual(fact["state"], "PROCESS_STARTED")
        self.assertTrue(fact.get("pid"))
        self.assertIsNotNone(fact.get("process_start_epoch"))
        self.assertTrue(ES.pid_alive(fact["pid"]))

        # simulated restart: adopt pid from fact, attach, no duplicate launch
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        st2 = json.loads(L.STATE_PATH.read_text(encoding="utf-8"))
        L._reconcile_experiment_handles(st2)
        rec2 = st2["experiments"][eid]
        self.assertEqual(rec2["pid"], fact["pid"])
        self.assertEqual(rec2["state"], "RUNNING")
        self.assertIn("reattached_utc", rec2)
        self.assertEqual(len(st2["experiments"]), 1)
        self.assertTrue(ES.pid_alive(fact["pid"]))
        self.assertTrue(L._SUPERVISOR.cancel(eid, grace=2.0,
                                            expected_start_epoch=rec2["process_start_epoch"]))
        self.assertFalse(ES.pid_alive(fact["pid"]))

    def test_spawn_crash_window_spawning_fact_and_orphan_adoption(self):
        # (a) durable intent + SPAWNING fact without pid -> QUARANTINED, no restart
        st = self._mk_state()
        c = self._cand("C561", status="stage10_running")
        st["candidates"]["C561"] = c
        eid = "EXP-C561-10ep-1-spawning"
        st["experiments"][eid] = {
            "experiment_id": eid, "lane_id": "A", "candidate_id": "C561",
            "candidate_sha": c["candidate_sha"], "stage": "10ep",
            "state": "CREATED", "pid": None, "process_start_epoch": None,
            "deadline_epoch": time.time() + 100}
        c["active_experiment_id"] = eid
        st["lanes"]["A"]["active_experiment_ids"] = [eid]
        (self.life / "experiments").mkdir(parents=True, exist_ok=True)
        fp = self.life / "experiments" / (eid + ".handle.json")
        fp.write_text(json.dumps({
            "experiment_id": eid, "state": "SPAWNING", "pid": None, "pgid": None,
            "process_start_epoch": None, "candidate_id": "C561", "stage": "10ep"}),
            encoding="utf-8")
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st)
        self.assertEqual(st["experiments"][eid]["state"], "QUARANTINED")
        self.assertEqual(st["experiments"][eid]["quarantine_reason"],
                         "spawn_state_unknown_fact_spawning")
        self.assertEqual(c["status"], "experiment_quarantined")
        self.assertEqual(c.get("active_experiment_id"), eid)
        self.assertEqual(st["lanes"]["A"]["active_experiment_ids"], [eid])
        fp.unlink()

        # (b) orphan fact (live pid, Handle never reached state) -> adopted + attached
        p, pid, start = self._spawn_sleep(30)
        st2 = self._mk_state()
        c2 = self._cand("C562", status="stage10_running")
        st2["candidates"]["C562"] = c2
        eid2 = "EXP-C562-10ep-1-orphan"
        fact2 = {
            "experiment_id": eid2, "state": "PROCESS_STARTED", "pid": pid, "pgid": pid,
            "process_start_epoch": start, "candidate_id": "C562", "lane_id": "A",
            "candidate_sha": c2["candidate_sha"], "stage": "10ep", "attempt": 1,
            "deadline_epoch": time.time() + 100, "log_path": str(self.life / "x.log")}
        (self.life / "experiments" / (eid2 + ".handle.json")).write_text(
            json.dumps(fact2), encoding="utf-8")
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st2)
        self.assertIn(eid2, st2["experiments"])
        self.assertEqual(st2["experiments"][eid2]["state"], "RUNNING")
        self.assertEqual(c2.get("active_experiment_id"), eid2)
        self.assertIn(eid2, st2["lanes"]["A"]["active_experiment_ids"])
        self.assertEqual(len(st2["experiments"]), 1)
        self.assertTrue(ES.pid_alive(pid))
        self.assertTrue(L._SUPERVISOR.cancel(eid2, grace=2.0, expected_start_epoch=start))
        self.assertFalse(ES.pid_alive(pid))


    # ------------------------------------------------------------------
    # Stage 1C-R2: Windows 64-bit handle, own-Popen identity, tree enum
    # status, POSIX EPERM, fact write fail-closed (R11-R17)
    # ------------------------------------------------------------------
    def test_r11_windows_64bit_process_identity_api(self):
        import ctypes
        from ctypes import wintypes
        self.assertEqual(ctypes.sizeof(ctypes.c_void_p), 8,
                         "test must run on 64-bit Python/Windows")
        k32 = ES._win_kernel32()
        self.assertEqual(k32.OpenProcess.restype, wintypes.HANDLE)
        self.assertEqual(k32.GetProcessTimes.restype, wintypes.BOOL)
        self.assertEqual(k32.CloseHandle.restype, wintypes.BOOL)
        self.assertEqual(k32.OpenProcess.argtypes[0], wintypes.DWORD)
        self.assertEqual(k32.OpenProcess.argtypes[2], wintypes.DWORD)
        me = os.getpid()
        s1 = ES.process_start_epoch(me)
        s2 = ES.process_start_epoch(me)
        self.assertIsNotNone(s1)
        self.assertAlmostEqual(s1, s2, places=2)
        self.assertEqual(ES.pid_identity_state(me, s1), "alive_match")
        self.assertEqual(ES.pid_identity_state(me, s1 + 1000.0), "alive_mismatch")
        self.assertEqual(ES.pid_identity_state(me, None), "unknown")
        p, pid, start = self._spawn_sleep(10)
        self.assertIsNotNone(start)
        import psutil
        self.assertAlmostEqual(start, psutil.Process(pid).create_time(), delta=1.5)
        self.assertEqual(ES.pid_identity_state(pid, start), "alive_match")
        self.assertEqual(ES.pid_identity_state(pid, start + 1000.0), "alive_mismatch")
        bad = ES.pid_probe(99999999)
        self.assertFalse(bad["alive"])
        self.assertEqual(ES.pid_identity_state(99999999, start), "dead")
        p2 = subprocess.Popen([sys.executable, "-c", "pass"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        s_child = ES.process_start_epoch(p2.pid)
        p2.wait(timeout=10)
        self.assertIn(ES.pid_identity_state(p2.pid, s_child), ("dead", "alive_mismatch"))
        # identity read failure must be classified unknown, never dead
        orig_probe = ES.pid_probe
        orig_start_fn = ES.process_start_epoch
        try:
            ES.pid_probe = lambda pid: {"alive": True, "start_epoch": None,
                                        "reason": "identity_unavailable"}
            ES.process_start_epoch = lambda pid: None
            self.assertEqual(ES.pid_identity_state(me, s1), "unknown")
            ES.pid_probe = lambda pid: {"alive": None, "start_epoch": None,
                                        "reason": "access_denied"}
            self.assertEqual(ES.pid_identity_state(me, s1), "unknown")
            self.assertFalse(ES.pid_alive(me))
        finally:
            ES.pid_probe = orig_probe
            ES.process_start_epoch = orig_start_fn

    def test_r12_popen_owned_cancel_identity_and_pid_reuse(self):
        short = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.5)"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._procs_to_kill.append(short)
        short_start = ES.process_start_epoch(short.pid)
        self.assertIsNotNone(short_start)
        short.wait(timeout=10)
        p_unrelated, upid, ustart = self._spawn_sleep(30)
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        eid = "E_REUSE_OWN"
        sup._procs[eid] = short
        sup._pids[eid] = upid  # simulate OS reusing the exited child's PID
        sup._starts[eid] = short_start
        self.assertTrue(sup.cancel(eid, grace=1.0))
        self.assertTrue(ES.pid_alive(upid), "unrelated process must survive reuse")
        # Popen handle alive but stored identity mismatch -> no kill, fail closed
        p1, pid1, start1 = self._spawn_sleep(30)
        sup2 = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        eid2 = "E_OWN_MISMATCH"
        sup2._procs[eid2] = p1
        sup2._pids[eid2] = pid1
        sup2._starts[eid2] = (start1 or 0.0) + 1000.0
        self.assertFalse(sup2.cancel(eid2, grace=1.0))
        self.assertTrue(ES.pid_alive(pid1), "identity mismatch must not kill")
        # real own child with matching identity is killed and confirmed dead
        sup3 = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        rec = sup3.start({"experiment_id": "E_OWN_OK",
                          "cmd": [sys.executable, "-c", "import time; time.sleep(30)"],
                          "cwd": str(self.root), "log_path": str(self.life / "own_ok.log")})
        self.assertTrue(sup3.cancel("E_OWN_OK", grace=2.0))
        self.assertFalse(ES.pid_alive(rec["pid"]))

    def test_r13_tree_enumeration_incomplete_or_unavailable_fail_closed(self):
        class _AccessDenied(Exception):
            pass

        class _NoSuchProcess(Exception):
            pass

        class _FakeProc:
            pid = 424242

            def children(self, recursive=True):
                raise _AccessDenied("denied")

        class _FakePs:
            AccessDenied = _AccessDenied
            NoSuchProcess = _NoSuchProcess

            @staticmethod
            def Process(pid):
                return _FakeProc()

        orig = ES._psutil_mod
        dead_pid = 99999999
        ES._psutil_mod = lambda: _FakePs
        try:
            cap = ES._capture_descendants(424242)
            self.assertEqual(cap["status"], ES.TREE_ENUM_INCOMPLETE)
            self.assertEqual(cap["descendants"], [])
            self.assertTrue(ES._tree_alive(dead_pid, None, cap),
                            "INCOMPLETE enumeration must not be treated as empty tree")
        finally:
            ES._psutil_mod = orig
        ES._psutil_mod = lambda: None
        try:
            cap2 = ES._capture_descendants(424242)
            self.assertEqual(cap2["status"], ES.TREE_ENUM_UNAVAILABLE)
            self.assertTrue(ES._tree_alive(dead_pid, None, cap2))
        finally:
            ES._psutil_mod = orig
        cap_ok = {"status": ES.TREE_ENUM_SUCCESS, "descendants": [], "reason": ""}
        self.assertFalse(ES._tree_alive(dead_pid, None, cap_ok))

    def test_r14_posix_group_probe_eperm_fails_closed(self):
        import errno

        def eperm(pgid, sig):
            raise PermissionError(errno.EPERM, "Operation not permitted")

        def esrch(pgid, sig):
            raise ProcessLookupError(errno.ESRCH, "No such process")

        def ok(pgid, sig):
            return None

        self.assertIsNone(ES._group_alive(123, killpg_fn=eperm))
        self.assertFalse(ES._group_alive(123, killpg_fn=esrch))
        self.assertTrue(ES._group_alive(123, killpg_fn=ok))
        cap_ok = {"status": ES.TREE_ENUM_SUCCESS, "descendants": [], "reason": ""}
        self.assertTrue(ES._tree_alive(99999999, None, cap_ok, group_probe=lambda pgid: None))
        self.assertTrue(ES._tree_alive(99999999, None, cap_ok, group_probe=lambda pgid: True))
        self.assertFalse(ES._tree_alive(99999999, None, cap_ok, group_probe=lambda pgid: False))

    def test_r15_spawning_fact_write_failure_prevents_popen(self):
        marker = self.root / "r15_marker.txt"
        code = ("import pathlib,sys,time; "
                "pathlib.Path(sys.argv[1]).write_text('spawned'); time.sleep(3)")
        cmd = [sys.executable, "-c", code, str(marker)]
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)

        def fail(rec):
            raise ES.FactWriteError("simulated disk full", phase="spawning")

        sup._write_fact = fail
        with self.assertRaises(ES.FactWriteError) as cm:
            sup.start({"experiment_id": "E_R15", "cmd": cmd, "cwd": str(self.root),
                       "log_path": str(self.life / "r15.log"),
                       "intent": {"candidate_id": "C570"}})
        self.assertEqual(cm.exception.phase, "spawning")
        time.sleep(0.5)
        self.assertFalse(marker.exists(), "Popen must not run when SPAWNING fact fails")
        self.assertEqual(sup._procs, {})
        self.assertFalse((self.life / "experiments" / "E_R15.handle.json").exists())
        # lifecycle path: SPAWNING fact failure -> PROCESS_LOST, no child
        L._SUPERVISOR = sup
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: cmd
        st = self._mk_state()
        c = self._cand("C570", status="stage10_running")
        st["candidates"]["C570"] = c
        st["lanes"]["A"]["current_candidate"] = "C570"
        rec = L._start_experiment(st, c, "10ep", policy_hint="v3_strict", attempt=1)
        self.assertEqual(rec["state"], "PROCESS_LOST")
        self.assertIsNone(rec.get("pid"))
        time.sleep(0.4)
        self.assertFalse(marker.exists())

    def test_r16_process_started_fact_write_failure_controlled_abort(self):
        marker = self.root / "r16_marker.txt"
        code = ("import pathlib,sys,time; "
                "pathlib.Path(sys.argv[1]).write_text('spawned'); time.sleep(30)")
        cmd = [sys.executable, "-c", code, str(marker)]
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        orig = sup._write_fact
        calls = {"n": 0}

        def flaky(rec):
            calls["n"] += 1
            if calls["n"] == 1:
                return orig(rec)
            raise ES.FactWriteError("simulated PROCESS_STARTED fact failure")

        sup._write_fact = flaky
        with self.assertRaises(ES.FactWriteError) as cm:
            sup.start({"experiment_id": "E_R16", "cmd": cmd, "cwd": str(self.root),
                       "log_path": str(self.life / "r16.log"),
                       "intent": {"candidate_id": "C571"}})
        exc = cm.exception
        self.assertEqual(exc.phase, "process_started")
        self.assertTrue(exc.pid)
        self.assertIsNotNone(exc.process_start_epoch)
        self.assertTrue(exc.confirmed_dead,
                        "spawned child must be terminated after PROCESS_STARTED fact failure")
        self.assertFalse(ES.pid_alive(exc.pid))
        fact = json.loads((self.life / "experiments" / "E_R16.handle.json").read_text(encoding="utf-8"))
        self.assertEqual(fact["state"], "SPAWNING")
        # lifecycle: unconfirmed termination -> QUARANTINED with identity retained
        class _BadSup:
            def start(self, spec):
                raise ES.FactWriteError("simulated fact failure", pid=424242,
                                        process_start_epoch=123456.0,
                                        confirmed_dead=False, phase="process_started")

        L._SUPERVISOR = _BadSup()
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: [sys.executable, "-c", "pass"]
        st = self._mk_state()
        c = self._cand("C571", status="stage10_running")
        st["candidates"]["C571"] = c
        st["lanes"]["A"]["current_candidate"] = "C571"
        rec = L._start_experiment(st, c, "10ep", policy_hint="v3_strict", attempt=1)
        self.assertEqual(rec["state"], "QUARANTINED")
        self.assertEqual(rec["quarantine_reason"], "fact_write_failed_process_unconfirmed")
        self.assertEqual(rec["pid"], 424242)
        self.assertEqual(rec["process_start_epoch"], 123456.0)
        self.assertEqual(c["status"], "experiment_quarantined")
        self.assertEqual(c.get("active_experiment_id"), rec["experiment_id"])

    def test_r17_fact_atomic_replace_and_fsync_failure_fail_closed(self):
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        rec = {"experiment_id": "E_R17", "state": "SPAWNING"}
        p = self.life / "experiments" / "E_R17.handle.json"
        orig_durable = ES._durable_replace

        def bad_replace(src, dst):
            raise OSError("simulated replace failure")

        ES._durable_replace = bad_replace
        try:
            with self.assertRaises(ES.FactWriteError):
                sup._write_fact(rec)
        finally:
            ES._durable_replace = orig_durable
        self.assertFalse(p.exists())
        self.assertEqual([x.name for x in (self.life / "experiments").iterdir()
                          if ".tmp." in x.name], [])
        orig_fsync = os.fsync

        def bad_fsync(fd):
            raise OSError("simulated fsync failure")

        os.fsync = bad_fsync
        try:
            with self.assertRaises(ES.FactWriteError):
                sup._write_fact(rec)
        finally:
            os.fsync = orig_fsync
        self.assertFalse(p.exists())
        self.assertEqual([x.name for x in (self.life / "experiments").iterdir()
                          if ".tmp." in x.name], [])
        marker = self.root / "r17_marker.txt"
        code = ("import pathlib,sys,time; "
                "pathlib.Path(sys.argv[1]).write_text('spawned'); time.sleep(2)")
        os.fsync = bad_fsync
        try:
            with self.assertRaises(ES.FactWriteError) as cm:
                sup.start({"experiment_id": "E_R17_START",
                           "cmd": [sys.executable, "-c", code, str(marker)],
                           "cwd": str(self.root),
                           "log_path": str(self.life / "r17.log")})
        finally:
            os.fsync = orig_fsync
        self.assertEqual(cm.exception.phase, "spawning")
        time.sleep(0.4)
        self.assertFalse(marker.exists())
        # recovery protocol fail-closed: intent with no pid and no fact
        st = self._mk_state()
        c = self._cand("C572", status="stage10_running")
        st["candidates"]["C572"] = c
        eid = "EXP-C572-10ep-1-nofact"
        st["experiments"][eid] = {
            "experiment_id": eid, "lane_id": "A", "candidate_id": "C572",
            "candidate_sha": c["candidate_sha"], "stage": "10ep",
            "state": "RESOURCE_GRANTED", "pid": None, "process_start_epoch": None,
            "deadline_epoch": time.time() + 100}
        c["active_experiment_id"] = eid
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        L._reconcile_experiment_handles(st)
        self.assertEqual(st["experiments"][eid]["state"], "QUARANTINED")
        self.assertEqual(st["experiments"][eid]["quarantine_reason"], "missing_pid_and_fact")
        self.assertEqual(c["status"], "experiment_quarantined")


    # ------------------------------------------------------------------
    # Stage 1C-R3: fact durability, containment, structured kill (R18-R28)
    # ------------------------------------------------------------------
    def test_r18_posix_dir_fsync_failure_and_windows_semantics(self):
        # strict POSIX dir fsync: open/fsync/close errors propagate
        with self.assertRaises(OSError):
            ES._fsync_dir_posix(self.life, open_fn=lambda *a: (_ for _ in ()).throw(OSError("open")))
        def bad_ff(fd):
            raise OSError("fsync failed")
        with self.assertRaises(OSError):
            ES._fsync_dir_posix(self.life, fsync_fn=bad_ff)
        closed = []
        ES._fsync_dir_posix(self.life, fsync_fn=lambda fd: None,
                            open_fn=lambda *a: 77,
                            close_fn=lambda fd: closed.append(fd))
        self.assertEqual(closed, [77])
        with self.assertRaises(OSError):
            ES._fsync_dir_posix(self.life, open_fn=lambda *a: 77,
                                fsync_fn=lambda fd: None,
                                close_fn=lambda fd: (_ for _ in ()).throw(OSError("close")))
        # Windows explicit semantics: write-through replace, not full POSIX dir fsync
        win_sem = ES._sync_parent_dir(self.life, platform_name="windows")
        self.assertFalse(win_sem["full_dir_fsync"])
        self.assertIn("WRITE_THROUGH", win_sem["replace_semantics"])
        # simulated dir fsync failure in _write_fact -> FactWriteError, SPAWNING blocks Popen
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        marker = self.root / "r18_marker.txt"
        code = "import pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text('x'); time.sleep(2)"
        orig_spd = ES._sync_parent_dir

        def bad_dir(path, platform_name=None):
            raise OSError("simulated POSIX directory fsync failure")

        ES._sync_parent_dir = bad_dir
        try:
            with self.assertRaises(ES.FactWriteError):
                sup._write_fact({"experiment_id": "E_R18_FACT", "state": "SPAWNING"})
            with self.assertRaises(ES.FactWriteError):
                sup.start({"experiment_id": "E_R18_START",
                           "cmd": [sys.executable, "-c", code, str(marker)],
                           "cwd": str(self.root), "log_path": str(self.life / "r18.log")})
        finally:
            ES._sync_parent_dir = orig_spd
        time.sleep(0.4)
        self.assertFalse(marker.exists())
        # real Windows write-through path succeeds and records semantics
        sup._write_fact({"experiment_id": "E_R18_REAL", "state": "SPAWNING"})
        self.assertTrue((self.life / "experiments" / "E_R18_REAL.handle.json").is_file())
        self.assertIsNotNone(sup.last_fact_durability)
        # temp cleanup failure still raises FactWriteError
        class _FakePath:
            def __init__(self, name): self.name = name
            def __str__(self): return self.name
            def __repr__(self): return self.name
        # target already exists: update failure leaves old target untouched
        p_target = self.life / "experiments" / "E_R18_EXIST.handle.json"
        p_target.write_text('{"state":"OLD"}\n', encoding="utf-8")
        orig_dr = ES._durable_replace
        ES._durable_replace = lambda t, p: (_ for _ in ()).throw(OSError("replace fail"))
        try:
            with self.assertRaises(ES.FactWriteError):
                sup._write_fact({"experiment_id": "E_R18_EXIST", "state": "NEW"})
        finally:
            ES._durable_replace = orig_dr
        self.assertEqual(json.loads(p_target.read_text(encoding="utf-8"))["state"], "OLD")

    def _spawn_root_exit_child_stay(self, marker, child_seconds=20):
        code = ("import subprocess,sys,pathlib,time; "
                "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(%d)']); "
                "pathlib.Path(sys.argv[1]).write_text(str(p.pid)); "
                "time.sleep(0.4)" % int(child_seconds))
        return [sys.executable, "-c", code, str(marker)]

    def test_r19_main_pid_exits_child_survives_no_tree_death(self):
        marker = self.root / "r19_child.pid"
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        rec = sup.start({"experiment_id": "E_R19",
                         "cmd": self._spawn_root_exit_child_stay(marker),
                         "cwd": str(self.root), "log_path": str(self.life / "r19.log")})
        cont = rec["containment"]
        deadline = time.time() + 5
        child_pid = None
        while time.time() < deadline:
            if marker.is_file():
                try:
                    child_pid = int(marker.read_text().strip())
                except Exception:
                    child_pid = None
            proc = sup._procs["E_R19"]
            if child_pid and proc.poll() is not None:
                break
            time.sleep(0.05)
        self.assertIsNotNone(child_pid)
        self.assertIsNotNone(proc.poll(), "root process should have exited")
        self.assertTrue(ES.pid_alive(child_pid), "child process should still be running")
        cs = sup.containment_state("E_R19", cont)
        self.assertEqual(cs["state"], "ALIVE", "containment must report tree alive")
        self.assertFalse(bool(sup._tree_dead_status("E_R19", cont, rec["pid"], rec["process_start_epoch"])))
        kr = sup.cancel("E_R19", grace=2.0, containment=cont)
        self.assertTrue(bool(kr), "cancel must confirm whole tree dead")
        self.assertFalse(ES.pid_alive(child_pid), "child must be killed with containment")

    def test_r20_main_pid_exits_process_group_still_exists(self):
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        cont = {"type": "posix_session", "pgid": 424242, "sid": 424242}
        orig_q = CT_QUERY = __import__("containment").query_containment_state
        mod = __import__("containment")
        try:
            mod.query_containment_state = lambda c, **kw: {"state": "ALIVE", "reason": "signal0_ok"}
            # even with root dead (pid 99999999), group ALIVE -> not dead, attachable, not released
            status = sup._tree_dead_status("E_PG", cont, 99999999, None)
            self.assertFalse(bool(status))
            dec = sup.reconcile_process_state({"experiment_id": "E_PG", "containment": cont,
                                               "pid": 99999999, "process_start_epoch": None})
            self.assertEqual(dec["action"], "attach")
            mod.query_containment_state = lambda c, **kw: {"state": "GONE", "reason": "esrch"}
            self.assertTrue(sup._tree_dead_status("E_PG", cont, 99999999, None))
            mod.query_containment_state = lambda c, **kw: {"state": "UNKNOWN", "reason": "eperm"}
            self.assertIsNone(sup._tree_dead_status("E_PG", cont, 99999999, None))
        finally:
            mod.query_containment_state = orig_q

    def test_r21_windows_job_object_live_child_active_processes(self):
        import containment as CMod
        if os.name != "nt":
            self.skipTest("Windows Job Object specific")
        job = CMod.WindowsJobContainment.create("Local\\R21Test_%s" % time.time_ns())
        try:
            rec = None
            sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
            # use supervisor job handle directly via sup.start and keep reference
            r = sup.start({"experiment_id": "E_R21",
                           "cmd": self._spawn_root_exit_child_stay(self.root / "r21.pid"),
                           "cwd": str(self.root), "log_path": str(self.life / "r21.log")})
            time.sleep(0.8)
            cs = sup.containment_state("E_R21", r["containment"])
            self.assertEqual(cs["state"], "ALIVE")
            self.assertGreaterEqual(int(cs.get("active_processes") or 0), 1)
            # R26-style: second supervisor opens by containment identity and attaches
            sup2 = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
            att = sup2.attach(r)
            self.assertTrue(att.get("ok"))
            kr = sup2.cancel("E_R21", grace=2.0, containment=r["containment"])
            self.assertTrue(bool(kr))
            cs_after = sup2.containment_state("E_R21", r["containment"])
            self.assertIn(cs_after.get("state"), ("EMPTY", "GONE"))
        finally:
            job.close()

    def test_r22_job_object_create_or_assign_failure_blocks_uncontained(self):
        marker = self.root / "r22_marker.txt"
        cmd = [sys.executable, "-c",
               "import pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text('x'); time.sleep(5)",
               str(marker)]
        if os.name != "nt":
            self.skipTest("Windows Job Object specific")
        import containment as CMod
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        orig_create = CMod.WindowsJobContainment.create

        def bad_create(name, kill_on_close=True):
            raise CMod.ContainmentError("simulated job create failure")

        CMod.WindowsJobContainment.create = bad_create
        try:
            with self.assertRaises(ES.ContainmentError):
                sup.start({"experiment_id": "E_R22A", "cmd": cmd, "cwd": str(self.root),
                           "log_path": str(self.life / "r22a.log")})
        finally:
            CMod.WindowsJobContainment.create = orig_create
        time.sleep(0.4)
        self.assertFalse(marker.exists(), "job create failure must prevent Popen")

        orig_assign = CMod.WindowsJobContainment.assign

        def bad_assign(self, h):
            raise CMod.ContainmentError("simulated job assign failure")

        CMod.WindowsJobContainment.assign = bad_assign
        try:
            with self.assertRaises(ES.ContainmentError) as cm:
                sup.start({"experiment_id": "E_R22B", "cmd": cmd, "cwd": str(self.root),
                           "log_path": str(self.life / "r22b.log")})
            self.assertTrue(cm.exception.confirmed_dead)
            self.assertTrue(cm.exception.pid)
            self.assertFalse(ES.pid_alive(cm.exception.pid))
        finally:
            CMod.WindowsJobContainment.assign = orig_assign
        # lifecycle: unconfirmed containment failure -> QUARANTINED
        class _BadContSup:
            def start(self, spec):
                raise ES.ContainmentError("unconfirmed assign", pid=987654,
                                          process_start_epoch=123.0, confirmed_dead=False)

        L._SUPERVISOR = _BadContSup()
        L._expected_experiment_identity = lambda *a, **k: ({}, {})
        L._experiment_command = lambda cand, stage, policy_hint=None: cmd
        st = self._mk_state()
        c = self._cand("C580", status="stage10_running")
        st["candidates"]["C580"] = c
        st["lanes"]["A"]["current_candidate"] = "C580"
        rec = L._start_experiment(st, c, "10ep", policy_hint="v3_strict", attempt=1)
        self.assertEqual(rec["state"], "QUARANTINED")
        self.assertEqual(rec["pid"], 987654)
        self.assertEqual(c["status"], "experiment_quarantined")

    def test_r23_job_object_query_failure_quarantines_and_keeps_resource(self):
        p, pid, start = self._spawn_sleep(30)
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        rec = sup.start({"experiment_id": "E_R23",
                         "cmd": [sys.executable, "-c", "import time; time.sleep(30)"],
                         "cwd": str(self.root), "log_path": str(self.life / "r23.log")})
        cont = rec["containment"]
        orig_q = sup.containment_state
        sup.containment_state = lambda eid, containment=None: {"state": "UNKNOWN", "reason": "injected_query_failure"}
        try:
            kr = sup.cancel("E_R23", grace=1.0, containment=cont)
            self.assertFalse(bool(kr))
            self.assertTrue(kr.unknown)
            self.assertTrue(ES.pid_alive(rec["pid"]), "unknown containment must not signal blindly")
        finally:
            sup.containment_state = orig_q
        # lifecycle _poll_experiments on containment_unknown event -> QUARANTINED, no release
        st = self._mk_state()
        c = self._cand("C581", status="stage10_running")
        st["candidates"]["C581"] = c
        eid = "E_R23_EV"
        st["experiments"][eid] = {
            "experiment_id": eid, "lane_id": "A", "candidate_id": "C581",
            "candidate_sha": c["candidate_sha"], "stage": "10ep", "state": "RUNNING",
            "pid": rec["pid"], "process_start_epoch": rec["process_start_epoch"],
            "containment": cont, "deadline_epoch": time.time() + 100}
        c["active_experiment_id"] = eid
        st["lanes"]["A"]["active_experiment_ids"] = [eid]
        L._SUPERVISOR = sup
        releases = []

        class _S:
            def release(self, **kw): releases.append(kw)

        L._resource_scheduler = lambda: _S()
        L._finish_stage10_experiment = lambda *a, **k: (_ for _ in ()).throw(AssertionError("finish called"))
        sup._events.put({"event": "exited", "experiment_id": eid, "rc": 0,
                         "containment_unknown": True, "attached": True})
        L._poll_experiments(st)
        self.assertEqual(st["experiments"][eid]["state"], "QUARANTINED")
        self.assertEqual(st["experiments"][eid]["quarantine_reason"], "containment_state_unverifiable")
        self.assertEqual(c.get("active_experiment_id"), eid)
        self.assertEqual(releases, [])
        self.assertTrue(ES.pid_alive(rec["pid"]))

    def test_r24_process_started_fact_failure_root_fast_exit_child(self):
        marker = self.root / "r24_child.pid"
        cmd = self._spawn_root_exit_child_stay(marker, child_seconds=20)
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        orig = sup._write_fact
        calls = {"n": 0}

        def flaky(r):
            calls["n"] += 1
            if calls["n"] == 1:
                return orig(r)
            raise ES.FactWriteError("simulated PROCESS_STARTED fact fail")

        sup._write_fact = flaky
        with self.assertRaises(ES.FactWriteError) as cm:
            sup.start({"experiment_id": "E_R24", "cmd": cmd, "cwd": str(self.root),
                       "log_path": str(self.life / "r24.log")})
        exc = cm.exception
        self.assertTrue(exc.confirmed_dead, "must confirm whole containment empty, not just root exit")
        # child pid must also be dead if it was written
        if marker.is_file():
            try:
                cpid = int(marker.read_text().strip())
                self.assertFalse(ES.pid_alive(cpid), "surviving child must be terminated too")
            except ValueError:
                pass

    def test_r25_cancel_request_failure_timeout_and_repeated_cancel(self):
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        rec = sup.start({"experiment_id": "E_R25",
                         "cmd": [sys.executable, "-c", "import time; time.sleep(30)"],
                         "cwd": str(self.root), "log_path": str(self.life / "r25.log")})
        cont = rec["containment"]
        # 1) terminate request fails -> cancel False, structured outcome separates request vs death
        orig_term = sup._terminate_via_containment
        sup._terminate_via_containment = lambda c, force=False: {
            "requested": True, "request_ok": False, "signal_sent": False,
            "method": "TerminateJobObject", "error": "simulated_request_denied"}
        try:
            r1 = sup.cancel("E_R25", grace=0.4, containment=cont)
            self.assertFalse(bool(r1))
            self.assertTrue(r1.requested)
            self.assertFalse(r1.request_ok)
            self.assertFalse(r1.signal_sent)
            self.assertFalse(r1.confirmed_dead)
            self.assertTrue(ES.pid_alive(rec["pid"]))
        finally:
            sup._terminate_via_containment = orig_term
        # 2) timeout with no-op termination -> False and unknown/unconfirmed
        sup._terminate_via_containment = lambda c, force=False: {
            "requested": True, "request_ok": True, "signal_sent": True,
            "method": "no_op", "error": None}
        try:
            r2 = sup.cancel("E_R25", grace=0.3, containment=cont)
            self.assertFalse(bool(r2))
            self.assertTrue(ES.pid_alive(rec["pid"]))
        finally:
            sup._terminate_via_containment = orig_term
        # 3) repeated cancel after previous failure now succeeds, then idempotent on dead job
        r3 = sup.cancel("E_R25", grace=2.0, containment=cont)
        self.assertTrue(bool(r3))
        self.assertFalse(ES.pid_alive(rec["pid"]))
        r4 = sup.cancel("E_R25", grace=1.0, containment=cont)
        self.assertTrue(bool(r4))
        self.assertFalse(r4.requested)
        self.assertEqual(r4.reason, "containment_already_dead")

    def test_r26_controller_restart_containment_identity_recovery(self):
        supA = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        rec = supA.start({"experiment_id": "E_R26",
                          "cmd": self._spawn_root_exit_child_stay(self.root / "r26.pid"),
                          "cwd": str(self.root), "log_path": str(self.life / "r26.log")})
        time.sleep(0.8)  # root exits, child remains in Job Object
        supB = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        dec = supB.reconcile_process_state(rec)
        self.assertEqual(dec["action"], "attach", "containment must survive root exit")
        att = supB.attach(rec)
        self.assertTrue(att.get("ok"))
        self.assertEqual(supB._cont_ids["E_R26"]["job_name"], rec["containment"]["job_name"])
        self.assertTrue(bool(supB.cancel("E_R26", grace=2.0, containment=rec["containment"])))
        # now job is empty -> reconcile reports dead, not attach
        dec2 = supB.reconcile_process_state(rec)
        self.assertEqual(dec2["action"], "dead")

    def test_r27_pid_reuse_old_experiment_cannot_kill_new_process(self):
        p2, pid2, start2 = self._spawn_sleep(30)
        sup = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        rec = sup.start({"experiment_id": "E_R27",
                         "cmd": [sys.executable, "-c", "time.sleep(0.1)"] if False else
                         [sys.executable, "-c", "import time; time.sleep(0.3)"],
                         "cwd": str(self.root), "log_path": str(self.life / "r27.log")})
        cont = rec["containment"]
        time.sleep(0.6)  # old process gone, job EMPTY
        # Handle now points to unrelated new process pid; cancel must only act on old job
        kr = sup.cancel("E_R27", grace=1.0, expected_start_epoch=rec["process_start_epoch"],
                        containment=cont)
        self.assertTrue(bool(kr))
        self.assertTrue(ES.pid_alive(pid2))
        # even if Handle pid replaced with unrelated pid, containment termination never targets it
        sup2 = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        fake_handle_cont = dict(cont)
        cs = sup.containment_state("E_R27", cont)
        if cs and cs.get("state") == "EMPTY":
            pass
        # direct pid path without containment and wrong start
        kr2 = sup2.cancel("E_UNREL", grace=1.0, expected_start_epoch=(start2 or 0) + 5000)
        self.assertFalse(bool(kr2))  # no pid registered and no containment
        kr3 = sup2.cancel("E_UNREL", grace=1.0, expected_start_epoch=start2,
                          containment={"type": "windows_job", "job_name": cont["job_name"]} if os.name == "nt" else None)
        self.assertTrue(ES.pid_alive(pid2))

    def test_r28_unconfirmed_death_never_releases_resources(self):
        p1, pid1, start1 = self._spawn_sleep(30)
        p2, pid2, start2 = self._spawn_sleep(30)
        st = self._mk_state()
        eids = []
        for i, (pid, s) in enumerate(((pid1, None), (pid2, start2))):
            cid = "C59%d" % i
            c = self._cand(cid, status="stage10_running")
            st["candidates"][cid] = c
            eid = "E_R28_%d" % i
            eids.append(eid)
            st["experiments"][eid] = {
                "experiment_id": eid, "lane_id": "A", "candidate_id": cid,
                "candidate_sha": c["candidate_sha"], "stage": "10ep", "state": "PROCESS_STARTED",
                "pid": pid, "pgid": pid, "process_start_epoch": s,
                "deadline_epoch": time.time() - 1}
            c["active_experiment_id"] = eid
            st["lanes"]["A"]["active_experiment_ids"].append(eid)
        releases = []

        class _Sched:
            def release(self, **kw): releases.append(kw)

        L._resource_scheduler = lambda: _Sched()
        L._SUPERVISOR = ES.ExperimentSupervisor(self.life, self.root, cfg=L.C.CFG)
        # pid1 has no start -> identity unverifiable -> cancel False; pid2 known by supervisor? supervisor has no pids -> False
        L._poll_experiments(st)
        self.assertEqual(releases, [])
        for eid in eids:
            self.assertEqual(st["experiments"][eid]["state"], "QUARANTINED")
        # stop path on a fresh unconfirmed handle
        st2 = self._mk_state()
        c2 = self._cand("C595", status="stage10_running")
        st2["candidates"]["C595"] = c2
        eid3 = "E_R28_STOP"
        st2["experiments"][eid3] = {
            "experiment_id": eid3, "lane_id": "A", "candidate_id": "C595",
            "candidate_sha": c2["candidate_sha"], "stage": "10ep", "state": "PROCESS_STARTED",
            "pid": pid1, "pgid": pid1, "process_start_epoch": None,
            "deadline_epoch": time.time() + 100}
        c2["active_experiment_id"] = eid3
        st2["lanes"]["A"]["active_experiment_ids"] = [eid3]
        L._cancel_active_experiments_for_stop(st2)
        self.assertEqual(releases, [])
        self.assertEqual(st2["experiments"][eid3]["state"], "QUARANTINED")
        self.assertEqual(c2.get("active_experiment_id"), eid3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
