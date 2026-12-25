#!/usr/bin/env python3
"""Per-GPU non-blocking runner locks + capability-aware parallel scheduler tests."""
import os
import pathlib
import sys
import tempfile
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
        L._PARALLEL_CAP_CACHE["new1"] = True
        L._PARALLEL_CAP_CACHE["new2"] = True
        L._PARALLEL_CAP_CACHE["old1"] = False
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


if __name__ == "__main__":
    unittest.main()
