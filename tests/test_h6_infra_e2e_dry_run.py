"""End-to-end dry-run of the H6 Executor-native autoresearch lifecycle.

Exercises the real Controller code paths on a temporary git repository with a
fake in-app Agent, a fake 10ep measurement and the real strict-gate/evaluator
fixtures (no GPU, no network, no production state):

  1. candidate task -> Agent output -> Controller commit -> 10ep screen
  2. 10ep gate pass -> 30ep -> 200ep -> RESEARCH_ACCEPTED
  3. 10ep gate fail -> evidence archive -> fused postmortem + next candidate
  4. hand-off timings: agent output consumed and verification started in
     bounded wall time (no 30 s poll / blocking GitHub publish).

The suite is a dry run of process wiring, not scientific evidence.
"""
import json
import os
import pathlib
import subprocess
import sys
import time
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "autoresearch"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402
import lifecycle as L  # noqa: E402
import native_agent as NA  # noqa: E402
import session_agent as SA  # noqa: E402
from tests.test_h6_native_agent import FAKE_AGENT, NativeFixture, _synth_result  # noqa: E402
from tests.test_h6_strict_gate_policy import make_real_result, _rows  # noqa: E402


def _ok_evidence(state, cand, stage, res=None, failure=None, report_path=None, meta_extra=None):
    rec = {"ok": True, "status": "SYNCED", "remote_verified": True,
           "remote_commit": "e" * 40, "branch": "autoresearch-evidence",
           "bundle_root": "x", "file_count": 38, "files": {}}
    state.setdefault("evidence_archive", {}).setdefault(cand["id"], {})[stage] = rec
    return rec


