#!/usr/bin/env python3
"""Minimal GPU idle/memory/disk queue check tests (no lease service)."""
import copy
import pathlib
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import gpu_check as GC  # noqa: E402
import lifecycle as L  # noqa: E402

G0 = "GPU-aaaaaaaa-0000-0000-0000-000000000000"
G1 = "GPU-bbbbbbbb-0000-0000-0000-000000000000"
G2 = "GPU-cccccccc-0000-0000-0000-000000000000"


def make_run_cmd(gpu_rows=None, apps_rows=None, rc_gpu=0, rc_apps=0):
    def run(cmd, timeout):
        if "--query-gpu=index,uuid,name,memory.used,memory.total,utilization.gpu" in " ".join(cmd):
            if rc_gpu != 0:
                return rc_gpu, "", "simulated nvidia-smi failure"
            lines = ["%d, %s, TestGPU, %s, 11019, %s" % (r[0], r[1], r[2], r[3]) for r in (gpu_rows or [])]
            return 0, "\n".join(lines) + "\n", ""
        if rc_apps != 0:
            return rc_apps, "", "apps query failed"
        if not apps_rows:
            return 0, "No running processes found\n", ""
        lines = ["%d, %s, %d" % (a[0], a[1], a[2]) for a in apps_rows]
        return 0, "\n".join(lines) + "\n", ""
    return run


POL = {
    "enabled": True, "max_running_experiments": 2, "one_experiment_per_gpu": True,
    "gpu_idle_memory_mib_max": 800, "gpu_idle_util_percent_max": 10,
    "min_disk_free_gb": 20, "retry_poll_seconds": 5,
}


