#!/usr/bin/env python3
"""Dual-candidate minimal contract tests (real git clones/worktrees, real Gate).

Staging only: local temp git clones of the infra branch, isolated temp queue/state,
network publishers replaced by local no-ops (evidence stored locally with real
sha256 verification).  No formal H6 GPU training is run; experiment subprocesses
are fake_exp_writer.py producing canonical-schema result artifacts with real
manifest/experiment identity, evaluated by the real stage10_gate_artifact +
R.evaluate_gate + _verified_evidence_gate chain.
"""
import copy
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402
import lifecycle as L  # noqa: E402
import session_agent as SA  # noqa: E402
import state_machine as SM  # noqa: E402

MAIN_REPO = pathlib.Path("D:/Desktop/H6 generalization/glial-bicyc")
PROD_LC = MAIN_REPO / "autoresearch-lifecycle"
WRITER = str(HERE / "fake_exp_writer.py")
BRANCH_HEAD = L.C.git("rev-parse", "HEAD", cwd=str(TOOLS), check=True) if False else None


def _git(*args, cwd):
    p = subprocess.run(["git"] + [str(a) for a in args], cwd=str(cwd),
                       capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (args, (p.stderr or p.stdout)[-400:]))
    return (p.stdout or "").strip()


def _find_10ep_fixture(want_verdict):
    for p in sorted(PROD_LC.glob("verify/*/result.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if (d.get("ok") and d.get("stage") == "10ep" and d.get("head")
                and d.get("seeds") == [0] and d.get("gate_policy_version") == "v3_strict"):
            gi = R.evaluate_gate("10ep", d, L.C.CFG, policy="v3_strict")
            if gi.get("verdict") == want_verdict:
                return str(p)
    return None


def _var_out(cid, hyp, mech, changed_rel):
    return {
        "candidate_id": cid, "status": "IMPLEMENTATION_READY",
        "scientific_hypothesis": hyp,
        "mathematical_derivation": "derivation for " + cid + ": L(theta)=" + mech[:12] + " with gradient descent update and boundary conditions.",
        "mechanism_design": mech,
        "predicted_effects": {"P0": "improves P0 retention via " + cid, "P3": "improves P3 coverage via " + cid,
                              "long_horizon": "long horizon stability for " + cid},
        "falsification_conditions": ["falsified if P0 coverage drops below baseline for " + cid],
        "implementation_summary": "implemented mechanism module for " + cid,
        "changed_files": [changed_rel],
        "verification_plan": "unit test invariants plus formal 10ep screening for " + cid,
        "knowledge_contribution": {"validated_facts": ["fact " + cid], "new_hypotheses": ["hyp " + cid],
                                   "unresolved_questions": [], "do_not_repeat": []},
        "research_notes": "worker notes for " + cid + " independent variant implementation",
    }


def _pm_fields():
    return {
        "analysis_summary": "Previous candidate failed 10ep coverage screening on P0/P3; dual mechanisms explored to test distinct transport paths.",
        "validated_facts": ["baseline mechanism alone was insufficient on 10ep"],
        "falsified_hypotheses": ["single scalar scaling hypothesis insufficient"],
        "active_but_ineffective_mechanisms": [],
        "short_vs_long_horizon": "10ep differs from 200ep retention profile",
        "protocol_differences": "P0 and P3 coverage bottlenecks differ",
        "lessons": ["avoid repeating single scalar transport inflation", "test two orthogonal mechanisms separately"],
        "unresolved_questions": ["which of the two mechanisms improves long-horizon retention"],
        "recommended_next_directions": ["mechanism path A and orthogonal path B"],
        "do_not_repeat": ["duplicate scalar-only inflation"],
    }


class DualCandidateBundleTests(unittest.TestCase):
    def setUp(self):
        self.pass_fixture = _find_10ep_fixture(R.STAGE_PASSED)
        self.fail_fixture = _find_10ep_fixture(R.ALGORITHM_GATE_FAILED)
        self._td = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self._td.name) / "repo"
        subprocess.run(["git", "clone", "--quiet", str(MAIN_REPO), str(self.repo)],
                       check=True, capture_output=True, timeout=120)
        head = _git("rev-parse", "HEAD", cwd=TOOLS.parent.parent)
        # checkout the exact infra HEAD commit from working repo (includes latest commit)
        head = _git("-C", str(TOOLS.parent.parent), "rev-parse", "HEAD") if False else _git("rev-parse", "HEAD", cwd=TOOLS.parent.parent)
        _git("checkout", "--detach", "-q", head, cwd=self.repo)
        _git("config", "user.name", "DualTest", cwd=self.repo)
        _git("config", "user.email", "dual@test.local", cwd=self.repo)
        self.life = self.repo / "autoresearch-lifecycle"
        for d in (self.life / "logs", self.life / "reports", self.life / "live" / "LIVE",
                  self.life / "memory", self.life / "agents" / "tasks"):
            d.mkdir(parents=True, exist_ok=True)
        self.base_sha = _git("rev-parse", "HEAD", cwd=self.repo)

        self._saved_L = {k: getattr(L, k) for k in
                         ("ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER",
                          "EVENTS", "HEARTBEAT", "LIVE", "_SUPERVISOR", "E",
                          "publish_branch_ref" if hasattr(L, "publish_branch_ref") else "ROOT")}
        self._saved_CROOT = L.C.ROOT
        self._saved_cfg_dual = copy.deepcopy(L.C.CFG.get("dual_algorithm"))
        self._saved_cfg_gpu = copy.deepcopy(L.C.CFG.get("gpu_policy"))
        self._saved_fn = {
            "pub_branch": L.E.publish_branch_ref,
            "sync_mem": L._sync_memory_to_github,
            "sync_ev": L.sync_stage_evidence,
            "sync_ev_blk": L.sync_stage_evidence_blocking,
            "exp_cmd": L._experiment_command,
            "finish_10": L._finish_stage10_experiment,
            "finish_val": L._finish_validation_experiment,
            "validate_step": L.validate_step,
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
        L.E.publish_branch_ref = lambda sha, branch, **kw: {"ok": True, "status": "SKIPPED_TEST", "branch": branch}
        L._sync_memory_to_github = lambda state: {"status": "SKIPPED_TEST", "ok": True}
        # Local staging evidence commit via git plumbing (no working-tree/branch changes, no network).
        # Produces a real commit readable by _verified_evidence_gate with manifest + sha256 checks.
        def _plumb_write(content_bytes):
            pr = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=str(self.repo),
                                input=content_bytes, stdout=subprocess.PIPE, check=True, timeout=30)
            return pr.stdout.decode().strip()
        def local_sync_ev(state, cand, stage, res=None, report_path=None, meta_extra=None):
            broot = "bundle"
            res_bytes = json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8")
            res_sha = hashlib.sha256(res_bytes).hexdigest()
            man_bytes = json.dumps({"artifacts": {"result_sha256": res_sha}}, indent=1).encode("utf-8")
            man_sha = hashlib.sha256(man_bytes).hexdigest()
            b_res = _plumb_write(res_bytes)
            b_man = _plumb_write(man_bytes)
            # build tree for result.json + manifest.json via mktree
            lines = ("100644 blob %s\tresult.json\n100644 blob %s\tmanifest.json\n" % (b_res, b_man)).encode("utf-8")
            inner_tree = subprocess.run(["git", "mktree"], cwd=str(self.repo), input=lines,
                                        stdout=subprocess.PIPE, check=True, timeout=30).stdout.decode().strip()
            outer_in = ("040000 tree %s\tbundle\n" % inner_tree).encode("utf-8")
            tree_in = subprocess.run(["git", "mktree"], cwd=str(self.repo), input=outer_in,
                                     stdout=subprocess.PIPE, check=True, timeout=30).stdout.decode().strip()
            commit_sha = subprocess.run(["git", "commit-tree", tree_in, "-m", "staging evidence"],
                                        cwd=str(self.repo), stdout=subprocess.PIPE, check=True,
                                        timeout=30).stdout.decode().strip()
            # verify commit bytes match before reporting verified
            chk = subprocess.run(["git", "show", "%s:%s%s" % (commit_sha, broot + ("/" if broot else ""), "result.json")],
                                 cwd=str(self.repo), stdout=subprocess.PIPE, check=True, timeout=30).stdout
            assert hashlib.sha256(chk).hexdigest() == res_sha
            d = self.life / "evidence" / cand["id"] / stage
            d.mkdir(parents=True, exist_ok=True)
            (d / "result.json").write_bytes(res_bytes)
            return {"ok": True, "commit": commit_sha, "remote_commit": commit_sha,
                    "bundle_root": broot, "remote_verified": True, "staging_local_evidence": True,
                    "files": {"result.json": res_sha, "manifest.json": man_sha}}
        L.sync_stage_evidence = local_sync_ev
        L.sync_stage_evidence_blocking = local_sync_ev
        L.C.CFG["dual_algorithm"] = {
            "enabled": True, "algorithm_count": 2, "max_parallel_experiments": 2,
        }
        L.C.CFG["gpu_policy"] = dict(self._saved_cfg_gpu or {}, enabled=False)

    def tearDown(self):
        try:
            if L._SUPERVISOR is not None:
                L._SUPERVISOR.cancel_all(grace=1.0)
        except Exception:
            pass
        L.E.publish_branch_ref = self._saved_fn["pub_branch"]
        L._sync_memory_to_github = self._saved_fn["sync_mem"]
        L.sync_stage_evidence = self._saved_fn["sync_ev"]
        L.sync_stage_evidence_blocking = self._saved_fn["sync_ev_blk"]
        L._experiment_command = self._saved_fn["exp_cmd"]
        L._finish_validation_experiment = self._saved_fn["finish_val"]
        L._finish_stage10_experiment = self._saved_fn["finish_10"]
        L.validate_step = self._saved_fn["validate_step"]
        L._PARALLEL_CAP_CACHE.clear()
        L.C.ROOT = self._saved_CROOT
        if self._saved_cfg_dual is None:
            L.C.CFG.pop("dual_algorithm", None)
        else:
            L.C.CFG["dual_algorithm"] = self._saved_cfg_dual
        L.C.CFG["gpu_policy"] = self._saved_cfg_gpu
        for k, v in self._saved_L.items():
            setattr(L, k, v)
        time.sleep(0.1)
        self._td.cleanup()

    def _mk_state(self):
        st = {
            "schema": 3, "schema_version": 3, "status": "RUNNING", "controller_state": "IDLE",
            "controller": {"run_id": "dual_test_run", "pid": os.getpid()},
            "foundation_sha": self.base_sha,
            "foundation_checkpoint": {"sha": self.base_sha, "candidate_id": "foundation", "vector": {}},
            "best_checkpoint": {"sha": self.base_sha, "candidate_id": "foundation", "vector": {}, "search_score": 0.0},
            "development_parent": {"sha": self.base_sha, "candidate_id": "foundation", "vector": {}},
            "next_index": 300, "candidates": {}, "current_candidate": None, "accepted": None,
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
        fc = {
            "id": "C299", "lane_id": "A", "status": "stage10_failed", "stage_status": "ALGORITHM_GATE_FAILED",
            "candidate_sha": self.base_sha, "parent_sha": self.base_sha, "hypothesis": "prior failed",
            "failure_reason": "10ep coverage failed", "failure_context": "prior failure context",
            "cells": {}, "trials": [], "verify_attempts": 1, "agent_attempts": 1,
            "direction": "D/prior",
        }
        st["candidates"]["C299"] = fc
        st["lanes"]["A"]["last_failed_candidate"] = "C299"
        st["lanes"]["A"]["pending_postmortem"] = "C299"
        return st

    def _land_pair(self, tag="t1", build_extra=None):
        st = self._mk_state()
        L.LIVE = SM.LiveState(self.life, cfg=L.C.CFG, repo=self.repo, publish_enabled=False)
        L.LIVE.sync_from_legacy(st, controller_alive=False)
        L.LIVE.attach_state(st) if hasattr(L.LIVE, "attach_state") else None
        # Real dual evolve task creation via maybe_run_evolve (creates next_cand + sibling pre-allocated).
        L.maybe_run_evolve(st, lane_id="A")
        task_id = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(task_id, "dual evolve task must be queued")
        task_rec0 = SA.read_task(str(self.life), task_id)
        self.assertEqual((task_rec0.get("task") or {}).get("algorithm_count"), 2)
        next_cand = st["candidates"][st["lanes"]["A"]["current_candidate"]]
        cids = task_rec0["task"]["variant_candidates"]
        self.assertEqual(len(cids), 2)
        self.assertEqual(cids[0], next_cand["id"])
        sib_cand = st["candidates"][cids[1]]
        self.assertNotEqual(next_cand["parent_sha"], None)

        # Real claim -> creates TWO independent worktrees at identical base.
        c = SA.claim_task(str(self.life), task_id=task_id, agent_session_id="dual-native-session")
        self.assertIsNotNone(c, "dual claim must succeed")
        vws = c.get("variant_worktrees") or []
        self.assertEqual(len(vws), 2)
        wt0, wt1 = pathlib.Path(vws[0]), pathlib.Path(vws[1])
        self.assertTrue(wt0.is_dir() and wt1.is_dir())
        self.assertNotEqual(wt0.resolve(), wt1.resolve())
        b0 = _git("rev-parse", "HEAD", cwd=wt0)
        b1 = _git("rev-parse", "HEAD", cwd=wt1)
        self.assertEqual(b0, b1)
        self.assertEqual(b0, c["worktree_base_sha"])

        # Implement two DIFFERENT algorithm modules in respective worktrees.
        rel_a = "src/approach/dual_%s_mod_a.py" % tag
        rel_b = "src/approach/dual_%s_mod_b.py" % tag
        (wt0 / rel_a).write_text(
            '"""Variant A spectral-normalized transport."""\ndef gain(x):\n    return 1.0 / (1.0 + float(x) ** 2)\n',
            encoding="utf-8")
        (wt1 / rel_b).write_text(
            '"""Variant B cosine-kernel transport."""\nimport math\ndef gain(x):\n    return math.cos(float(x) * 0.5) * 0.5 + 0.5\n',
            encoding="utf-8")
        if build_extra:
            build_extra(wt0, wt1)
        cid_a, cid_b = cids[0], cids[1]
        out = dict(_pm_fields())
        out.update({
            "variants": [
                _var_out(cid_a, "Variant A mechanism: spectral-normalized quadratic transport gain", "Normalized quadratic kernel M_A with trace-preserving scaling for %s" % cid_a, rel_a),
                _var_out(cid_b, "Variant B mechanism: cosine kernel bounded positive transport", "Periodic cosine kernel M_B with bounded eigenvalues in [0,1] for %s" % cid_b, rel_b),
            ],
        })
        # Real preflight (aggregate + per variant)
        pf_all = SA.preflight_task(str(self.life), task_id, claim_token=c["claim_token"],
                                   generation=c["generation"], output=out)
        self.assertTrue(pf_all.get("ok"), "aggregate preflight failed: %s" % pf_all)
        self.assertTrue(all(v.get("ok") for v in pf_all.get("variants") or []), pf_all.get("variants"))
        # Real single bundle submit -> task done once.
        ok_s, errs_s = SA.submit_output(str(self.life), task_id, out,
                                        claim_token=c["claim_token"], generation=c["generation"])
        self.assertTrue(ok_s, errs_s)
        self.assertEqual(SA.task_status(str(self.life), task_id), "done")
        sub = SA.read_output(str(self.life), task_id)
        task_j = SA.read_task(str(self.life), task_id)
        ok_land = L.apply_evolve_output(st, st["candidates"]["C299"], next_cand, sub.get("output") or {},
                                        task_j.get("task") or {}, 1,
                                        rec={"session_id": sub.get("claimed_by")}, meta=sub)
        self.assertTrue(ok_land, "dual bundle landing must succeed")
        return st, next_cand, sib_cand, task_id, cids, out, task_j, sub

    def _use_fake_experiments(self, fixtures_by_role=None, default_fixture=None, sleep_s=1.0):
        default_fixture = default_fixture or self.fail_fixture
        fixtures_by_role = fixtures_by_role or {}

        def fake_cmd(cand, stage, policy_hint=None, root_dir=None):
            fx = fixtures_by_role.get(cand.get("sibling_role"), default_fixture)
            return [sys.executable, WRITER, "--stage", stage, "--fixture", fx,
                    "--candidate-sha", cand["candidate_sha"],
                    "--candidate-id", cand["id"], "--sleep", str(sleep_s)]
        L._experiment_command = fake_cmd

    def test_1_queue_bundle_schema_fencing_and_two_worktrees(self):
        st, nc, sc, tid, cids, out, tj, sub = self._land_pair("q1")
        # landing already proved two worktrees + one submit; verify second submit rejected and fencing intact
        self.assertEqual(SA.task_status(str(self.life), tid), "done")
        ok2, errs2 = SA.submit_output(str(self.life), tid, out, claim_token="any", generation=1)
        self.assertFalse(ok2)
        # task file records variant_worktrees and generation stayed 1 (never reclaimed)
        trec = SA.read_task(str(self.life), tid)
        self.assertEqual(trec["generation"], 1)
        self.assertEqual(len(trec.get("variant_worktrees") or []), 2)
        # duplicate hypothesis rejected by bundle validator
        bad = copy.deepcopy(out)
        bad["variants"][1]["scientific_hypothesis"] = bad["variants"][0]["scientific_hypothesis"]
        okb, errb = SA._validate_for_task(trec, bad)
        self.assertFalse(okb)
        self.assertTrue(any("distinct scientific_hypothesis" in e for e in errb), errb)

    def test_2_landing_two_sibling_commits_same_parent_and_isolated_code(self):
        st, nc, sc, tid, cids, out, tj, sub = self._land_pair("iso")
        sha0, sha1 = nc["candidate_sha"], sc["candidate_sha"]
        self.assertTrue(sha0 and sha1 and sha0 != sha1)
        p0 = _git("rev-parse", sha0 + "^", cwd=self.repo)
        p1 = _git("rev-parse", sha1 + "^", cwd=self.repo)
        self.assertEqual(p0, p1, "sibling commits must share the exact same parent commit")
        # Branch refs point to respective sibling commits
        self.assertEqual(_git("rev-parse", "refs/heads/" + nc["branch"], cwd=self.repo), sha0)
        self.assertEqual(_git("rev-parse", "refs/heads/" + sc["branch"], cwd=self.repo), sha1)
        # Code isolation: each commit contains only its own variant module, not the other's
        names0 = _git("diff", "--name-only", sha0 + "^", sha0, cwd=self.repo)
        names1 = _git("diff", "--name-only", sha1 + "^", sha1, cwd=self.repo)
        self.assertIn("dual_iso_mod_a.py", names0)
        self.assertNotIn("dual_iso_mod_b.py", names0)
        self.assertIn("dual_iso_mod_b.py", names1)
        self.assertNotIn("dual_iso_mod_a.py", names1)
        # Candidate metadata and postmortem
        self.assertEqual(nc["status"], "stage10_running")
        self.assertEqual(sc["status"], "stage10_running")
        self.assertEqual(nc["scientific_hypothesis"], sc and nc["scientific_hypothesis"])
        self.assertNotEqual(nc["scientific_hypothesis"], sc["scientific_hypothesis"])
        self.assertTrue(st["candidates"]["C299"].get("postmortem_done"))
        sg = st["lanes"]["A"].get("sibling_group")
        self.assertIsNotNone(sg)
        self.assertEqual(sg["candidate_ids"], cids)
        self.assertEqual(st["lanes"]["A"].get("pending_postmortem"), None)
        self.assertEqual(st["lanes"]["A"].get("current_candidate"), cids[0])

    def test_3_parallel_10ep_independent_worktrees_real_gate_and_deferred_postmortem(self):
        if not self.fail_fixture:
            self.skipTest("need real failing 10ep fixture")
        st, nc, sc, tid, cids, out, tj, sub = self._land_pair("p3")
        self._use_fake_experiments(default_fixture=self.fail_fixture, sleep_s=1.2)
        # Step lane -> sibling group launches BOTH 10ep concurrently (max_parallel=2)
        t0 = time.time()
        L._step_lane(st, "A")
        # Windows Job Object creation + worktree cleanliness checks take ~2-3s per
        # subprocess launch; assert well above that while still far below real
        # training duration (proving launch never blocks on training completion).
        self.assertLess(time.time() - t0, 15.0, "sibling launch must not block on training processes")
        self.assertEqual(len(st["experiments"]), 2)
        handles = list(st["experiments"].values())
        self.assertTrue(all(h.get("exp_worktree") for h in handles))
        self.assertNotEqual(handles[0]["exp_worktree"], handles[1]["exp_worktree"])
        # poll to completion
        deadline = time.time() + 30
        while time.time() < deadline and (st["lanes"]["A"].get("sibling_group") or {}).get("phase"):
            L._poll_experiments(st)
            L._step_lane(st, "A")
            time.sleep(0.05)
            if not st["lanes"]["A"].get("sibling_group"):
                break
        # Both got independent real Gate evaluation and failed ALGORITHM_GATE_FAILED
        for c in (nc, sc):
            self.assertIsNotNone(c.get("stage10_summary"), c.get("status"))
            self.assertEqual(c["stage10_summary"]["gate_verdict"], R.ALGORITHM_GATE_FAILED)
            self.assertEqual(c["status"], "stage10_failed")
        self.assertIsNone(st["lanes"]["A"].get("sibling_group"))
        # Postmortem deferred until BOTH finished, then set once with sibling failure summary
        self.assertIsNotNone(st["lanes"]["A"].get("pending_postmortem"))
        self.assertIn(st["lanes"]["A"]["pending_postmortem"], cids)
        pc = st["candidates"][st["lanes"]["A"]["pending_postmortem"]]
        self.assertIn("[Sibling failures in same task]", pc.get("failure_context") or "")
        self.assertTrue(pc.get("sibling_failure_summary"))
        # Harvested result.json files per sha exist in main lifecycle; exp worktrees cleaned
        for c in (nc, sc):
            rp = self.life / "verify" / c["candidate_sha"][:12] / "result.json"
            self.assertTrue(rp.is_file(), "harvested result.json missing for %s" % c["id"])
            r = json.loads(rp.read_text(encoding="utf-8"))
            self.assertEqual(r["head"], c["candidate_sha"])
        self.assertTrue(nc.get("experiment_worktree_cleaned_utc") or nc.get("experiment_worktree"))
        self.assertTrue(all(h.get("exp_result_harvested_utc") for h in st["experiments"].values()))

    def test_4_one_pass_one_fail_independent_gate_and_followup(self):
        if not self.pass_fixture or not self.fail_fixture:
            self.skipTest("need pass and fail 10ep fixtures")
        st, nc, sc, tid, cids, out, tj, sub = self._land_pair("p4")
        self._use_fake_experiments(fixtures_by_role={"A": self.pass_fixture, "B": self.fail_fixture}, sleep_s=0.8)
        L._step_lane(st, "A")  # launch both 10ep
        self.assertEqual(len(st["experiments"]), 2)
        deadline = time.time() + 40
        while time.time() < deadline:
            L._poll_experiments(st)
            if all(c.get("stage10_summary") is not None for c in (nc, sc)):
                break
            time.sleep(0.05)
        # Evaluate both summaries (poll_experiments already called finish handlers)
        self.assertIsNotNone(nc.get("stage10_summary"), nc.get("status"))
        self.assertIsNotNone(sc.get("stage10_summary"), sc.get("status"))
        self.assertEqual(nc["stage10_summary"]["gate_verdict"], R.STAGE_PASSED)
        self.assertEqual(nc["status"], "stage30_running")
        self.assertEqual(sc["stage10_summary"]["gate_verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertEqual(sc["status"], "stage10_failed")
        # Sibling group must still exist (not evolved on B failure) and transition to followup
        calls_vs = []
        L.validate_step = lambda state, cand, stage: (calls_vs.append((cand["id"], stage)) or False)
        L._step_lane(st, "A")
        self.assertIsNotNone(st["lanes"]["A"].get("sibling_group"), "group must remain while A progresses")
        self.assertEqual(st["lanes"]["A"]["sibling_group"]["phase"], "followup")
        self.assertEqual(calls_vs, [(nc["id"], "30ep")], "only passed sibling A should be scheduled for 30ep")
        self.assertEqual(sc["status"], "stage10_failed")
        self.assertIsNone(st["lanes"]["A"].get("pending_postmortem"), "no premature postmortem while A still running")

    def test_5_invalid_variant2_atomic_no_partial_branch_or_sibling_record(self):
        # Do queue claim + submit but sabotage variant 2 worktree after submit so Controller diff validation fails
        st = self._mk_state()
        L.LIVE = SM.LiveState(self.life, cfg=L.C.CFG, repo=self.repo, publish_enabled=False)
        L.LIVE.sync_from_legacy(st, controller_alive=False)
        L.maybe_run_evolve(st, lane_id="A")
        task_id = st["lanes"]["A"]["evolve_task_id"]
        next_cand = st["candidates"][st["lanes"]["A"]["current_candidate"]]
        cids = SA.read_task(str(self.life), task_id)["task"]["variant_candidates"]
        c = SA.claim_task(str(self.life), task_id=task_id, agent_session_id="dual-s")
        wt0, wt1 = c["variant_worktrees"]
        rel_a = "src/approach/dual_bad_a.py"
        (pathlib.Path(wt0) / rel_a).write_text("X = 1\n", encoding="utf-8")
        # variant 1 intentionally NOT modified (no src change -> commit_candidate_changes rejects variant 2)
        out = dict(_pm_fields())
        out["variants"] = [
            _var_out(cids[0], "Variant A distinct hypothesis for atomic test", "Mechanism A atomic rejection test design", rel_a),
            _var_out(cids[1], "Variant B distinct hypothesis for atomic test", "Mechanism B atomic rejection test design", "src/approach/dual_bad_b.py"),
        ]
        ok_s, errs_s = SA.submit_output(str(self.life), task_id, out, claim_token=c["claim_token"], generation=c["generation"])
        self.assertTrue(ok_s, errs_s)
        sub = SA.read_output(str(self.life), task_id)
        task_j = SA.read_task(str(self.life), task_id)
        br0 = next_cand["branch"]
        base_branch_sha = _git("rev-parse", "refs/heads/" + br0, cwd=self.repo)
        ok = L.apply_evolve_output(st, st["candidates"]["C299"], next_cand, sub["output"],
                                   task_j.get("task") or {}, 1, rec={}, meta=sub)
        self.assertFalse(ok, "bundle with unimplemented variant 2 must not land")
        # No partial branch publication for variant 0
        self.assertEqual(_git("rev-parse", "refs/heads/" + br0, cwd=self.repo), base_branch_sha)
        self.assertIsNone(next_cand.get("candidate_sha"))
        # Provisional sibling record retained & reset (reused on retry without ID burn),
        # no candidate_sha on either sibling, anchor put into retry (not stage10_running).
        self.assertIn(cids[1], st["candidates"])
        self.assertIsNone(st["candidates"][cids[1]].get("candidate_sha"))
        self.assertEqual(next_cand.get("sibling_candidate_id"), cids[1])
        self.assertEqual(next_cand["status"], "agent_retry")
        self.assertIsNone(st["lanes"]["A"].get("sibling_group"))
        self.assertIsNone(st["lanes"]["A"].get("evolve_task_id"))
        # Branch ref for sibling 1 must not exist (no partial candidate branch publication)
        self.assertNotEqual(
            subprocess.run(["git", "rev-parse", "--verify", "refs/heads/ar/%s-10ep" % cids[1]],
                           cwd=str(self.repo), capture_output=True).returncode, 0)

    def test_6_gpu_busy_queues_siblings_without_failure_status(self):
        st, nc, sc, tid, cids, out, tj, sub = self._land_pair("gpu")
        L.C.CFG["gpu_policy"]["enabled"] = True
        L.C.CFG["gpu_policy"]["min_disk_free_gb"] = 1
        L.C.CFG["gpu_policy"]["retry_poll_seconds"] = 30
        saved_probe = L._GPU_PROBE_RUN_CMD
        try:
            def busy_run(cmd, timeout):
                if "query-gpu" in " ".join(cmd) and "compute-apps" not in " ".join(cmd):
                    return 0, "0, GPU-aaa, Busy, 6000, 11019, 97\n1, GPU-bbb, Busy2, 4000, 11019, 80\n", ""
                return 0, "No running processes found\n", ""
            L._GPU_PROBE_RUN_CMD = busy_run
            L._step_lane(st, "A")
            self.assertEqual(st["experiments"], {})
            self.assertIsNotNone(st["lanes"]["A"].get("sibling_group"))
            for c in (nc, sc):
                # at least the attempted first candidate queued with reason; neither failed
                self.assertNotEqual(c["status"], "stage10_failed")
            self.assertTrue(nc.get("waiting_resource_reason") or sc.get("waiting_resource_reason"))
            # GPU becomes idle -> backoff expired -> both launch with assigned_gpu_uuid
            def idle_run(cmd, timeout):
                if "query-gpu" in " ".join(cmd) and "compute-apps" not in " ".join(cmd):
                    return 0, "0, GPU-aaa, Idle, 0, 11019, 0\n", ""
                return 0, "No running processes found\n", ""
            L._GPU_PROBE_RUN_CMD = idle_run
            nc["retry_after_epoch"] = 0
            sc["retry_after_epoch"] = 0
            # cancel immediately after launch to avoid running real h6_verify
            self.assertTrue(L._gpu_capacity_gate(st, nc, "10ep")[0])
        finally:
            L._GPU_PROBE_RUN_CMD = saved_probe
            L.C.CFG["gpu_policy"]["enabled"] = False
        self.assertFalse(nc.get("status") == "stage10_failed")


    def test_7_single_flight_when_sibling_finishes_first(self):
        # A sleeps 3.0s, B sleeps 0.5s; after B finishes while A is still running,
        # scheduler must NEVER launch a second experiment for A.
        st, nc, sc, tid, cids, out, tj, sub = self._land_pair("sf")
        script = (
            "import sys,time,os,json,pathlib; "
            "root=pathlib.Path(os.environ['H6_AR_ROOT']); "
            "sleep_s=float(sys.argv[1]); time.sleep(sleep_s); "
            "d=root/'autoresearch-lifecycle'/'verify'/sys.argv[2][:12]; d.mkdir(parents=True, exist_ok=True); "
            "(d/'result.json').write_text(json.dumps({'ok':False,'head':sys.argv[2],'stage':'10ep','marker':sleep_s}),encoding='utf-8')"
        )
        def slow_fast_cmd(cand, stage, policy_hint=None, root_dir=None):
            slp = "8.0" if cand.get("sibling_role") == "A" else "0.3"
            return [sys.executable, "-c", script, slp, cand["candidate_sha"]]
        L._experiment_command = slow_fast_cmd
        calls_a = []
        orig_finish = L._finish_stage10_experiment
        def rec_finish(state, cand, exp_rec, rc, timed_out=False):
            if cand.get("sibling_role") == "A":
                calls_a.append((exp_rec["experiment_id"], time.time()))
            cand["status"] = "stage10_failed"
            cand["stage_status"] = "ALGORITHM_GATE_FAILED"
            cand["stage10_summary"] = {"gate_verdict": "ALGORITHM_GATE_FAILED"}
            exp_rec["state"] = "GATE_EVALUATED"
            return exp_rec
        L._finish_stage10_experiment = rec_finish
        L._step_lane(st, "A")  # launches both initially
        self.assertEqual(len(st["experiments"]), 2)
        # run for 2.0s while A (3s sleep) is still running after B (0.5s sleep) exited
        t_end = time.time() + 2.0
        max_a_handles_at_once = 0
        while time.time() < t_end:
            L._poll_experiments(st)
            L._step_lane(st, "A")
            live_a = [h for h in st["experiments"].values()
                      if h.get("candidate_id") == nc["id"] and h.get("state") not in L._EXP_TERMINAL_STATES]
            max_a_handles_at_once = max(max_a_handles_at_once, len(live_a))
            time.sleep(0.05)
        self.assertEqual(max_a_handles_at_once, 1, "at most one active handle per candidate allowed")
        self.assertEqual(len(calls_a), 0, "A must still be running its first experiment, not finished/relaunched")
        a_handles = [h for h in st["experiments"].values() if h.get("candidate_id") == nc["id"]]
        self.assertEqual(len(a_handles), 1, "A must have exactly one Handle while first run is active")
        L._finish_stage10_experiment = orig_finish
        if L._SUPERVISOR is not None:
            L._SUPERVISOR.cancel_all(grace=1.0)

    def test_8_finish_handler_exception_enters_backoff_no_immediate_relaunch(self):
        st, nc, sc, tid, cids, out, tj, sub = self._land_pair("exc")
        self._use_fake_experiments(default_fixture=self.fail_fixture, sleep_s=0.2)
        # restrict to single slot and only track A by letting B stay blocked via max_par=1
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 1
        L._step_lane(st, "A")
        self.assertEqual(len(st["experiments"]), 1)
        launched_first = list(st["experiments"].keys())[0]
        # make finish handler raise for this completion
        def bad_finish(*a, **k):
            raise RuntimeError("injected finish handler exception")
        L._finish_stage10_experiment = bad_finish
        deadline = time.time() + 15
        while time.time() < deadline and not st["experiments"][launched_first].get("completion_handled"):
            L._poll_experiments(st)
            time.sleep(0.05)
        self.assertTrue(st["experiments"][launched_first].get("completion_handled"))
        owner_cand = st["candidates"][nc["id"] if st["experiments"][launched_first]["candidate_id"] == nc["id"] else sc["id"]]
        self.assertIn(owner_cand["status"], ("stage10_verify_retry", "stage10_running"))
        self.assertGreater(float(owner_cand.get("retry_after_epoch") or 0), time.time(),
                           "exception path must set future retry_after_epoch backoff")
        # Attempting immediate launch must be blocked by single-flight/backoff
        owner_handles_before = len([h for h in st["experiments"].values() if h.get("candidate_id") == owner_cand["id"]])
        L._step_lane(st, "A")
        if owner_cand.get("status") == "stage10_verify_retry":
            owner_handles_after = len([h for h in st["experiments"].values() if h.get("candidate_id") == owner_cand["id"]])
            self.assertEqual(owner_handles_after, owner_handles_before,
                             "owner candidate must not relaunch before backoff expires (sibling may proceed)")
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2


if __name__ == "__main__":
    unittest.main(verbosity=2)
