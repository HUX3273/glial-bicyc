"""Infrastructure hardening tests for the H6 autoresearch controller.

Covers the hand-off-latency fixes and safety fixes introduced by the infra
takeover round:

  * duplicate-controller guard: a live PID can never be displaced by a
    second controller because its heartbeat is stale;
  * monotonic event sequence uses a tail-read cache (O(1) per emit) and the
    live event log rotates losslessly instead of growing without bound;
  * Waiting telemetry is deduplicated (one event per task/status change);
  * incremental in-memory git commits (temp index) do not re-read/re-hash the
    complete archive on every evidence publish;
  * live publish is single-flight/off the main loop.

No GPU / network is used; all tests are pure CPU and use local bare repos.
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "autoresearch"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import evidence_sync as E  # noqa: E402
import h6_common as C  # noqa: E402
import lifecycle as L  # noqa: E402
import session_agent as SA  # noqa: E402
import state_machine as SM  # noqa: E402
from tests.test_h6_strict_gate_policy import make_real_result, _rows  # noqa: E402


class TestDuplicateControllerGuard(unittest.TestCase):
    def test_dead_pid_allows_takeover(self):
        live, why = L.detect_live_controller({"controller": {"run_id": "r", "pid": 99999999}})
        self.assertFalse(live)
        self.assertEqual(why, "pid_dead")

    def test_live_pid_with_stale_heartbeat_blocks_second_controller(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            hb = pathlib.Path(tmp.name) / "heartbeat.json"
            hb.write_text(json.dumps({
                "controller_run_id": "run-live",
                "last_heartbeat": "2020-01-01T00:00:00Z",
            }), encoding="utf-8")
            with mock.patch.object(L, "HEARTBEAT", hb):
                live, why = L.detect_live_controller(
                    {"controller": {"run_id": "run-live", "pid": __import__("os").getpid()}})
            self.assertTrue(live)
            self.assertEqual(why, "pid_alive_stale_heartbeat")
        finally:
            tmp.cleanup()

    def test_live_pid_with_fresh_heartbeat_blocks_second_controller(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            hb = pathlib.Path(tmp.name) / "heartbeat.json"
            hb.write_text(json.dumps({
                "controller_run_id": "run-live",
                "last_heartbeat": L.utc(),
            }), encoding="utf-8")
            with mock.patch.object(L, "HEARTBEAT", hb):
                live, why = L.detect_live_controller(
                    {"controller": {"run_id": "run-live", "pid": __import__("os").getpid()}})
            self.assertTrue(live)
            self.assertEqual(why, "fresh_heartbeat")
        finally:
            tmp.cleanup()


class TestEventLedger(unittest.TestCase):
    def _live(self, tmp, **kw):
        cfg = {"live_policy": {"branch": "autoresearch-live-test", "heartbeat_publish_seconds": 60,
                               "heartbeat_stale_seconds": 900}}
        return SM.LiveState(pathlib.Path(tmp), cfg=cfg, repo=pathlib.Path(tmp), publish_enabled=False, **kw)

    def test_seq_is_monotonic_and_cached_across_instances(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            live = self._live(tmp.name)
            for i in range(3):
                live.emit("T%d" % i)
            self.assertEqual(live._last_seq(), 3)
            live2 = self._live(tmp.name)
            self.assertEqual(live2._last_seq(), 3)
            live2.emit("T3")
            self.assertEqual(live2._last_seq(), 4)
            seqs = [e["seq"] for e in live2.events()]
            self.assertEqual(seqs, [1, 2, 3, 4])
        finally:
            tmp.cleanup()

    def test_event_log_rotates_losslessly(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            live = self._live(tmp.name)
            live.max_event_log_bytes = 600
            for i in range(12):
                live.emit("E%d" % i)
            self.assertTrue(list((live.dir_live / "EVENT_LOG_ARCHIVE").glob("*.jsonl")),
                            "event log should rotate past the threshold")
            self.assertLess(live.events_path.stat().st_size, 3 * live.max_event_log_bytes)
            # Seq stays monotonic across the rotation boundary.
            live.emit("after-rotation")
            seqs = [e["seq"] for e in live.events()]
            self.assertEqual(seqs[-1], 13)
            archives = list((live.dir_live / "EVENT_LOG_ARCHIVE").glob("*.jsonl"))
            # No event is lost: archive + active log together hold every event.
            archived = 0
            for p in archives:
                with open(p, encoding="utf-8") as fh:
                    archived += sum(1 for line in fh if line.strip())
            self.assertEqual(archived + len(seqs), 13)
        finally:
            tmp.cleanup()

    def test_emit_does_not_read_whole_event_log(self):
        """The old implementation read the entire (multi-MB) log per event."""
        tmp = tempfile.TemporaryDirectory()
        try:
            live = self._live(tmp.name)
            live.events_path.parent.mkdir(parents=True, exist_ok=True)
            live.events_path.write_text(
                "".join(json.dumps({"seq": i, "event": "OLD"}) + "\n" for i in range(1, 20001)),
                encoding="utf-8")
            reads = {"bytes": 0}
            real_open = open

            class CountingFile:
                def __init__(self, fh):
                    self._fh = fh

                def __enter__(self):
                    return self

                def __exit__(self, *a):
                    return self._fh.__exit__(*a)

                def __getattr__(self, name):
                    return getattr(self._fh, name)

                def read(self, *a):
                    data = self._fh.read(*a)
                    reads["bytes"] += len(data)
                    return data

            def fake_open(path, *a, **kw):
                fh = real_open(path, *a, **kw)
                if str(path) == str(live.events_path):
                    return CountingFile(fh)
                return fh

            with mock.patch("builtins.open", fake_open):
                live.emit("NEW")
            self.assertLess(reads["bytes"], 100000,
                            "emit must not read the whole event log (read=%d bytes)" % reads["bytes"])
        finally:
            tmp.cleanup()


class TestWaitTelemetry(unittest.TestCase):
    def test_emit_wait_once_deduplicates(self):
        L._WAIT_TELEMETRY.clear()
        seen = []

        def record(event, **kw):
            seen.append(event)

        with mock.patch.object(L, "live_event", side_effect=record):
            for _ in range(20):
                L._emit_wait_once("k", "EVOLVE_TASK_WAITING",
                                  details={"task_id": "t1", "queue_status": "pending"})
            self.assertEqual(seen, ["EVOLVE_TASK_WAITING"])
            L._emit_wait_once("k", "EVOLVE_TASK_WAITING",
                              details={"task_id": "t1", "queue_status": "claimed"})
            self.assertEqual(seen, ["EVOLVE_TASK_WAITING", "EVOLVE_TASK_WAITING"])

    def test_poll_agent_waiting_does_not_sleep_30s(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "lifecycle"
            rec = SA.write_task(life, {"kind": "candidate"}, kind="candidate",
                                candidate_id="C900", attempt=1)
            cand = {"id": "C900", "agent_task_id": rec["task_id"], "status": "agent_waiting"}
            state = {"current_candidate": "C900", "candidates": {"C900": cand}}
            L._WAIT_TELEMETRY.clear()
            events = []

            def record(event, **kw):
                events.append({"event": event, **kw})

            with mock.patch.object(L, "LIFECYCLE", life), \
                 mock.patch.object(L, "live_event", side_effect=record), \
                 mock.patch.object(L, "live_sync_candidate"):
                t0 = time.time()
                for _ in range(10):
                    L.poll_agent_waiting(state, cand)
                elapsed = time.time() - t0
            self.assertLess(elapsed, 1.0, "poll must not block the controller loop")
            self.assertEqual(len([e for e in events if e.get("event") == "AGENT_TASK_WAITING"]), 1)
        finally:
            tmp.cleanup()


def _git(repo, *args, **kw):
    return subprocess.run(["git"] + list(args), cwd=str(repo), check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw).stdout.decode()


class TestIncrementalCommit(unittest.TestCase):
    def test_make_commit_reads_only_changed_files(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name)
            _git(repo, "init", "-q")
            _git(repo, "config", "user.email", "test@example.com")
            _git(repo, "config", "user.name", "test")
            for i in range(60):
                p = repo / "old" / ("f%02d.txt" % i)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("old-%d\n" % i, encoding="utf-8")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "-m", "base")
            _git(repo, "branch", "test-evidence")

            calls = []
            real_git = E._git

            def counting(args, repo_path, **kw):
                calls.append(list(args)[0] if args else "")
                return real_git(args, repo_path, **kw)

            t0 = time.time()
            with mock.patch.object(E, "_git", side_effect=counting):
                commit, old = E._make_commit(repo, "test-evidence", {"new/n.txt": b"new\n"}, "incremental")
            elapsed = time.time() - t0
            self.assertLess(elapsed, 2.0)
            self.assertNotIn("cat-file", calls)
            self.assertEqual(calls.count("update-index"), 1)
            self.assertEqual(calls.count("hash-object"), 1)
            names = _git(repo, "ls-tree", "-r", "--name-only", commit).splitlines()
            self.assertEqual(len(names), 61)
            self.assertIn("new/n.txt", names)
            self.assertEqual(_git(repo, "show", "%s:old/f00.txt" % commit).strip(), "old-0")
        finally:
            tmp.cleanup()

    def test_publish_branch_ref_round_trip(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name) / "repo"
            repo.mkdir()
            _git(repo, "init", "-q")
            _git(repo, "config", "user.email", "test@example.com")
            _git(repo, "config", "user.name", "test")
            (repo / "a.txt").write_text("a", encoding="utf-8")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "-m", "base")
            commit = _git(repo, "rev-parse", "HEAD").strip()
            bare = pathlib.Path(tmp.name) / "remote.git"
            subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
            rec = E.publish_branch_ref(commit, "ar/C900-10ep", repo=repo, remote_url=str(bare))
            self.assertTrue(rec["ok"], rec)
            remote = subprocess.run(["git", "--git-dir", str(bare), "rev-parse", "refs/heads/ar/C900-10ep"],
                                    capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(remote, commit)
        finally:
            tmp.cleanup()

    def test_make_commit_no_parent_branch(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name)
            _git(repo, "init", "-q")
            _git(repo, "config", "user.email", "test@example.com")
            _git(repo, "config", "user.name", "test")
            (repo / "seed.txt").write_text("seed", encoding="utf-8")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "-m", "base")
            commit, old = E._make_commit(repo, "fresh-branch", {"a/b.txt": b"b"}, "first")
            self.assertIsNone(old)
            self.assertIn("a/b.txt", _git(repo, "ls-tree", "-r", "--name-only", commit))
        finally:
            tmp.cleanup()


class TestEvidenceSourceSnapshot(unittest.TestCase):
    def test_real_bundle_embeds_complete_source_snapshot(self):
        sha = C.git_head(ROOT)
        man = C.source_manifest_commit(sha)
        res = make_real_result("10ep", {0: {"P0": _rows("10ep", "P0", 0, 8),
                                            "P3": _rows("10ep", "P3", 0, 16)}})
        res["head"] = sha
        res["candidate_sha"] = sha
        res["manifest_sha256"] = man["manifest_sha256"]
        res["manifest_n_files"] = man["n_files"]
        files = E.bundle_from_result("T900", "10ep", res)
        errs = E.validate_bundle(files)
        self.assertEqual(errs, [])
        manj = json.loads(files["manifest.json"])
        self.assertEqual(manj["source_snapshot"]["status"], "INCLUDED")
        snap = json.loads(files["source_manifest.json"])
        self.assertEqual(snap["manifest_sha256"], man["manifest_sha256"])
        self.assertGreater(len(snap["files"]), 10)
        for rel in ("src/official_metrics.py", "fsccl74/run_h6_reset.py"):
            if rel in snap["files"]:
                self.assertIn("source_snapshot/" + rel, files)

    def test_tampered_source_snapshot_is_rejected(self):
        sha = C.git_head(ROOT)
        man = C.source_manifest_commit(sha)
        res = make_real_result("10ep", {0: {"P0": _rows("10ep", "P0", 0, 8),
                                            "P3": _rows("10ep", "P3", 0, 16)}})
        res["head"] = sha
        res["candidate_sha"] = sha
        res["manifest_sha256"] = man["manifest_sha256"]
        res["manifest_n_files"] = man["n_files"]
        files = E.bundle_from_result("T901", "10ep", res)
        victim = next(k for k in files if k.startswith("source_snapshot/"))
        files[victim] = b"tampered"
        self.assertTrue(any("hash mismatch" in x or "missing" in x for x in E.validate_bundle(files)))


class TestAsyncPublisher(unittest.TestCase):
    def test_live_maybe_publish_returns_immediately(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            calls = {"n": 0, "blocked": 0.0}

            class FakeLive:
                def attach_state(self, state):
                    self.state = state
                    return self

                def maybe_publish(self, force=False):
                    calls["n"] += 1
                    time.sleep(0.5)
                    return {"ok": True, "status": "SYNCED"}

            L._PUBLISH_STOP.clear()
            L._PUBLISH_WAKE.clear()
            with mock.patch.object(L, "_live", return_value=FakeLive()), \
                 mock.patch.object(L, "ACTIVE_STATE", {"status": "RUNNING"}):
                L.start_publish_worker()
                t0 = time.time()
                L.live_maybe_publish()
                self.assertLess(time.time() - t0, 0.2)
                deadline = time.time() + 3
                while calls["n"] == 0 and time.time() < deadline:
                    time.sleep(0.05)
                self.assertGreaterEqual(calls["n"], 1)
                # force path is synchronous
                t0 = time.time()
                L.live_maybe_publish(force=True)
                self.assertGreaterEqual(time.time() - t0, 0.4)
            L._PUBLISH_STOP.set()
            L._PUBLISH_WAKE.set()
            if L._PUBLISH_THREAD:
                L._PUBLISH_THREAD.join(timeout=2)
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
