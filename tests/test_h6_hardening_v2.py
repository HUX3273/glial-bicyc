"""Hardening v2 tests: experiment identity, decision binding, snapshot seq,
event archive metadata, and claim-generation fencing."""
import json
import os
import pathlib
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
import evidence_sync as E  # noqa: E402
import h6_verify as V  # noqa: E402
import lifecycle as L  # noqa: E402
import session_agent as SA  # noqa: E402
import state_machine as SM  # noqa: E402


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TestExperimentIdentity(unittest.TestCase):
    def test_identity_hash_changes_when_config_or_evaluator_changes(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            root = pathlib.Path(tmp.name)
            tools = root / "tools" / "autoresearch"
            _write(tools / "stage_config.json", '{"a": 1}')
            _write(tools / "h6_common.py", "x = 1")
            _write(tools / "h6_rules.py", "y = 1")
            _write(tools / "h6_verify.py", "z = 1")
            _write(tools / "reference" / "b0_10ep.json", '{"b0": 1}')
            _write(root / "src" / "official_metrics.py", "m = 1")
            _write(root / "src" / "datasets" / "dataset_config.py", "d = 1")
            manifest = {"manifest_sha256": "a" * 64, "n_files": 10}
            with mock.patch.object(C, "ROOT", root), mock.patch.object(C, "TOOLS", tools), \
                 mock.patch.dict(C.CFG, {"gate_policy_version": "v3_strict"}):
                i1 = V.experiment_identity(manifest, "10ep", "H6-AR", [0])
                i2 = V.experiment_identity(manifest, "10ep", "H6-AR", [0])
                self.assertEqual(i1["identity_hash"], i2["identity_hash"])
                self.assertEqual(len(i1["identity_hash"]), 64)
                _write(tools / "stage_config.json", '{"a": 2}')
                i3 = V.experiment_identity(manifest, "10ep", "H6-AR", [0])
                self.assertNotEqual(i1["identity_hash"], i3["identity_hash"])
                _write(root / "src" / "official_metrics.py", "m = 2")
                i4 = V.experiment_identity(manifest, "10ep", "H6-AR", [0])
                self.assertNotEqual(i3["identity_hash"], i4["identity_hash"])
                i5 = V.experiment_identity(manifest, "10ep", "H6-AR", [0, 1])
                self.assertNotEqual(i4["identity_hash"], i5["identity_hash"])
        finally:
            tmp.cleanup()


class TestDecisionBinding(unittest.TestCase):
    def _res(self, value=1.0):
        per = [{"seed": 0, "matrix": [[value, 0.0], [0.0, value]], "b0_matrix": [[0.0, 0.0], [0.0, 0.0]],
                "candidate_metrics": {"A_last": value}, "signed_deltas": {"d_A_last": value},
                "terminal_coverage_count": 1}]
        return {"ok": True, "stage": "10ep", "seeds": [0], "experiment_identity_hash": "b" * 64,
                "protocols": {"P0": {"per_seed": per}, "P3": {"per_seed": per}}}

    def test_decision_meta_hashes_are_stable_and_change_with_matrix(self):
        m1 = L._decision_binding_meta(self._res(1.0), {"vector": {"P0.d_A_last": 1.0}}, "10ep", "v3_strict")
        m2 = L._decision_binding_meta(self._res(1.0), {"vector": {"P0.d_A_last": 1.0}}, "10ep", "v3_strict")
        m3 = L._decision_binding_meta(self._res(2.0), {"vector": {"P0.d_A_last": 2.0}}, "10ep", "v3_strict")
        for k in ("raw_matrix_sha256", "metrics_sha256", "result_sha256", "gate_policy_hash"):
            self.assertEqual(len(m1[k]), 64)
            self.assertEqual(m1[k], m2[k])
        self.assertNotEqual(m1["raw_matrix_sha256"], m3["raw_matrix_sha256"])
        self.assertNotEqual(m1["metrics_sha256"], m3["metrics_sha256"])
        self.assertNotEqual(m1["result_sha256"], m3["result_sha256"])
        self.assertEqual(m1["experiment_identity_hash"], "b" * 64)
        self.assertIsNotNone(m1["gate_implementation_sha256"])


class TestEventArchiveAndSnapshot(unittest.TestCase):
    def test_rotation_writes_sidecar_metadata(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            cfg = {"live_policy": {"branch": "autoresearch-live-test",
                                   "heartbeat_publish_seconds": 60, "heartbeat_stale_seconds": 900}}
            live = SM.LiveState(pathlib.Path(tmp.name), cfg=cfg, repo=pathlib.Path(tmp.name),
                                publish_enabled=False)
            live.max_event_log_bytes = 500
            for i in range(12):
                live.emit("E%d" % i)
            metas = sorted((live.dir_live / "EVENT_LOG_ARCHIVE").glob("*.meta.json"))
            self.assertTrue(metas)
            meta = json.loads(metas[0].read_text(encoding="utf-8"))
            self.assertIn("first_seq", meta)
            self.assertIn("last_seq", meta)
            self.assertEqual(len(meta["sha256"]), 64)
            self.assertGreater(meta["bytes"], 0)
            self.assertIsNotNone(meta["first_seq"])
            self.assertGreaterEqual(meta["last_seq"], meta["first_seq"])
        finally:
            tmp.cleanup()

    def test_live_state_has_snapshot_sequence_fields(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            cfg = {"live_policy": {"branch": "autoresearch-live-test",
                                   "heartbeat_publish_seconds": 60, "heartbeat_stale_seconds": 900}}
            live = SM.LiveState(pathlib.Path(tmp.name), cfg=cfg, repo=pathlib.Path(tmp.name),
                                publish_enabled=False)
            self.assertIn("snapshot_seq", live._current)
            self.assertEqual(live._current["snapshot_seq"], 0)
            self.assertIn("snapshot_event_seq", live._current)
        finally:
            tmp.cleanup()


class TestClaimWorktreeIsolation(unittest.TestCase):
    def test_claim_creates_isolated_worktree_only_when_enabled(self):
        import subprocess
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name) / "repo"
            repo.mkdir()
            def g(*args):
                subprocess.run(["git"] + list(args), cwd=str(repo), check=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            g("init", "-q"); g("config", "user.email", "t@e"); g("config", "user.name", "t")
            _write(repo / "a.txt", "a\n")
            g("add", "-A"); g("commit", "-q", "-m", "base")
            life = repo / "autoresearch-lifecycle"
            rec = SA.write_task(life, {}, kind="candidate", candidate_id="C901", attempt=1, ttl=60)
            with mock.patch.dict(C.CFG, {"infra_policy": {**(C.CFG.get("infra_policy") or {}),
                                                          "worker_worktree_isolation": True}}):
                claim = SA.claim_task(life, task_id=rec["task_id"], agent_session_id="A")
            self.assertIsNotNone(claim.get("worktree"))
            wt = pathlib.Path(claim["worktree"])
            self.assertTrue(wt.is_dir())
            self.assertNotEqual(wt.resolve(), repo.resolve())
            # Edits in the isolated worktree do not touch the main checkout.
            _write(wt / "a.txt", "changed\n")
            self.assertEqual((repo / "a.txt").read_text(encoding="utf-8"), "a\n")
            # Disabled flag: no worktree created.
            rec2 = SA.write_task(life, {}, kind="candidate", candidate_id="C902", attempt=1, ttl=60)
            with mock.patch.dict(C.CFG, {"infra_policy": {**(C.CFG.get("infra_policy") or {}),
                                                          "worker_worktree_isolation": False}}):
                claim2 = SA.claim_task(life, task_id=rec2["task_id"], agent_session_id="B")
            self.assertIsNone(claim2.get("worktree"))
        finally:
            tmp.cleanup()


class TestClaimGenerationFencing(unittest.TestCase):
    def setUp(self):
        self._infra_saved = dict(C.CFG.get("infra_policy") or {})
        C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False

    def tearDown(self):
        C.CFG["infra_policy"] = self._infra_saved

    def _out(self):
        return {"candidate_id": "C900", "status": "IMPLEMENTATION_READY",
                "scientific_hypothesis": "hypothesis long enough for validation",
                "mathematical_derivation": "derivation long enough for validation",
                "mechanism_design": "mechanism design long enough",
                "predicted_effects": {"P0": "positive", "P3": "positive", "long_horizon": "stable"},
                "falsification_conditions": ["no positive effect"],
                "implementation_summary": "implementation summary long enough",
                "changed_files": ["src/approach/x.py"],
                "verification_plan": "run 10ep screen",
                "knowledge_contribution": {"validated_facts": [], "new_hypotheses": [],
                                           "unresolved_questions": [], "do_not_repeat": []},
                "research_notes": "notes long enough for validation"}

    def test_stale_generation_and_token_rejected(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "lifecycle"
            rec = SA.write_task(life, {}, kind="candidate", candidate_id="C900", attempt=1, ttl=1)
            claim1 = SA.claim_task(life, task_id=rec["task_id"], agent_session_id="A")
            token1, gen1 = claim1["claim_token"], claim1["generation"]
            ok, reason = SA.claim_is_current(life, rec["task_id"], token1, gen1)
            self.assertTrue(ok, reason)
            # Wrong generation rejected even with correct token.
            ok2, errs2 = SA.submit_output(life, rec["task_id"], self._out(), claim_token=token1,
                                          generation=gen1 + 1)
            self.assertFalse(ok2)
            self.assertTrue(any("generation" in e for e in errs2))
            # Lease expiry -> reclaim -> new generation/token; old token invalid.
            stale = json.loads((SA.tasks_dir(life) / (rec["task_id"] + ".json")).read_text(encoding="utf-8"))
            stale["lease_expires_epoch"] = 0
            (SA.tasks_dir(life) / (rec["task_id"] + ".json")).write_text(json.dumps(stale), encoding="utf-8")
            self.assertIn(rec["task_id"], SA.reclaim_stale(life))
            claim2 = SA.claim_task(life, task_id=rec["task_id"], agent_session_id="B")
            self.assertGreater(claim2["generation"], gen1)
            ok3, errs3 = SA.submit_output(life, rec["task_id"], self._out(), claim_token=token1, generation=gen1)
            self.assertFalse(ok3)
            self.assertTrue(errs3)
            ok4, errs4 = SA.submit_output(life, rec["task_id"], self._out(),
                                          claim_token=claim2["claim_token"], generation=claim2["generation"])
            self.assertTrue(ok4, errs4)
            self.assertTrue((SA.tasks_dir(life) / (rec["task_id"] + ".output.json")).exists())
            self.assertFalse(SA.claim_is_current(life, rec["task_id"], token1, gen1)[0])
        finally:
            tmp.cleanup()


class TestEvidenceBranchRemoteBase(unittest.TestCase):
    def test_missing_local_branch_bases_on_remote_tracking_ref(self):
        import subprocess
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name)
            env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e",
                       GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e")
            subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True, env=env)
            (repo / "README.txt").write_text("x", encoding="utf-8")
            subprocess.run(["git", "add", "README.txt"], cwd=str(repo), check=True, env=env)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(repo), check=True, env=env)
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo), capture_output=True,
                                  text=True, check=True).stdout.strip()
            # Remote branch exists only as a tracking ref; no local branch yet.
            subprocess.run(["git", "update-ref", "refs/remotes/origin/autoresearch-evidence", base],
                           cwd=str(repo), check=True, env=env)
            commit, old = E._make_commit(str(repo), "autoresearch-evidence",
                                         {"research/e.txt": b"evidence"}, "evidence test")
            self.assertEqual(old, base)
            parent = subprocess.run(["git", "rev-parse", commit + "^"], cwd=str(repo),
                                    capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(parent, base)
            local = subprocess.run(["git", "rev-parse", "refs/heads/autoresearch-evidence"],
                                   cwd=str(repo), capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(local, commit)
        finally:
            tmp.cleanup()


class TestPreCommittedWorkerEdits(unittest.TestCase):
    CARD = ("<!-- H6_MECHANISM_EVIDENCE {\"hypothesis\": \"h\", \"falsifier\": \"f\", "
            "\"activation_counts\": 3} -->\n")

    def _init_repo(self, root):
        import subprocess
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e")
        def g(*args):
            return subprocess.run(["git", *args], cwd=str(root), env=env, check=True,
                                  capture_output=True, text=True).stdout.strip()
        g("init", "-q")
        _write(root / "src" / "approach" / "base.py", "x = 1\n")
        _write(root / "tools" / "autoresearch" / "identity_pins.json", '{"files": {}}')
        g("add", "-A")
        g("commit", "-q", "-m", "parent")
        return g

    def test_worker_pre_committed_edits_are_still_validated_and_committed_once(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name)
            g = self._init_repo(repo)
            base = g("rev-parse", "HEAD")
            cand = {"id": "C901", "parent_sha": base, "harness_sync_commit": base}
            _write(repo / "src" / "approach" / "new_alg.py", "y = 2\n")
            _write(repo / "research" / "h6_autoresearch" / "candidate_cards" / "C901.md", self.CARD)
            g("add", "-A")
            g("commit", "-q", "-m", "worker pre-commit")
            worker_sha = g("rev-parse", "HEAD")
            self.assertNotEqual(worker_sha, base)
            out = {"scientific_hypothesis": "h",
                   "changed_files": ["src/approach/new_alg.py",
                                     "research/h6_autoresearch/candidate_cards/C901.md"]}
            cfg_patch = {"mutable_scope": ["src/approach/", "research/h6_autoresearch/candidate_cards/"]}
            with mock.patch.object(L, "ROOT", repo), \
                    mock.patch.dict(L.C.CFG, cfg_patch), \
                    mock.patch.object(L, "ensure_trial_ref"), \
                    mock.patch.object(L.E, "publish_branch_ref", return_value={"ok": True, "status": "SYNCED"}), \
                    mock.patch.object(L, "log_event"):
                sha, info = L.commit_candidate_changes({}, cand, out, worktree=str(repo))
            self.assertNotEqual(sha, worker_sha)
            self.assertEqual(g("rev-parse", "HEAD^"), base)
            self.assertEqual(g("status", "--porcelain"), "")
            names = g("diff", "--name-only", base, sha).splitlines()
            self.assertEqual(sorted(names), sorted(out["changed_files"]))
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
