#!/usr/bin/env python3
"""Per-GPU non-blocking runner locks + capability-aware parallel scheduler tests."""
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import remote_runner as RR  # noqa: E402
import lifecycle as L  # noqa: E402


class _FakeFcntl:
    """Emulates Linux flock open-file-description semantics for unit tests."""
    LOCK_EX = 2
    LOCK_NB = 4
    LOCK_UN = 8

    def __init__(self):
        self.held = {}  # path -> fileno fd

    def flock(self, fd, op):
        # Find path by probing via _PATHS registry set by wrapper below
        path = self._fd_paths[fd]
        if op & self.LOCK_UN:
            if self.held.get(path) == fd:
                del self.held[path]
            return
        if path in self.held and self.held[path] != fd:
            raise OSError(11, "Resource temporarily unavailable")
        self.held[path] = fd

    _fd_paths = {}


class TestPerGpuRunnerLocks(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.lock_dir = self._td.name
        self.fake = _FakeFcntl()
        self._orig_open = open
        self._orig_fcntl = RR.fcntl
        fake = self.fake
        real_open = open

        def tracked_open(path, mode="r", *a, **k):
            fh = real_open(path, mode, *a, **k)
            fake._fd_paths[fh.fileno()] = str(path)
            return fh

        RR.fcntl = self.fake
        import builtins
        self._builtins_open = builtins.open
        builtins.open = tracked_open

    def tearDown(self):
        import builtins
        builtins.open = self._builtins_open
        RR.fcntl = self._orig_fcntl
        self._td.cleanup()

    def test_same_gpu_mutually_exclusive_different_gpus_parallel(self):
        fh2a = RR.try_acquire_gpu_lock(2, lock_dir=self.lock_dir)
        self.assertIsNotNone(fh2a)
        try:
            self.assertIsNone(RR.try_acquire_gpu_lock(2, lock_dir=self.lock_dir))
            fh3 = RR.try_acquire_gpu_lock(3, lock_dir=self.lock_dir)
            self.assertIsNotNone(fh3)
            RR.release_gpu_lock(fh3)
        finally:
            RR.release_gpu_lock(fh2a)
        # After release the card can be acquired again.
        fh2b = RR.try_acquire_gpu_lock(2, lock_dir=self.lock_dir)
        self.assertIsNotNone(fh2b)
        RR.release_gpu_lock(fh2b)

    def test_acquire_free_gpu_items_skips_busy_and_locked_cards(self):
        orig_free = RR.free_gpus
        RR.free_gpus = lambda stage, free_mib: [2, 3, 4]
        try:
            held4 = RR.try_acquire_gpu_lock(4, lock_dir=self.lock_dir)
            self.assertIsNotNone(held4)
            orig_dir = RR.SERVER.get("gpu_lock_dir")
            RR.SERVER["gpu_lock_dir"] = self.lock_dir
            try:
                items = RR.acquire_free_gpu_items("10ep", 800, 4)
            finally:
                RR.SERVER["gpu_lock_dir"] = orig_dir
            got_gpus = sorted(g for g, _ in items)
            self.assertEqual(got_gpus, [2, 3])
            for _g, fh in items:
                RR.release_gpu_lock(fh)
            RR.release_gpu_lock(held4)
        finally:
            RR.free_gpus = orig_free

    def test_wait_for_gpu_items_timeout_and_return(self):
        orig_free = RR.free_gpus
        RR.free_gpus = lambda stage, free_mib: []
        try:
            with self.assertRaises(RuntimeError):
                RR.wait_for_gpu_items("10ep", 800, 1, 2, wait_seconds=0.2, poll_seconds=0.05,
                                      lock_dir=self.lock_dir)
        finally:
            RR.free_gpus = orig_free


class TestParallelSchedulerCapability(unittest.TestCase):
    def setUp(self):
        self.c_new = {"id": "N1", "candidate_sha": "new1"}
        self.c_new2 = {"id": "N2", "candidate_sha": "new2"}
        self.c_old = {"id": "O1", "candidate_sha": "old1"}
        self._saved_cache = dict(L._PARALLEL_CAP_CACHE)
        L._PARALLEL_CAP_CACHE.clear()
        L._PARALLEL_CAP_CACHE[str(L.ROOT)] = {"new1": True, "new2": True, "old1": False}
        self.state = {"candidates": {"N1": self.c_new, "N2": self.c_new2, "O1": self.c_old}}

    def tearDown(self):
        L._PARALLEL_CAP_CACHE.clear()
        L._PARALLEL_CAP_CACHE.update(self._saved_cache)

    def test_new_runner_parallel_up_to_max_par(self):
        self.assertTrue(L._parallel_launch_allowed(self.state, self.c_new2, [], 2))
        act1 = [{"candidate_id": "N1", "state": "PROCESS_STARTED"}]
        self.assertTrue(L._parallel_launch_allowed(self.state, self.c_new2, act1, 2))
        act2 = [{"candidate_id": "N1", "state": "PROCESS_STARTED"},
                {"candidate_id": "N2", "state": "PROCESS_STARTED"}]
        self.assertFalse(L._parallel_launch_allowed(self.state, self.c_new2, act2, 2))

    def test_legacy_runner_never_mixes_with_concurrent_runs(self):
        # Legacy candidate never launches alongside anything active.
        self.assertTrue(L._parallel_launch_allowed(self.state, self.c_old, [], 2))
        act_new = [{"candidate_id": "N1", "state": "PROCESS_STARTED"}]
        self.assertFalse(L._parallel_launch_allowed(self.state, self.c_old, act_new, 2))
        # New candidate never launches alongside an active legacy candidate.
        act_old = [{"candidate_id": "O1", "state": "PROCESS_STARTED"}]
        self.assertFalse(L._parallel_launch_allowed(self.state, self.c_new2, act_old, 2))

    def test_production_stage_config_has_parallel_2(self):
        import json
        cfg = json.loads((TOOLS / "stage_config.json").read_text(encoding="utf-8"))
        self.assertEqual(int(cfg["dual_algorithm"]["max_parallel_experiments"]), 2)
        rr_src = (TOOLS / "remote_runner.py").read_text(encoding="utf-8")
        self.assertIn("per_gpu_flock_v1", rr_src)
        self.assertNotIn("fcntl.flock(lock_fh, fcntl.LOCK_EX)", rr_src)


class _FakeGpuPool:
    """Simulates free-GPU visibility + non-blocking per-card locks (one per card)."""

    def __init__(self, free_cards, preference=None):
        self.free_cards = set(free_cards)
        self.external_locked = set()
        self.held = {}               # gpu -> token
        self.tokens = {}             # token -> gpu
        self.max_simultaneous_per_gpu = {}
        self.lock = __import__("threading").Lock()
        self.preference = preference or [2, 3, 4, 5, 6, 7, 1, 0]

    def free_gpus(self, stage, free_mib):
        return [g for g in self.preference if g in self.free_cards and g not in self.external_locked]

    def acquire(self, stage, free_mib, max_cards, allow_over_return=False):
        with self.lock:
            out = []
            # allow_over_return simulates a buggy/oversized probe returning extras
            limit = max_cards if not allow_over_return else max(max_cards, 4)
            for g in self.preference:
                if g in self.free_cards and g not in self.external_locked and g not in self.held:
                    tok = object()
                    self.held[g] = tok
                    self.tokens[tok] = g
                    self.max_simultaneous_per_gpu[g] = 1
                    out.append((g, tok))
                    if len(out) >= limit:
                        break
            return out

    def release(self, tok):
        with self.lock:
            g = self.tokens.pop(tok, None)
            if g is not None and self.held.get(g) is tok:
                del self.held[g]


class TestContinuousWorkerPoolScheduler(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._td.name)
        self.pool = _FakeGpuPool([2])
        self._saved = {}
        for name in ("git_out", "source_manifest_sha", "find_reusable", "acquire_free_gpu_items",
                     "release_gpu_lock", "free_gpus", "run_job", "write_json_atomic"):
            self._saved[name] = getattr(RR, name)
        self._saved_run_root = RR.SERVER["run_root"]
        self._saved_argv = list(sys.argv)
        RR.SERVER["run_root"] = str(self.tmp / "runs")
        RR.git_out = lambda *a: ("a" * 40 if a and a[0] == "rev-parse" else "")
        RR.source_manifest_sha = lambda: ("m" * 64, 53)
        RR.find_reusable = lambda cell_dir, manifest_sha, variant: None
        RR.acquire_free_gpu_items = self.pool.acquire
        RR.release_gpu_lock = self.pool.release
        RR.free_gpus = self.pool.free_gpus
        self._summary_writes = []
        orig_wja = self._saved["write_json_atomic"]

        def spy_wja(path, payload):
            self._summary_writes.append(dict(payload))
            return orig_wja(path, str(self.tmp / "last_summary.json"))

        RR.write_json_atomic = spy_wja

    def tearDown(self):
        for name, val in self._saved.items():
            setattr(RR, name, val)
        RR.SERVER["run_root"] = self._saved_run_root
        sys.argv = self._saved_argv
        self._td.cleanup()

    def _run_main(self, stage="10ep", protocols="P0,P3", seeds="0", max_attempts=12, max_concurrent=6,
                  run_job=None, timeout=40.0):
        import threading
        sys.argv = ["remote_runner.py", "--stage", stage, "--out", str(self.tmp / "out.json"),
                    "--protocols", protocols, "--seeds", seeds,
                    "--max-attempts", str(max_attempts), "--max-concurrent", str(max_concurrent)]
        RR.run_job = run_job
        rc_box = []

        def _m():
            rc_box.append(RR.main())

        t = threading.Thread(target=_m)
        t.start()
        t.join(timeout=timeout)
        self.assertFalse(t.is_alive(), "scheduler did not terminate within %ss" % timeout)
        return rc_box[0], self._summary_writes[-1]

    @staticmethod
    def _ok_cell(job):
        return {"protocol": job["protocol"], "seed": job["seed"], "ok": True}

    def test_a_overlap_proof_via_timestamps(self):
        events = {}
        lock = threading.Lock()

        def run_job(job, gpu, args, variant):
            with lock:
                events[job["protocol"]] = {"start": time.time(), "gpu": gpu}
            time.sleep(3.0 if job["protocol"] == "P0" else 0.4)
            with lock:
                events[job["protocol"]]["end"] = time.time()
            return {"ok": True, "cell": self._ok_cell(job)}

        # Card 2 is the only free card at dispatch time; card 6 becomes free
        # (e.g. another process releases it) while P0 is still running (~0.3s in).
        self.pool.free_cards.add(6)
        self.pool.external_locked.add(6)
        threading.Timer(0.3, lambda: self.pool.external_locked.discard(6)).start()
        t0 = time.time()
        rc, summary = self._run_main(run_job=run_job, timeout=15.0)
        elapsed = time.time() - t0
        self.assertEqual(rc, 0)
        p0, p3 = events["P0"], events["P3"]
        self.assertEqual(len({p0["gpu"], p3["gpu"]}), 2, "must run on two different cards")
        self.assertLess(p3["start"], p0["end"] - 0.5, "P3 must start BEFORE P0 finishes (true backfill)")
        self.assertLess(elapsed, 3.8, "wall time must reflect overlap (P0 3.0s + P3 0.4s), got %.2fs" % elapsed)
        self.assertFalse(self.pool.held, "all card locks must be released at exit")

    def test_b_extra_returned_cards_are_released_immediately(self):
        # Simulate buggy probe returning 3 cards even though only 1 job is queued.
        orig_acquire = self.pool.acquire
        RR.acquire_free_gpu_items = lambda s, m, w: orig_acquire(s, m, w, allow_over_return=True)
        self.pool.free_cards.update([3, 4, 5])

        def run_job(job, gpu, args, variant):
            time.sleep(0.05)
            return {"ok": True, "cell": self._ok_cell(job)}

        rc, summary = self._run_main(protocols="P0", run_job=run_job)
        self.assertEqual(rc, 0)
        self.assertFalse(self.pool.held, "extra card locks leaked: %s" % self.pool.held)
        self.assertTrue(summary["ok"])

    def test_c_max_concurrent_respected_and_no_double_card_use(self):
        self.pool.free_cards.update([2, 3, 4])
        concurrent = [0, 0]  # cur, max_seen
        lock = __import__("threading").Lock()
        used_cards = {}

        def run_job(job, gpu, args, variant):
            with lock:
                concurrent[0] += 1
                concurrent[1] = max(concurrent[1], concurrent[0])
                used_cards.setdefault(gpu, 0)
                used_cards[gpu] += 1
                self.assertEqual(used_cards[gpu], 1, "same GPU double-booked concurrently")
            time.sleep(0.15)
            with lock:
                used_cards[gpu] -= 1
                concurrent[0] -= 1
            return {"ok": True, "cell": self._ok_cell(job)}

        rc, summary = self._run_main(stage="200ep", protocols="P0,P3", seeds="0,1",
                                     max_concurrent=2, run_job=run_job)
        self.assertEqual(rc, 0)
        self.assertTrue(summary["ok"])
        self.assertEqual(len(summary["cells"]), 4)
        self.assertLessEqual(concurrent[1], 2)
        self.assertFalse(self.pool.held)

    def test_d_transient_failure_retries_without_starving_never_run_cells(self):
        self.pool.free_cards.update([2, 3])
        calls = {}
        order = []
        lock = __import__("threading").Lock()

        def run_job(job, gpu, args, variant):
            key = (job["protocol"], job["seed"], int(job["attempt"]))
            with lock:
                calls[key] = calls.get(key, 0) + 1
                order.append((job["protocol"], job["seed"], int(job["attempt"])))
                n = sum(1 for k in calls if k[0] == job["protocol"] and k[1] == job["seed"])
            time.sleep(0.08)
            # First attempt of P0 s0 fails transiently; everything else succeeds.
            if (job["protocol"], job["seed"]) == ("P0", 0) and n == 1:
                return {"ok": False, "error": "transient infra", "log": None}
            return {"ok": True, "cell": self._ok_cell(job)}

        rc, summary = self._run_main(stage="200ep", protocols="P0,P3", seeds="0,1",
                                     max_attempts=3, run_job=run_job)
        self.assertEqual(rc, 0, summary)
        self.assertTrue(summary["ok"], summary)
        self.assertEqual(len(summary["cells"]), 4)
        self.assertNotIn("failed", summary)
        # Retried P0 s0 exactly once (2 total calls for it); every other cell called once.
        self.assertEqual(calls.get(("P0", 0, 1)), 1)
        self.assertEqual(calls.get(("P0", 0, 2)), 1)
        self.assertEqual(len(calls), 5)
        self.assertFalse(self.pool.held)

    def test_e_fatal_crash_aborts_sibling_and_exits_77_without_retry(self):
        self.pool.free_cards.update([2, 3])
        calls = {}
        lock = __import__("threading").Lock()

        def run_job(job, gpu, args, variant):
            key = (job["protocol"], int(job["attempt"]))
            with lock:
                calls[key] = calls.get(key, 0) + 1
            if job["protocol"] == "P0":
                # Simulate a crash log written during run_job.
                time.sleep(0.1)
                return {"ok": False, "fatal": True, "failure_class": "CANDIDATE_RUNTIME_ERROR",
                        "error": "CANDIDATE_RUNTIME_ERROR: torch._C._LinAlgError",
                        "log": "attempt.log"}
            # Sibling long-running job: must be aborted promptly via job['aborted'].
            t_end = time.time() + 8.0
            while time.time() < t_end and not job.get("aborted"):
                time.sleep(0.05)
            return {"ok": False, "error": "killed after abort", "log": None}

        t0 = time.time()
        rc, summary = self._run_main(run_job=run_job, timeout=6.0)
        elapsed = time.time() - t0
        self.assertEqual(rc, RR.CANDIDATE_CRASH_EXIT, summary)
        self.assertTrue(summary.get("candidate_runtime_error"))
        self.assertFalse(summary["ok"])
        self.assertLess(elapsed, 3.5, "fatal crash must abort sibling quickly, took %.2fs" % elapsed)
        self.assertEqual(calls.get(("P0", 1)), 1, "crashed cell must never be retried")
        self.assertEqual(calls.get(("P0", 2), 0), 0)
        self.assertEqual(len(summary["failed"]), 1)
        self.assertFalse(self.pool.held, "all card locks must be released after fatal abort")


if __name__ == "__main__":
    unittest.main()
