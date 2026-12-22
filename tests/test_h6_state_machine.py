"""Tests for the Autoresearch state machine + GitHub live observation interface (policy v4).

CPU only; synthetic result fixtures and a local bare git repo as the GitHub
remote fixture.  No GPU / network / training is used.

Coverage (policy v4 section 11):
  1. state transition correctness (controller / cell / evidence tables)
  2. event sequence monotonicity + append-only across restarts
  3. current-state snapshot consistency
  4. heartbeat freshness + stale detection (dead process never refreshes)
  5. cell completion accounting
  6. stage seed mapping (10ep/30ep seed0, 200ep seeds 0,1)
  7. stage finalization ordering (evidence verified before gate decision/promotion)
  8. GitHub live sync + remote read-back
  9. recovery after controller interruption (cells + restore from remote)
 10. SYNC_PENDING behavior (no promotion while unverified, retry succeeds)
 11. infrastructure retry without candidate replacement
 12. algorithm failure followed by next-candidate creation
 13. final SUCCESS only after all six 200ep mean deltas pass + verified evidence
plus brain_control HOLD/STOP poll semantics.
"""
import json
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

import h6_common as C
import h6_rules as R
import evidence_sync as E
import state_machine as SM
import lifecycle as L


def synth_result(stage, deltas_by_proto=None, cov=None, seeds=None, head="a" * 40):
    if seeds is None:
        seeds = [int(x) for x in C.CFG["stages"][stage]["seeds"]]
    deltas_by_proto = deltas_by_proto or {
        "P0": {"d_A_last": 0.5, "d_A_inc": 0.2, "d_F_last": 0.3},
        "P3": {"d_A_last": 0.4, "d_A_inc": 0.1, "d_F_last": 0.2},
    }
    cov = cov or {"P0": 8, "P3": 16}
    protocols = {}
    for proto, tasks in (("P0", 10), ("P3", 20)):
        matrix = [[0.0] * tasks for _ in range(tasks)]
        per = []
        for seed in seeds:
            per.append({
                "seed": seed, "matrix": matrix,
                "candidate_metrics": {"A_last": 10.0, "A_inc": 20.0, "F_last": 5.0},
                "b0_metrics": {"A_last": 9.5, "A_inc": 19.8, "F_last": 5.3},
                "signed_deltas": deltas_by_proto[proto],
                "terminal_deltas": ([0.1] * int(cov[proto]) + [-0.1] * (tasks - int(cov[proto]))),
                "terminal_coverage_count": cov[proto],
                "diag_counts": {"pgq": 2, "pgq_eval": 3, "lebt": 1, "apg": 4},
                "identity_audit_subset": {
                    "frozen_base_hash": C.CFG["frozen_base_hash"],
                    "candidate_keys": {"GLIA_H6_VARIANT": C.CFG["candidate_variant"]},
                },
                "acc_tag_sha256": "ab" * 32,
                "run_dir": "/tmp/fake",
            })
        protocols[proto] = {
            "seeds": seeds, "per_seed": per,
            "mean_signed_deltas": deltas_by_proto[proto],
            "terminal_coverage_count": cov[proto],
            "mean_candidate_metrics": {"A_last": 10.0, "A_inc": 20.0, "F_last": 5.0},
        }
    return {
        "ok": True, "synthetic_fixture": True, "schema_version": 4, "stage": stage, "variant": C.CFG["candidate_variant"],
        "seeds": seeds, "seed_policy_version": "v3_stage_dependent",
        "evidence_scope": "single_seed_screening" if len(seeds) == 1 else "two_seed_confirmation",
        "head": head, "candidate_sha": head,
        "manifest_sha256": "b" * 64, "manifest_n_files": 50,
        "worktree": "/tmp/wt", "protocols": protocols, "search_score": 0.25,
        "gate_verdict": R.STAGE_PASSED, "gate_pass": True, "gate_verdict_10ep": R.STAGE_PASSED,
        "gate_pass_10ep": True, "gate_reasons": ["ok"], "gate_rule": "test",
        "gate_policy_version": "v2",
    }


def init_bare_remote(base):
    remote = pathlib.Path(base) / "remote.git"
    if not remote.exists():
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
    return remote


