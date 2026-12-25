#!/usr/bin/env python3
"""Stage 1A queue transaction & lock safety tests (real multi-process).

All tests run in independent temporary directories (no production paths,
no production credentials).  Cross-process contention uses persistent helper
subprocesses (`worker_proc.py`) operating on real task files.
"""
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SA_PATH = str((HERE.parent / "autoresearch" / "session_agent.py").resolve())
WORKER = str((HERE / "worker_proc.py").resolve())

_spec = importlib.util.spec_from_file_location("sa_stage1_test", SA_PATH)
sa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sa)
sa.C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False


def valid_out(cid="C900"):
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


class Worker:
    def __init__(self):
        env = dict(os.environ)
        env["STAGE1_SESSION_AGENT"] = SA_PATH
        env["PYTHONIOENCODING"] = "utf-8"
        self.p = subprocess.Popen(
            [sys.executable, "-u", WORKER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", env=env)

    def send(self, **cmd):
        self.p.stdin.write(json.dumps(cmd, ensure_ascii=False) + "\n")
        self.p.stdin.flush()

    def recv(self):
        line = self.p.stdout.readline()
        if not line:
            err = ""
            try:
                err = self.p.stderr.read()[:800]
            except Exception:
                pass
            raise RuntimeError("worker died before reply: " + err)
        return json.loads(line)

    def call(self, **cmd):
        self.send(**cmd)
        return self.recv()

    def close(self):
        try:
            self.p.stdin.close()
        except Exception:
            pass
        try:
            self.p.wait(timeout=5)
        except Exception:
            self.p.kill()


def make_life(td):
    life = os.path.join(td, "autoresearch-lifecycle")
    os.makedirs(os.path.join(life, "agents", "tasks"), exist_ok=True)
    return life


def new_task(life, cid="C900"):
    task = {"kind": "candidate", "candidate_id": cid,
            "candidate": {"candidate_id": cid}, "postmortem": None}
    return sa.write_task(life, task, kind="candidate", candidate_id=cid, attempt=1)


def expire_lease(life, tid, seconds=5.0):
    with sa._cross_process_lock(sa._lock_path(life), purpose="test_expire"):
        rec = sa.read_task(life, tid)
        rec["lease_expires_epoch"] = time.time() - float(seconds)
        sa._write_task_locked(life, rec)


def clear_task_files(life):
    tdir = sa.tasks_dir(life)
    if not tdir.is_dir():
        return
    for p in list(tdir.iterdir()):
        if p.name in (".queue.lock", "locks_audit.jsonl"):
            continue
        try:
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink()
        except Exception:
            pass


class Stage1AQueueTests(unittest.TestCase):
    def test_two_processes_claim_same_task(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            rec = new_task(life)
            w1, w2 = Worker(), Worker()
            try:
                w1.send(cmd="claim", life=life, task_id=rec["task_id"], sid="s1")
                w2.send(cmd="claim", life=life, task_id=rec["task_id"], sid="s2")
                r1, r2 = w1.recv(), w2.recv()
                self.assertEqual(sum([r1["ok"], r2["ok"]]), 1, (r1, r2))
                final = sa.read_task(life, rec["task_id"])
                self.assertEqual(final["status"], "claimed")
                self.assertEqual(final["generation"], 1)
                winner = r1 if r1["ok"] else r2
                self.assertEqual(final["claim_token"], winner["claim_token"])
            finally:
                w1.close()
                w2.close()

    def test_1000_submit_reclaim_interleavings(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            w1, w2 = Worker(), Worker()
            submit_first = 0
            reclaim_first = 0
            try:
                for i in range(1000):
                    clear_task_files(life)
                    rec = new_task(life)
                    tid = rec["task_id"]
                    c = sa.claim_task(life, task_id=tid, agent_session_id="main")
                    self.assertIsNotNone(c)
                    expire_lease(life, tid)
                    w1.send(cmd="submit", life=life, task_id=tid,
                            output=valid_out("C900"), claim_token=c["claim_token"], generation=1)
                    w2.send(cmd="claim", life=life, task_id=tid, sid="w2")
                    r1, r2 = w1.recv(), w2.recv()
                    final = sa.read_task(life, tid)
                    out_exists = sa._out_path(life, tid).exists()
                    self.assertNotEqual(bool(r1["ok"]), bool(r2["ok"]),
                                        "both submit and claim succeeded in iteration %d: %s / %s" % (i, r1, r2))
                    if final["status"] == "done":
                        self.assertTrue(r1["ok"])
                        self.assertFalse(r2["ok"])
                        self.assertEqual(final["generation"], 1)
                        self.assertTrue(out_exists)
                        submit_first += 1
                    elif final["status"] == "claimed":
                        self.assertTrue(r2["ok"])
                        self.assertFalse(r1["ok"])
                        # reclaim increments generation (1->2) and the new claim increments again (2->3)
                        self.assertEqual(final["generation"], 3)
                        self.assertFalse(out_exists,
                                         "stale submit wrote output after reclaim (iteration %d)" % i)
                        reclaim_first += 1
                    else:
                        self.fail("unexpected final status %r in iteration %d" % (final.get("status"), i))
            finally:
                w1.close()
                w2.close()
            print("\n[1000 interleavings] submit_first=%d reclaim_first=%d" % (submit_first, reclaim_first))
            self.assertEqual(submit_first + reclaim_first, 1000)

    def test_old_token_and_old_generation_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            rec = new_task(life)
            tid = rec["task_id"]
            c1 = sa.claim_task(life, task_id=tid, agent_session_id="w1")
            expire_lease(life, tid)
            rel = sa.reclaim_stale(life)
            self.assertIn(tid, rel)
            c2 = sa.claim_task(life, task_id=tid, agent_session_id="w2")
            self.assertEqual(c2["generation"], 3)  # reclaim 1->2, new claim 2->3
            ok, errs = sa.submit_output(life, tid, valid_out(), claim_token=c1["claim_token"], generation=1)
            self.assertFalse(ok)
            self.assertTrue(any("token mismatch" in e for e in errs), errs)
            ok, errs = sa.submit_output(life, tid, valid_out(), claim_token=c2["claim_token"], generation=1)
            self.assertFalse(ok)
            self.assertTrue(any("generation mismatch" in e for e in errs), errs)
            self.assertFalse(sa._out_path(life, tid).exists())
            ok, errs = sa.submit_output(life, tid, valid_out(), claim_token=c2["claim_token"], generation=c2["generation"])
            self.assertTrue(ok, errs)
            self.assertEqual(sa.read_task(life, tid)["status"], "done")

    def test_generation_regression_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            rec = new_task(life)
            rec["generation"] = 5
            with sa._cross_process_lock(sa._lock_path(life), purpose="test_regress"):
                sa._write_task_locked(life, rec)
                bad = dict(rec)
                bad["generation"] = 3
                with self.assertRaises(RuntimeError):
                    sa._write_task_locked(life, bad)
            audit = open(sa.tasks_dir(life) / "locks_audit.jsonl", encoding="utf-8").read()
            self.assertIn("generation_regression_refused", audit)
            self.assertEqual(sa.read_task(life, rec["task_id"])["generation"], 5)

    def test_live_holder_not_preempted_by_old_mtime(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            w = Worker()
            try:
                w.send(cmd="hold_lock", life=life, seconds=2.5)
                ready = w.recv()
                self.assertTrue(ready.get("ready"), ready)
                lock_p = sa._lock_path(life)
                old = time.time() - 3600
                try:
                    os.utime(lock_p, (old, old))
                except Exception:
                    pass
                t0 = time.time()
                with self.assertRaises(RuntimeError):
                    with sa._cross_process_lock(lock_p, timeout=0.7, purpose="probe"):
                        pass
                self.assertGreaterEqual(time.time() - t0, 0.6)
                rel = w.recv()
                self.assertTrue(rel.get("released"), rel)
            finally:
                w.close()
            with sa._cross_process_lock(sa._lock_path(life), timeout=2, purpose="after_release"):
                pass

    def test_dead_holder_released_by_os(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            w = Worker()
            try:
                w.send(cmd="hold_lock_crash", life=life)
                ready = w.recv()
                self.assertTrue(ready.get("ready"), ready)
                w.p.wait(timeout=5)
                self.assertEqual(w.p.returncode, 17)
            finally:
                try:
                    w.p.kill()
                except Exception:
                    pass
            t0 = time.time()
            with sa._cross_process_lock(sa._lock_path(life), timeout=2.0, purpose="after_crash"):
                pass
            self.assertLess(time.time() - t0, 1.5)

    def test_lock_owner_pid_reuse_fencing(self):
        start = sa._process_start_epoch(os.getpid())
        self.assertIsNotNone(start)
        self.assertTrue(sa.lock_owner_is_alive({"pid": os.getpid(), "process_start_epoch": start}))
        self.assertFalse(sa.lock_owner_is_alive({"pid": os.getpid(), "process_start_epoch": start + 100.0}))
        self.assertFalse(sa.lock_owner_is_alive({"pid": 999999, "process_start_epoch": start}))
        self.assertFalse(sa.lock_owner_is_alive(None))

    def test_release_lock_meta_owner_check(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "lockmeta")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"owner_token": "OTHER", "pid": 1}) + "\n")
            fd = os.open(p, os.O_RDWR)
            try:
                self.assertFalse(sa._release_lock_meta(fd, "MINE"))
                first = open(p, encoding="utf-8").read().splitlines()[0]
                self.assertIn("OTHER", first)
                self.assertTrue(sa._release_lock_meta(fd, "OTHER"))
                first2 = json.loads(open(p, encoding="utf-8").read().splitlines()[0])
                self.assertTrue(first2.get("released"))
            finally:
                os.close(fd)

    def test_crash_after_output_valid_recovers_done(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            rec = new_task(life)
            tid = rec["task_id"]
            c = sa.claim_task(life, task_id=tid, agent_session_id="w1")
            payload = {"task_id": tid, "kind": "candidate", "candidate_id": "C900",
                       "status": "submitted", "output": valid_out("C900")}
            sa._out_path(life, tid).write_text(json.dumps(payload), encoding="utf-8")
            acts = sa.recover_task_state(life)
            self.assertTrue(any(a.get("action") == "done_recovered" for a in acts), acts)
            final = sa.read_task(life, tid)
            self.assertEqual(final["status"], "done")
            self.assertIsNone(final["claim_token"])
            self.assertTrue(final.get("recovered_from_hanging_output"))
            # Also recover via claim_task path (another expired claimed task with output)
            rec2 = new_task(life, cid="C901")
            tid2 = rec2["task_id"]
            sa.claim_task(life, task_id=tid2, agent_session_id="w2")
            expire_lease(life, tid2)
            payload2 = {"task_id": tid2, "kind": "candidate", "candidate_id": "C901",
                        "status": "submitted", "output": valid_out("C901")}
            sa._out_path(life, tid2).write_text(json.dumps(payload2), encoding="utf-8")
            got = sa.claim_task(life)
            self.assertIsNone(got)
            self.assertEqual(sa.read_task(life, tid2)["status"], "done")

    def test_crash_invalid_output_quarantined_then_retry(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            rec = new_task(life)
            tid = rec["task_id"]
            c = sa.claim_task(life, task_id=tid, agent_session_id="w1")
            sa._out_path(life, tid).write_text("{not valid json", encoding="utf-8")
            acts = sa.recover_task_state(life)
            self.assertTrue(any(a.get("action") == "output_quarantined" for a in acts), acts)
            self.assertFalse(sa._out_path(life, tid).exists())
            qdir = sa.tasks_dir(life) / ".quarantine"
            self.assertTrue(qdir.is_dir() and any(qdir.iterdir()))
            self.assertEqual(sa.read_task(life, tid)["status"], "claimed")
            ok, errs = sa.submit_output(life, tid, valid_out(), claim_token=c["claim_token"], generation=1)
            self.assertTrue(ok, errs)
            self.assertEqual(sa.read_task(life, tid)["status"], "done")

    def test_renew_fixed_ttl_and_fencing(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            rec = new_task(life)
            tid = rec["task_id"]
            c = sa.claim_task(life, task_id=tid, agent_session_id="w1")
            for _ in range(3):
                ok = sa.renew_lease(life, tid, c["claim_token"], extend_seconds=60)
                self.assertTrue(ok)
                r = sa.read_task(life, tid)
                ttl = r["lease_expires_epoch"] - time.time()
                self.assertGreaterEqual(ttl, 50.0)
                self.assertLessEqual(ttl, 61.0)
                time.sleep(0.2)
            self.assertFalse(sa.renew_lease(life, tid, "bad-token", 60))
            self.assertFalse(sa.renew_lease(life, tid, c["claim_token"], 60, generation=99))
            ok = sa.renew_lease(life, tid, c["claim_token"], 9999, generation=1, max_ttl_seconds=60)
            self.assertTrue(ok)
            r = sa.read_task(life, tid)
            self.assertLessEqual(r["lease_expires_epoch"] - time.time(), 61.0)

    def test_cli_submit_requires_generation(self):
        with tempfile.TemporaryDirectory() as td:
            root = os.path.join(td, "repo")
            os.makedirs(os.path.join(root, "autoresearch-lifecycle", "agents", "tasks"), exist_ok=True)
            life = os.path.join(root, "autoresearch-lifecycle")
            rec = new_task(life)
            tid = rec["task_id"]
            c = sa.claim_task(life, task_id=tid, agent_session_id="w1")
            outp = os.path.join(td, "out.json")
            open(outp, "w", encoding="utf-8").write(json.dumps(valid_out()))
            p = subprocess.run([sys.executable, SA_PATH, "submit", "--root", root, "--task-id", tid,
                                "--claim-token", c["claim_token"], "--output", outp],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertIn("generation", (p.stdout + p.stderr).lower())

    def test_single_lock_domain_no_task_locks(self):
        with tempfile.TemporaryDirectory() as td:
            life = make_life(td)
            rec = new_task(life)
            tid = rec["task_id"]
            c = sa.claim_task(life, task_id=tid, agent_session_id="w1")
            ok, errs = sa.submit_output(life, tid, valid_out(), claim_token=c["claim_token"], generation=1)
            self.assertTrue(ok, errs)
            locks = [p.name for p in sa.tasks_dir(life).iterdir() if p.name.startswith(".") and p.name.endswith(".lock")]
            self.assertEqual(locks, [".queue.lock"])
            src = open(SA_PATH, encoding="utf-8").read()
            self.assertNotIn("_task_lock_path", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