class GpuCheckTests(unittest.TestCase):
    def test_1_idle_selection_excludes_busy_memory_util_processes_and_assigned(self):
        # GPU1 mirrors real busy server card (3166 MiB / 97% util); GPU2 low mem/util but has compute pid
        rows = [(0, G0, 10, 1), (1, G1, 3166, 97), (2, G2, 120, 2)]
        apps = [(9999, G2, 120)]
        ev = GC.evaluate_capacity({"experiments": {}}, policy=POL, disk_free_fn=lambda p: 200,
                                  run_cmd=make_run_cmd(rows, apps))
        self.assertTrue(ev["allow_launch"])
        self.assertEqual(ev["gpu"]["uuid"], G0)
        # GPU0 assigned to an active experiment in Controller state -> excluded
        st = {"experiments": {"E1": {"state": "PROCESS_STARTED", "assigned_gpu_uuid": G0}}}
        ev2 = GC.evaluate_capacity(st, policy=POL, disk_free_fn=lambda p: 200,
                                   run_cmd=make_run_cmd(rows, apps))
        self.assertFalse(ev2["allow_launch"])
        self.assertEqual(ev2["reason"], "no_idle_gpu_available")
        # if max running reached -> queues on max_running
        st3 = {"experiments": {"E1": {"state": "RUNNING"}, "E2": {"state": "PROCESS_STARTED"}}}
        ev3 = GC.evaluate_capacity(st3, policy=POL, disk_free_fn=lambda p: 200,
                                   run_cmd=make_run_cmd([(0, G0, 0, 0)], []))
        self.assertFalse(ev3["allow_launch"])
        self.assertEqual(ev3["reason"], "max_running_experiments_reached")

    def test_2_disk_low_and_probe_failures_fail_closed(self):
        run_ok = make_run_cmd([(0, G0, 0, 0)], [])
        ev = GC.evaluate_capacity({"experiments": {}}, policy=POL, disk_free_fn=lambda p: 5, run_cmd=run_ok)
        self.assertFalse(ev["allow_launch"])
        self.assertEqual(ev["reason"], "disk_headroom_low")
        ev2 = GC.evaluate_capacity({"experiments": {}}, policy=POL, disk_free_fn=lambda p: 200,
                                   run_cmd=make_run_cmd(rc_gpu=1))
        self.assertFalse(ev2["allow_launch"])
        self.assertEqual(ev2["reason"], "gpu_probe_unavailable")
        ev3 = GC.evaluate_capacity({"experiments": {}}, policy=POL, disk_free_fn=lambda p: 200,
                                   run_cmd=make_run_cmd([(0, G0, 0, 0)], rc_apps=1))
        self.assertFalse(ev3["allow_launch"])
        self.assertEqual(ev3["reason"], "gpu_process_probe_unavailable")

    def test_3_lifecycle_queues_on_busy_gpu_and_launches_with_cuda_env_when_idle(self):
        saved = {k: getattr(L, k) for k in
                 ("ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER", "EVENTS",
                  "HEARTBEAT", "LIVE", "_SUPERVISOR", "_GPU_PROBE_RUN_CMD", "_experiment_command",
                  "_finish_stage10_experiment")}
        saved_pol = copy.deepcopy(L.C.CFG.get("gpu_policy"))
        td = tempfile.TemporaryDirectory()
        try:
            root = pathlib.Path(td.name) / "repo"
            life = root / "autoresearch-lifecycle"
            for d in (life / "logs", life / "reports", life / "live" / "LIVE", life / "memory"):
                d.mkdir(parents=True, exist_ok=True)
            L.ROOT = root; L.LIFECYCLE = life; L.STATE_PATH = life / "state.json"
            L.LOGS = life / "logs"; L.REPORTS = life / "reports"; L.LEDGER = life / "LEDGER.md"
            L.EVENTS = life / "events.jsonl"; L.HEARTBEAT = life / "heartbeat.json"; L.LIVE = None
            L._SUPERVISOR = None
            L.C.CFG["gpu_policy"] = dict(POL, retry_poll_seconds=1)
            st = {
                "schema": 3, "schema_version": 3, "status": "RUNNING", "controller_state": "IDLE",
                "controller": {"run_id": "r1", "pid": __import__("os").getpid()},
                "next_index": 2, "candidates": {}, "current_candidate": "C901", "accepted": None,
                "pareto_archive": [], "evidence_archive": {},
                "foundation_checkpoint": {"sha": "f" * 40, "candidate_id": "f", "vector": {}},
                "best_checkpoint": {"sha": "f" * 40, "candidate_id": "f", "vector": {}},
                "development_parent": {"sha": "f" * 40, "candidate_id": "f", "vector": {}},
                "lanes": {"A": {"lane_id": "A", "enabled": True, "state": "10EP",
                                "current_candidate": "C901", "error": None, "active_experiment_ids": []}},
                "experiments": {},
            }
            c = {"id": "C901", "lane_id": "A", "status": "stage10_running",
                 "stage_status": "10ep_screening", "candidate_sha": "a" * 40,
                 "parent_sha": "b" * 40, "hypothesis": "h",
                 "verify_attempts": 0, "cells": {}}
            st["candidates"]["C901"] = c
            # 1) GPU busy -> queue, no launch, status unchanged (not failure)
            L._GPU_PROBE_RUN_CMD = make_run_cmd([(0, G0, 3166, 97)], [])
            t0 = time.time()
            L._step_lane(st, "A")
            self.assertLess(time.time() - t0, 2.0)
            self.assertEqual(st["experiments"], {})
            self.assertEqual(c["status"], "stage10_running")
            self.assertEqual(c["stage_status"], "10ep_screening")
            self.assertEqual(c["waiting_resource_reason"], "no_idle_gpu_available")
            self.assertGreater(c.get("retry_after_epoch", 0), time.time())
            # backoff not expired -> still does not launch even if GPU now idle
            L._GPU_PROBE_RUN_CMD = make_run_cmd([(0, G0, 0, 0)], [])
            L._step_lane(st, "A")
            self.assertEqual(st["experiments"], {})
            # 2) expire backoff + GPU idle -> launch with CUDA_VISIBLE_DEVICES=<index>
            c["retry_after_epoch"] = time.time() - 1
            finished = []
            def fake_fin(state, cand, exp_rec, rc, timed_out=False):
                finished.append(rc)
                exp_rec["state"] = "GATE_EVALUATED"
                cand["status"] = "stage30_running"
                return exp_rec
            L._finish_stage10_experiment = fake_fin
            L._experiment_command = lambda cand, stage, policy_hint=None: [
                sys.executable, "-c", "import os; print('CUDA=' + str(os.environ.get('CUDA_VISIBLE_DEVICES')))"]
            L._step_lane(st, "A")
            self.assertEqual(len(st["experiments"]), 1)
            eid = list(st["experiments"].keys())[0]
            erec = st["experiments"][eid]
            self.assertEqual(erec["assigned_gpu_index"], 0)
            self.assertEqual(erec["assigned_gpu_uuid"], G0)
            t_end = time.time() + 10
            while time.time() < t_end and not finished:
                L._poll_experiments(st)
                time.sleep(0.05)
            self.assertTrue(finished)
            log_txt = pathlib.Path(erec["log_path"]).read_text(encoding="utf-8")
            self.assertIn("CUDA=0", log_txt)
            self.assertNotIn("waiting_resource_reason", c)
        finally:
            if L._SUPERVISOR is not None:
                L._SUPERVISOR.cancel_all(grace=1.0)
            for k, v in saved.items():
                setattr(L, k, v)
            L.C.CFG["gpu_policy"] = saved_pol
            td.cleanup()


if __name__ == "__main__":
    unittest.main(verbosity=2)
