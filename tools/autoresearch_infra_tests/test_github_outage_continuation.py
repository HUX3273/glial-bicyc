#!/usr/bin/env python3
"""GitHub-outage continuation tests: local-first evidence with deferred sync outbox.

Covers:
  * _evidence_local_ready / _evidence_local_commit_check / _mark_evidence_deferred;
  * StateMachine.record_decision accepting a locally-committed deferred bundle
    (recorded honestly as remote_verified=false, sync_deferred=true) while still
    rejecting a bare SYNC_PENDING record;
  * _archive_and_complete_stage10 proceeding with Gate decisions on local evidence
    for both failed and passed 10ep outcomes;
  * resume_stage10_sync_pending reusing the existing local evidence commit
    (no bundle regeneration / commit churn) and continuing to the decision;
  * sync_stage_evidence_blocking returning a deferred record immediately instead
    of looping forever (and still retrying when continuation is disabled);
  * deferred outbox retry: success flips the record to SYNCED/remote_verified,
    failure applies exponential backoff without blocking the caller;
  * _maybe_sync_memory_outcome exponential backoff during a GitHub outage;
  * evidence_sync.retry_stage_bundle_sync re-reading the local commit tree and
    rejecting a hash-mismatched record.
"""
import copy
import hashlib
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
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402
import lifecycle as L  # noqa: E402
import state_machine as SM  # noqa: E402
from test_dual_lifecycle_flows import _Fixtures, _make_stage_fixture, MAIN_REPO, _git  # noqa: E402


class GitHubOutageContinuationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _Fixtures.paths()

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self._td.name) / "repo"
        subprocess.run(["git", "clone", "--quiet", str(MAIN_REPO), str(self.repo)],
                       check=True, capture_output=True, timeout=120)
        head = _git("rev-parse", "HEAD", cwd=TOOLS.parent.parent)
        _git("checkout", "--detach", "-q", head, cwd=self.repo)
        _git("config", "user.name", "OutageTest", cwd=self.repo)
        _git("config", "user.email", "outage@test.local", cwd=self.repo)
        self.life = self.repo / "autoresearch-lifecycle"
        for d in (self.life / "logs", self.life / "reports", self.life / "live" / "LIVE",
                  self.life / "live" / "decisions", self.life / "memory",
                  self.life / "agents" / "tasks", self.life / "verify"):
            d.mkdir(parents=True, exist_ok=True)
        self.base_sha = _git("rev-parse", "HEAD", cwd=self.repo)

        self._saved_L = {k: getattr(L, k) for k in
                         ("ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER",
                          "EVENTS", "HEARTBEAT", "LIVE", "_SUPERVISOR")}
        self._saved_CROOT = L.C.ROOT
        self._saved_cfg_ev = copy.deepcopy(L.C.CFG.get("evidence_policy"))
        self._saved_fn = {
            "sync_ev": L.sync_stage_evidence,
            "sync_ev_blk": L.sync_stage_evidence_blocking,
            "sync_mem": L._sync_memory_to_github,
            "retry_sleep": L._evidence_retry_sleep,
            "retry_bundle": L.E.retry_stage_bundle_sync,
            "push_tip": L.E.push_branch_tip_and_verify_bundles,
            "load_token": L.E._load_token,
        }
        L.ROOT = self.repo
        L.C.ROOT = self.repo
        L.LIFECYCLE = self.life
        L.STATE_PATH = self.life / "state.json"
        L.LOGS = self.life / "logs"
        L.REPORTS = self.life / "reports"
        L.LEDGER = self.life / "LEDGER.md"
        L.EVENTS = self.life / "events.jsonl"
        L.HEARTBEAT = self.life / "heartbeat.json"
        L._SUPERVISOR = None
        # Never allow tests to reach the network or read a real token.
        L.E._load_token = lambda: ""
        self.st = self._base_state()
        L.LIVE = SM.LiveState(self.life, cfg=L.C.CFG, repo=self.repo, publish_enabled=False)
        L.LIVE.sync_from_legacy(self.st, controller_alive=False)
        if hasattr(L.LIVE, "attach_state"):
            L.LIVE.attach_state(self.st)

    def tearDown(self):
        L.sync_stage_evidence = self._saved_fn["sync_ev"]
        L.sync_stage_evidence_blocking = self._saved_fn["sync_ev_blk"]
        L._sync_memory_to_github = self._saved_fn["sync_mem"]
        L._evidence_retry_sleep = self._saved_fn["retry_sleep"]
        L.E.retry_stage_bundle_sync = self._saved_fn["retry_bundle"]
        L.E.push_branch_tip_and_verify_bundles = self._saved_fn["push_tip"]
        L.E._load_token = self._saved_fn["load_token"]
        L.C.ROOT = self._saved_CROOT
        L.C.CFG["evidence_policy"] = self._saved_cfg_ev
        for k, v in self._saved_L.items():
            setattr(L, k, v)
        time.sleep(0.05)
        self._td.cleanup()

    # ------------------------------------------------------------------ helpers
    def _base_state(self):
        return {
            "schema": 3, "schema_version": 3, "status": "RUNNING", "controller_state": "IDLE",
            "controller": {"run_id": "outage_test_run", "pid": os.getpid()},
            "foundation_sha": self.base_sha,
            "foundation_checkpoint": {"sha": self.base_sha, "candidate_id": "foundation", "vector": {}},
            "best_checkpoint": {"sha": self.base_sha, "candidate_id": "foundation",
                                "vector": {}, "search_score": 0.0},
            "development_parent": {"sha": self.base_sha, "candidate_id": "foundation", "vector": {}},
            "next_index": 900, "candidates": {}, "current_candidate": None, "accepted": None,
            "pareto_archive": [], "evidence_archive": {},
            "gate_policy_version": "v3_strict", "policy_version": "v3_stage_dependent",
            "lanes": {
                "A": {"lane_id": "A", "enabled": True, "state": "IDLE", "current_candidate": None,
                      "pending_postmortem": None, "evolve_task_id": None, "error": None,
                      "active_experiment_ids": [], "last_failed_candidate": None},
                "B": {"lane_id": "B", "enabled": False, "state": "IDLE", "current_candidate": None,
                      "pending_postmortem": None, "evolve_task_id": None, "error": None,
                      "active_experiment_ids": [], "last_failed_candidate": None},
            },
            "experiments": {},
        }

    def _local_bundle_commit(self, cid, stage, res):
        """Create a local evidence commit (bundle/result.json + manifest.json) like sync_stage_bundle."""
        res_bytes = json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8")
        res_sha = hashlib.sha256(res_bytes).hexdigest()
        man_bytes = json.dumps({"artifacts": {"result_sha256": res_sha}}, indent=1).encode("utf-8")
        man_sha = hashlib.sha256(man_bytes).hexdigest()

        def blob_write(data):
            pr = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=str(self.repo),
                                input=data, stdout=subprocess.PIPE, check=True, timeout=30)
            return pr.stdout.decode().strip()

        b_res = blob_write(res_bytes)
        b_man = blob_write(man_bytes)
        lines = ("100644 blob %s\tresult.json\n100644 blob %s\tmanifest.json\n" % (b_res, b_man)).encode()
        inner_tree = subprocess.run(["git", "mktree"], cwd=str(self.repo), input=lines,
                                    stdout=subprocess.PIPE, check=True, timeout=30).stdout.decode().strip()
        outer_in = ("040000 tree %s\tbundle\n" % inner_tree).encode()
        tree_in = subprocess.run(["git", "mktree"], cwd=str(self.repo), input=outer_in,
                                 stdout=subprocess.PIPE, check=True, timeout=30).stdout.decode().strip()
        commit = subprocess.run(["git", "commit-tree", tree_in, "-m", "outage test evidence"],
                                cwd=str(self.repo), stdout=subprocess.PIPE, check=True,
                                timeout=30).stdout.decode().strip()
        d = self.life / "evidence" / cid / stage
        d.mkdir(parents=True, exist_ok=True)
        (d / "result.json").write_bytes(res_bytes)
        return {
            "ok": False, "status": "SYNC_PENDING", "branch": "autoresearch-evidence",
            "candidate_id": cid, "stage": stage, "commit": commit, "previous_commit": None,
            "remote_verified": False, "remote_commit": None, "bundle_root": "bundle/",
            "file_count": 2, "files": {"result.json": res_sha, "manifest.json": man_sha},
            "error": ("git push failed (128): fatal: unable to access "
                      "'https://github.com/HUX3273/glial-bicyc.git/': "
                      "OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443"),
        }

    def _write_verify_artifact(self, sha, res):
        res = copy.deepcopy(res)
        ident, man = L._expected_experiment_identity(
            sha, "10ep", res["variant"], [int(x) for x in res["seeds"]])
        res["head"] = sha
        res["manifest_sha256"] = man["manifest_sha256"]
        res["experiment_identity_hash"] = ident["identity_hash"]
        res["stage"] = "10ep"
        d = self.life / "verify" / sha[:12]
        d.mkdir(parents=True, exist_ok=True)
        (d / "result.json").write_text(json.dumps(res), encoding="utf-8")
        return res

    def _events(self):
        p = self.life / "events.jsonl"
        if not p.is_file():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

    # -------------------------------------------------------------------- tests
    def test_01_evidence_local_ready_and_mark_deferred(self):
        res = _make_stage_fixture("10ep", R.ALGORITHM_GATE_FAILED)
        ev = self._local_bundle_commit("C901", "10ep", res)
        self.assertTrue(L._evidence_local_ready(ev))
        self.assertTrue(L._evidence_local_commit_check(ev))
        self.assertTrue(L._evidence_usable(ev))
        self.assertFalse(L._evidence_local_ready({"ok": True}))
        self.assertFalse(L._evidence_local_ready(
            {"ok": False, "commit": "x", "bundle_root": "b/", "files": {"result.json": "h"}}))
        bad = dict(ev)
        bad["files"] = dict(ev["files"], **{"result.json": "0" * 64})
        self.assertFalse(L._evidence_local_commit_check(bad))

        cand = {"id": "C901", "lane_id": "A", "parent_sha": self.base_sha,
                "status": "stage10_running", "hypothesis": "h"}
        self.st["candidates"]["C901"] = cand
        ev2 = L._mark_evidence_deferred(self.st, cand, "10ep", ev)
        self.assertTrue(ev2["sync_deferred"])
        self.assertTrue(ev2["local_commit_verified"])
        self.assertFalse(ev2["remote_verified"])
        self.assertEqual(ev2["commit"], ev["commit"])
        self.assertEqual(self.st["evidence_archive"]["C901"]["10ep"]["commit"], ev["commit"])
        self.assertEqual(cand["evidence_deferred_remote_sync"]["stage"], "10ep")
        self.assertTrue(any(e.get("event") == "evidence_sync_deferred" for e in self._events()))

    def test_02_record_decision_requires_remote_or_deferred_local_evidence(self):
        cand = {"id": "C902", "candidate_sha": self.base_sha, "parent_sha": self.base_sha,
                "gate_policy": "v3_strict"}
        gi = {"verdict": R.ALGORITHM_GATE_FAILED, "reasons": ["coverage"], "vector": {"d_A_last": -1.0}}
        pending = {"ok": False, "status": "SYNC_PENDING", "commit": "a" * 40,
                   "files": {"manifest.json": "x"}, "bundle_root": "b/"}
        with self.assertRaises(RuntimeError):
            L._live().record_decision(cand, "10ep", gi, evidence=pending)
        # even a deferred flag without local commit verification must be rejected
        with self.assertRaises(RuntimeError):
            L._live().record_decision(cand, "10ep", gi, evidence=dict(pending, sync_deferred=True))
        res = _make_stage_fixture("10ep", R.ALGORITHM_GATE_FAILED)
        ev = self._local_bundle_commit("C902", "10ep", res)
        ev.update({"sync_deferred": True, "local_commit_verified": True})
        dec = L._live().record_decision(cand, "10ep", gi, evidence=ev)
        self.assertEqual(dec["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertFalse(dec["evidence_sync"]["remote_verified"])
        self.assertTrue(dec["evidence_sync"]["sync_deferred"])
        self.assertEqual(dec["evidence_sync"]["commit"], ev["commit"])

    def test_03_archive_stage10_deferred_evidence_fail_and_pass(self):
        # failure outcome: archived and postmortem queued despite GitHub being blocked
        res = _make_stage_fixture("10ep", R.ALGORITHM_GATE_FAILED)
        cand = {"id": "C903", "lane_id": "A", "status": "stage10_running",
                "stage_status": "10ep_screening", "candidate_sha": self.base_sha,
                "parent_sha": self.base_sha, "gate_policy": "v3_strict",
                "hypothesis": "h", "trials": []}
        self.st["candidates"]["C903"] = cand
        self.st["lanes"]["A"]["current_candidate"] = "C903"
        ev = self._local_bundle_commit("C903", "10ep", res)
        L.sync_stage_evidence = lambda *a, **k: dict(ev)
        gi = R.evaluate_gate("10ep", res, C.CFG, policy="v3_strict")
        L._archive_and_complete_stage10(self.st, cand, res, gi, True, [])
        self.assertEqual(cand["status"], "stage10_failed")
        self.assertEqual(cand["stage_status"], R.ALGORITHM_GATE_FAILED)
        rec = self.st["evidence_archive"]["C903"]["10ep"]
        self.assertTrue(rec["sync_deferred"])
        self.assertFalse(rec["ok"])
        self.assertFalse(rec["remote_verified"])
        dec = L._live().has_decision("C903", "10ep")
        self.assertIsNotNone(dec)
        self.assertTrue(dec["evidence_sync"]["sync_deferred"])
        self.assertFalse(dec["evidence_sync"]["remote_verified"])
        self.assertEqual(dec["evidence_sync"]["commit"], ev["commit"])
        self.assertEqual(dec["evidence_commit_sha"], ev["commit"])
        self.assertTrue(dec["evidence_sync_deferred"])
        self.assertFalse(dec["evidence_remote_verified"])

        # passing outcome: promoted to 30ep even with remote push pending
        res_p = _make_stage_fixture("10ep", R.STAGE_PASSED)
        cand2 = {"id": "C904", "lane_id": "A", "status": "stage10_running",
                 "stage_status": "10ep_screening", "candidate_sha": self.base_sha,
                 "parent_sha": self.base_sha, "gate_policy": "v3_strict",
                 "hypothesis": "h2", "trials": []}
        self.st["candidates"]["C904"] = cand2
        self.st["lanes"]["A"]["current_candidate"] = "C904"
        ev2 = self._local_bundle_commit("C904", "10ep", res_p)
        L.sync_stage_evidence = lambda *a, **k: dict(ev2)
        gi2 = R.evaluate_gate("10ep", res_p, C.CFG, policy="v3_strict")
        L._archive_and_complete_stage10(self.st, cand2, res_p, gi2, True, [])
        self.assertEqual(cand2["status"], "stage30_running")
        self.assertEqual(cand2["stage_status"], "30ep_confirmation")
        self.assertEqual(cand2["stage10_summary"]["gate_verdict"], R.STAGE_PASSED)
        dec2 = L._live().has_decision("C904", "10ep")
        self.assertTrue(dec2["gate_pass"])
        self.assertTrue(dec2["evidence_sync"]["sync_deferred"])
        self.assertEqual(dec2["evidence_sync"]["commit"], ev2["commit"])

    def test_04_resume_sync_pending_reuses_local_commit_and_continues(self):
        res = self._write_verify_artifact(
            self.base_sha, _make_stage_fixture("10ep", R.ALGORITHM_GATE_FAILED))
        ev = self._local_bundle_commit("C905", "10ep", res)
        cand = {"id": "C905", "lane_id": "A", "status": "stage10_sync_pending",
                "stage_status": "SYNC_PENDING", "pending_evidence_stage": "10ep",
                "candidate_sha": self.base_sha, "parent_sha": self.base_sha,
                "gate_policy": "v3_strict", "hypothesis": "h", "trials": [],
                "sibling_group_id": "SG-test", "retry_after_epoch": time.time() + 999}
        self.st["candidates"]["C905"] = cand
        self.st["evidence_archive"]["C905"] = {"10ep": ev}
        self.st["lanes"]["A"]["current_candidate"] = "C905"
        called = {"retry": 0}

        def fake_retry(rec, **kw):
            called["retry"] += 1
            out = dict(rec)
            out.update({"ok": False, "status": "SYNC_PENDING",
                        "error": "fatal: unable to access ... SSL_ERROR_SYSCALL"})
            return out

        L.E.retry_stage_bundle_sync = fake_retry

        def must_not_regenerate(*a, **k):
            raise AssertionError("resume must reuse the local evidence commit, not regenerate")

        L.sync_stage_evidence = must_not_regenerate
        L.resume_stage10_sync_pending(self.st, cand)
        self.assertEqual(called["retry"], 1)
        self.assertEqual(cand["status"], "stage10_failed")
        self.assertNotIn("pending_evidence_stage", cand)
        self.assertNotIn("retry_after_epoch", cand)
        rec = self.st["evidence_archive"]["C905"]["10ep"]
        self.assertTrue(rec["sync_deferred"])
        self.assertEqual(rec["commit"], ev["commit"])
        dec = L._live().has_decision("C905", "10ep")
        self.assertIsNotNone(dec)
        self.assertTrue(dec["evidence_sync"]["sync_deferred"])
        self.assertEqual(dec["evidence_sync"]["commit"], ev["commit"])

    def test_05_sync_stage_evidence_blocking_returns_deferred(self):
        res = _make_stage_fixture("30ep", R.ALGORITHM_GATE_FAILED)
        cand = {"id": "C906", "lane_id": "A", "status": "stage30_running",
                "candidate_sha": self.base_sha, "parent_sha": self.base_sha,
                "gate_policy": "v3_strict"}
        self.st["candidates"]["C906"] = cand
        ev = self._local_bundle_commit("C906", "30ep", res)
        calls = {"n": 0}

        def fake_sync(*a, **k):
            calls["n"] += 1
            return dict(ev)

        L.sync_stage_evidence = fake_sync
        t0 = time.time()
        rec = L.sync_stage_evidence_blocking(self.st, cand, "30ep", res=res)
        self.assertLess(time.time() - t0, 2.0)
        self.assertEqual(calls["n"], 1)
        self.assertTrue(rec["sync_deferred"])
        self.assertFalse(rec["ok"])
        self.assertFalse(rec["remote_verified"])
        self.assertTrue(self.st["evidence_archive"]["C906"]["30ep"]["sync_deferred"])

        # With continuation disabled the old retry loop behavior is preserved.
        L.C.CFG["evidence_policy"]["continue_when_github_blocked"] = False
        cnt = {"n": 0}

        def fake_sync_loop(*a, **k):
            cnt["n"] += 1
            if cnt["n"] >= 2:
                raise RuntimeError("loop_retried")
            return dict(ev)

        L.sync_stage_evidence = fake_sync_loop
        L._evidence_retry_sleep = lambda: 0.01
        with self.assertRaises(RuntimeError) as ctx:
            L.sync_stage_evidence_blocking(self.st, cand, "30ep", res=res)
        self.assertIn("loop_retried", str(ctx.exception))

    def test_06_retry_deferred_evidence_sync_verifies_and_backs_off(self):
        res = _make_stage_fixture("10ep", R.ALGORITHM_GATE_FAILED)
        ev = self._local_bundle_commit("C907", "10ep", res)
        ev.update({"sync_deferred": True, "local_commit_verified": True})
        cand = {"id": "C907", "lane_id": "A", "parent_sha": self.base_sha,
                "status": "stage10_failed", "hypothesis": "h",
                "evidence_deferred_remote_sync": {"stage": "10ep", "commit": ev["commit"]}}
        self.st["candidates"]["C907"] = cand
        self.st["evidence_archive"]["C907"] = {"10ep": ev}
        calls = {"n": 0}

        def push_fail(branch, recs, **kw):
            calls["n"] += 1
            return {"ok": False, "status": "SYNC_PENDING", "verified": [], "unverified": [],
                    "error": "TLS blocked"}

        L.E.push_branch_tip_and_verify_bundles = push_fail
        self.assertFalse(L._retry_deferred_evidence_sync(self.st))
        self.assertEqual(calls["n"], 1)
        ds = self.st["deferred_sync"]
        self.assertEqual(ds["attempts"], 1)
        self.assertEqual(ds["pending_count"], 1)
        self.assertGreater(ds["next_attempt_epoch"], time.time())
        # not due yet -> no second network call
        self.assertFalse(L._retry_deferred_evidence_sync(self.st))
        self.assertEqual(calls["n"], 1)
        # force due -> second failure doubles the backoff
        ds["next_attempt_epoch"] = 0
        self.assertFalse(L._retry_deferred_evidence_sync(self.st))
        self.assertEqual(calls["n"], 2)
        self.assertEqual(ds["attempts"], 2)
        self.assertGreaterEqual(ds["next_attempt_epoch"] - time.time(), 50.0)

        # success flips record to SYNCED/remote_verified with the same commit
        L.E.push_branch_tip_and_verify_bundles = lambda branch, recs, **kw: {
            "ok": True, "status": "SYNCED", "remote_tip": recs[0]["commit"],
            "remote_verified": True, "verified": list(range(len(recs))), "unverified": []}
        ds["next_attempt_epoch"] = 0
        self.assertTrue(L._retry_deferred_evidence_sync(self.st))
        rec = self.st["evidence_archive"]["C907"]["10ep"]
        self.assertTrue(rec["ok"])
        self.assertTrue(rec["remote_verified"])
        self.assertEqual(rec["remote_commit"], ev["commit"])
        self.assertIsNone(rec["error"])
        self.assertEqual(self.st["deferred_sync"]["attempts"], 0)
        self.assertEqual(self.st["deferred_sync"]["pending_count"], 0)
        self.assertNotIn("evidence_deferred_remote_sync", cand)
        self.assertIsNotNone(cand.get("evidence_deferred_resolved_utc"))
        self.assertTrue(any(e.get("event") == "evidence_sync" and e.get("event_result") == "SYNCED"
                            for e in self._events()))

    def test_07_memory_sync_outcome_backoff(self):
        self.st["candidates"]["C908"] = {"id": "C908", "lane_id": "A", "status": "stage10_failed",
                                         "parent_sha": self.base_sha, "hypothesis": "h"}
        self.st["lanes"]["A"]["last_failed_candidate"] = "C908"
        calls = {"n": 0}

        def fake_sync(state):
            calls["n"] += 1
            ms = state.setdefault("memory_sync", {})
            ms.update({"status": "SYNC_PENDING", "commit": None,
                       "error": "TLS blocked", "updated_utc": L.utc()})
            return {"ok": False, "status": "SYNC_PENDING", "error": "TLS blocked"}

        L._sync_memory_to_github = fake_sync
        L._maybe_sync_memory_outcome(self.st)
        self.assertEqual(calls["n"], 1)
        self.assertEqual(self.st["memory_sync"]["attempts"], 1)
        self.assertGreater(self.st["memory_sync"]["next_attempt_epoch"], time.time())
        L._maybe_sync_memory_outcome(self.st)
        self.assertEqual(calls["n"], 1, "backoff must skip immediate retry")
        # force due + success resets attempts/backoff
        self.st["memory_sync"]["next_attempt_epoch"] = 0
        self.st["memory_sync"]["last_attempt_epoch"] = 0

        def fake_ok(state):
            calls["n"] += 1
            ms = state.setdefault("memory_sync", {})
            ms.update({"status": "SYNCED", "commit": "c" * 40, "error": None,
                       "updated_utc": L.utc()})
            return {"ok": True, "status": "SYNCED", "commit": "c" * 40}

        L._sync_memory_to_github = fake_ok
        L._maybe_sync_memory_outcome(self.st)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(self.st["memory_sync"]["status"], "SYNCED")
        self.assertEqual(self.st["memory_sync"]["attempts"], 0)

    def test_08_retry_stage_bundle_sync_local_commit_reuse(self):
        res = _make_stage_fixture("10ep", R.ALGORITHM_GATE_FAILED)
        ev = self._local_bundle_commit("C909", "10ep", res)
        out = L.E.retry_stage_bundle_sync(ev, repo=self.repo)
        self.assertFalse(out["ok"])
        self.assertEqual(out["commit"], ev["commit"])
        self.assertIn("token", (out.get("error") or "").lower())
        bad = dict(ev)
        bad["files"] = dict(ev["files"], **{"result.json": "f" * 64})
        out2 = L.E.retry_stage_bundle_sync(bad, repo=self.repo)
        self.assertFalse(out2["ok"])
        self.assertIn("hash mismatch", out2["error"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
