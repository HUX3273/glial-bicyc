"""ENM-2 in-app session Agent backend: task queue + Controller integration.

CPU-only synthetic tests; no CLI, no GPU, no model/network calls.
"""
import json
import os
import pathlib
import subprocess
import sys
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
import native_agent as NA  # noqa: E402
import session_agent as SA  # noqa: E402
import lifecycle as L  # noqa: E402
import research_memory as RM  # noqa: E402
from tests.test_h6_native_agent import NativeFixture, FAKE_AGENT, _synth_result  # noqa: E402


def _valid_candidate_output(cid="C800"):
    return {
        "candidate_id": cid, "status": "IMPLEMENTATION_READY",
        "scientific_hypothesis": "Composition-aware residual projection stabilizes transport moments.",
        "mathematical_derivation": "Projecting the closure residual onto the moment subspace bounds drift by O(eps^2).",
        "mechanism_design": "Track closure residual and subtract its covariance-projected part before regeneration.",
        "predicted_effects": {"P0": "A_last and A_inc improve.", "P3": "F_last decreases.",
                              "long_horizon": "P0 coverage stays above 50%."},
        "falsification_conditions": ["No positive P0/P3 signal with non-zero residual counter."],
        "implementation_summary": "Added residual state and wrote the candidate card.",
        "changed_files": ["src/approach/example.py"],
        "verification_plan": "Run the registered 10ep seed0 P0/P3 screens.",
        "knowledge_contribution": {"validated_facts": ["C005 P0 coverage drop"],
                                   "new_hypotheses": ["covariance-aware residual projection"],
                                   "unresolved_questions": ["safe residual magnitude"],
                                   "do_not_repeat": ["plain affine anchor reparameterization"]},
        "research_notes": "In-app session agent synthetic candidate.",
    }


def _valid_postmortem_output(cid="C810", stage="10ep"):
    return {
        "candidate_id": cid, "stage": stage, "verdict": R.ALGORITHM_GATE_FAILED,
        "analysis_summary": "The mechanism activated but did not improve long-horizon P0 coverage.",
        "validated_facts": ["P0 terminal coverage was below 50% in this failure"],
        "falsified_hypotheses": ["residual-only correction is sufficient"],
        "lessons": ["Control P0 terminal coverage before adding residual terms"],
        "unresolved_questions": ["which term stabilizes P0 coverage without hurting P3"],
        "recommended_next_directions": ["covariance-aware residual normalization"],
        "do_not_repeat": ["residual-only correction without coverage control"],
    }


