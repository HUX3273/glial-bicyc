#!/usr/bin/env python3
"""Worker CLI stale-lease recovery tests.

A crashed/interrupted Worker session that leaves a task in `claimed` with an
expired lease must never permanently strand the task: the Worker entrypoint
`session_agent.py list` now calls reclaim_stale before listing, and an explicit
`reclaim` command is available.  Active (unexpired) claims must be untouched.
"""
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

import h6_common as C  # noqa: E402
import session_agent as SA  # noqa: E402

PY = sys.executable
CLI = str(TOOLS / "session_agent.py")
MAIN_REPO = pathlib.Path("D:/Desktop/H6 generalization/glial-bicyc")


def _git(*args, cwd):
    p = subprocess.run(["git"] + [str(a) for a in args], cwd=str(cwd),
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (args, (p.stderr or p.stdout)[-300:]))
    return (p.stdout or "").strip()


class WorkerCliStaleLeaseTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self._td.name) / "repo"
        subprocess.run(["git", "clone", "--quiet", str(MAIN_REPO), str(self.repo)],
                       check=True, capture_output=True, timeout=120)
        self.life = self.repo / "autoresearch-lifecycle"
        for d in (self.life / "logs", self.life / "agents" / "tasks",
                  self.life / "live" / "LIVE", self.life / "memory"):
            d.mkdir(parents=True, exist_ok=True)
        self._saved_CROOT = C.ROOT
        C.ROOT = self.repo

    def tearDown(self):
        C.ROOT = self._saved_CROOT
        time.sleep(0.05)
        self._td.cleanup()

    def _cli(self, cmd, *args):
        env = dict(os.environ)
        env.pop("H6_AR_ROOT", None)
        env["PYTHONIOENCODING"] = "utf-8"
        p = subprocess.run([PY, CLI, cmd, "--root", str(self.repo)] + [str(a) for a in args],
                           cwd=str(self.repo), stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=120, env=env)
        try:
            return p.returncode, json.loads(p.stdout)
        except Exception:
            return p.returncode, {"_raw": p.stdout[-1000:], "_stderr": p.stderr[-1000:]}

    def _new_task(self, tid="evolve_C900_01_deadbeef"):
        rec = {
            "task_id": tid, "kind": "evolve", "status": "pending", "attempt": 1,
            "created_utc": SA._utc(), "claim_ttl_seconds": 14400,
            "task": {"kind": "evolve", "algorithm_count": 2,
                     "variant_candidates": ["C900", "C901"]},
        }
        SA._write_task_locked(self.life, rec)
        return tid

    def test_01_list_reclaims_expired_claim_then_claim_succeeds(self):
        """Exact production deadlock: claimed + expired lease + Worker only runs `list`."""
        tid = self._new_task()
        c = SA.claim_task(str(self.life), task_id=tid, agent_session_id="crashed-session")
        self.assertEqual(c["status"], "claimed")
        gen1 = c["generation"]
        # Force the lease into the past (session died without renewing/submitting).
        p = SA._task_path(self.life, tid)
        rec = json.loads(p.read_text(encoding="utf-8"))
        rec["lease_expires_epoch"] = time.time() - 10.0
        SA._write_task_locked(self.life, rec)
        self.assertEqual(SA.task_status(str(self.life), tid), "claimed")
        # Worker entrypoint `list` must release the expired claim -> pending.
        rc, body = self._cli("list")
        self.assertEqual(rc, 0, body)
        listed = {r["task_id"]: r for r in body}
        self.assertEqual(listed[tid]["status"], "pending")
        self.assertEqual(listed[tid]["generation"], gen1 + 1)
        self.assertIsNone(listed[tid]["claim_token"])
        # A fresh Worker can now claim it with fencing (list reclaim +1, claim +1).
        c2 = SA.claim_task(str(self.life), task_id=tid, agent_session_id="fresh-session")
        self.assertEqual(c2["status"], "claimed")
        self.assertEqual(c2["generation"], gen1 + 2)

    def test_02_list_preserves_active_claim(self):
        """An active lease holder (unexpired) must NOT be reclaimed by `list`."""
        tid = self._new_task()
        c = SA.claim_task(str(self.life), task_id=tid, agent_session_id="active-session")
        rc, body = self._cli("list")
        self.assertEqual(rc, 0, body)
        self.assertEqual(body[0]["status"], "claimed")
        self.assertEqual(body[0]["claim_token"], c["claim_token"])
        self.assertEqual(body[0]["generation"], c["generation"])

    def test_03_explicit_reclaim_command(self):
        tid = self._new_task()
        SA.claim_task(str(self.life), task_id=tid, agent_session_id="crashed-session")
        p = SA._task_path(self.life, tid)
        rec = json.loads(p.read_text(encoding="utf-8"))
        rec["lease_expires_epoch"] = time.time() - 10.0
        SA._write_task_locked(self.life, rec)
        rc, body = self._cli("reclaim")
        self.assertEqual(rc, 0, body)
        self.assertTrue(body["ok"])
        self.assertIn(tid, body["released"])
        self.assertEqual(SA.task_status(str(self.life), tid), "pending")


if __name__ == "__main__":
    unittest.main(verbosity=2)