def init_repo(base):
    repo = pathlib.Path(base) / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    if not (repo / ".git").is_dir():
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "test@h6.local"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "H6 Test"], cwd=repo, check=True)
        (repo / "README.md").write_text("fixture\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo


class LiveFixture(unittest.TestCase):
    """Common temp lifecycle dir + local bare remote fixture."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="h6_live_test_")
        self.base = pathlib.Path(self.tmp.name)
        self.repo = init_repo(self.base)
        self.remote = init_bare_remote(self.base)
        self.lifecycle = self.base / "autoresearch-lifecycle"
        self.lifecycle.mkdir(parents=True, exist_ok=True)
        self.now = [1_800_000_000.0]
        self.live = self.new_live()

    def tearDown(self):
        self.tmp.cleanup()

    def new_live(self, branch="autoresearch-live-test", publish=True):
        return SM.LiveState(
            self.lifecycle, cfg=C.CFG, repo=self.repo, remote_url=str(self.remote),
            branch=branch, clock=lambda: self.now[0], publish_enabled=publish)

    def make_state(self, cid="C900", status="stage30_running", cand_status=None):
        cand = {
            "id": cid, "parent_sha": "c" * 40, "parent_candidate": "foundation",
            "gate_policy": "v2", "direction": "transport_composition",
            "hypothesis": "[direction C] composition-aware transport",
            "branch": "ar/%s-10ep" % cid,
            "status": cand_status or status, "stage_status": "30ep_confirmation",
            "candidate_sha": "d" * 40, "trials_seen": [], "trials": [],
            "infra_retry_count": 0, "created_at": "2026-12-22T00:00:00Z",
            "updated_at": "2026-12-22T00:00:00Z",
            "lineage": {"foundation_sha": "f" * 40, "parent_sha": "c" * 40,
                        "new_mechanism": "transport"},
        }
        state = {
            "schema_version": 3, "gate_policy_version": "v2",
            "policy_version": "v3_stage_dependent",
            "status": "RUNNING", "controller": {"run_id": "run-" + cid, "pid": 999999},
            "current_candidate": cid, "candidates": {cid: cand},
            "foundation_checkpoint": {"sha": "f" * 40, "candidate_id": "foundation",
                                      "kind": "foundation", "vector": {}},
            "best_checkpoint": {"sha": "c" * 40, "search_score": 0.8,
                                "candidate_id": "foundation", "vector": {}},
            "development_parent": {"sha": "c" * 40, "candidate_id": "foundation", "vector": {}},
            "pareto_archive": [], "evidence_archive": {}, "next_index": 901,
            "accepted": None, "last_failed_candidate": None,
        }
        return state


class TestTransitions(LiveFixture):
    def test_controller_full_sequence_and_snapshot(self):
        state = self.make_state()
        self.live.sync_from_legacy(state)
        self.assertEqual(self.live._current["controller_status"], "RUNNING_30EP")
        # reset explicit start and walk the full legal path
        with self.live._lock:
            self.live._current["controller_status"] = "INITIALIZING"
        seq = ["RECOVERING", "IDLE", "DESIGNING_CANDIDATE", "IMPLEMENTING_CANDIDATE",
               "RUNNING_10EP", "FINALIZING_10EP", "ARCHIVING_10EP", "EVALUATING_10EP_GATE",
               "RUNNING_30EP", "FINALIZING_30EP", "ARCHIVING_30EP", "EVALUATING_30EP_GATE",
               "RUNNING_200EP", "FINALIZING_200EP", "ARCHIVING_200EP",
               "EVALUATING_200EP_GATE", "SUCCESS"]
        for st in seq:
            self.live.transition(st)
            self.assertEqual(self.live._current["controller_status"], st)
            on_disk = json.loads(self.live.current_path.read_text(encoding="utf-8"))
            self.assertEqual(on_disk["controller_status"], st)
        events = self.live.events()
        trans = [e for e in events if e["event"] == "STATE_TRANSITION"]
        self.assertEqual([e["outcome"] for e in trans], seq)
        self.assertEqual([e["seq"] for e in events], sorted(e["seq"] for e in events))
        self.assertEqual(len({e["event_id"] for e in events}), len(events))
        self.assertEqual(self.live._current["controller_status"], "SUCCESS")

    def test_invalid_controller_transitions_rejected(self):
        bad_pairs = [("IDLE", "SUCCESS"), ("IDLE", "RUNNING_30EP"),
                     ("RUNNING_10EP", "RUNNING_30EP"),
                     ("RUNNING_30EP", "FINALIZING_10EP"),
                     ("ARCHIVING_10EP", "RUNNING_30EP"),
                     ("EVALUATING_10EP_GATE", "SUCCESS"),
                     ("SUCCESS", "IDLE"), ("STOPPED", "IDLE"),
                     ("DESIGNING_CANDIDATE", "RUNNING_200EP")]
        for cur, nxt in bad_pairs:
            self.live._current["controller_status"] = cur
            with self.assertRaises(SM.InvalidTransition, msg="%s -> %s" % (cur, nxt)):
                self.live.transition(nxt)
            self.assertEqual(self.live._current["controller_status"], cur)

    def test_evidence_and_cell_transition_tables(self):
        self.live._current["evidence_sync_status"] = "NOT_CREATED"
        with self.assertRaises(SM.InvalidTransition):
            self.live.set_evidence_state("ARCHIVED", "10ep", candidate_id="C900", commit="e" * 40)
        for st in ("GENERATING", "LOCAL_VALIDATED", "PUSHED", "REMOTE_VERIFIED", "ARCHIVED"):
            self.live.set_evidence_state(st, "10ep", candidate_id="C900", commit="e" * 40)
        self.assertEqual(self.live._current["evidence_sync_status"], "ARCHIVED")
        with self.assertRaises(SM.InvalidTransition):
            self.live.set_evidence_state("LOCAL_VALIDATED", "10ep", candidate_id="C900")

        cand = {"id": "C900", "candidate_sha": "d" * 40}
        self.live.ensure_stage_cells(cand, "10ep")
        with self.assertRaises(SM.InvalidTransition):
            self.live.set_cell(cand, "10ep", "P0", 0, "COMPLETED")
        self.live.set_cell(cand, "10ep", "P0", 0, "QUEUED")
        self.live.set_cell(cand, "10ep", "P0", 0, "RUNNING")
        self.live.set_cell(cand, "10ep", "P0", 0, "FAILED_INFRA", error="ssh timeout")
        self.live.set_cell(cand, "10ep", "P0", 0, "RETRYING")
        self.live.set_cell(cand, "10ep", "P0", 0, "QUEUED")
        self.live.set_cell(cand, "10ep", "P0", 0, "RUNNING")
        self.live.set_cell(cand, "10ep", "P0", 0, "COMPLETED")
        self.live.set_cell(cand, "10ep", "P0", 0, "ARCHIVED")
        with self.assertRaises(SM.InvalidTransition):
            self.live.set_cell(cand, "10ep", "P0", 0, "RUNNING")
        ev = self.live.events()
        self.assertEqual([e["outcome"] for e in ev if e["event"].startswith("CELL_")],
                         ["QUEUED", "RUNNING", "FAILED_INFRA", "RETRYING", "QUEUED",
                          "RUNNING", "COMPLETED", "ARCHIVED"])


class TestEventsAndSnapshot(LiveFixture):
    def test_event_fields_and_monotonic_seq_across_restart(self):
        st = self.make_state()
        self.live.sync_from_legacy(st)
        e1 = self.live.emit("CANDIDATE_CREATED", candidate_id="C900", stage="10ep",
                            code_sha="a" * 40, outcome="created", details={"k": 1})
        e2 = self.live.emit("CELL_QUEUED", candidate_id="C900", stage="10ep",
                            protocol="P0", seed=0, outcome="QUEUED")
        self.assertEqual((e1["seq"], e2["seq"]), (1, 2))
        required = {"seq", "event_id", "utc", "controller_run_id", "candidate_id",
                    "stage", "event", "protocol", "seed", "cell_id", "code_sha",
                    "evidence_commit", "outcome", "error", "details"}
        for e in (e1, e2):
            self.assertTrue(required.issubset(set(e)), required - set(e))
        self.assertEqual(e2["cell_id"], "P0_s0")
        # simulate restart: new LiveState instance over same dir keeps append-only log
        live2 = SM.LiveState(self.lifecycle, cfg=C.CFG, repo=self.repo,
                             remote_url=str(self.remote), branch="autoresearch-live-test",
                             clock=lambda: self.now[0], publish_enabled=False)
        e3 = live2.emit("STAGE_STARTED", candidate_id="C900", stage="10ep", outcome="RUNNING")
        self.assertEqual(e3["seq"], 3)
        lines = live2.events_path.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(json.loads(lines[0])["event"], "CANDIDATE_CREATED")
        self.assertEqual(json.loads(lines[2])["seq"], 3)

    def test_current_state_consistency_fields(self):
        cur = self.live._current
        for k in ("controller_run_id", "controller_status", "current_candidate",
                  "parent_candidate", "candidate_code_sha", "current_stage",
                  "current_protocol", "current_seed", "completed_cells", "total_cells",
                  "current_cell_status", "stage_seed_policy", "last_stage_gate",
                  "evidence_sync_status", "last_verified_sync_commit",
                  "last_updated_utc", "current_error"):
            self.assertIn(k, cur)
        # event is appended before the snapshot is written: after a cell event the
        # snapshot on disk already contains the new cell state and an older event seq
        cand = {"id": "C900", "candidate_sha": "d" * 40, "parent_candidate": "foundation"}
        cur["current_candidate"] = "C900"
        self.live.ensure_stage_cells(cand, "10ep", queue=True)
        self.live.set_cell(cand, "10ep", "P0", 0, "COMPLETED")
        disk = json.loads(self.live.current_path.read_text(encoding="utf-8"))
        self.assertEqual(disk["cells"]["10ep"]["P0_s0"]["state"], "COMPLETED")
        self.assertEqual(disk["completed_cells"], 1)
        self.assertEqual(disk["total_cells"], 2)
        self.assertEqual(disk["current_stage"], "10ep")
        events = self.live.events()
        self.assertEqual(events[-1]["event"], "CELL_COMPLETED")
        self.assertEqual(events[-1]["seq"], max(e["seq"] for e in events))


class TestHeartbeat(LiveFixture):
    def test_fresh_and_stale_detection(self):
        self.now[0] = 1_800_000_000.0
        self.live.heartbeat(controller_status="RUNNING_10EP", process_alive=True)
        info = self.live.heartbeat_info(now=self.now[0] + 60)
        self.assertEqual(info["freshness"], "FRESH")
        self.assertLess(info["age_seconds"], 900)
        info = self.live.heartbeat_info(now=self.now[0] + 901)
        self.assertEqual(info["freshness"], "STALE")
        self.assertGreater(info["age_seconds"], 900)

    def test_dead_process_does_not_refresh_heartbeat(self):
        self.live.heartbeat(controller_status="RUNNING_10EP", process_alive=True)
        t0 = json.loads(self.live.hb_path.read_text(encoding="utf-8"))["heartbeat_utc"]
        self.now[0] += 500
        res = self.live.heartbeat(controller_status="RUNNING_10EP", process_alive=False)
        self.assertFalse(res.get("ok"))
        self.assertTrue(res.get("skipped"))
        t1 = json.loads(self.live.hb_path.read_text(encoding="utf-8"))["heartbeat_utc"]
        self.assertEqual(t0, t1)
        info = self.live.heartbeat_info(now=self.now[0] + 500)
        self.assertEqual(info["freshness"], "STALE")
        dash = self.live.write_dashboard({})
        self.assertIn("Last known synchronized state", dash)
        self.assertIn("STALE", dash)

    def test_missing_heartbeat_is_missing(self):
        info = self.live.heartbeat_info(now=self.now[0])
        self.assertEqual(info["freshness"], "MISSING")


class TestCellsAndSeeds(LiveFixture):
    def test_stage_cell_mapping(self):
        self.assertEqual(SM.cells_for_stage("10ep", C.CFG),
                         [("P0", 0), ("P3", 0)])
        self.assertEqual(SM.cells_for_stage("30ep", C.CFG),
                         [("P0", 0), ("P3", 0)])
        self.assertEqual(SM.cells_for_stage("200ep", C.CFG),
                         [("P0", 0), ("P0", 1), ("P3", 0), ("P3", 1)])
        state = self.make_state()
        self.live.sync_from_legacy(state)
        self.assertEqual(self.live._current["stage_seed_policy"],
                         {"10ep": [0], "30ep": [0], "200ep": [0, 1]})

    def test_cell_completion_accounting_and_view(self):
        cand = {"id": "C901", "candidate_sha": "e" * 40, "parent_candidate": "C900"}
        self.live.ensure_stage_cells(cand, "30ep", queue=True)
        self.assertEqual(self.live._current["total_cells"], 2)
        self.assertEqual(self.live._current["completed_cells"], 0)
        self.live.start_stage_cells(cand, "30ep")
        view = self.live._current
        self.assertEqual((view["current_protocol"], view["current_seed"],
                          view["current_cell_status"]), ("P0", 0, "RUNNING"))
        self.live.set_cell(cand, "30ep", "P0", 0, "COMPLETED")
        self.assertEqual(self.live._current["completed_cells"], 1)
        res30 = synth_result("30ep")
        self.live.complete_stage_cells(cand, "30ep", res30, trial_sha="e" * 40)
        self.assertEqual(self.live._current["completed_cells"], 2)
        self.live.archive_stage_cells(cand, "30ep")
        self.assertEqual(self.live._current["completed_cells"], 2)
        self.assertEqual(self.live._current["current_cell_status"], "ARCHIVED")
        ev_states = [e["outcome"] for e in self.live.events() if e["event"].startswith("CELL_")]
        self.assertEqual(ev_states[:6], ["QUEUED", "QUEUED", "RUNNING", "RUNNING",
                                         "COMPLETED", "COMPLETED"])
        self.assertIn("COMPLETED", ev_states)
        self.assertIn("ARCHIVED", ev_states)

    def test_failed_cells_retry_same_identity(self):
        cand = {"id": "C902", "candidate_sha": "f" * 40}
        self.live.ensure_stage_cells(cand, "200ep", queue=True)
        self.live.start_stage_cells(cand, "200ep")
        self.live.fail_stage_cells(cand, "200ep", "FAILED_INFRA", error="gpu timeout",
                                   then_retrying=True)
        for cid in ("P0_s0", "P0_s1", "P3_s0", "P3_s1"):
            self.assertEqual(cand["cells"]["200ep"][cid]["state"], "RETRYING")
        self.assertEqual(self.live._current["total_cells"], 4)
        # retry keeps the same cell ids (no candidate replacement, same identity)
        self.live.start_stage_cells(cand, "200ep")
        self.assertEqual(cand["cells"]["200ep"]["P0_s1"]["state"], "RUNNING")
        self.assertEqual(cand["cells"]["200ep"]["P0_s1"]["attempt"], 1)


class TestEvidenceAndPublish(LiveFixture):
    def test_real_sync_progress_order_and_publish_readback(self):
        states = []
        res = synth_result("200ep")
        with mock.patch.object(E, "_load_token", return_value="x"):
            rec = E.sync_stage_bundle("T900", "200ep", result=res, repo=self.repo,
                                      remote_url=str(self.remote), branch="ev-test",
                                      verify=True,
                                      on_progress=lambda s, info: states.append(s))
        self.assertTrue(rec["ok"], rec)
        self.assertTrue(rec["remote_verified"])
        self.assertEqual(states, ["GENERATING", "LOCAL_VALIDATED", "REMOTE_VERIFIED"])

        # live publish + remote byte read-back
        state = self.make_state()
        self.live.sync_from_legacy(state)
        self.live.emit("CONTROLLER_STARTED", outcome="RECOVERING", details={"test": True})
        self.live.heartbeat(controller_status="RUNNING_30EP", process_alive=True)
        self.live.write_current_candidate(state["candidates"]["C900"])
        self.live.write_dashboard(state)
        out = self.live.publish(force=True, reason="test")
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["remote_verified"])
        remote_head = subprocess.run(
            ["git", "--git-dir", str(self.remote), "rev-parse", "refs/heads/autoresearch-live-test"],
            stdout=subprocess.PIPE, text=True, check=True).stdout.strip()
        self.assertEqual(remote_head, out["commit"])
        prefix = "research/h6_autoresearch/"
        for rel in ("LIVE/HEARTBEAT.json", "LIVE/EVENT_LOG.jsonl",
                    "LIVE/CURRENT_CANDIDATE.md", "AUTORESEARCH_STATUS.md"):
            blob = subprocess.run(
                ["git", "--git-dir", str(self.remote), "show",
                 "refs/heads/autoresearch-live-test:" + prefix + rel],
                stdout=subprocess.PIPE, check=True).stdout
            self.assertEqual(blob, (self.lifecycle / "live" / rel).read_bytes(), rel)
        # CURRENT_STATE: local file additionally records the just-verified commit
        rem_cur = json.loads(subprocess.run(
            ["git", "--git-dir", str(self.remote), "show",
             "refs/heads/autoresearch-live-test:" + prefix + "LIVE/CURRENT_STATE.json"],
            stdout=subprocess.PIPE, check=True).stdout.decode("utf-8"))
        loc_cur = json.loads((self.lifecycle / "live" / "LIVE" / "CURRENT_STATE.json").read_text(encoding="utf-8"))
        for k in ("controller_run_id", "controller_status", "current_candidate",
                  "candidate_code_sha", "stage_seed_policy", "evidence_sync_status"):
            self.assertEqual(rem_cur[k], loc_cur[k], k)
        self.assertEqual(rem_cur["current_candidate"], "C900")
        dash = (self.lifecycle / "live" / "AUTORESEARCH_STATUS.md").read_text(encoding="utf-8")
        for needle in ("Last known synchronized state", "controller_status", "heartbeat",
                       "evidence_sync_status", "stage_seed_policy"):
            self.assertIn(needle, dash)
        # hello: is it in the remote snapshot?
        st_blob = json.loads(subprocess.run(
            ["git", "--git-dir", str(self.remote), "show",
             "refs/heads/autoresearch-live-test:" + prefix + "LIVE/CURRENT_STATE.json"],
            stdout=subprocess.PIPE, check=True).stdout.decode("utf-8"))
        self.assertEqual(st_blob["current_candidate"], "C900")

    def test_sync_pending_blocks_gate_decision_then_retry(self):
        cand = {"id": "C903", "candidate_sha": "a" * 40, "parent_sha": "c" * 40,
                "gate_policy": "v2", "parent_candidate": "foundation"}
        gi = {"verdict": R.STAGE_PASSED, "reasons": ["ok"], "vector": {"x": 1.0},
              "metrics_positive": 6}
        bad_ev = {"ok": False, "status": "SYNC_PENDING", "remote_verified": False,
                  "error": "network"}
        with self.assertRaises(RuntimeError):
            self.live.record_decision(cand, "30ep", gi, evidence=bad_ev)
        self.assertEqual(self.live.events(), [])
        self.assertFalse(self.live.final_acceptance_path.exists())
        good_ev = {"ok": True, "status": "SYNCED", "remote_verified": True,
                   "remote_commit": "9" * 40, "branch": "ev",
                   "bundle_root": "research/h6_autoresearch/candidates/C903/30ep/",
                   "file_count": 40}
        dec = self.live.record_decision(cand, "30ep", gi,
                                        summary={"delta": {"P0": {}}, "coverage": {"P0": "8/10"},
                                                 "seeds": [0]}, evidence=good_ev)
        self.assertEqual(dec["verdict"], R.STAGE_PASSED)
        self.assertTrue(dec["evidence_sync"]["remote_verified"])
        events = [e["event"] for e in self.live.events()]
        self.assertEqual(events, ["GATE_EVALUATED", "DECISION_RECORDED", "GATE_PASSED"])
        # rerun is idempotent (no duplicate decision)
        again = self.live.record_decision(cand, "30ep", gi, evidence=good_ev)
        self.assertEqual(again["decision_id"], dec["decision_id"])
        self.assertEqual(len(self.live.events()), 3)

    def test_stage_finalization_ordering_events(self):
        cand = {"id": "C904", "candidate_sha": "a" * 40, "parent_sha": "c" * 40,
                "gate_policy": "v2", "parent_candidate": "foundation"}
        res = synth_result("30ep")
        gi = {"verdict": R.STAGE_PASSED, "reasons": ["ok"],
              "vector": R.vector_from_result(res), "metrics_positive": 6}
        self.live._current["evidence_sync_status"] = "NOT_CREATED"
        self.live._current["controller_status"] = "RUNNING_30EP"
        self.live.ensure_stage_cells(cand, "30ep", queue=True)
        self.live.start_stage_cells(cand, "30ep")
        self.live.transition("FINALIZING_30EP")
        self.live.complete_stage_cells(cand, "30ep", res, trial_sha="a" * 40)
        self.live.emit("STAGE_FINALIZED", candidate_id="C904", stage="30ep",
                       outcome="metrics_computed")
        self.live.transition("ARCHIVING_30EP")
        self.live.set_evidence_state("GENERATING", "30ep", candidate_id="C904")
        self.live.set_evidence_state("LOCAL_VALIDATED", "30ep", candidate_id="C904")
        self.live.set_evidence_state("PUSHED", "30ep", candidate_id="C904", commit="8" * 40)
        self.live.set_evidence_state("REMOTE_VERIFIED", "30ep", candidate_id="C904", commit="8" * 40)
        self.live.set_evidence_state("ARCHIVED", "30ep", candidate_id="C904", commit="8" * 40)
        self.live.transition("EVALUATING_30EP_GATE")
        ev = {"ok": True, "status": "SYNCED", "remote_verified": True, "remote_commit": "8" * 40,
              "branch": "autoresearch-evidence", "bundle_root": "research/h6_autoresearch/candidates/C904/30ep/",
              "file_count": 38}
        self.live.archive_stage_cells(cand, "30ep")
        self.live.record_decision(cand, "30ep", gi, evidence=ev,
                                  summary={"delta": res["protocols"]["P0"]["mean_signed_deltas"],
                                           "coverage": {"P0": "8/10"}, "seeds": [0]})
        self.live.transition("RUNNING_200EP")
        names = [e["event"] for e in self.live.events()]
        order = ["CELL_QUEUED", "CELL_QUEUED", "CELL_STARTED", "CELL_STARTED",
                 "STATE_TRANSITION", "CELL_COMPLETED", "CELL_COMPLETED", "STAGE_FINALIZED",
                 "STATE_TRANSITION", "EVIDENCE_GENERATING", "EVIDENCE_LOCAL_VALIDATED",
                 "EVIDENCE_PUSHED", "EVIDENCE_REMOTE_VERIFIED", "EVIDENCE_ARCHIVED",
                 "STATE_TRANSITION", "CELL_ARCHIVED", "CELL_ARCHIVED",
                 "GATE_EVALUATED", "DECISION_RECORDED", "GATE_PASSED", "STATE_TRANSITION"]
        self.assertEqual(names, order)
        # every evidence state transition occurred before GATE_EVALUATED / decision
        idx_gate = names.index("GATE_EVALUATED")
        for evname in ("EVIDENCE_GENERATING", "EVIDENCE_LOCAL_VALIDATED", "EVIDENCE_PUSHED",
                       "EVIDENCE_REMOTE_VERIFIED", "EVIDENCE_ARCHIVED"):
            self.assertLess(names.index(evname), idx_gate)

    def test_publish_sync_pending_then_retry_succeeds(self):
        state = self.make_state()
        self.live.sync_from_legacy(state)
        bad = SM.LiveState(self.lifecycle, cfg=C.CFG, repo=self.repo,
                           remote_url=str(self.base / "missing.git"),
                           branch="autoresearch-live-test2", clock=lambda: self.now[0],
                           publish_enabled=True)
        out = bad.publish(force=True, reason="bad_remote")
        self.assertFalse(out["ok"])
        self.assertEqual(out["status"], "SYNC_PENDING")
        self.assertTrue(bad._current["live_sync_pending"])
        self.assertTrue(bad.current_path.is_file())
        ev_names = [e["event"] for e in bad.events()]
        self.assertIn("LIVE_SYNC_PENDING", ev_names)
        # retry with a working remote on the same branch
        good = SM.LiveState(self.lifecycle, cfg=C.CFG, repo=self.repo,
                            remote_url=str(self.remote),
                            branch="autoresearch-live-test2", clock=lambda: self.now[0],
                            publish_enabled=True)
        out2 = good.publish(force=True, reason="retry")
        self.assertTrue(out2["ok"], out2)
        self.assertFalse(good._current["live_sync_pending"])
        self.assertEqual(good._current["live_sync_status"], "SYNCED")
        self.assertIn("LIVE_SYNC_VERIFIED", [e["event"] for e in good.events()])

    def test_maybe_publish_heartbeat_interval(self):
        state = self.make_state()
        self.live.sync_from_legacy(state)
        self.live.heartbeat(controller_status="RUNNING_30EP", process_alive=True)
        self.now[0] = 1_800_000_000.0
        out = self.live.publish(force=True, reason="init")
        self.assertTrue(out["ok"], out)
        self.live.heartbeat(controller_status="RUNNING_30EP", process_alive=True)
        # no event/no dirty -> not republished before 300 s
        r = self.live.maybe_publish()
        self.assertEqual(r["status"], "IDLE")
        self.now[0] += 301
        self.live.heartbeat(controller_status="RUNNING_30EP", process_alive=True)
        r2 = self.live.maybe_publish()
        self.assertTrue(r2.get("ok"), r2)
        self.assertEqual(r2["status"], "SYNCED")

    def test_record_decision_transitions_evidence_and_remote(self):
        # actual publish of a decision + final acceptance to the remote live branch
        state = self.make_state("C905", cand_status="stage200_running")
        self.live.attach_state(state)
        self.live.sync_from_legacy(state)
        self.live.publish(force=True, reason="bootstrap")
        cand = state["candidates"]["C905"]
        res = synth_result("200ep")
        vec = R.vector_from_result(res)
        gi = {"verdict": R.STAGE_PASSED, "reasons": ["all six mean deltas > 0"],
              "vector": vec, "metrics_positive": 6}
        ev = {"ok": True, "status": "SYNCED", "remote_verified": True,
              "remote_commit": "7" * 40, "branch": "autoresearch-evidence",
              "bundle_root": "research/h6_autoresearch/candidates/C905/200ep/",
              "file_count": 50}
        self.live.record_decision(cand, "200ep", gi,
                                  summary={"delta": res["protocols"]["P0"]["mean_signed_deltas"],
                                           "coverage": {"P0": "8/10", "P3": "16/20"},
                                           "seeds": [0, 1]}, evidence=ev)
        self.assertTrue(self.live.final_acceptance_path.is_file())
        fa = json.loads(self.live.final_acceptance_path.read_text(encoding="utf-8"))
        self.assertTrue(fa["accepted"])
        self.assertTrue(fa["all_six_mean_deltas_positive"])
        self.assertEqual(fa["candidate_id"], "C905")
        self.live.transition("FINALIZING_200EP")
        self.live.transition("ARCHIVING_200EP")
        self.live.transition("EVALUATING_200EP_GATE")
        self.live.transition("SUCCESS")
        out = self.live.publish(force=True, reason="success")
        self.assertTrue(out["ok"], out)
        listing = subprocess.run(
            ["git", "--git-dir", str(self.remote), "ls-tree", "-r", "--name-only",
             "refs/heads/autoresearch-live-test"], stdout=subprocess.PIPE, text=True,
            check=True).stdout
        for rel in ("AUTORESEARCH_STATUS.md", "LIVE/CURRENT_STATE.json",
                    "LIVE/EVENT_LOG.jsonl", "decisions/candidate_gate_decisions.jsonl",
                    "decisions/final_acceptance.json"):
            self.assertIn("research/h6_autoresearch/" + rel, listing)


class TestRecoveryAndControl(LiveFixture):
    def test_recovery_interrupted_cells(self):
        cand = {"id": "C910", "candidate_sha": "a" * 40}
        self.live.ensure_stage_cells(cand, "30ep")
        self.live.start_stage_cells(cand, "30ep")
        state = {"candidates": {"C910": cand}}
        recovered = self.live.recover_interrupted_cells(state)
        self.assertEqual(sorted(recovered), ["C910/30ep/P0_s0", "C910/30ep/P3_s0"])
        for cid in ("P0_s0", "P3_s0"):
            rec = cand["cells"]["30ep"][cid]
            self.assertEqual(rec["state"], "RETRYING")
            self.assertIn("interrupted", rec["error"])
        names = [e["outcome"] for e in self.live.events()
                 if e["event"].startswith("CELL_")]
        self.assertIn("FAILED_INFRA", names)
        self.assertIn("RETRYING", names)

    def test_restore_from_remote_into_empty_lifecycle(self):
        cand = {"id": "C911", "candidate_sha": "a" * 40, "parent_sha": "c" * 40,
                "gate_policy": "v2", "parent_candidate": "foundation"}
        state = self.make_state("C911")
        self.live.sync_from_legacy(state)
        self.live.write_candidate_card(state["candidates"]["C911"])
        ev = {"ok": True, "status": "SYNCED", "remote_verified": True,
              "remote_commit": "6" * 40, "branch": "autoresearch-evidence",
              "bundle_root": "research/h6_autoresearch/candidates/C911/10ep/",
              "file_count": 30}
        self.live.record_decision(cand, "10ep",
                                  {"verdict": R.STAGE_PASSED, "reasons": ["ok"],
                                   "vector": {"P0.d_A_last": 0.5, "P0.d_A_inc": 0.2,
                                              "P0.d_F_last": 0.3, "P3.d_A_last": 0.4,
                                              "P3.d_A_inc": 0.1, "P3.d_F_last": 0.2},
                                   "metrics_positive": 6},
                                  evidence=ev)
        self.live.emit("STAGE_STARTED", candidate_id="C911", stage="30ep", outcome="RUNNING")
        out = self.live.publish(force=True, reason="recovery_fixture")
        self.assertTrue(out["ok"], out)
        original_events = self.live.events()
        original_decisions = SM._read_jsonl(self.live.decisions_path)

        # simulated lost local lifecycle dir on a new machine
        empty_lifecycle = self.base / "recovered-lifecycle"
        empty_lifecycle.mkdir(parents=True, exist_ok=True)
        live2 = SM.LiveState(empty_lifecycle, cfg=C.CFG, repo=self.repo,
                             remote_url=str(self.remote), branch="autoresearch-live-test",
                             clock=lambda: self.now[0], publish_enabled=False)
        stats = live2.restore_from_remote()
        self.assertTrue(stats.get("ok"), stats)
        self.assertGreater(stats["restored"], 0)
        self.assertTrue(live2.current_path.is_file())
        self.assertEqual(live2.events(), original_events)
        self.assertEqual(SM._read_jsonl(live2.decisions_path), original_decisions)
        # event sequence continues monotonic after restore
        e_next = live2.emit("RESTORED_RESUME", candidate_id="C911", stage="30ep",
                            outcome="RECOVERING")
        self.assertEqual(e_next["seq"], max(e["seq"] for e in original_events) + 1)

    def test_brain_control_defaults_and_poll(self):
        ctl = SM.read_brain_control(self.lifecycle, C.CFG)
        self.assertFalse(ctl["hold_requested"])
        self.assertFalse(ctl["stop_requested"])
        # empty file / missing fields never mean stop
        (self.lifecycle / "brain_control.json").write_text("{}", encoding="utf-8")
        ctl = SM.read_brain_control(self.lifecycle, C.CFG)
        self.assertFalse(ctl["hold_requested"])
        self.assertFalse(ctl["stop_requested"])
        (self.lifecycle / "brain_control.json").write_text(
            json.dumps({"hold_requested": True, "reason": "inspect candidate"}),
            encoding="utf-8")
        ctl = SM.read_brain_control(self.lifecycle, C.CFG)
        self.assertTrue(ctl["hold_requested"])
        self.assertFalse(ctl["stop_requested"])
        # hold/resume transitions are legal
        self.live._current["controller_status"] = "RUNNING_30EP"
        self.live.transition("PAUSED", detail={"reason": "brain_hold"})
        self.live.transition("IDLE", detail={"reason": "brain_resume"})
        (self.lifecycle / "brain_control.json").write_text(
            json.dumps({"stop_requested": True, "stop_reason": "done"}),
            encoding="utf-8")
        ctl = SM.read_brain_control(self.lifecycle, C.CFG)
        self.assertTrue(ctl["stop_requested"])
        self.live.transition("STOPPED", detail={"reason": "brain_stop"})


class TestLifecycleIntegration(LiveFixture):
    """validate_loop / pick_next integration with LiveState, mocked measurements."""

    def setUp(self):
        super().setUp()
        self._saved = (L.LIVE, L.LIFECYCLE, L.ACTIVE_STATE)
        self.local_lifecycle = self.base / "lifecycle-integration"
        self.local_lifecycle.mkdir(parents=True, exist_ok=True)
        L.LIFECYCLE = self.local_lifecycle
        L.LIVE = SM.LiveState(self.local_lifecycle, cfg=C.CFG, repo=self.repo,
                              remote_url=str(self.remote), branch="live-integration",
                              clock=lambda: self.now[0], publish_enabled=False)
        L.ACTIVE_STATE = None
        self._saved_cfg = L.C.CFG
        L.refresh_cfg()

    def tearDown(self):
        L.LIVE, L.LIFECYCLE, L.ACTIVE_STATE = self._saved
        super().tearDown()

    def _run_validate(self, state, cand, stage, run_validation, gate_seq, capture_evidence=None):
        sync_ok = {"ok": True, "status": "SYNCED", "remote_verified": True,
                   "remote_commit": "5" * 40, "branch": "autoresearch-evidence-test",
                   "bundle_root": "research/h6_autoresearch/candidates/%s/%s/" % (cand["id"], stage),
                   "file_count": 40}

        def _sync(state_, cand_, stage_, **kw):
            if capture_evidence is not None:
                capture_evidence.append(kw)
            return dict(sync_ok)

        L.LIVE.sync_from_legacy(state)
        with mock.patch.object(L, "save_state"), \
             mock.patch.object(L, "write_candidate_report"), \
             mock.patch.object(L, "log_event"), \
             mock.patch.object(L, "log"), \
             mock.patch.object(L.time, "sleep", lambda s: None), \
             mock.patch.object(L, "_sleep_interruptible", lambda s: True), \
             mock.patch.object(L, "run_validation", side_effect=run_validation), \
             mock.patch.object(L, "sync_stage_evidence_blocking", side_effect=_sync), \
             mock.patch.object(L.R, "evaluate_gate", side_effect=gate_seq):
            L.validate_loop(state, cand, stage)
        return sync_ok

    def test_infra_retry_same_candidate_then_pass(self):
        state = self.make_state("C920", cand_status="stage30_running")
        cand = state["candidates"]["C920"]
        res30 = synth_result("30ep", head="d" * 40)
        gi_ok = {"verdict": R.STAGE_PASSED, "reasons": ["ok"],
                 "vector": R.vector_from_result(res30), "metrics_positive": 6}
        calls = {"n": 0}

        def rv(state_, cand_, stage_):
            calls["n"] += 1
            if calls["n"] <= 2:
                return {"kind": "failure", "failure_class": R.INFRA_RETRYING, "rc": 255,
                        "log": "ssh connection timed out"}
            return {"kind": "result", "result": res30, "rc": 0}

        cap = []
        self._run_validate(state, cand, "30ep", rv, [gi_ok, gi_ok, gi_ok], capture_evidence=cap)
        self.assertEqual(calls["n"], 3)
        self.assertEqual(cand["infra_retry_count"], 2)
        self.assertEqual(cand["status"], "stage200_running")
        self.assertEqual(cand["id"], "C920")
        self.assertEqual(cand["stage30_summary"]["gate_verdict"], R.STAGE_PASSED)
        # cells: retried same identities, ended COMPLETED -> ARCHIVED
        for cid in ("P0_s0", "P3_s0"):
            rec = cand["cells"]["30ep"][cid]
            self.assertEqual(rec["state"], "ARCHIVED")
            self.assertEqual(rec["protocol"], cid.split("_")[0])
        events = L.LIVE.events()
        names = [e["event"] for e in events]
        self.assertGreaterEqual(names.count("CELL_FAILED"), 4)  # 2 attempts x 2 cells
        self.assertIn("CELL_RETRYING", names)
        self.assertEqual([e["event"] for e in events].count("STATE_TRANSITION"),
                         len([e for e in events if e["event"] == "STATE_TRANSITION"]))
        # decisions: 30ep pass recorded once + live state advanced
        decs = SM._read_jsonl(L.LIVE.decisions_path)
        self.assertEqual([(d["candidate_id"], d["stage"], d["verdict"]) for d in decs],
                         [("C920", "30ep", R.STAGE_PASSED)])
        self.assertEqual(L.LIVE._current["controller_status"], "RUNNING_200EP")
        self.assertEqual(L.LIVE._current["current_stage"], "200ep")
        self.assertEqual(L.LIVE._current["total_cells"], 4)  # next stage = 200ep (4 cells)
        for cid in ("P0_s0", "P3_s0"):
            self.assertEqual(cand["cells"]["30ep"][cid]["state"], "ARCHIVED")
        self.assertEqual(len(cap), 1)

    def test_algorithm_failure_then_next_candidate(self):
        state = self.make_state("C930", cand_status="stage30_running")
        cand = state["candidates"]["C930"]
        res30 = synth_result("30ep", head="d" * 40,
                             deltas_by_proto={
                                 "P0": {"d_A_last": -0.4, "d_A_inc": 0.1, "d_F_last": 0.2},
                                 "P3": {"d_A_last": 0.3, "d_A_inc": 0.1, "d_F_last": 0.2}})
        gi_fail = {"verdict": R.ALGORITHM_GATE_FAILED,
                   "reasons": ["catastrophic P0.d_A_last=-0.400"],
                   "vector": R.vector_from_result(res30), "metrics_positive": 5}
        self._run_validate(state, cand, "30ep",
                           lambda s, c, st: {"kind": "result", "result": res30, "rc": 0},
                           [gi_fail, gi_fail])
        self.assertEqual(cand["status"], "stage30_failed")
        self.assertEqual(cand["stage_status"], R.ALGORITHM_GATE_FAILED)
        self.assertIsNone(state["current_candidate"])
        self.assertEqual(state["last_failed_candidate"], "C930")
        decs = SM._read_jsonl(L.LIVE.decisions_path)
        self.assertEqual(decs[0]["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertEqual(L.LIVE._current["controller_status"], "CREATING_NEXT_CANDIDATE")
        # evidence was archived before the failure decision
        names = [e["event"] for e in L.LIVE.events()]
        self.assertLess(names.index("EVIDENCE_ARCHIVED"),
                        names.index("DECISION_RECORDED"))
        self.assertIn("CANDIDATE_ARCHIVED", names)
        # next candidate creation carries failure knowledge and new direction rotation
        with mock.patch.object(L, "save_state"), mock.patch.object(L, "log_event"), \
             mock.patch.object(L, "log"):
            nxt = L.pick_next_from_failure(state)
        self.assertEqual(nxt["id"], "C901")
        self.assertEqual(state["current_candidate"], "C901")
        self.assertEqual(nxt["status"], "new")
        self.assertIn("C930", nxt["failure_context"])
        self.assertEqual(L.LIVE._current["controller_status"], "IMPLEMENTING_CANDIDATE")
        self.assertEqual(L.LIVE._current["current_candidate"], "C901")
        names = [e["event"] for e in L.LIVE.events()]
        self.assertIn("CANDIDATE_CREATED", names)

    def test_200ep_one_negative_not_accepted_then_all_positive_accepted(self):
        # (a) one negative among six -> gate failed, not exact all-six
        res200 = synth_result("200ep", head="d" * 40)
        vec = R.vector_from_result(res200)
        self.assertEqual(len(vec), 6)
        bad_vec = dict(vec)
        bad_vec["P3.d_F_last"] = -0.01
        # sanity: strict gate rejects the mixed vector
        self.assertEqual(R.positive_count(bad_vec), 5)
        state = self.make_state("C940", cand_status="stage200_running")
        cand = state["candidates"]["C940"]
        gi_fail = {"verdict": R.ALGORITHM_GATE_FAILED,
                   "reasons": ["P3.d_F_last not > 0 (-0.0100)"],
                   "vector": bad_vec, "metrics_positive": 5}
        self._run_validate(state, cand, "200ep",
                           lambda s, c, st: {"kind": "result", "result": res200, "rc": 0},
                           [gi_fail, gi_fail])
        self.assertEqual(cand["status"], "stage200_failed")
        self.assertEqual(state["status"], "RUNNING")
        self.assertFalse(L.LIVE.final_acceptance_path.exists())
        self.assertEqual(L.LIVE._current["controller_status"], "CREATING_NEXT_CANDIDATE")

        # (b) all six positive + verified evidence -> accepted + final_acceptance.json
        state2 = self.make_state("C941", cand_status="stage200_running")
        cand2 = state2["candidates"]["C941"]
        gi_ok = {"verdict": R.STAGE_PASSED,
                 "reasons": ["all six mean deltas > 0"], "vector": vec,
                 "metrics_positive": 6}
        self._run_validate(state2, cand2, "200ep",
                           lambda s, c, st: {"kind": "result", "result": res200, "rc": 0},
                           [gi_ok, gi_ok])
        self.assertEqual(cand2["status"], "accepted")
        self.assertEqual(state2["status"], "ACCEPTED")
        self.assertEqual(L.LIVE._current["controller_status"], "SUCCESS")
        fa = json.loads(L.LIVE.final_acceptance_path.read_text(encoding="utf-8"))
        self.assertTrue(fa["accepted"])
        self.assertTrue(fa["all_six_mean_deltas_positive"])
        self.assertEqual(fa["evidence_sync"]["remote_verified"], True)
        names = [e["event"] for e in L.LIVE.events()]
        self.assertIn("FINAL_ACCEPTANCE_RECORDED", names)
        self.assertIn("RESEARCH_ACCEPTED", names)
        self.assertLess(names.index("EVIDENCE_ARCHIVED"),
                        names.index("GATE_EVALUATED", names.index("EVIDENCE_ARCHIVED")))

    def test_hold_interrupts_backoff_retry_without_gate_failure(self):
        state = self.make_state("C950", cand_status="stage30_running")
        cand = state["candidates"]["C950"]
        (self.local_lifecycle / "brain_control.json").write_text(
            json.dumps({"hold_requested": True, "reason": "brain inspect"}), encoding="utf-8")
        L.LIVE.sync_from_legacy(state)
        # make _sleep_interruptible use the real implementation (control file present)
        with mock.patch.object(L, "save_state"), \
             mock.patch.object(L, "write_candidate_report"), \
             mock.patch.object(L, "log_event"), \
             mock.patch.object(L, "log"), \
             mock.patch.object(L.time, "sleep", lambda s: None), \
             mock.patch.object(L, "run_validation",
                               return_value={"kind": "failure",
                                             "failure_class": R.INFRA_RETRYING,
                                             "rc": 255, "log": "ssh timeout"}):
            L.validate_loop(state, cand, "30ep")
        self.assertEqual(cand["status"], "stage30_running")
        self.assertEqual(cand["stage_status"], R.INFRA_RETRYING)
        self.assertNotEqual(cand.get("status"), "stage30_failed")
        # no gate decision was recorded while held
        self.assertFalse(L.LIVE.decisions_path.exists())
        self.assertEqual(cand["cells"]["30ep"]["P0_s0"]["state"], "RETRYING")
        self.assertIn("HOLD_PENDING_DURING_RETRY",
                      [e["event"] for e in L.LIVE.events()])


if __name__ == "__main__":
    unittest.main()