class TestSessionAgentQueue(unittest.TestCase):
    def setUp(self):
        self._infra_saved = dict(C.CFG.get("infra_policy") or {})
        C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False
        self.tmp = tempfile.TemporaryDirectory()
        self.life = pathlib.Path(self.tmp.name) / "lifecycle"

    def tearDown(self):
        C.CFG["infra_policy"] = self._infra_saved
        self.tmp.cleanup()

    def test_validation_a_interrupted_session_recovers_without_duplicate_submission(self):
        """Validation A: a dead Agent session must not lose or duplicate a task."""
        rec = SA.write_task(self.life, {"kind": "candidate", "candidate_id": "C802"},
                            kind="candidate", candidate_id="C802", attempt=1)
        first = SA.claim_task(self.life, task_id=rec["task_id"], agent_session_id="dead-session")
        self.assertEqual(first["status"], "claimed")
        # session dies before submit; no output exists
        self.assertIsNone(SA.read_output(self.life, rec["task_id"]))
        # simulate TTL expiry and recovery by a fresh session
        path = SA.tasks_dir(self.life) / (rec["task_id"] + ".json")
        stale = json.loads(path.read_text(encoding="utf-8"))
        stale["claimed_utc"] = "2000-01-01T00:00:00Z"
        stale["lease_expires_epoch"] = 0
        path.write_text(json.dumps(stale), encoding="utf-8")
        self.assertIn(rec["task_id"], SA.reclaim_stale(self.life))
        second = SA.claim_task(self.life, task_id=rec["task_id"], agent_session_id="fresh-session")
        self.assertEqual(second["task_id"], rec["task_id"])
        ok, errs = SA.submit_output(self.life, rec["task_id"], _valid_candidate_output("C802"),
                                    claim_token=second["claim_token"])
        self.assertTrue(ok, errs)
        # exactly one output, one done task; re-claim is impossible
        self.assertIsNone(SA.claim_task(self.life, agent_session_id="late-session"))
        self.assertEqual(len(list(SA.tasks_dir(self.life).glob("*.output.json"))), 1)
        self.assertEqual(SA.task_status(self.life, rec["task_id"]), "done")

    def test_queue_claim_submit_roundtrip_and_exclusivity(self):
        rec = SA.write_task(self.life, {"kind": "candidate", "candidate_id": "C800"},
                            kind="candidate", candidate_id="C800", attempt=1)
        self.assertEqual(rec["status"], "pending")
        self.assertEqual(len(SA.list_pending(self.life)), 1)
        claimed = SA.claim_task(self.life, agent_session_id="session-A")
        self.assertEqual(claimed["task_id"], rec["task_id"])
        self.assertEqual(claimed["claimed_by"], "session-A")
        self.assertIsNone(SA.claim_task(self.life, agent_session_id="session-B"))
        ok, errs = SA.submit_output(self.life, rec["task_id"], _valid_candidate_output("C800"),
                                    claim_token=claimed["claim_token"])
        self.assertTrue(ok, errs)
        self.assertEqual(SA.task_status(self.life, rec["task_id"]), "done")
        out = SA.read_output(self.life, rec["task_id"])
        self.assertEqual(out["output"]["candidate_id"], "C800")
        self.assertEqual(SA.list_pending(self.life), [])

    def test_invalid_output_is_rejected_and_task_reclaimable(self):
        rec = SA.write_task(self.life, {}, kind="postmortem", candidate_id="C801", attempt=1)
        claimed = SA.claim_task(self.life, task_id=rec["task_id"])
        # Wrong token must still be rejected (concurrency fencing preserved).
        bad = _valid_postmortem_output("C801")
        ok_tok, errs_tok = SA.submit_output(self.life, rec["task_id"], bad, claim_token="wrong-token")
        self.assertFalse(ok_tok)
        self.assertTrue(errs_tok)
        # Mechanical schema gaps (empty lessons) are auto-filled from summary, never rejected.
        bad["lessons"] = []
        ok, errs = SA.submit_output(self.life, rec["task_id"], bad, claim_token=claimed["claim_token"])
        self.assertTrue(ok, errs)
        self.assertTrue(SA.read_output(self.life, rec["task_id"])["output"]["lessons"])
        # Mark back to claimed to exercise stale-lease reclaim behavior below.
        tp = SA.tasks_dir(self.life) / (rec["task_id"] + ".json")
        rec_now = json.loads(tp.read_text(encoding="utf-8"))
        rec_now["status"] = "claimed"
        rec_now["claim_token"] = claimed["claim_token"]
        rec_now["lease_expires_epoch"] = 0
        tp.write_text(json.dumps(rec_now), encoding="utf-8")
        out_p = SA.tasks_dir(self.life) / (rec["task_id"] + ".output.json")
        if out_p.exists():
            out_p.unlink()
        # expired claim returns to pending
        stale = json.loads((SA.tasks_dir(self.life) / (rec["task_id"] + ".json")).read_text(encoding="utf-8"))
        stale["claimed_utc"] = "2000-01-01T00:00:00Z"
        stale["lease_expires_epoch"] = 0
        (SA.tasks_dir(self.life) / (rec["task_id"] + ".json")).write_text(
            json.dumps(stale), encoding="utf-8")
        self.assertIn(rec["task_id"], SA.reclaim_stale(self.life))
        self.assertEqual(SA.task_status(self.life, rec["task_id"]), "pending")


