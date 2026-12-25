#!/usr/bin/env python3
"""POSIX-only real tests for Stage 1C-R3 (run on Linux staging host)."""
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

if os.name == "nt":
    raise unittest.SkipTest("POSIX-only tests")

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
sys.path.insert(0, str(TOOLS))

import containment as CT  # noqa: E402
import experiment_supervisor as ES  # noqa: E402


class Stage1PosixTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="h6_posix_test_")
        self.root = pathlib.Path(self.td)
        self.life = self.root / "life"
        (self.life / "experiments").mkdir(parents=True)
        self.pgids = []

    def tearDown(self):
        for pgid in self.pgids:
            try:
                os.killpg(int(pgid), signal.SIGKILL)
            except Exception:
                pass
        shutil.rmtree(self.td, ignore_errors=True)

    def test_posix_real_dir_fsync_and_failure_blocks_spawn(self):
        info = ES._sync_parent_dir(self.life, platform_name="posix")
        self.assertTrue(info["full_dir_fsync"])
        sup = ES.ExperimentSupervisor(self.life, self.root)
        sup._write_fact({"experiment_id": "P_DIR_REAL", "state": "SPAWNING"})
        self.assertTrue((self.life / "experiments" / "P_DIR_REAL.handle.json").is_file())
        self.assertTrue(sup.last_fact_durability.get("full_dir_fsync"))
        orig = ES._fsync_dir_posix
        ES._fsync_dir_posix = lambda path, **kw: (_ for _ in ()).throw(OSError("dir fsync EIO"))
        marker = self.root / "posix_marker.txt"
        try:
            with self.assertRaises(ES.FactWriteError):
                sup._write_fact({"experiment_id": "P_DIR_FAIL", "state": "SPAWNING"})
            with self.assertRaises(ES.FactWriteError):
                sup.start({"experiment_id": "P_DIR_START",
                           "cmd": [sys.executable, "-c",
                                   "import pathlib,sys; pathlib.Path(sys.argv[1]).write_text('x')",
                                   str(marker)],
                           "cwd": str(self.root), "log_path": str(self.life / "p.log")})
        finally:
            ES._fsync_dir_posix = orig
        time.sleep(0.3)
        self.assertFalse(marker.exists(), "dir fsync failure must prevent Popen")

    def test_posix_main_pid_exits_group_survives_and_cancel(self):
        marker = self.root / "child.pid"
        code = ("import subprocess,sys,pathlib,time; "
                "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(20)']); "
                "pathlib.Path(sys.argv[1]).write_text(str(p.pid)); "
                "time.sleep(0.4)")
        sup = ES.ExperimentSupervisor(self.life, self.root)
        rec = sup.start({"experiment_id": "P_GRP",
                         "cmd": [sys.executable, "-c", code, str(marker)],
                         "cwd": str(self.root), "log_path": str(self.life / "p_grp.log")})
        cont = rec["containment"]
        self.assertEqual(cont["type"], "posix_session")
        pgid = cont["pgid"]
        self.pgids.append(pgid)
        deadline = time.time() + 5
        cpid = None
        while time.time() < deadline and cpid is None:
            if marker.is_file():
                try:
                    cpid = int(marker.read_text().strip())
                except Exception:
                    cpid = None
            time.sleep(0.05)
        self.assertIsNotNone(cpid)
        proc = sup._procs["P_GRP"]
        proc.wait(timeout=5)
        time.sleep(0.2)
        self.assertIsNotNone(proc.poll(), "root process must have exited")
        # root exited; group must still exist via killpg ESRCH semantics
        ga = ES._group_alive(pgid)
        self.assertTrue(ga, "process group must survive root exit")
        cs = sup.containment_state("P_GRP", cont)
        self.assertEqual(cs["state"], "ALIVE")
        self.assertFalse(bool(sup._tree_dead_status("P_GRP", cont, rec["pid"], rec["process_start_epoch"])))
        kr = sup.cancel("P_GRP", grace=2.0, containment=cont)
        self.assertTrue(bool(kr), "killpg must terminate whole group")
        deadline = time.time() + 3
        while time.time() < deadline and ES._group_alive(pgid) is not False:
            time.sleep(0.05)
        self.assertFalse(ES._group_alive(pgid))

    def test_posix_eperm_unknown_and_esrch_gone(self):
        def eperm(pgid, sig):
            raise PermissionError(1, "Operation not permitted")

        def esrch(pgid, sig):
            raise ProcessLookupError(3, "No such process")

        self.assertIsNone(ES._group_alive(999, killpg_fn=eperm))
        self.assertFalse(ES._group_alive(999, killpg_fn=esrch))
        st = CT.PosixGroupContainment(999).query_state(killpg_fn=eperm)
        self.assertEqual(st["state"], "UNKNOWN")
        sup = ES.ExperimentSupervisor(self.life, self.root)
        orig_q = CT.query_containment_state
        CT.query_containment_state = lambda c, **kw: {"state": "UNKNOWN", "reason": "eperm"}
        try:
            cont = {"type": "posix_session", "pgid": 999999}
            sup._cont_ids["P_EPERM"] = cont
            kr = sup.cancel("P_EPERM", grace=0.5, containment=cont)
            self.assertFalse(bool(kr))
            self.assertTrue(kr.unknown)
            rec = {"experiment_id": "P_EPERM", "containment": cont, "pid": None}
            dec = sup.reconcile_process_state(rec)
            self.assertEqual(dec["action"], "quarantine")
        finally:
            CT.query_containment_state = orig_q

    def test_posix_fact_write_then_immediate_crash_durable(self):
        script = (
            "import sys, os; "
            "sys.path.insert(0, sys.argv[1]); "
            "import experiment_supervisor as ES; "
            "sup = ES.ExperimentSupervisor(sys.argv[2], sys.argv[2]); "
            "sup._write_fact({'experiment_id': 'P_CRASH', 'state': 'PROCESS_STARTED', 'marker': 123}); "
            "os._exit(9)"
        )
        p = subprocess.run([sys.executable, "-c", script, str(TOOLS), str(self.life)],
                           capture_output=True, text=True, timeout=20)
        self.assertEqual(p.returncode, 9, p.stderr)
        fp = self.life / "experiments" / "P_CRASH.handle.json"
        self.assertTrue(fp.is_file())
        d = json.loads(fp.read_text(encoding="utf-8"))
        self.assertEqual(d["marker"], 123)
        self.assertEqual(d["state"], "PROCESS_STARTED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
