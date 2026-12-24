"""Hardening v3 tests: true worktree fencing, ledger consistency/recovery,
experiment identity cache gating, Gate-evidence binding, monotonic live seq,
200ep formal policy math, task slimming, graceful stop, watchdog/provenance/GC.
"""
import contextlib
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "autoresearch"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402
import lifecycle as L  # noqa: E402
import research_memory as RM  # noqa: E402
import session_agent as SA  # noqa: E402
import state_machine as SM  # noqa: E402
import watchdog as W  # noqa: E402
import provenance_graph as PG  # noqa: E402
import worktree_gc as WG  # noqa: E402


def _g(repo, *args, check=True):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e")
    p = subprocess.run(["git", *args], cwd=str(repo), env=env, check=check,
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if check and p.returncode != 0:
        raise RuntimeError(p.stderr)
    return p.stdout.strip()


def _init_repo(repo):
    repo = pathlib.Path(repo)
    _g(repo, "init", "-q")
    (repo / "src" / "approach").mkdir(parents=True)
    (repo / "src" / "approach" / "base.py").write_text("BASE = 1\n", encoding="utf-8")
    (repo / "tools" / "autoresearch").mkdir(parents=True)
    (repo / "tools" / "autoresearch" / "identity_pins.json").write_text('{"files": {}}', encoding="utf-8")
    _g(repo, "add", "-A")
    _g(repo, "commit", "-q", "-m", "base")
    return _g(repo, "rev-parse", "HEAD").strip()


class TestTrueWorktreeFencing(unittest.TestCase):
    def test_A_pauses_B_claims_submits_A_resumes_fully_fenced(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name) / "repo"
            repo.mkdir()
            base_sha = _init_repo(repo)
            branch = "ar/C950-10ep"
            _g(repo, "branch", branch, base_sha)
            life = repo / "autoresearch-lifecycle"
            task = {"kind": "candidate", "candidate_id": "C950", "worktree_isolation": True,
                    "candidate": {"branch": branch},
                    "stage": "10ep"}
            rec = SA.write_task(life, task, kind="candidate", candidate_id="C950", attempt=1)

            cfg_patch = {"infra_policy": {"worker_worktree_isolation": True}}
            with mock.patch.dict(C.CFG, cfg_patch):
                claimA = SA.claim_task(life, task_id=rec["task_id"], agent_session_id="WorkerA")
                self.assertIsNotNone(claimA)
                self.assertTrue(claimA.get("worktree_isolation"))
                wtA = pathlib.Path(claimA["worktree"])
                self.assertNotEqual(wtA.resolve(), repo.resolve())
                self.assertEqual(claimA["task"]["worktree"], str(wtA))
                self.assertEqual(claimA["worktree_base_sha"], base_sha)
                self.assertEqual(claimA["generation"], 1)
                # A writes partial work in its own worktree and pauses past lease TTL.
                (wtA / "src" / "approach" / "from_A.py").write_text("A = 'stale'\n", encoding="utf-8")
                tp = SA.tasks_dir(life) / (rec["task_id"] + ".json")
                tj = json.loads(tp.read_text(encoding="utf-8"))
                tj["lease_expires_epoch"] = time.time() - 10
                tp.write_text(json.dumps(tj), encoding="utf-8")

                claimB = SA.claim_task(life, task_id=rec["task_id"], agent_session_id="WorkerB")
                self.assertIsNotNone(claimB)
                wtB = pathlib.Path(claimB["worktree"])
                self.assertNotEqual(wtA.resolve(), wtB.resolve())
                self.assertGreater(claimB["generation"], claimA["generation"])
                self.assertIn(str(wtA), [x["path"] for x in claimB["retired_worktrees"]])
                # B implements in its isolated worktree and submits.
                (wtB / "src" / "approach" / "from_B.py").write_text("B = 'fresh'\n", encoding="utf-8")

                def out_for(files):
                    return {
                        "candidate_id": "C950", "status": "IMPLEMENTATION_READY",
                        "scientific_hypothesis": "isolated worktree fencing test hypothesis",
                        "mathematical_derivation": "d" * 20, "mechanism_design": "m" * 20,
                        "implementation_summary": "i" * 20, "verification_plan": "v" * 20,
                        "research_notes": "r" * 20,
                        "predicted_effects": {"P0": "up", "P3": "up", "long_horizon": "up"},
                        "falsification_conditions": ["gate fails"], "changed_files": files,
                        "knowledge_contribution": {"validated_facts": [], "new_hypotheses": [],
                                                   "unresolved_questions": [], "do_not_repeat": []},
                    }
                okB, errsB = SA.submit_output(life, rec["task_id"], out_for(["src/approach/from_B.py"]),
                                              claim_token=claimB["claim_token"],
                                              generation=claimB["generation"])
                self.assertTrue(okB, errsB)

                # A resumes: can only touch its own isolated wtA, cannot touch B or main tree.
                self.assertFalse((wtB / "src" / "approach" / "from_A.py").exists())
                self.assertFalse((repo / "src" / "approach" / "from_A.py").exists())
                okA, errsA = SA.submit_output(life, rec["task_id"], out_for(["src/approach/from_A.py"]),
                                              claim_token=claimA["claim_token"],
                                              generation=claimA["generation"])
                self.assertFalse(okA)
                self.assertTrue(errsA)
                # Only one candidate output exists; task done by B.
                outs = list(SA.tasks_dir(life).glob("*.output.json"))
                self.assertEqual(len(outs), 1)
                self.assertEqual(SA.task_status(life, rec["task_id"]), "done")
                # Old retired worktree pruned after retention; B's worktree preserved.
                removed = SA.prune_retired_worktrees(life, min_age_seconds=0)
                self.assertIn(str(wtA), removed)
                self.assertFalse(wtA.exists())
                self.assertTrue(wtB.exists())

            # Controller commits from B's isolated worktree and fast-forwards branch.
            cand = {"id": "C950", "parent_sha": base_sha, "harness_sync_commit": base_sha,
                    "branch": branch, "direction": "test"}
            # Commit content diff from wtB onto main branch via commit_candidate_changes.
            with mock.patch.object(L, "ROOT", repo), \
                    mock.patch.object(L, "LIFECYCLE", life), \
                    mock.patch.dict(L.C.CFG, {"mutable_scope": ["src/approach", "research/h6_autoresearch"]}), \
                    mock.patch.object(L, "ensure_trial_ref"), \
                    mock.patch.object(L.E, "publish_branch_ref", return_value={"ok": True}), \
                    mock.patch.object(L, "log_event"):
                sha, info = L.commit_candidate_changes({}, cand, out_for([]), worktree=str(wtB),
                                                       worktree_base_sha=base_sha)
            names = _g(repo, "diff", "--name-only", base_sha, sha).splitlines()
            self.assertIn("src/approach/from_B.py", names)
            self.assertNotIn("src/approach/from_A.py", names)
            self.assertFalse((wtB).exists())  # isolated worktree retired after merge
        finally:
            tmp.cleanup()

    def test_isolation_failure_fails_closed_without_sharing_main_tree(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name) / "repo"
            repo.mkdir()
            _init_repo(repo)
            life = repo / "autoresearch-lifecycle"
            rec = SA.write_task(life, {"worktree_isolation": True}, kind="candidate", candidate_id="C951", attempt=1)
            with mock.patch.dict(C.CFG, {"infra_policy": {"worker_worktree_isolation": True}}), \
                    mock.patch.object(SA, "_create_claim_worktree", return_value=(None, None)):
                cl = SA.claim_task(life, task_id=rec["task_id"])
            self.assertIsNone(cl)
            self.assertEqual(SA.task_status(life, rec["task_id"]), "pending")
        finally:
            tmp.cleanup()


class TestLedgerConsistencyAndRecovery(unittest.TestCase):
    def test_baseline_continuity_torn_tail_quarantine_and_corruption_fail_closed(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "life"
            ls = SM.LiveState(life, publish_enabled=False)
            ls._current["controller_run_id"] = "run-A"
            ls.ensure_ledger_baseline()
            for i in range(5):
                ls.emit("STEP", outcome="OK")
            a1 = ls.audit_event_ledger(repair=False)
            self.assertTrue(a1["ok"], a1)
            self.assertTrue(a1["contiguous"])

            # Crash mid-append -> torn final line without newline.
            with open(ls.events_path, "ab") as fh:
                fh.write(b'{"seq": 999, "event": "BROKEN_PARTIAL"')
            a2 = ls.audit_event_ledger(repair=False)
            self.assertTrue(a2["ok"])  # torn tail is recoverable crash, not corruption
            self.assertTrue(a2["partial_tail_present"])
            a3 = ls.audit_event_ledger(repair=True)
            self.assertTrue(a3["ok"])
            self.assertTrue(a3["torn_tail_repaired"])
            qfiles = list((life / "EVENT_LOG_QUARANTINE").glob("*.bin"))
            self.assertTrue(qfiles)
            rec_after = ls.emit("AFTER_REPAIR")
            self.assertEqual(rec_after["seq"], a1["last_seq"] + 1)
            self.assertTrue(ls.audit_event_ledger(repair=False)["ok"])

            # Interior seq corruption -> fail closed.
            raw = ls.events_path.read_text(encoding="utf-8").splitlines()
            off = ls._baseline["active_log_offset"]
            post = raw[-3:]
            obj = json.loads(post[0])
            obj["seq"] = obj["seq"] + 50  # gap
            post[0] = json.dumps(obj)
            raw[-3:] = post
            ls.events_path.write_text("\n".join(raw) + "\n", encoding="utf-8")
            # Fresh instance resets known-offset cache so external modification not masked.
            ls2 = SM.LiveState(life, publish_enabled=False)
            bad = ls2.audit_event_ledger(repair=False)
            self.assertFalse(bad["ok"], bad)
            self.assertFalse(bad["contiguous"])

            # External writer appended behind our back while writer live -> detected on next emit.
            ls3 = SM.LiveState(life, publish_enabled=False)
            with open(ls3.events_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"seq": 1, "event": "EXTERNAL", "controller_run_id": "other"}) + "\n")
            ls3.emit("NEXT")
            self.assertIsNotNone(ls3._ledger_external_write)
        finally:
            tmp.cleanup()

    def test_iter_events_by_run_id(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            ls = SM.LiveState(pathlib.Path(tmp.name) / "life", publish_enabled=False)
            ls._current["controller_run_id"] = "r1"
            ls.emit("A")
            ls._current["controller_run_id"] = "r2"
            ls.emit("B")
            r1 = list(ls.iter_events_for_run("r1"))
            self.assertEqual(len(r1), 1)
            self.assertEqual(r1[0]["event"], "A")
        finally:
            tmp.cleanup()


class TestIdentityCacheGateAndEvidenceBinding(unittest.TestCase):
    def test_stage10_gate_artifact_requires_full_identity(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            sha = "a" * 40
            vp = pathlib.Path(tmp.name) / "autoresearch-lifecycle" / "verify" / sha[:12]
            vp.mkdir(parents=True)
            res = {"ok": True, "head": sha, "stage": "10ep", "variant": "H6-AR", "seeds": [0],
                   "manifest_sha256": "m_good", "experiment_identity_hash": "h_good"}
            (vp / "result.json").write_text(json.dumps(res), encoding="utf-8")
            with mock.patch.object(L, "ROOT", pathlib.Path(tmp.name)), \
                    mock.patch.dict(L.C.CFG, {"candidate_variant": "H6-AR"}), \
                    mock.patch.object(L, "_expected_experiment_identity",
                                      return_value=({"identity_hash": "h_good"}, {"manifest_sha256": "m_good"})):
                self.assertIsNotNone(L.stage10_gate_artifact(sha))
            # Stale identity hash (config changed, same candidate sha) -> refused.
            with mock.patch.object(L, "ROOT", pathlib.Path(tmp.name)), \
                    mock.patch.dict(L.C.CFG, {"candidate_variant": "H6-AR"}), \
                    mock.patch.object(L, "_expected_experiment_identity",
                                      return_value=({"identity_hash": "h_new_config"}, {"manifest_sha256": "m_good"})):
                self.assertIsNone(L.stage10_gate_artifact(sha))
            # Missing identity hash -> refused.
            res.pop("experiment_identity_hash")
            (vp / "result.json").write_text(json.dumps(res), encoding="utf-8")
            with mock.patch.object(L, "ROOT", pathlib.Path(tmp.name)), \
                    mock.patch.dict(L.C.CFG, {"candidate_variant": "H6-AR"}), \
                    mock.patch.object(L, "_expected_experiment_identity",
                                      return_value=({"identity_hash": "h_good"}, {"manifest_sha256": "m_good"})):
                self.assertIsNone(L.stage10_gate_artifact(sha))
        finally:
            tmp.cleanup()

    def test_gate_reads_immutable_evidence_commit_and_detects_post_sync_edit(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name) / "repo"
            repo.mkdir()
            _init_repo(repo)
            res = {"ok": True, "stage": "10ep", "variant": "H6-AR", "seeds": [0], "synthetic_fixture": True,
                   "protocols": {}}
            manifest = {"artifacts": {}}
            r_bytes = json.dumps(res, sort_keys=True).encode("utf-8")
            manifest["artifacts"]["result_sha256"] = hashlib.sha256(r_bytes).hexdigest()
            m_bytes = json.dumps(manifest).encode("utf-8")
            broot = "research/h6_autoresearch/candidates/C960/10ep/"
            # Commit evidence bundle into a branch without touching main checkout branch via plumbing:
            # simpler: write files in repo, commit, remember sha, reset --hard back.
            (repo / broot).mkdir(parents=True)
            (repo / (broot + "result.json")).write_bytes(r_bytes)
            (repo / (broot + "manifest.json")).write_bytes(m_bytes)
            _g(repo, "add", "-A")
            _g(repo, "commit", "-q", "-m", "evidence")
            ev_commit = _g(repo, "rev-parse", "HEAD")
            _g(repo, "reset", "--hard", "HEAD~1")
            ev = {"ok": True, "remote_verified": True, "remote_commit": ev_commit,
                  "branch": "autoresearch-evidence", "bundle_root": broot,
                  "files": {"result.json": hashlib.sha256(r_bytes).hexdigest()}}
            gi_local = {"verdict": "ALGORITHM_GATE_FAILED", "vector": {"P0.d_A_last": 1.0}}
            cand = {"id": "C960"}
            with mock.patch.object(L, "C") as Mc:
                # Use real C for ROOT/git paths via side_effect? Simpler patch only ROOT attribute on real module.
                pass
            with mock.patch.object(L.C, "ROOT", str(repo)), \
                    mock.patch.object(L, "ROOT", repo), \
                    mock.patch.object(R, "evaluate_gate", return_value=gi_local):
                rv, giv, extra = L._verified_evidence_gate("10ep", "v3_strict", ev, cand, res, gi_local)
                self.assertEqual(rv["ok"], True)
                self.assertEqual(extra["evidence_commit_sha"], ev_commit)
                self.assertEqual(extra["evidence_result_sha256"], hashlib.sha256(r_bytes).hexdigest())

            # Modify what was archived (wrong manifest hash -> mismatch raises).
            ev_bad = dict(ev, files={"result.json": "0" * 64})
            with mock.patch.object(L, "ROOT", repo), \
                    mock.patch.object(R, "evaluate_gate", return_value=gi_local):
                with self.assertRaises(L.EvidenceBindingError):
                    L._verified_evidence_gate("10ep", "v3_strict", ev_bad, cand, res, gi_local)

            # Archive committed on branch differs from local result -> mismatch raises.
            different_res = dict(res, note="mutated")
            with mock.patch.object(L, "ROOT", repo), \
                    mock.patch.object(R, "evaluate_gate", return_value=gi_local):
                with self.assertRaises(L.EvidenceBindingError):
                    L._verified_evidence_gate("10ep", "v3_strict", ev, cand, different_res, gi_local)
        finally:
            tmp.cleanup()

    def test_no_promotion_without_persisted_decision(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            res = {"ok": True, "stage": "10ep", "seeds": [0]}
            gi = {"verdict": R.STAGE_PASSED, "vector": {"a": 1}, "reasons": [], "metrics_positive": 6}
            ev = {"ok": True, "remote_verified": True, "remote_commit": "e" * 40,
                  "bundle_root": "x/", "files": {}}
            cand = {"id": "C970", "candidate_sha": "b" * 40, "status": "stage10_running"}
            state = {"candidates": {"C970": cand}, "evidence_archive": {}}
            fake_live = mock.Mock()
            fake_live.record_decision.side_effect = RuntimeError("disk full")
            fake_live.complete_stage_cells = mock.Mock()
            fake_live.archive_stage_cells = mock.Mock()
            with mock.patch.object(L, "LIFECYCLE", pathlib.Path(tmp.name)), \
                    mock.patch.object(L, "LIVE", fake_live), \
                    mock.patch.object(L, "summarize_validation", return_value={"delta": {}, "coverage": {}}), \
                    mock.patch.object(L, "_verified_evidence_gate", return_value=(res, gi, {})), \
                    mock.patch.object(L, "consider_checkpoint"), \
                    mock.patch.object(L, "save_state"), \
                    mock.patch.object(L, "write_candidate_report"), \
                    mock.patch.object(L, "log_event"), \
                    mock.patch.object(L, "live_transition"), \
                    mock.patch.object(L, "live_event"), \
                    mock.patch.object(L, "live_evidence"), \
                    mock.patch.object(L, "live_sync_candidate"), \
                    mock.patch.object(L, "live_card"), \
                    mock.patch.object(L, "log"):
                L._archive_and_complete_stage10(state, cand, res, gi, True, [], pre_ev=ev)
            self.assertEqual(cand["status"], "stage10_sync_pending")
            self.assertEqual(cand["stage_status"], "DECISION_PERSIST_RETRY")
        finally:
            tmp.cleanup()


class TestLiveMonotonicAndPolicy200(unittest.TestCase):
    def test_snapshot_seq_monotonic_across_restart_and_predecessor_run(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "life"
            life.mkdir(parents=True)
            (life / "live_publish_state.json").write_text(json.dumps({
                "last_snapshot_seq": 41, "last_verified_snapshot_seq": 41,
                "last_controller_run_id": "run_old"}), encoding="utf-8")
            ls = SM.LiveState(life, publish_enabled=True)
            ls._current["snapshot_seq"] = 0
            ls._current["controller_run_id"] = "run_new"
            with mock.patch.object(ls, "_ls_remote_branch", return_value=None), \
                    mock.patch.object(ls, "_collect_local_files", return_value={"LIVE/CURRENT_STATE.json": b"{}"}), \
                    mock.patch.object(ls, "write_dashboard"), \
                    mock.patch.object(ls, "_fingerprint", return_value="fp"), \
                    mock.patch("evidence_sync._make_commit", return_value=("c" * 40, None)), \
                    mock.patch("evidence_sync._push_and_verify", return_value={"ok": True, "remote_commit": "c" * 40, "remote_verified": True}):
                rec = ls.publish(force=True)
            self.assertTrue(rec["ok"])
            self.assertEqual(rec["snapshot_seq"], 42)
            self.assertEqual(ls._current["predecessor_run_id"], "run_old")
            ps = json.loads((life / "live_publish_state.json").read_text(encoding="utf-8"))
            self.assertEqual(ps["last_verified_snapshot_seq"], 42)
            self.assertEqual(ps["last_controller_run_id"], "run_new")
        finally:
            tmp.cleanup()

    def test_200ep_policy_spec_and_mean_vs_per_seed_coverage(self):
        spec = R.gate_policy_spec("200ep", policy="v3_strict")
        self.assertEqual(spec["seeds_required"], [0, 1])
        self.assertFalse(spec["aggregation"]["per_seed_delta_must_be_positive_individually"])
        self.assertIn("mean_over_seeds", spec["aggregation"]["six_delta_formula"])
        self.assertIn("EVERY seed", spec["aggregation"]["coverage_scope"])
        self.assertEqual(len(spec["spec_sha256"]), 64)

        # Case A: seed0 d_A_last positive, seed1 negative, mean > 0, all per-seed coverage pass -> PASS.
        # Vector on synthetic fixture: recompute_gate_vector uses mean_signed_deltas for synthetic.
        def mk(delta_a_last, cov_p0=(9, 9), cov_p3=(17, 17)):
            per = []
            for s in (0, 1):
                per.append({"seed": s, "matrix": [[0.0] * (10 if p == "P0" else 20) for p in ("P0", "P3")],
                            "identity_audit_subset": {"frozen_base_hash": C.CFG["frozen_base_hash"],
                                                      "candidate_keys": {"GLIA_H6_VARIANT": C.CFG["candidate_variant"]}},
                            "candidate_metrics": {"A_last": 10.0, "A_inc": 10.0, "F_last": 10.0},
                            "terminal_coverage_count": (cov_p0 if cov_p0 else [0, 0])[s] if False else 9,
                            "b0_metrics": {"A_last": 10.0, "A_inc": 10.0, "F_last": 10.0},
                            "signed_deltas": {"d_A_last": 0.5, "d_A_inc": 0.5, "d_F_last": 0.5}})
            # Simpler: exercise R.evaluate_gate logic with synthetic_fixture and explicit per-seed counts.
            return None

        # Build fixture with matrices-free synthetic branch? evaluate_gate checks matrix shape before gate rule.
        # Use real matrices from B0 reference so shape + canonical metrics match.
        b0_10 = R._b0_reference("200ep")
        def make_res(cov_p0, cov_p3, per_seed_d):
            protos = {}
            for proto, n in (("P0", 10), ("P3", 20)):
                ps_list = []
                for s in (0, 1):
                    bm = b0_10[proto][str(s)]["matrix"]
                    cm = [row[:] for row in bm]
                    want_c = cov_p0[s] if proto == "P0" else cov_p3[s]
                    for i in range(n):
                        # ties (>= B0) count toward coverage, so uncovered slots must be strictly lower
                        cm[-1][i] = float(bm[-1][i]) + (5.0 if i < want_c else -5.0)
                    canon = C.official_metrics(cm, C.protocol_class_counts(proto))
                    bcanon = C.official_metrics(bm, C.protocol_class_counts(proto))
                    # Override signed_deltas and mean_signed_deltas to controlled values for six-delta test,
                    # but recompute_gate_vector cross-checks per-seed signed_deltas against canonical within 2e-3.
                    sd = {"d_A_last": canon["A_last"] - bcanon["A_last"],
                          "d_A_inc": canon["A_inc"] - bcanon["A_inc"],
                          "d_F_last": bcanon["F_last"] - canon["F_last"]}
                    ps_list.append({"seed": s, "matrix": cm, "candidate_metrics": canon, "b0_metrics": bcanon,
                                    "signed_deltas": sd, "terminal_coverage_count": sum(1 for i in range(n) if cm[-1][i] >= bm[-1][i]),
                                    "identity_audit_subset": {"frozen_base_hash": C.CFG["frozen_base_hash"],
                                                              "candidate_keys": {"GLIA_H6_VARIANT": C.CFG["candidate_variant"]}}})
                md = {d: sum(x["signed_deltas"][d] for x in ps_list) / 2.0 for d in ("d_A_last", "d_A_inc", "d_F_last")}
                protos[proto] = {"per_seed": ps_list, "mean_signed_deltas": md,
                                 "signed_deltas": md, "terminal_coverage_count": sum(1 for i in range(n))}
            return {"ok": True, "stage": "200ep", "variant": C.CFG["candidate_variant"],
                    "seeds": [0, 1], "protocols": protos, "synthetic_fixture": False}

        # All coverage pass, natural canonical deltas from pure improvements (+5 on covered items) -> mean deltas > 0?
        res = make_res((10, 10), (20, 20), None)
        g = R.evaluate_gate("200ep", res, C.CFG, policy="v3_strict")
        self.assertEqual(g["verdict"], R.STAGE_PASSED, g.get("reasons"))
        # Per-seed coverage fails on ONE seed of P3 (15/20) even if everything else positive.
        res2 = make_res((10, 10), (20, 15), None)
        g2 = R.evaluate_gate("200ep", res2, C.CFG, policy="v3_strict")
        self.assertEqual(g2["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertTrue(any("seed1" in r and "15/20" in r for r in g2["reasons"]), g2["reasons"])
        self.assertIsNotNone(g2.get("gate_policy_spec_sha256"))


class TestSlimmingStopWatchdogProvenanceGC(unittest.TestCase):
    def test_task_slimming_snapshot_and_protocol_mirror(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "life"
            (life / "memory").mkdir(parents=True)
            (life / "memory" / "RESEARCH_KNOWLEDGE.md").write_text("FACT " * 5000, encoding="utf-8")
            task = {"candidate": {"memory": {"big": "x" * 20000}, "history": [{"id": "C1"}] * 200},
                    "postmortem": {"memory": {"big": "x" * 20000}}}
            size_before = len(json.dumps(task))
            with mock.patch.object(L, "LIFECYCLE", life):
                L.prepare_task_refs(task, {"candidates": {}})
            size_after = len(json.dumps(task))
            self.assertLess(size_after, size_before / 3)
            self.assertNotIn("memory", task["postmortem"])
            self.assertTrue(task["memory_snapshot_id"].startswith("ms_"))
            mpath = pathlib.Path(task["memory_snapshot_dir"]) / "RESEARCH_KNOWLEDGE.md"
            self.assertEqual(hashlib.sha256(mpath.read_bytes()).hexdigest(),
                             task["memory_hashes"]["RESEARCH_KNOWLEDGE.md"])
            self.assertTrue(pathlib.Path(task["protocol_path"]).is_file())
            self.assertEqual(hashlib.sha256(pathlib.Path(task["protocol_path"]).read_bytes()).hexdigest(),
                             task["protocol_sha256"])
        finally:
            tmp.cleanup()

    def test_graceful_stop_file_and_session_end_watchdog(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "life"
            life.mkdir()
            with mock.patch.object(L, "LIFECYCLE", life):
                L.request_graceful_stop(life, "end of session")
                r1 = L._consume_stop_file()
                r2 = L._consume_stop_file()
            self.assertEqual(r1, "end of session")
            self.assertIsNone(r2)

            # Session ended cleanly -> SESSION_ENDED verdict, not STALE.
            (life / "state.json").write_text(json.dumps({
                "status": "STOPPED_BY_SESSION", "shutdown_reason": "end of session", "candidates": {}}), encoding="utf-8")
            (life / "heartbeat.json").write_text(json.dumps({"pid": 123456, "heartbeat_utc": "2000-01-01T00:00:00Z"}), encoding="utf-8")
            wd = W.evaluate_watchdog(life, alive_override=False)
            self.assertEqual(wd["verdict"], "SESSION_ENDED", wd)
            # Process dead without clean stop -> STALE.
            (life / "state.json").write_text(json.dumps({"status": "RUNNING", "candidates": {}}), encoding="utf-8")
            wd2 = W.evaluate_watchdog(life, alive_override=False)
            self.assertEqual(wd2["verdict"], "STALE")
            # RECOVERY_REQUIRED state -> RECOVERY_REQUIRED verdict.
            (life / "state.json").write_text(json.dumps({"status": "RECOVERY_REQUIRED", "candidates": {}}), encoding="utf-8")
            wd3 = W.evaluate_watchdog(life, alive_override=True)
            self.assertEqual(wd3["verdict"], "RECOVERY_REQUIRED")
        finally:
            tmp.cleanup()

    def test_provenance_and_worktree_gc(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "life"
            (life / "live" / "decisions").mkdir(parents=True)
            state = {"candidates": {
                "C001": {"id": "C001", "candidate_sha": "a" * 40, "postmortem_done": True, "postmortem": {}},
                "C002": {"id": "C002", "candidate_sha": "b" * 40, "status": "stage10_running"}},
                "evidence_archive": {"C001": {"10ep": {"ok": True, "remote_commit": "e" * 40,
                                                       "bundle_root": "r/", "files": {"result.json": "x"}}}}}
            (life / "state.json").write_text(json.dumps(state), encoding="utf-8")
            (life / "live" / "decisions" / "candidate_gate_decisions.jsonl").write_text(
                json.dumps({"decision_id": "D1", "candidate_id": "C001", "stage": "10ep",
                            "verdict": "ALGORITHM_GATE_FAILED"}) + "\n", encoding="utf-8")
            (life / "agents" / "tasks").mkdir(parents=True)
            (life / "agents" / "tasks" / "evolve_C002_01.json").write_text(json.dumps({
                "task_id": "t1", "task": {"failed_candidate_id": "C001", "next_candidate_id": "C002"}}), encoding="utf-8")
            g = PG.build_provenance(life)
            types = {n["type"] for n in g["nodes"]}
            self.assertTrue({"Candidate", "GateDecision", "Postmortem", "EvidenceBundle"}.issubset(types))
            rels = {e["type"] for e in g["edges"]}
            self.assertIn("INFORMED_NEXT_CANDIDATE", rels)

            # GC classification on simple repo: main worktree ACTIVE, others dry-run safe.
            repo = pathlib.Path(tmp.name) / "repo"
            repo.mkdir()
            _init_repo(repo)
            wt2 = repo.parent / "claim_wt"
            _g(repo, "worktree", "add", "--detach", str(wt2), "HEAD")
            # Fake active claim referencing wt2
            tdir = life / "agents" / "tasks"
            (tdir / "t_claim.json").write_text(json.dumps({
                "status": "claimed", "task_id": "t_claim", "worktree": str(wt2)}), encoding="utf-8")
            plan = WG.classify_worktrees(repo, life, retention_seconds=3600)
            states = {str(pathlib.Path(it["path"]).resolve()): it["state"] for it in plan["worktrees"]}
            self.assertEqual(states[str(repo.resolve())], "ACTIVE")
            self.assertEqual(states[str(wt2.resolve())], "ACTIVE")
            removed = WG.apply_gc(repo, life, plan, dry_run=True)
            self.assertEqual(removed, [])
            self.assertTrue(wt2.exists())
            _g(repo, "worktree", "remove", "--force", str(wt2))
        finally:
            tmp.cleanup()


class TestSaveStateLiveSync(unittest.TestCase):
    def test_save_state_syncs_controller_state_from_live_and_tracks_disk_cs(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "life"
            ls = SM.LiveState(life, publish_enabled=False)
            ls._current["controller_status"] = "IMPLEMENTING_CANDIDATE"
            state_p = life / "state.json"
            st = {"controller_state": "RECOVERING", "controller": {"run_id": "r", "last_heartbeat": "t"}}
            with mock.patch.object(L, "LIVE", ls), mock.patch.object(L, "STATE_PATH", state_p), \
                    mock.patch.object(L, "write_ledger"), mock.patch.object(L, "_LAST_SAVED_CS", None):
                L.save_state(st)
                self.assertEqual(st["controller_state"], "IMPLEMENTING_CANDIDATE")
                disk = json.loads(state_p.read_text(encoding="utf-8"))
                self.assertEqual(disk["controller_state"], "IMPLEMENTING_CANDIDATE")
                self.assertEqual(L._LAST_SAVED_CS, "IMPLEMENTING_CANDIDATE")
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