class TestLifecycleSessionMode(NativeFixture):
    def setUp(self):
        super().setUp()
        self._saved = {k: getattr(L, k) for k in (
            "ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER", "EVENTS",
            "HEARTBEAT", "HERE", "LIVE", "ACTIVE_STATE")}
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
        (ctrl_tools / "harness_probe_v4.txt").write_text("controller harness\n", encoding="utf-8")
        L.HERE = ctrl_tools
        L.LIVE = None
        L.ACTIVE_STATE = None
        C.ROOT = self.repo
        C.CFG = json.loads(json.dumps(C.CFG))
        C.CFG["native_agent"]["agent_mode"] = "session"

    def tearDown(self):
        L.LIVE = None
        L.ACTIVE_STATE = None
        C.ROOT, C.CFG = self._saved_croot, self._saved_cfg
        for k, v in self._saved.items():
            setattr(L, k, v)
        super().tearDown()

    def _state(self, cid="C800"):
        cand = {
            "id": cid, "parent_sha": _git_head(self.repo), "parent_candidate": "foundation",
            "gate_policy": "v2", "direction": "transport_composition",
            "hypothesis": "placeholder", "status": "new", "stage_status": "10ep_screening",
            "branch": "ar/%s-10ep" % cid, "trials_seen": [], "trials": [],
            "launch_attempts": 0, "infra_retry_count": 0,
            "failure_context": "Previous candidate failed 30ep.",
            "created_at": L.utc(), "updated_at": L.utc(),
            "lineage": {"foundation_sha": "f" * 40, "parent_sha": "a" * 40},
        }
        state = {
            "schema_version": 3, "gate_policy_version": "v2", "policy_version": "v4_executor_native_enm1",
            "status": "RUNNING", "controller": {"run_id": "run-test", "pid": os.getpid()},
            "current_candidate": cid, "candidates": {cid: cand},
            "foundation_checkpoint": {"sha": "f" * 40, "kind": "foundation", "vector": {}},
            "best_checkpoint": {"sha": "a" * 40, "search_score": 0.8, "vector": {}},
            "development_parent": {"sha": "a" * 40}, "pareto_archive": [],
            "evidence_archive": {}, "next_index": int(cid[1:]) + 1, "accepted": None,
            "last_failed_candidate": None, "pending_postmortem": None,
        }
        L._live().attach_state(state)
        L.live_transition(state, "IDLE")
        return state, cand

    def _fake_in_app_agent(self, cid, mode="candidate"):
        """Simulate the scheduled Agent session: edit files + submit output."""
        env = dict(os.environ)
        env["H6_FAKE_AGENT_MODE"] = mode
        env["H6_FAKE_AGENT_BEHAVIOR"] = "valid"
        proc = subprocess.run([sys.executable, FAKE_AGENT], input=b"- candidate_id: %s\n" % cid.encode(),
                              cwd=str(self.repo), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env=env, timeout=60)
        out, _ = NA.parse_agent_stdout(proc.stdout.decode("utf-8", "replace"))
        return out

    def test_candidate_task_queued_then_applied(self):
        state, cand = self._state("C800")
        L.run_agent_candidate(state, cand)
        self.assertEqual(cand["status"], "agent_waiting")
        task_id = cand["agent_task_id"]
        self.assertTrue(task_id.startswith("candidate_C800"))
        self.assertEqual(SA.task_status(self.lifecycle, task_id), "pending")
        self.assertIn("AGENT_TASK_QUEUED", [e["event"] for e in L.LIVE.events()])
        # in-app agent does the research and submits
        out = self._fake_in_app_agent("C800")
        claim = SA.claim_task(self.lifecycle, task_id=task_id, agent_session_id="automation-session")
        self.assertIsNotNone(claim)
        ok, errs = SA.submit_output(self.lifecycle, task_id, out, claim_token=claim["claim_token"])
        self.assertTrue(ok, errs)
        with mock.patch.object(L, "_execute_10ep_measurement",
                               side_effect=self._fake_measure("pass")), \
             self._patch_sync():
            L.poll_agent_waiting(state, cand)
            self.assertEqual(cand["status"], "stage10_running")
            L.run_stage10_verification(state, cand)
        self.assertEqual(cand["status"], "stage30_running")
        self.assertTrue(cand["candidate_sha"])
        names = [e["event"] for e in L.LIVE.events()]
        for name in ("AGENT_TASK_QUEUED", "AGENT_OUTPUT_RECEIVED", "CANDIDATE_CODE_COMMITTED",
                     "EVIDENCE_REMOTE_VERIFIED", "GATE_PASSED", "CANDIDATE_PROMOTED"):
            self.assertIn(name, names)
        self.assertEqual(_git_head(self.repo), cand["candidate_sha"])

    def _fake_measure(self, verdict):
        def _exec(cid, sha, log_path, timeout):
            res = _synth_result(sha, verdict)
            _ident, _man = L._expected_experiment_identity(sha, "10ep", res.get("variant"), res.get("seeds") or [0])
            res["manifest_sha256"] = _man["manifest_sha256"]
            res["experiment_identity_hash"] = _ident["identity_hash"]
            art = L.LIFECYCLE / "verify" / sha[:12]
            art.mkdir(parents=True, exist_ok=True)
            (art / "result.json").write_text(json.dumps(res), encoding="utf-8")
            (art / "report.md").write_text("# synthetic 10ep\n", encoding="utf-8")
            return 0, False
        return _exec

    def _patch_sync(self):
        def fake_sync(state, cand, stage, res=None, failure=None, report_path=None, meta_extra=None):
            L.live_evidence("LOCAL_VALIDATED", cand, stage)
            L.live_evidence("PUSHED", cand, stage, commit="e" * 40)
            L.live_evidence("REMOTE_VERIFIED", cand, stage, commit="e" * 40)
            rec = {"ok": True, "status": "SYNCED", "remote_verified": True,
                   "remote_commit": "e" * 40, "branch": "autoresearch-evidence",
                   "bundle_root": "x", "file_count": 38, "files": {}}
            state.setdefault("evidence_archive", {}).setdefault(cand["id"], {})[stage] = rec
            return rec
        return mock.patch.object(L, "sync_stage_evidence", side_effect=fake_sync)

    def test_postmortem_task_queued_then_knowledge_appended(self):
        state, cand = self._state("C810")
        cand["status"] = "stage10_failed"
        cand["postmortem_stage"] = "10ep"
        cand["postmortem_verdict"] = R.ALGORITHM_GATE_FAILED
        cand["failure_context"] = "P0 coverage dropped"
        state["pending_postmortem"] = "C810"
        self.assertFalse(L.maybe_run_postmortem(state))
        task_id = state["postmortem_task_id"]
        self.assertTrue(task_id.startswith("postmortem_C810"))
        claim = SA.claim_task(self.lifecycle, task_id=task_id, agent_session_id="automation-session")
        self.assertIsNotNone(claim)
        ok, errs = SA.submit_output(self.lifecycle, task_id, _valid_postmortem_output("C810"),
                                    claim_token=claim["claim_token"])
        self.assertTrue(ok, errs)
        self.assertTrue(L.maybe_run_postmortem(state))
        self.assertTrue(cand["postmortem_done"])
        self.assertIsNone(state["postmortem_task_id"])
        knowledge = (self.lifecycle / "memory" / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
        self.assertIn("Control P0 terminal coverage", knowledge)
        self.assertIn("POSTMORTEM_RECORDED", [e["event"] for e in L.LIVE.events()])


class TestFusedEvolveTask(unittest.TestCase):
    """One evolve task lands postmortem AND designs/implement the successor."""

    def setUp(self):
        self._infra_saved = dict(C.CFG.get("infra_policy") or {})
        C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False

    def tearDown(self):
        C.CFG["infra_policy"] = self._infra_saved

    def test_fused_evolve_task_carries_both_halves_and_rejects_partial_output(self):
        failed = {"id": "C810", "postmortem_stage": "10ep",
                  "postmortem_verdict": R.ALGORITHM_GATE_FAILED,
                  "candidate_sha": "a" * 40, "parent_sha": "b" * 40,
                  "direction": "E", "hypothesis": "old hypothesis",
                  "failure_context": "P0 coverage dropped",
                  "stage10_summary": {"delta": {"P0": {"d_A_last": -0.5}}}}
        nxt = {"id": "C811", "parent_sha": "a" * 40, "parent_candidate": "C810",
               "branch": "ar/C811-10ep", "direction": "E", "hypothesis": "new hypothesis",
               "failure_context": "P0 coverage dropped", "status": "new"}
        state = {"candidates": {"C810": failed, "C811": nxt},
                 "pending_postmortem": "C810", "current_candidate": "C811",
                 "next_index": 12, "last_failed_candidate": "C810",
                 "controller": {"run_id": "test-run"}}
        with mock.patch.dict(L.C.CFG["native_agent"], {"fused_evolve": True}):
            self.assertTrue(L._fused_evolve_enabled())
            task = L.build_evolve_task(state, failed, nxt)
        self.assertEqual(task["kind"], "evolve")
        self.assertEqual(task["failed_candidate_id"], "C810")
        self.assertEqual(task["next_candidate_id"], "C811")
        self.assertEqual(task["postmortem"]["candidate_id"], "C810")
        self.assertEqual(task["candidate"]["candidate_id"], "C811")
        self.assertEqual(task["output_schema"]["mode"], "single_flat_json_object")
        self.assertFalse(L._evolve_output_complete(_valid_postmortem_output("C810"))[0])
        self.assertFalse(L._evolve_output_complete(_valid_candidate_output("C811"))[0])
        fused = dict(_valid_postmortem_output("C810"))
        fused.update(_valid_candidate_output("C811"))
        self.assertTrue(L._evolve_output_complete(fused)[0])
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "lifecycle"
            rec = SA.write_task(life, task, kind="evolve", candidate_id="C811", attempt=1)
            self.assertEqual(SA.read_task(life, rec["task_id"])["task"]["kind"], "evolve")
            claim = SA.claim_task(life, task_id=rec["task_id"], agent_session_id="worker")
            ok, errs = SA.submit_output(life, rec["task_id"], fused, claim_token=claim["claim_token"])
            self.assertTrue(ok, errs)
            self.assertEqual(SA.read_output(life, rec["task_id"])["output"]["candidate_id"], "C811")
        finally:
            tmp.cleanup()

    def test_failure_boundary_queues_single_evolve_task_without_dropping_postmortem(self):
        """Regression: failure sets pending_postmortem before any successor exists."""
        failed = {"id": "C808", "postmortem_stage": "200ep",
                  "postmortem_verdict": R.ALGORITHM_GATE_FAILED,
                  "status": "stage200_failed"}
        nxt = {"id": "C809", "status": "new", "agent_attempts": 0,
               "parent_sha": "a" * 40, "parent_candidate": "C808",
               "branch": "ar/C809-10ep", "direction": "E", "hypothesis": "h",
               "failure_context": "failed"}
        state = {"candidates": {"C808": failed}, "pending_postmortem": "C808",
                 "current_candidate": None, "last_failed_candidate": "C808",
                 "evolve_task_id": None}
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "lifecycle"
            calls = {"write_task": [], "sync_harness": [], "prepare": 0}

            def fake_pick(st):
                st["candidates"][nxt["id"]] = nxt
                st["current_candidate"] = nxt["id"]
                return nxt

            real_write = SA.write_task

            def fake_write(lifecycle_dir, task, kind="", candidate_id="", attempt=1):
                calls["write_task"].append((kind, candidate_id, task))
                return real_write(lifecycle_dir, task, kind=kind,
                                  candidate_id=candidate_id, attempt=attempt)

            with mock.patch.dict(L.C.CFG["native_agent"], {"fused_evolve": True}), \
                 mock.patch.object(L, "LIFECYCLE", life), \
                 mock.patch.object(L, "pick_next_from_failure", side_effect=fake_pick), \
                 mock.patch.object(L, "prepare_candidate_branch",
                                   side_effect=lambda *a: calls.__setitem__("prepare", calls["prepare"] + 1)), \
                 mock.patch.object(L, "_harness_snapshot", return_value={"stage_config.json": b"{}"}), \
                 mock.patch.object(L, "sync_harness_into_branch",
                                   side_effect=lambda *a, **kw: calls["sync_harness"].append(kw.get("snapshot"))), \
                 mock.patch.object(L.SA, "write_task", side_effect=fake_write), \
                 mock.patch.object(L, "save_state"), \
                 mock.patch.object(L, "live_sync_candidate"), \
                 mock.patch.object(L, "live_card"), \
                 mock.patch.object(L, "live_event"):
                done = L.maybe_run_evolve(state)
            self.assertFalse(done)
            self.assertEqual(state["pending_postmortem"], "C808")
            self.assertEqual(len(calls["write_task"]), 1)
            kind, cid, task = calls["write_task"][0]
            self.assertEqual(kind, "evolve")
            self.assertEqual(cid, "C809")
            self.assertEqual(task["postmortem"]["candidate_id"], "C808")
            self.assertEqual(task["candidate"]["candidate_id"], "C809")
            self.assertEqual(calls["prepare"], 1)
            self.assertEqual(len(calls["sync_harness"]), 1)
            self.assertTrue(state["evolve_task_id"].startswith("evolve_C809"))
        finally:
            tmp.cleanup()


def _git_head(repo):
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo), stdout=subprocess.PIPE,
                          check=True).stdout.decode().strip()


if __name__ == "__main__":
    unittest.main()