class TestE2EDryRun(NativeFixture):
    def setUp(self):
        super().setUp()
        self._saved = {k: getattr(L, k) for k in (
            "ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER", "EVENTS",
            "HEARTBEAT", "HERE", "LIVE", "ACTIVE_STATE", "_WAIT_TELEMETRY")}
        self._saved_croot, self._saved_cfg = C.ROOT, C.CFG
        L.ROOT = self.repo
        L.LIFECYCLE = self.lifecycle
        L.STATE_PATH = self.lifecycle / "state.json"
        L.LOGS = self.lifecycle / "logs"
        L.REPORTS = self.lifecycle / "reports"
        L.LEDGER = self.lifecycle / "LEDGER.md"
        L.EVENTS = self.lifecycle / "events.jsonl"
        L.HEARTBEAT = self.lifecycle / "heartbeat.json"
        ctrl_tools = self.base / "controller" / "tools" / "autoresearch"
        ctrl_tools.mkdir(parents=True, exist_ok=True)
        L.HERE = ctrl_tools
        L.LIVE = None
        L.ACTIVE_STATE = None
        L._WAIT_TELEMETRY.clear()
        C.ROOT = self.repo
        C.CFG = json.loads(json.dumps(C.CFG))
        C.CFG["native_agent"]["agent_mode"] = "session"
        C.CFG["native_agent"]["fused_evolve"] = True

    def tearDown(self):
        L.LIVE = None
        L.ACTIVE_STATE = None
        C.ROOT, C.CFG = self._saved_croot, self._saved_cfg
        for k, v in self._saved.items():
            setattr(L, k, v)
        super().tearDown()

    def _state(self, cid):
        head = self._head()
        cand = {
            "id": cid, "parent_sha": head, "parent_candidate": "foundation",
            "gate_policy": "v3_strict", "direction": "open_direction",
            "hypothesis": "placeholder", "status": "new", "stage_status": "10ep_screening",
            "branch": "ar/%s-10ep" % cid, "trials_seen": [], "trials": [],
            "launch_attempts": 0, "infra_retry_count": 0,
            "failure_context": "", "created_at": L.utc(), "updated_at": L.utc(),
            "lineage": {"foundation_sha": "f" * 40, "parent_sha": "a" * 40},
        }
        state = {
            "schema_version": 3, "gate_policy_version": "v3_strict",
            "policy_version": "v4_executor_native_enm1", "status": "RUNNING",
            "controller": {"run_id": "dry-run", "pid": __import__("os").getpid()},
            "current_candidate": cid, "candidates": {cid: cand},
            "foundation_checkpoint": {"sha": head, "kind": "foundation", "vector": {}},
            "best_checkpoint": {"sha": head, "search_score": 0.8, "vector": {}},
            "development_parent": {"sha": head}, "pareto_archive": [],
            "evidence_archive": {}, "next_index": int(cid[1:]) + 1, "accepted": None,
            "last_failed_candidate": None, "pending_postmortem": None,
            "evolve_task_id": None, "postmortem_task_id": None,
        }
        L.ACTIVE_STATE = state
        L._live().attach_state(state)
        L.live_transition(state, "IDLE")
        return state, cand

    def _head(self):
        return __import__("subprocess").run(
            ["git", "rev-parse", "HEAD"], cwd=str(self.repo), capture_output=True,
            check=True).stdout.decode().strip()

    def _submit_fake_agent(self, cid, task_id):
        env = dict(os.environ)
        env["H6_FAKE_AGENT_MODE"] = "candidate"
        env["H6_FAKE_AGENT_BEHAVIOR"] = "valid"
        proc = subprocess.run([sys.executable, FAKE_AGENT],
                              input=b"- candidate_id: %s\n" % cid.encode(),
                              cwd=str(self.repo), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, env=env, timeout=60)
        out, _ = NA.parse_agent_stdout(proc.stdout.decode("utf-8", "replace"))
        claim = SA.claim_task(self.lifecycle, task_id=task_id, agent_session_id="dry-run-session")
        self.assertIsNotNone(claim)
        ok, errs = SA.submit_output(self.lifecycle, task_id, out, claim_token=claim["claim_token"])
        self.assertTrue(ok, errs)

    def _fake_10ep(self, verdict):
        def _exec(cid, sha, log_path, timeout):
            res = _synth_result(sha, verdict)
            res["candidate_sha"] = sha
            _ident, _man = L._expected_experiment_identity(sha, "10ep", res.get("variant"), res.get("seeds") or [0])
            res["manifest_sha256"] = _man["manifest_sha256"]
            res["experiment_identity_hash"] = _ident["identity_hash"]
            art = L.LIFECYCLE / "verify" / sha[:12]
            art.mkdir(parents=True, exist_ok=True)
            (art / "result.json").write_text(json.dumps(res), encoding="utf-8")
            (art / "report.md").write_text("# synthetic 10ep\n", encoding="utf-8")
            return 0, False
        return _exec

    def _pass_result(self, stage):
        if stage == "30ep":
            rows = {0: {"P0": _rows("30ep", "P0", 0, 8, plus=0.8),
                        "P3": _rows("30ep", "P3", 0, 16, plus=0.8)}}
        else:
            rows = {
                0: {"P0": _rows("200ep", "P0", 0, 8, plus=0.8),
                    "P3": _rows("200ep", "P3", 0, 16, plus=0.8)},
                1: {"P0": _rows("200ep", "P0", 1, 8, plus=0.8),
                    "P3": _rows("200ep", "P3", 1, 16, plus=0.8)},
            }
        return make_real_result(stage, rows)

    def test_full_pass_chain_and_handoff_speed(self):
        state, cand = self._state("C880")
        t0 = time.time()
        L.run_agent_candidate(state, cand)
        self.assertEqual(cand["status"], "agent_waiting")
        task_id = cand["agent_task_id"]
        self._submit_fake_agent("C880", task_id)
        # hand-off 1: output file -> candidate commit + 10ep running
        with mock.patch.object(L, "_execute_10ep_measurement", side_effect=self._fake_10ep("pass")), \
             mock.patch.object(L, "sync_stage_evidence", side_effect=_ok_evidence):
            L.poll_agent_waiting(state, cand)
            self.assertEqual(cand["status"], "stage10_running")
            self.assertTrue(cand.get("candidate_sha"))
            L.run_stage10_verification(state, cand)
        handoff_1 = time.time() - t0
        self.assertEqual(cand["status"], "stage30_running", cand.get("stage_status"))
        # 30ep + 200ep through the real validate_loop
        canned = {"30ep": self._pass_result("30ep"), "200ep": self._pass_result("200ep")}

        def fake_run_validation(st, c, stage):
            return {"kind": "result", "result": canned[stage], "rc": 0}

        with mock.patch.object(L, "run_validation", side_effect=fake_run_validation), \
             mock.patch.object(L, "sync_stage_evidence_blocking", side_effect=_ok_evidence):
            L.validate_loop(state, cand, "30ep")
            self.assertEqual(cand["status"], "stage200_running")
            L.validate_loop(state, cand, "200ep")
        self.assertEqual(state["status"], "ACCEPTED")
        self.assertEqual(cand["status"], "accepted")
        self.assertLess(handoff_1, 20.0,
                        "agent output -> verification start hand-off took %.1fs" % handoff_1)

    def test_gate_fail_creates_next_candidate_and_waits_without_spam(self):
        state, cand = self._state("C890")
        L.run_agent_candidate(state, cand)
        self._submit_fake_agent("C890", cand["agent_task_id"])
        with mock.patch.object(L, "_execute_10ep_measurement", side_effect=self._fake_10ep("fail")), \
             mock.patch.object(L, "sync_stage_evidence", side_effect=_ok_evidence):
            L.poll_agent_waiting(state, cand)
            L.run_stage10_verification(state, cand)
        self.assertEqual(cand["status"], "stage10_failed")
        self.assertEqual(state["pending_postmortem"], "C890")
        # Failure boundary -> fused evolve task for the next candidate.
        L._WAIT_TELEMETRY.clear()
        events = []

        def record(event, **kw):
            events.append({"event": event, **kw})

        with mock.patch.object(L, "live_event", side_effect=record):
            done = L.maybe_run_evolve(state)
            for _ in range(25):
                L.maybe_run_evolve(state)
        self.assertFalse(done)
        self.assertTrue(state.get("evolve_task_id", "").startswith("evolve_C891"))
        self.assertEqual(len([e for e in events if e["event"] == "EVOLVE_TASK_WAITING"]), 1,
                         "waiting telemetry must not spam the event ledger")


if __name__ == "__main__":
    unittest.main()
