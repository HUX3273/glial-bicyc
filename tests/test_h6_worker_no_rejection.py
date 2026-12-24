"""Anti-waste guarantee: mechanical Worker mistakes never cause Controller rejection."""
import hashlib
import json
import os
import pathlib
import re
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

import lifecycle as L  # noqa: E402
import session_agent as SA  # noqa: E402


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _sha_norm(b):
    return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()


class TestControllerNeverRejectsMechanicalMistakes(unittest.TestCase):
    def _setup_repo(self, root):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e")

        def g(*args):
            return subprocess.run(["git", *args], cwd=str(root), env=env, check=True,
                                  capture_output=True, text=True).stdout.strip()
        g("init", "-q")
        _write(root / "src" / "approach" / "base.py", "x = 1\n")
        _write(root / "research" / "ITERATION_LOG.md", "base log\n")
        _write(root / "tools" / "autoresearch" / "h6_rules.py", "RULE = 1\n")
        pins = {"files": {"tools/autoresearch/h6_rules.py": _sha_norm(b"RULE = 1\n")}}
        _write(root / "tools" / "autoresearch" / "identity_pins.json", json.dumps(pins))
        g("add", "-A")
        g("commit", "-q", "-m", "parent")
        return g

    def test_full_mechanical_mess_is_sanitized_and_accepted(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name)
            g = self._setup_repo(repo)
            base = g("rev-parse", "HEAD")
            cand = {"id": "C902", "parent_sha": base, "harness_sync_commit": base}
            # Worker edits real code...
            _write(repo / "src" / "approach" / "snr_mask.py", "def f():\n    return 1\n")
            # ...but also: commits itself, leaves claim token file, writes automation
            # memory inside repo, edits ITERATION_LOG, tampers protected harness,
            # and makes NO candidate card.  reported changed_files also wrong.
            _write(repo / ".claim_C902.json", '{"token": "abc"}\n')
            _write(repo / ".workbuddy-ai" / "memory" / "automations" / "x" / "memory.md", "note\n")
            _write(repo / "research" / "ITERATION_LOG.md", "worker log spam\n")
            _write(repo / "tools" / "autoresearch" / "h6_rules.py", "RULE = 999\n")
            g("add", "-A")
            g("commit", "-q", "-m", "worker self-commit mess")
            worker_head = g("rev-parse", "HEAD")
            # post-commit extra untracked junk
            _write(repo / ".claim_tmp2.json", "{}\n")

            out = {"scientific_hypothesis": "SNR-weighted spectral mask improves terminal coverage",
                   "mechanism_design": "weight mask by b/(b+w)",
                   "changed_files": ["wrong/path.py"]}
            cfg_patch = {"mutable_scope": ["src/approach", "tests", "research/h6_autoresearch"]}
            with mock.patch.object(L, "ROOT", repo), \
                    mock.patch.dict(L.C.CFG, cfg_patch), \
                    mock.patch.object(L, "ensure_trial_ref"), \
                    mock.patch.object(L.E, "publish_branch_ref", return_value={"ok": True}), \
                    mock.patch.object(L, "log_event"):
                sha, info = L.commit_candidate_changes({}, cand, out, worktree=str(repo))

            self.assertNotEqual(sha, worker_head)
            self.assertEqual(g("rev-parse", "HEAD"), sha)
            self.assertEqual(g("rev-parse", "HEAD^"), base)
            self.assertEqual(g("status", "--porcelain"), "")
            names = g("diff", "--name-only", base, sha).splitlines()
            self.assertIn("src/approach/snr_mask.py", names)
            self.assertTrue(any(n.startswith("research/h6_autoresearch/candidate_cards/C902")
                                for n in names), names)
            # Out-of-scope / protected / temp files are NOT in the commit.
            for bad in (".claim_C902.json", ".claim_tmp2.json", "research/ITERATION_LOG.md",
                        "tools/autoresearch/h6_rules.py"):
                self.assertNotIn(bad, names)
            self.assertFalse((repo / ".claim_tmp2.json").exists())
            # Protected pins still valid against the committed tree.
            ok_pins, bad_pins = L.check_identity_pins_tree(root=str(repo))
            self.assertTrue(ok_pins, bad_pins)
            # Auto-generated card block re-parses cleanly like prepromotion guard.
            card_text = (repo / info["card"]).read_text(encoding="utf-8")
            m = re.search(r"<!--\s*H6_MECHANISM_EVIDENCE\s*(\{.*?\})\s*-->", card_text, re.S)
            self.assertIsNotNone(m)
            spec = json.loads(m.group(1))
            self.assertTrue(spec.get("hypothesis") and spec.get("falsifier"))
        finally:
            tmp.cleanup()

    def test_broken_existing_card_block_is_repaired_not_rejected(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            repo = pathlib.Path(tmp.name)
            g = self._setup_repo(repo)
            base = g("rev-parse", "HEAD")
            cand = {"id": "C903", "parent_sha": base}
            _write(repo / "src" / "approach" / "m.py", "z = 3\n")
            _write(repo / "research" / "h6_autoresearch" / "candidate_cards" / "C903.md",
                   "# card\n<!-- H6_MECHANISM_EVIDENCE {broken json,} -->\n")
            out = {"scientific_hypothesis": "testable hypothesis for C903",
                   "falsification_conditions": ["P3 coverage drops"]}
            with mock.patch.object(L, "ROOT", repo), \
                    mock.patch.object(L, "ensure_trial_ref"), \
                    mock.patch.object(L.E, "publish_branch_ref", return_value={"ok": True}), \
                    mock.patch.object(L, "log_event"):
                sha, info = L.commit_candidate_changes({}, cand, out, worktree=str(repo))
            card_text = (repo / info["card"]).read_text(encoding="utf-8")
            spec, err = L._parse_card_spec(card_text)
            self.assertIsNone(err, err)
            self.assertEqual(spec["falsifier"], "P3 coverage drops")
        finally:
            tmp.cleanup()


class TestSubmitNormalizationAndPreflight(unittest.TestCase):
    def setUp(self):
        import h6_common as C
        self._C = C
        self._infra_saved = dict(C.CFG.get("infra_policy") or {})
        C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False

    def tearDown(self):
        self._C.CFG["infra_policy"] = self._infra_saved

    def _valid_core(self, cid):
        return {
            "candidate_id": cid, "status": "IMPLEMENTATION_READY",
            "scientific_hypothesis": "a sufficiently long scientific hypothesis for testing",
            "mathematical_derivation": "derivation details of sufficient length",
            "mechanism_design": "mechanism design details of sufficient length",
            "implementation_summary": "implementation summary of sufficient length",
            "verification_plan": "verification plan details of sufficient length",
            "research_notes": "risk notes of sufficient length here",
            "predicted_effects": {"P0": "up", "P3": "up", "long_horizon": "better"},
            "falsification_conditions": ["coverage below 8/10"],
            "changed_files": ["src/approach/x.py"],
            "knowledge_contribution": {"validated_facts": [], "new_hypotheses": [],
                                       "unresolved_questions": [], "do_not_repeat": []},
        }

    def test_candidate_missing_fields_and_expired_lease_accepted_but_wrong_token_rejected(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "life"
            rec = SA.write_task(life, {"stage": "10ep"}, kind="evolve", candidate_id="C910", attempt=1)
            cl = SA.claim_task(life, task_id=rec["task_id"], agent_session_id="w1")
            tp = SA.tasks_dir(life) / (rec["task_id"] + ".json")
            tj = json.loads(tp.read_text(encoding="utf-8"))
            tj["lease_expires_epoch"] = time.time() - 50  # expired clock, still owner
            tp.write_text(json.dumps(tj), encoding="utf-8")

            messy = {
                "candidate_id": "C999", "status": "done", "changed_files": [],
                "scientific_hypothesis": "SNR routing mask hypothesis with enough length",
                "postmortem": {"analysis_summary": "C021 failed because covariance closure amplified forgetting on early tasks"},
            }
            ok_wrong, _ = SA.submit_output(life, rec["task_id"], messy, claim_token="bad")
            self.assertFalse(ok_wrong)
            ok, errs = SA.submit_output(life, rec["task_id"], messy,
                                        claim_token=cl["claim_token"], generation=cl["generation"])
            self.assertTrue(ok, errs)
            out = SA.read_output(life, rec["task_id"])
            self.assertEqual(out["output"]["candidate_id"], "C910")
            self.assertEqual(out["output"]["status"], "IMPLEMENTATION_READY")
            self.assertTrue(out["output"]["lessons"])
            self.assertTrue(out["output"]["analysis_summary"])
            self.assertTrue(out["output"]["research_notes"])
            self.assertTrue(out.get("auto_normalization", {}).get("lease_renewed"))
            # Second submit must not overwrite (never-overwrite invariant kept).
            ok2, _ = SA.submit_output(life, rec["task_id"], messy, claim_token=cl["claim_token"])
            self.assertFalse(ok2)
        finally:
            tmp.cleanup()

    def test_postmortem_normalization_and_preflight_readonly(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            life = pathlib.Path(tmp.name) / "life"
            rec = SA.write_task(life, {"stage": "10ep"}, kind="postmortem", candidate_id="C911", attempt=1)
            cl = SA.claim_task(life, task_id=rec["task_id"], agent_session_id="w")
            before = (SA.tasks_dir(life) / (rec["task_id"] + ".json")).read_bytes()
            pf = SA.preflight_task(life, rec["task_id"], claim_token=cl["claim_token"],
                                   output={"analysis_summary": "x" * 30})
            self.assertTrue(pf["claim_ok"])
            self.assertTrue(pf["schema_ok"])
            self.assertEqual(before, (SA.tasks_dir(life) / (rec["task_id"] + ".json")).read_bytes())
            ok, errs = SA.submit_output(life, rec["task_id"], {"analysis_summary": "x" * 30},
                                        claim_token=cl["claim_token"])
            self.assertTrue(ok, errs)
            o = SA.read_output(life, rec["task_id"])["output"]
            self.assertEqual(o["stage"], "10ep")
            self.assertTrue(o["lessons"])
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
