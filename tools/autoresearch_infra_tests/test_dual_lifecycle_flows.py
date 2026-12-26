#!/usr/bin/env python3
"""Controller dual-candidate lifecycle flows, state transitions and fault injection tests.

Covers dispatch (candidate & fused evolve), legacy single-contract task supersede,
real CLI claim/renew/preflight(--variant-index 0/1/aggregate)/submit fencing, atomic
bundle landing (branch refs, pins, isolation, ROOT untouched), sibling scheduler
serial/parallel progression, 10ep/30ep/200ep Gate outcomes, deferred postmortems,
verify-retry exhaustion isolation, quarantine fail-closed behavior, stale lease
reclaim generation fencing, task loss/supersede recovery, and restart reconciliation
at every phase boundary.

Hermetic: temporary git clones/worktrees, local plumbing evidence commits, network
publishers replaced, fake experiment subprocesses only (no SSH/GPU/production queue).
"""
import copy
import hashlib
import json
import os
import pathlib
import statistics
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
import session_agent as SA  # noqa: E402
import state_machine as SM  # noqa: E402

MAIN_REPO = pathlib.Path("D:/Desktop/H6 generalization/glial-bicyc")
PY = sys.executable
WRITER = str(HERE / "fake_exp_writer.py")
SESSION_CLI = str(TOOLS / "session_agent.py")


def _git(*args, cwd):
    p = subprocess.run(["git"] + [str(a) for a in args], cwd=str(cwd),
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (args, (p.stderr or p.stdout)[-400:]))
    return (p.stdout or "").strip()


def _pm_fields():
    return {
        "analysis_summary": "Previous candidate failed coverage/delta screening; two orthogonal transport mechanisms tested.",
        "validated_facts": ["single baseline mechanism insufficient on target protocols"],
        "falsified_hypotheses": ["uniform scalar gain inflation hypothesis"],
        "active_but_ineffective_mechanisms": ["pure scalar gain scaling"],
        "short_vs_long_horizon": "short-term fit vs long-horizon retention tradeoff",
        "protocol_differences": "P0 10-task vs P3 20-task coverage pressure",
        "lessons": ["avoid scalar-only inflation", "separate spectral vs periodic transport"],
        "unresolved_questions": ["which transport family retains tasks better"],
        "recommended_next_directions": ["spectral normalization", "bounded periodic kernel"],
        "do_not_repeat": ["unscaled scalar gain repeat"],
    }


def _var_out(cid, hyp, mech, changed_rel):
    return {
        "candidate_id": cid, "status": "IMPLEMENTATION_READY",
        "scientific_hypothesis": hyp,
        "mathematical_derivation": "derivation for %s: L(theta)=E[||z||^2] + reg(%s); gradient update preserves norm bounds" % (cid, mech[:16]),
        "mechanism_design": mech,
        "predicted_effects": {"P0": "improves P0 retention via %s" % cid, "P3": "improves P3 coverage via %s" % cid,
                              "long_horizon": "long horizon stability for %s" % cid},
        "falsification_conditions": ["falsified if any mean P0/P3 signed delta <= 0 or coverage < 80%"],
        "implementation_summary": "implemented independent mechanism module for " + cid,
        "changed_files": [changed_rel],
        "verification_plan": "unit invariants plus formal 10ep/30ep/200ep gate screening for " + cid,
        "knowledge_contribution": {"validated_facts": ["fact " + cid], "new_hypotheses": ["hyp " + cid],
                                   "unresolved_questions": [], "do_not_repeat": []},
        "research_notes": "worker notes for " + cid + " independent variant implementation",
    }


def _make_stage_fixture(stage, want_verdict):
    b0 = C.load_b0_reference(stage)
    seeds = [int(x) for x in C.CFG["stages"][stage]["seeds"]]
    sign = 1 if want_verdict == R.STAGE_PASSED else -1
    protos_out = {}
    all_signed = []
    for proto in ("P0", "P3"):
        cc = C.protocol_class_counts(proto)
        k = int(C.CFG["protocols"][proto]["num_tasks"])
        per = []
        for seed in seeds:
            bc = b0[proto][str(seed)]
            bm = bc["matrix"]
            cm_mat = [[max(0.0, min(100.0, float(v) + sign * (8.0 if j < i else 2.0)))
                       for j, v in enumerate(row)] for i, row in enumerate(bm)]
            cm = C.official_metrics(cm_mat, cc)
            bmm = {m: float(bc[m]) for m in ("A_last", "A_inc", "F_last")}
            sd = {"d_A_last": cm["A_last"] - bmm["A_last"],
                  "d_A_inc": cm["A_inc"] - bmm["A_inc"],
                  "d_F_last": bmm["F_last"] - cm["F_last"]}
            term = [float(cm_mat[-1][i]) - float(bm[-1][i]) for i in range(k)]
            cov = sum(1 for d in term if d >= 0.0)
            per.append({"seed": seed, "candidate_metrics": cm, "b0_metrics": bmm, "signed_deltas": sd,
                        "terminal_deltas": term, "terminal_coverage_count": cov, "matrix": cm_mat, "b0_matrix": bm,
                        "diag_counts": {"apg": 100, "lebt": 20, "pgq": 50, "pgq_eval": 50},
                        "identity_audit_subset": {
                            "frozen_base_hash": C.CFG["frozen_base_hash"],
                            "candidate_keys": {"GLIA_H6_VARIANT": C.CFG["candidate_variant"]}}})
            all_signed.extend(sd.values())
        md = {d: statistics.mean(x["signed_deltas"][d] for x in per) for d in ("d_A_last", "d_A_inc", "d_F_last")}
        term_mean = [statistics.mean(x["terminal_deltas"][i] for x in per) for i in range(k)]
        cov_cnt = sum(1 for x in term_mean if x >= 0.0)
        req = C.CFG["coverage_required"][proto]
        cov_pass = all(int(p["terminal_coverage_count"]) >= int(req) for p in per)
        mp = all(v > 0.0 for v in md.values())
        protos_out[proto] = {"seeds": seeds, "per_seed": per, "mean_signed_deltas": md,
                             "mean_terminal_deltas": term_mean, "terminal_coverage_count": cov_cnt,
                             "terminal_coverage_required": req, "terminal_coverage": cov_cnt / float(k),
                             "per_seed_coverage_counts": [p["terminal_coverage_count"] for p in per],
                             "per_seed_coverage_pass": cov_pass, "metrics_pass": mp, "coverage_pass": cov_pass,
                             "gate_pass": mp and cov_pass}
    res = {"schema_version": 4, "ok": True, "stage": stage, "variant": C.CFG["candidate_variant"],
           "seeds": seeds, "protocols": protos_out, "search_score": sum(all_signed) / float(len(all_signed)),
           "seed_policy_version": "v3_stage_dependent", "gate_policy_version": "v3_strict"}
    gi = R.evaluate_gate(stage, res, C.CFG, policy="v3_strict")
    assert gi["verdict"] == want_verdict, (stage, want_verdict, gi)
    res["vector"] = gi.get("vector") or {}
    res["gate_verdict"] = gi.get("verdict")
    res["gate_pass"] = bool(gi.get("verdict") == R.STAGE_PASSED)
    res["gate_pass_10ep"] = bool(gi.get("verdict") == R.STAGE_PASSED)
    return res


class _Fixtures:
    _paths = None

    @classmethod
    def paths(cls):
        if cls._paths is None:
            cls._td = tempfile.TemporaryDirectory()
            d = pathlib.Path(cls._td.name)
            cls._paths = {}
            for stage in ("10ep", "30ep", "200ep"):
                for key, verdict in (("pass", R.STAGE_PASSED), ("fail", R.ALGORITHM_GATE_FAILED)):
                    p = d / ("%s_%s.json" % (stage, key))
                    p.write_text(json.dumps(_make_stage_fixture(stage, verdict)), encoding="utf-8")
                    cls._paths[(stage, key)] = str(p)
        return cls._paths


class DualLifecycleFlowsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _Fixtures.paths()

    def setUp(self):
        self.fx = _Fixtures.paths()
        self._td = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self._td.name) / "repo"
        subprocess.run(["git", "clone", "--quiet", str(MAIN_REPO), str(self.repo)],
                       check=True, capture_output=True, timeout=120)
        head = _git("rev-parse", "HEAD", cwd=TOOLS.parent.parent)
        _git("checkout", "--detach", "-q", head, cwd=self.repo)
        _git("config", "user.name", "DualFlowTest", cwd=self.repo)
        _git("config", "user.email", "dualflow@test.local", cwd=self.repo)
        self.life = self.repo / "autoresearch-lifecycle"
        for d in (self.life / "logs", self.life / "reports", self.life / "live" / "LIVE",
                  self.life / "memory", self.life / "agents" / "tasks"):
            d.mkdir(parents=True, exist_ok=True)
        self.base_sha = _git("rev-parse", "HEAD", cwd=self.repo)

        self._saved_L = {k: getattr(L, k) for k in
                         ("ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER",
                          "EVENTS", "HEARTBEAT", "LIVE", "_SUPERVISOR")}
        self._saved_CROOT = L.C.ROOT
        self._saved_cfg_dual = copy.deepcopy(L.C.CFG.get("dual_algorithm"))
        self._saved_cfg_gpu = copy.deepcopy(L.C.CFG.get("gpu_policy"))
        self._saved_fn = {
            "pub_branch": L.E.publish_branch_ref,
            "sync_mem": L._sync_memory_to_github,
            "sync_ev": L.sync_stage_evidence,
            "sync_ev_blk": L.sync_stage_evidence_blocking,
            "exp_cmd": L._experiment_command,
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

        def _plumb_write(content_bytes):
            pr = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=str(self.repo),
                                input=content_bytes, stdout=subprocess.PIPE, check=True, timeout=30)
            return pr.stdout.decode().strip()

        def local_sync_ev(state, cand, stage, res=None, report_path=None, meta_extra=None, pre_ev=None):
            if pre_ev and pre_ev.get("ok"):
                return pre_ev
            broot = "bundle"
            res_bytes = json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False).encode("utf-8")
            res_sha = hashlib.sha256(res_bytes).hexdigest()
            man_bytes = json.dumps({"artifacts": {"result_sha256": res_sha}}, indent=1).encode("utf-8")
            man_sha = hashlib.sha256(man_bytes).hexdigest()
            b_res = _plumb_write(res_bytes)
            b_man = _plumb_write(man_bytes)
            lines = ("100644 blob %s\tresult.json\n100644 blob %s\tmanifest.json\n" % (b_res, b_man)).encode("utf-8")
            inner_tree = subprocess.run(["git", "mktree"], cwd=str(self.repo), input=lines,
                                        stdout=subprocess.PIPE, check=True, timeout=30).stdout.decode().strip()
            outer_in = ("040000 tree %s\tbundle\n" % inner_tree).encode("utf-8")
            tree_in = subprocess.run(["git", "mktree"], cwd=str(self.repo), input=outer_in,
                                     stdout=subprocess.PIPE, check=True, timeout=30).stdout.decode().strip()
            commit_sha = subprocess.run(["git", "commit-tree", tree_in, "-m", "flow test evidence"],
                                        cwd=str(self.repo), stdout=subprocess.PIPE, check=True,
                                        timeout=30).stdout.decode().strip()
            d = self.life / "evidence" / cand["id"] / stage
            d.mkdir(parents=True, exist_ok=True)
            (d / "result.json").write_bytes(res_bytes)
            return {"ok": True, "commit": commit_sha, "remote_commit": commit_sha,
                    "bundle_root": broot, "remote_verified": True,
                    "files": {"result.json": res_sha, "manifest.json": man_sha}}

        L.sync_stage_evidence = local_sync_ev
        L.sync_stage_evidence_blocking = local_sync_ev
        L.C.CFG["dual_algorithm"] = {
            "enabled": True, "algorithm_count": 2, "max_parallel_experiments": 2,
            "claim_ttl_seconds": 14400,
        }
        L.C.CFG["gpu_policy"] = dict(self._saved_cfg_gpu or {}, enabled=False)
        self._init_live()

    def tearDown(self):
        try:
            if L._SUPERVISOR is not None:
                L._SUPERVISOR.cancel_all(grace=1.0)
                time.sleep(0.2)
                L._SUPERVISOR.cancel_all(grace=1.0)
        except Exception:
            pass
        L._SUPERVISOR = None
        L.E.publish_branch_ref = self._saved_fn["pub_branch"]
        L._sync_memory_to_github = self._saved_fn["sync_mem"]
        L.sync_stage_evidence = self._saved_fn["sync_ev"]
        L.sync_stage_evidence_blocking = self._saved_fn["sync_ev_blk"]
        L._experiment_command = self._saved_fn["exp_cmd"]
        L.C.ROOT = self._saved_CROOT
        L.C.CFG["dual_algorithm"] = self._saved_cfg_dual
        L.C.CFG["gpu_policy"] = self._saved_cfg_gpu
        for k, v in self._saved_L.items():
            setattr(L, k, v)
        time.sleep(0.2)
        self._td.cleanup()

    # ------------------------------------------------------------------ helpers
    def _init_live(self, st=None):
        L.LIVE = SM.LiveState(self.life, cfg=L.C.CFG, repo=self.repo, publish_enabled=False)
        if st is not None:
            L.LIVE.sync_from_legacy(st, controller_alive=False)
            if hasattr(L.LIVE, "attach_state"):
                L.LIVE.attach_state(st)
        return L.LIVE

    def _base_state(self):
        st = {
            "schema": 3, "schema_version": 3, "status": "RUNNING", "controller_state": "IDLE",
            "controller": {"run_id": "flow_test_run", "pid": os.getpid()},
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
        st["candidates"]["C299"] = {
            "id": "C299", "lane_id": "A", "status": "stage10_failed", "stage_status": "ALGORITHM_GATE_FAILED",
            "candidate_sha": self.base_sha, "parent_sha": self.base_sha, "hypothesis": "prior failed scalar gain",
            "failure_reason": "10ep coverage failed", "failure_context": "prior failure context",
            "postmortem_stage": "10ep", "postmortem_verdict": R.ALGORITHM_GATE_FAILED,
            "stage10_summary": {"gate_verdict": R.ALGORITHM_GATE_FAILED, "coverage": {"P0": "6/10", "P3": "12/20"}},
            "cells": {}, "trials": [], "verify_attempts": 1, "agent_attempts": 1, "direction": "D/prior",
        }
        st["lanes"]["A"]["last_failed_candidate"] = "C299"
        st["lanes"]["A"]["pending_postmortem"] = "C299"
        self._init_live(st)
        return st

    def _reload_state(self, st):
        return json.loads(L.STATE_PATH.read_text(encoding="utf-8"))

    def _cli(self, *args, env_extra=None):
        env = dict(os.environ)
        env.pop("H6_AR_ROOT", None)
        env["PYTHONIOENCODING"] = "utf-8"
        if env_extra:
            env.update(env_extra)
        p = subprocess.run([PY, SESSION_CLI] + [str(a) for a in args] + ["--root", str(self.repo)],
                           cwd=str(self.repo), stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=120, env=env)
        try:
            body = json.loads(p.stdout)
        except Exception:
            body = {"_raw_stdout": p.stdout[-1500:], "_stderr": p.stderr[-1500:]}
        return p.returncode, body

    def _write_variant_impl(self, wt, cid, tag, hyp, mech):
        wt = pathlib.Path(wt)
        rel = "src/approach/%s_%s.py" % (tag, cid.lower())
        mech_code = ("import math\n\ndef transport(x):\n    return 1.0 / (1.0 + x * x)\n" if tag.endswith("a")
                     else "import math\n\ndef transport(x):\n    return 0.5 + 0.5 * math.cos(0.5 * x)\n")
        (wt / rel).write_text(mech_code, encoding="utf-8")
        card_rel = "research/h6_autoresearch/candidate_cards/%s-impl.md" % cid
        spec = {"hypothesis": hyp, "falsifier": "nonpositive P0/P3 signed deltas at 10ep",
                "activation_counts": ["lebt", "apg"]}
        (wt / card_rel).parent.mkdir(parents=True, exist_ok=True)
        (wt / card_rel).write_text("# %s\n\n%s\n\n<!-- H6_MECHANISM_EVIDENCE %s -->\n"
                                   % (cid, hyp, json.dumps(spec)), encoding="utf-8")
        rdir = wt / "research" / "h6_autoresearch" / "variants" / cid
        rdir.mkdir(parents=True, exist_ok=True)
        for fn in ("research_spec.md", "research_pseudocode.md", "research_evidence.md"):
            (rdir / fn).write_text("# %s %s\n%s\n" % (cid, fn, hyp), encoding="utf-8")
        (rdir / "scientific_fields.json").write_text(json.dumps({"scientific_hypothesis": hyp, "mechanism_design": mech}), encoding="utf-8")
        return rel

    def _make_out(self, cids, tag="v", build_files=True, c=None):
        va_hyp = "Variant A spectral-normalized quadratic transport kernel (%s)" % tag
        vb_hyp = "Variant B bounded cosine-phase periodic transport kernel (%s)" % tag
        rel_a = "src/approach/%s_%s.py" % (tag + "a", cids[0].lower())
        rel_b = "src/approach/%s_%s.py" % (tag + "b", cids[1].lower())
        if build_files and c is not None:
            vws = c["variant_worktrees"]
            rel_a = self._write_variant_impl(vws[0], cids[0], tag + "a", va_hyp, "Spectral quadratic kernel with trace normalization for A")
            rel_b = self._write_variant_impl(vws[1], cids[1], tag + "b", vb_hyp, "Bounded cosine-phase periodic kernel for B")
        out = dict(_pm_fields())
        out["variants"] = [
            _var_out(cids[0], va_hyp, "Spectral quadratic transport kernel M_A for %s" % tag, rel_a),
            _var_out(cids[1], vb_hyp, "Bounded cosine-phase periodic kernel M_B for %s" % tag, rel_b),
        ]
        return out

    def _dispatch_dual_evolve(self, st):
        L.maybe_run_evolve(st, lane_id="A")
        tid = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(tid)
        return tid

    def _land_default_pair(self, tag="land", st=None):
        st = st or self._base_state()
        tid = self._dispatch_dual_evolve(st)
        c = SA.claim_task(str(self.life), task_id=tid, agent_session_id="flow-worker")
        self.assertIsNotNone(c)
        tj = SA.read_task(str(self.life), tid)
        cids = tj["task"]["variant_candidates"]
        out = self._make_out(cids, tag=tag, build_files=True, c=c)
        ok, errs = SA.submit_output(str(self.life), tid, out, claim_token=c["claim_token"], generation=c["generation"])
        self.assertTrue(ok, errs)
        L._step_lane(st, "A")
        self.assertIsNotNone(st["lanes"]["A"].get("sibling_group"))
        return st, st["candidates"][cids[0]], st["candidates"][cids[1]], cids, tid, c, out

    def _use_fake_fixtures(self, role_stage_map, sleep_s=0.15):
        def fake_cmd(cand, stage, policy_hint=None, root_dir=None):
            key = role_stage_map.get((cand.get("sibling_role"), stage)) or role_stage_map.get((None, stage)) or "fail"
            fx = self.fx[(stage, key)]
            return [PY, WRITER, "--stage", stage, "--fixture", fx,
                    "--candidate-sha", cand["candidate_sha"],
                    "--candidate-id", cand["id"], "--sleep", str(sleep_s)]
        L._experiment_command = fake_cmd

    def _use_deferred_sync(self):
        """Simulate GitHub unreachable: bundle is locally committed, push fails.

        Only sync_stage_evidence is wrapped; the real sync_stage_evidence_blocking
        runs and must return the locally-committed bundle as deferred evidence.
        """
        base_sync = L.sync_stage_evidence

        def deferred_sync(state, cand, stage, res=None, report_path=None,
                          meta_extra=None, pre_ev=None, failure=None):
            rec = dict(base_sync(state, cand, stage, res=res, report_path=report_path,
                                 meta_extra=meta_extra, pre_ev=pre_ev))
            rec.update({
                "ok": False, "status": "SYNC_PENDING", "remote_verified": False,
                "remote_commit": None,
                "error": ("git push failed (128): fatal: unable to access "
                          "'https://github.com/HUX3273/glial-bicyc.git/': "
                          "OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443"),
            })
            return rec

        L.sync_stage_evidence = deferred_sync
        L.sync_stage_evidence_blocking = self._saved_fn["sync_ev_blk"]

    def _drive_until(self, st, cond, timeout=120.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            L._poll_experiments(st)
            L._step_lane(st, "A")
            if cond(st):
                return True
            time.sleep(0.05)
        return False

    # -------------------------------------------------------------------- tests
    def test_01_legacy_single_pending_superseded_and_dual_dispatched(self):
        # Production C041/C040 analog: legacy singleton state (no lanes), single-contract evolve task.
        st = self._base_state()
        st.pop("lanes", None)
        st["current_candidate"] = "C041"
        st["pending_postmortem"] = "C040"
        st["last_failed_candidate"] = None
        st["next_index"] = 42
        c40 = copy.deepcopy(st["candidates"]["C299"])
        c40["id"] = "C040"
        st["candidates"]["C040"] = c40
        del st["candidates"]["C299"]
        st["candidates"]["C041"] = {
            "id": "C041", "lane_id": None, "status": "agent_waiting", "stage_status": "agent_task_queued",
            "branch": "ar/C041-10ep", "parent_sha": self.base_sha, "parent_candidate": "C015",
            "agent_task_id": None, "agent_attempts": 1, "hypothesis": "h", "direction": "D/a",
        }
        legacy_task = {
            "kind": "evolve", "candidate_id": "C041", "next_candidate_id": "C041", "failed_candidate_id": "C040",
            "output_schema": {"mode": "single_flat_json_object", "postmortem_fields": list(L._EVOLVE_POSTMORTEM_KEYS),
                              "candidate_fields": list(L._EVOLVE_CANDIDATE_KEYS)},
            "candidate": {"branch": "ar/C041-10ep", "worktree": str(self.repo), "parent_sha": self.base_sha},
            "postmortem": {"stage": "10ep", "verdict": R.ALGORITHM_GATE_FAILED},
        }
        rec0 = SA.write_task(str(self.life), legacy_task, kind="evolve", candidate_id="C041", attempt=1, ttl=3600)
        old_tid = rec0["task_id"]
        st["evolve_task_id"] = old_tid
        st["candidates"]["C041"]["agent_task_id"] = old_tid
        L.save_state(st)

        st = L.migrate_state(st)
        self.assertIsInstance(st["lanes"], dict)
        self.assertEqual(st["lanes"]["A"]["pending_postmortem"], "C040")
        self.assertEqual(st["lanes"]["A"]["last_failed_candidate"], "C040")
        self.assertIn("B", st["lanes"])
        self.assertFalse(st["lanes"]["B"]["enabled"])
        self.assertEqual(L._lane_ids(st), ["A"])

        L.save_state(st)
        L._step_lane(st, "A")

        old_rec = SA.read_task(str(self.life), old_tid)
        self.assertEqual(old_rec["status"], "superseded")
        new_tid = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(new_tid and new_tid != old_tid)
        self.assertEqual(st["lanes"]["A"]["current_candidate"], "C041")
        nc = st["candidates"]["C041"]
        self.assertEqual(nc["agent_task_id"], new_tid)
        self.assertEqual(nc["status"], "agent_waiting")
        trec = SA.read_task(str(self.life), new_tid)
        t = trec["task"]
        self.assertEqual(trec["status"], "pending")
        self.assertEqual(trec["kind"], "evolve")
        self.assertEqual(t["algorithm_count"], 2)
        self.assertEqual(trec["algorithm_count"], 2)
        self.assertEqual(t["output_schema"]["mode"], "dual_variant_bundle")
        self.assertEqual(len(t["variant_candidates"]), 2)
        self.assertEqual(t["variant_candidates"][0], "C041")
        self.assertEqual(t["variant_candidates"][1], st["candidates"]["C041"]["sibling_candidate_id"])
        self.assertEqual(t["variant_candidates"][1], "C042")
        self.assertTrue(t["worktree_isolation"])
        self.assertEqual(trec["claim_ttl_seconds"], 14400)
        self.assertEqual(t["worktree_base_ref"], nc["harness_sync_commit"])
        self.assertIn("variant_worktrees", t["variant_worktree_contract"]["source"])
        self.assertEqual(t["output_schema"]["isolation_contract"]["two_worktrees_from_claim_field"], "variant_worktrees")
        # Real CLI list returns only the new dual pending task (superseded hidden).
        rc, listed = self._cli("list")
        self.assertEqual(rc, 0, listed)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["task_id"], new_tid)

    def test_02_real_cli_claim_renew_preflight_variants_and_one_submit(self):
        st = self._base_state()
        tid = self._dispatch_dual_evolve(st)
        rc, c = self._cli("claim", "--task-id", tid, env_extra={"CODEBUDDY_SESSION_ID": "cli-worker-session"})
        self.assertEqual(rc, 0, c)
        self.assertTrue(c.get("claim_token"))
        vws = c.get("variant_worktrees") or []
        self.assertEqual(len(vws), 2)
        self.assertNotEqual(pathlib.Path(vws[0]).resolve(), pathlib.Path(vws[1]).resolve())
        b0 = _git("rev-parse", "HEAD", cwd=vws[0])
        b1 = _git("rev-parse", "HEAD", cwd=vws[1])
        self.assertEqual(b0, b1)
        self.assertEqual(b0, c["worktree_base_sha"])
        self.assertEqual(b0, (c["task"].get("worktree_base_ref") or b0))
        cids = c["variant_candidates"]
        self.assertEqual(len(cids), 2)
        self.assertEqual(c["task"]["variant_worktrees"], vws)

        # Lease renew via real CLI.
        rc_r, rbody = self._cli("renew", "--task-id", tid, "--claim-token", c["claim_token"],
                                "--generation", c["generation"], "--extend", 3600)
        self.assertEqual(rc_r, 0, rbody)
        self.assertTrue(rbody.get("ok"))

        out = self._make_out(cids, tag="cli", build_files=True, c=c)
        out_path = pathlib.Path(self._td.name) / "bundle_out.json"
        out_path.write_text(json.dumps(out), encoding="utf-8")

        for vi_args in (["--variant-index", "0"], ["--variant-index", "1"], []):
            rc_p, pf = self._cli("preflight", "--task-id", tid, "--claim-token", c["claim_token"],
                                 "--generation", c["generation"], "--output", out_path, *vi_args)
            self.assertEqual(rc_p, 0, pf)
            self.assertTrue(pf["ok"], pf)
            self.assertTrue(pf["schema_ok"], pf)
            self.assertTrue(pf["tree_ok"], pf)
            self.assertTrue(pf["claim_ok"], pf)

        # Variant-level candidate_id mismatch is reported in raw_schema_errors AND
        # auto-normalized to task variant_candidates[i] (same rule submit uses).
        bad = copy.deepcopy(out)
        bad["variants"][1]["candidate_id"] = "WRONG_ID"
        bad_path = pathlib.Path(self._td.name) / "bad_bundle.json"
        bad_path.write_text(json.dumps(bad), encoding="utf-8")
        rc2, pf_v1_align = self._cli("preflight", "--task-id", tid, "--claim-token", c["claim_token"],
                                     "--generation", c["generation"], "--output", bad_path, "--variant-index", "1")
        self.assertEqual(rc2, 0, pf_v1_align)
        self.assertTrue(pf_v1_align["ok"])
        self.assertTrue(pf_v1_align["raw_schema_errors"])

        # Variant-specific isolation of preflight tree checks: empty variant-1 worktree
        # fails --variant-index 1 while variant 0 (implemented) passes independently.
        clean_out = self._make_out(cids, tag="treechk", build_files=False)
        clean_out["variants"][0]["changed_files"] = out["variants"][0]["changed_files"]
        # Remove src/approach from variant 1 only by using a fresh pair below instead:
        # Variant-specific tree_ok isolation tested on a fresh task where only wt0 edited.
        st_t = self._base_state()
        tid_t = self._dispatch_dual_evolve(st_t)
        ct = SA.claim_task(str(self.life), task_id=tid_t, agent_session_id="tree-only-w")
        ctids = ct["variant_candidates"]
        wt0_t = ct["variant_worktrees"][0]
        rel_only = self._write_variant_impl(wt0_t, ctids[0], "onlya", "Only variant A hypothesis distinct", "Mech A only")
        out_t = self._make_out(ctids, tag="only", build_files=False)
        out_t["variants"][0]["changed_files"] = [rel_only]
        out_t_path = pathlib.Path(self._td.name) / "tree_only_bundle.json"
        out_t_path.write_text(json.dumps(out_t), encoding="utf-8")
        rc_t0, pf_t0 = self._cli("preflight", "--task-id", tid_t, "--claim-token", ct["claim_token"],
                                 "--generation", ct["generation"], "--output", out_t_path, "--variant-index", "0")
        rc_t1, pf_t1 = self._cli("preflight", "--task-id", tid_t, "--claim-token", ct["claim_token"],
                                 "--generation", ct["generation"], "--output", out_t_path, "--variant-index", "1")
        self.assertEqual(rc_t0, 0, pf_t0)
        self.assertTrue(pf_t0["ok"])
        self.assertTrue(pf_t0["tree_ok"])
        self.assertNotEqual(rc_t1, 0)
        self.assertFalse(pf_t1["ok"])
        self.assertFalse(pf_t1["tree_ok"])

        # Out-of-range variant index fails cleanly without traceback.
        rc_o, pf_o = self._cli("preflight", "--task-id", tid, "--claim-token", c["claim_token"],
                               "--generation", c["generation"], "--variant-index", "5")
        self.assertNotEqual(rc_o, 0)
        self.assertFalse(pf_o.get("ok"))

        # Missing evolve postmortem fails aggregate preflight schema.
        nopm = {"variants": out["variants"]}
        nopm_path = pathlib.Path(self._td.name) / "nopm.json"
        nopm_path.write_text(json.dumps(nopm), encoding="utf-8")
        rc_n, pf_n = self._cli("preflight", "--task-id", tid, "--claim-token", c["claim_token"],
                               "--generation", c["generation"], "--output", nopm_path)
        self.assertNotEqual(rc_n, 0)
        self.assertFalse(pf_n.get("schema_ok"))

        # Exactly ONE bundle submit marks task done once.
        rc_s, sb = self._cli("submit", "--task-id", tid, "--claim-token", c["claim_token"],
                             "--generation", c["generation"], "--output", out_path)
        self.assertEqual(rc_s, 0, sb)
        self.assertTrue(sb["ok"], sb)
        self.assertEqual(SA.task_status(str(self.life), tid), "done")
        _, st_out = self._cli("status", "--task-id", tid)
        self.assertEqual(st_out.get("status"), "done")
        rc_s2, sb2 = self._cli("submit", "--task-id", tid, "--claim-token", c["claim_token"],
                               "--generation", c["generation"], "--output", out_path)
        self.assertNotEqual(rc_s2, 0)
        self.assertFalse(sb2.get("ok"))
        rc_l, lst = self._cli("list")
        self.assertEqual(rc_l, 0, lst)
        self.assertTrue(all(x.get("task_id") != tid for x in lst), lst)

    def test_03_rejected_bundle_evolve_retry_reuses_sibling_and_lands_once(self):
        st = self._base_state()
        tid = self._dispatch_dual_evolve(st)
        c = SA.claim_task(str(self.life), task_id=tid, agent_session_id="w1")
        tj = SA.read_task(str(self.life), tid)
        cids = list(tj["task"]["variant_candidates"])
        # Implement A only; B intentionally lacks src/approach change -> Controller rejects whole bundle.
        self._write_variant_impl(c["variant_worktrees"][0], cids[0], "taga", "Hyp A only src", "Mech A")
        out = self._make_out(cids, tag="rej", build_files=False)
        out["variants"][0]["changed_files"] = [x for x in out["variants"][0]["changed_files"] if x.startswith("src/approach/")] or ["src/approach/x.py"]
        ok_s, errs_s = SA.submit_output(str(self.life), tid, out, claim_token=c["claim_token"], generation=c["generation"])
        self.assertTrue(ok_s, errs_s)
        head_root_before = _git("rev-parse", "HEAD", cwd=self.repo)
        branch_root_before = _git("rev-parse", "--abbrev-ref", "HEAD", cwd=self.repo)

        L._step_lane(st, "A")  # consumes via maybe_run_evolve -> bundle rejected atomically
        nc = st["candidates"]["C300"]
        self.assertEqual(nc["status"], "agent_retry")
        self.assertIsNone(nc.get("candidate_sha"))
        self.assertIsNone(st["lanes"]["A"].get("evolve_task_id"))
        self.assertEqual(st["lanes"]["A"]["pending_postmortem"], "C299")
        self.assertFalse(st["candidates"]["C299"].get("postmortem_done"))
        self.assertIn(cids[1], st["candidates"])
        self.assertIsNone(st["candidates"][cids[1]].get("candidate_sha"))
        self.assertEqual(nc.get("sibling_candidate_id"), cids[1])
        self.assertIsNone(st["lanes"]["A"].get("sibling_group"))
        self.assertIn("src/approach", (nc.get("agent_feedback") or ""))
        # No partial branch publication; ROOT untouched by landing.
        self.assertEqual(_git("rev-parse", "refs/heads/" + nc["branch"], cwd=self.repo), nc["harness_sync_commit"])
        self.assertEqual(_git("rev-parse", "HEAD", cwd=self.repo), head_root_before)
        self.assertEqual(_git("rev-parse", "--abbrev-ref", "HEAD", cwd=self.repo), branch_root_before)
        self.assertEqual(SA.list_pending(str(self.life)), [])
        # Consumed done task is NOT re-consumed repeatedly during backoff.
        nc["retry_after_epoch"] = time.time() + 1.0
        L._step_lane(st, "A")
        self.assertIsNone(st["lanes"]["A"].get("evolve_task_id"))
        self.assertEqual(SA.list_pending(str(self.life)), [])

        # Retry after backoff -> FUSED evolve task re-dispatched with SAME candidate IDs.
        nc["retry_after_epoch"] = time.time() - 1
        L._step_lane(st, "A")
        new_tid = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(new_tid and new_tid != tid)
        nt = SA.read_task(str(self.life), new_tid)
        self.assertEqual(nt["kind"], "evolve")
        self.assertEqual(nt["status"], "pending")
        self.assertEqual(nt["task"]["variant_candidates"], cids)
        self.assertEqual(nc["agent_attempts"], 2)
        self.assertIn("src/approach", json.dumps(nt["task"].get("agent_feedback")))

        # Second Worker claim -> clean worktrees -> valid dual implementation -> lands once.
        c2 = SA.claim_task(str(self.life), task_id=new_tid, agent_session_id="w2")
        self.assertIsNotNone(c2)
        out2 = self._make_out(cids, tag="ok2", build_files=True, c=c2)
        ok2, errs2 = SA.submit_output(str(self.life), new_tid, out2, claim_token=c2["claim_token"], generation=c2["generation"])
        self.assertTrue(ok2, errs2)
        L._step_lane(st, "A")
        self.assertIsNotNone(st["lanes"]["A"].get("sibling_group"))
        self.assertIsNone(st["lanes"]["A"].get("evolve_task_id"))
        self.assertIsNone(st["lanes"]["A"].get("pending_postmortem"))
        self.assertTrue(st["candidates"]["C299"]["postmortem_done"])
        sha0, sha1 = nc["candidate_sha"], st["candidates"][cids[1]]["candidate_sha"]
        self.assertTrue(sha0 and sha1 and sha0 != sha1)
        self.assertEqual(_git("rev-parse", sha0 + "^", cwd=self.repo), _git("rev-parse", sha1 + "^", cwd=self.repo))
        self.assertEqual(_git("rev-parse", "refs/heads/" + nc["branch"], cwd=self.repo), sha0)
        self.assertEqual(_git("status", "--porcelain", cwd=self.repo), "")
        self.assertEqual(_git("rev-parse", "HEAD", cwd=self.repo), nc["harness_sync_commit"])

        # Superseded tasks must never be resurrected by hanging-output recovery.
        rec_old = SA.read_task(str(self.life), tid)
        self.assertEqual(rec_old["status"], "done")
        # Construct a fresh superseded task with a stray output file to test recovery guard.
        srec = SA.write_task(str(self.life), {"kind": "candidate", "candidate_id": "C500", "worktree_isolation": True},
                             kind="candidate", candidate_id="C500", attempt=1)
        self.assertTrue(SA.supersede_task(str(self.life), srec["task_id"], reason="test"))
        out_file = pathlib.Path(str(self.life)) / "agents" / "tasks" / (srec["task_id"] + ".output.json")
        out_file.write_text(json.dumps({"task_id": srec["task_id"], "output": {"status": "IMPLEMENTATION_READY"}}), encoding="utf-8")
        SA.recover_task_state(str(self.life))
        self.assertEqual(SA.task_status(str(self.life), srec["task_id"]), "superseded")

    def test_04_candidate_kind_dual_dispatch_legacy_supersede_and_evolve_safety_net(self):
        st = self._base_state()
        ln = st["lanes"]["A"]
        ln["pending_postmortem"] = None
        ln["last_failed_candidate"] = None
        st["status"] = "RUNNING"
        cand = L.pick_next_from_failure(st, lane_id="A")  # creates C300 with parent
        cand["status"] = "new"
        L.save_state(st)
        L._step_lane(st, "A")
        cid_task = cand.get("agent_task_id")
        self.assertTrue(cid_task)
        trec = SA.read_task(str(self.life), cid_task)
        self.assertEqual(trec["kind"], "candidate")
        self.assertEqual(trec["task"]["algorithm_count"], 2)
        self.assertEqual(trec["task"]["output_schema"]["mode"], "dual_variant_bundle")
        self.assertEqual(trec["task"]["output_schema"]["postmortem_fields"], [])
        self.assertEqual(trec["claim_ttl_seconds"], 14400)

        # Legacy single candidate task on an agent_waiting candidate -> superseded -> new dual task.
        st2 = self._base_state()
        ln2 = st2["lanes"]["A"]
        ln2["pending_postmortem"] = None
        ln2["current_candidate"] = None
        c2 = L.pick_next_from_failure(st2, lane_id="A")
        c2["status"] = "agent_waiting"
        single = SA.write_task(str(self.life), {"kind": "candidate", "candidate_id": c2["id"], "parent_sha": c2["parent_sha"],
                                               "output_schema": {"mode": "single_flat_json_object"},
                                               "candidate": {"branch": c2["branch"]}},
                               kind="candidate", candidate_id=c2["id"], attempt=1)
        c2["agent_task_id"] = single["task_id"]
        c2["agent_attempts"] = 1
        L.save_state(st2)
        L.poll_agent_waiting(st2, c2)
        self.assertEqual(SA.task_status(str(self.life), single["task_id"]), "superseded")
        self.assertEqual(c2["status"], "new")
        self.assertEqual(c2["agent_attempts"], 0)
        L._step_lane(st2, "A")
        ntid = st2["lanes"]["A"]["current_candidate"] and c2["agent_task_id"]
        self.assertTrue(ntid and ntid != single["task_id"])
        self.assertEqual(SA.read_task(str(self.life), ntid)["task"]["algorithm_count"], 2)

        # Safety net: evolve task misrouted into poll_agent_waiting delegates to evolve path.
        st3 = self._base_state()
        ev_tid = self._dispatch_dual_evolve(st3)
        ln3 = st3["lanes"]["A"]
        nc3 = st3["candidates"][ln3["current_candidate"]]
        ln3["evolve_task_id"] = None
        nc3["status"] = "agent_waiting"
        nc3["agent_task_id"] = ev_tid
        L.poll_agent_waiting(st3, nc3)
        self.assertEqual(ln3["evolve_task_id"], ev_tid)
        self.assertEqual(ln3["pending_postmortem"], "C299")
        self.assertFalse(nc3.get("candidate_sha"))

        # Full candidate-kind bundle landing via poll_agent_waiting -> apply_agent_output dual path.
        c = SA.claim_task(str(self.life), task_id=cid_task, agent_session_id="cand-w")
        ccids = c["variant_candidates"]
        out = self._make_out(ccids, tag="candk", build_files=True, c=c)
        ok, errs = SA.submit_output(str(self.life), cid_task, out, claim_token=c["claim_token"], generation=c["generation"])
        self.assertTrue(ok, errs)
        L._step_lane(st, "A")
        self.assertIsNotNone(ln.get("sibling_group"))
        self.assertEqual(ln["sibling_group"]["kind"], "candidate")
        self.assertEqual(cand["status"], "stage10_running")
        sib_cand = st["candidates"][ccids[1]]
        self.assertEqual(sib_cand["status"], "stage10_running")
        self.assertFalse(st["candidates"]["C299"].get("postmortem_done"))
        self.assertIsNone(ln.get("pending_postmortem"))

    def test_05_serial_max_parallel_one_and_both_fail_deferred_postmortem(self):
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 1
        st, nc, sc, cids, tid, c, out = self._land_default_pair("ser")
        self._use_fake_fixtures({(None, "10ep"): "fail"}, sleep_s=0.25)
        max_active_seen = 0
        saw_two_concurrent = False

        def group_done(s):
            nonlocal max_active_seen, saw_two_concurrent
            active = [h for h in s["experiments"].values()
                      if h.get("state") not in L._EXP_TERMINAL_STATES and not h.get("completion_handled")]
            max_active_seen = max(max_active_seen, len(active))
            if len(active) > 1:
                saw_two_concurrent = True
            return s["lanes"]["A"].get("sibling_group") is None

        ok_done = self._drive_until(st, group_done, timeout=120)
        self.assertTrue(ok_done, "sibling group did not finish in time")
        self.assertFalse(saw_two_concurrent)
        self.assertLessEqual(max_active_seen, 1)
        self.assertEqual(len(st["experiments"]), 2)
        for cand in (nc, sc):
            self.assertEqual(cand["status"], "stage10_failed")
            self.assertEqual((cand.get("stage10_summary") or {}).get("gate_verdict"), R.ALGORITHM_GATE_FAILED)
            self.assertTrue((self.life / "verify" / cand["candidate_sha"][:12] / "result.json").is_file())
        self.assertEqual(st["status"], "RUNNING")
        self.assertIsNone(st["lanes"]["A"].get("sibling_group"))
        pm_id = st["lanes"]["A"]["pending_postmortem"]
        self.assertIn(pm_id, cids)
        pc = st["candidates"][pm_id]
        self.assertEqual(st["lanes"]["A"]["last_failed_candidate"], pm_id)
        self.assertIn("[Sibling failures in same task]", pc["failure_context"])
        self.assertEqual(len(pc["sibling_failure_summary"]), 2)
        other_id = cids[1] if pm_id == cids[0] else cids[0]
        self.assertEqual(st["candidates"][other_id].get("postmortem_covered_by"), pm_id)
        pm_task = L.build_postmortem_task(st, pc)
        self.assertEqual(pm_task["sibling_failure_summary"], pc["sibling_failure_summary"])
        self.assertTrue(all(h.get("exp_result_harvested_utc") for h in st["experiments"].values()))
        # Next step creates the next evolve task with primary postmortem and two fresh variants.
        L._step_lane(st, "A")
        etid = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(etid)
        et = SA.read_task(str(self.life), etid)["task"]
        self.assertEqual(et["failed_candidate_id"], pm_id)
        self.assertEqual(et["postmortem"]["candidate_id"], pm_id)
        self.assertEqual(et["algorithm_count"], 2)
        self.assertEqual(len(et["variant_candidates"]), 2)

    def test_06_one_pass_one_fail_survivor_30ep_200ep_accepted(self):
        st, nc, sc, cids, tid, c, out = self._land_default_pair("acc")
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2
        self._use_fake_fixtures({("A", "10ep"): "pass", ("A", "30ep"): "pass", ("A", "200ep"): "pass",
                                 ("B", "10ep"): "fail"}, sleep_s=0.2)
        ok_done = self._drive_until(
            st, lambda s: s.get("status") == "ACCEPTED" and not L._has_active_sibling_group(s), timeout=150)
        self.assertTrue(ok_done, "expected sibling A to reach accepted 200ep")
        self.assertEqual(nc["status"], "accepted")
        for k in ("stage10_summary", "stage30_summary", "stage200_summary"):
            self.assertEqual((nc.get(k) or {}).get("gate_verdict"), R.STAGE_PASSED, (k, nc.get(k)))
        self.assertEqual(sc["status"], "stage10_failed")
        self.assertIsNone(st["lanes"]["A"].get("sibling_group"))
        self.assertIsNone(st["lanes"]["A"].get("pending_postmortem"))
        self.assertEqual(st["accepted"]["candidate_id"], nc["id"])
        # B only ever ran 10ep (never promoted to 30ep).
        b_handles = [h for h in st["experiments"].values() if h["candidate_id"] == sc["id"]]
        self.assertEqual(len(b_handles), 1)
        self.assertEqual(b_handles[0]["stage"], "10ep")
        a_stages = sorted(h["stage"] for h in st["experiments"].values() if h["candidate_id"] == nc["id"])
        self.assertEqual(a_stages, ["10ep", "200ep", "30ep"])

    def test_07_survivor_30ep_fail_sets_primary_postmortem_for_next_evolve(self):
        st, nc, sc, cids, tid, c, out = self._land_default_pair("v30f")
        self._use_fake_fixtures({("A", "10ep"): "pass", ("A", "30ep"): "fail", ("B", "10ep"): "fail"}, sleep_s=0.2)
        ok_done = self._drive_until(st, lambda s: s["lanes"]["A"].get("sibling_group") is None, timeout=150)
        self.assertTrue(ok_done)
        self.assertEqual(nc["status"], "stage30_failed")
        self.assertEqual((nc.get("stage30_summary") or {}).get("gate_verdict"), R.ALGORITHM_GATE_FAILED)
        self.assertEqual(st["status"], "RUNNING")
        self.assertEqual(st["lanes"]["A"]["last_failed_candidate"], nc["id"])
        self.assertEqual(st["lanes"]["A"]["pending_postmortem"], nc["id"])
        self.assertEqual(st["lanes"]["A"]["current_candidate"], None)
        L._step_lane(st, "A")
        etid = st["lanes"]["A"].get("evolve_task_id")
        et = SA.read_task(str(self.life), etid)["task"]
        self.assertEqual(et["failed_candidate_id"], nc["id"])
        self.assertEqual(et["postmortem"]["stage"], "30ep")
        self.assertEqual(et["algorithm_count"], 2)

    def test_08_verify_retry_exhaustion_of_one_sibling_does_not_pause_global(self):
        st, nc, sc, cids, tid, c, out = self._land_default_pair("exh")
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2
        max_a = L._agent_max_attempts()
        nc["verify_attempts"] = max_a - 1  # next launch is attempt #max_a -> exhausts on failure
        self._use_fake_fixtures({("B", "10ep"): "fail"}, sleep_s=4.0)
        real_cmd = L._experiment_command

        def mixed_cmd(cand, stage, policy_hint=None, root_dir=None):
            if cand.get("sibling_role") == "A" and stage == "10ep":
                return [PY, "-c", "import sys; sys.exit(2)"]
            return real_cmd(cand, stage, policy_hint=policy_hint, root_dir=root_dir)

        L._experiment_command = mixed_cmd
        # Launch and drive until A exhausts (stage10_failed converted from stage10_paused).
        L._step_lane(st, "A")
        deadline = time.time() + 45
        while time.time() < deadline and nc["status"] not in ("stage10_failed", "stage10_paused", "stage30_running"):
            L._poll_experiments(st)
            L._step_lane(st, "A")
            time.sleep(0.05)
        self.assertEqual(nc["status"], "stage10_failed", (nc.get("status"), nc.get("stage_status")))
        self.assertIn("verification retries exhausted", nc.get("failure_reason") or "")
        self.assertEqual(st["status"], "RUNNING", "sibling exhaustion must NOT set global PAUSED state")
        b_active = [h for h in st["experiments"].values()
                    if h["candidate_id"] == sc["id"] and h["state"] not in L._EXP_TERMINAL_STATES and not h.get("completion_handled")]
        self.assertTrue(b_active or sc["stage10_summary"] is not None, "B experiment must not be killed by A exhaustion")
        # Drive to group completion cleanly.
        done = self._drive_until(st, lambda s: s["lanes"]["A"].get("sibling_group") is None, timeout=90)
        self.assertTrue(done)
        self.assertEqual(st["status"], "RUNNING")
        self.assertIn(st["lanes"]["A"]["pending_postmortem"], cids)

    def test_09_experiment_quarantine_in_group_is_fail_closed(self):
        st, nc, sc, cids, tid, c, out = self._land_default_pair("quar")
        nc["status"] = "experiment_quarantined"
        nc["failure_reason"] = "experiment EXP-test quarantined: containment_unknown"
        L.save_state(st)
        L._step_lane(st, "A")
        self.assertEqual(st["status"], "PAUSED_EXPERIMENT_QUARANTINED")
        self.assertIn("containment_unknown", st["pause_reason"])
        self.assertIsNotNone(st["lanes"]["A"].get("sibling_group"))
        self.assertIsNone(st["lanes"]["A"].get("pending_postmortem"))

    def test_10_restart_while_evolve_pending_or_claimed_no_duplicate_task(self):
        st = self._base_state()
        tid = self._dispatch_dual_evolve(st)
        L.save_state(st)
        # Simulate restart from disk while pending.
        st2 = self._reload_state(st)
        self._init_live(st2)
        L._step_lane(st2, "A")
        self.assertEqual(st2["lanes"]["A"]["evolve_task_id"], tid)
        self.assertEqual(len(SA.list_pending(str(self.life))), 1)

        c = SA.claim_task(str(self.life), task_id=tid, agent_session_id="w-persist")
        self.assertIsNotNone(c)
        st3 = self._reload_state(st)
        self._init_live(st3)
        L.reconcile_startup(st3)
        L._step_lane(st3, "A")
        self.assertEqual(st3["lanes"]["A"]["evolve_task_id"], tid)
        self.assertEqual(SA.task_status(str(self.life), tid), "claimed")
        self.assertEqual(SA.read_task(str(self.life), tid)["claim_token"], c["claim_token"])
        self.assertEqual(SA.list_pending(str(self.life)), [])
        audit_ok, audit = L.run_startup_recovery_audit(st3, previous_run_id="prev_run")
        self.assertTrue(audit_ok, audit.get("ledger"))

    def test_11_stale_lease_reclaim_generation_fencing_and_dual_worktrees(self):
        st = self._base_state()
        tid = self._dispatch_dual_evolve(st)
        c1 = SA.claim_task(str(self.life), task_id=tid, agent_session_id="w-first")
        self.assertIsNotNone(c1)
        g1 = c1["generation"]
        tok1 = c1["claim_token"]
        old_vws = list(c1["variant_worktrees"])
        self.assertEqual(len(old_vws), 2)

        # Pure API stale reclaim at a future timestamp releases lease once.
        released = SA.reclaim_stale(str(self.life), now=time.time() + 20000)
        self.assertIn(tid, released)
        rec_after = SA.read_task(str(self.life), tid)
        self.assertEqual(rec_after["status"], "pending")
        self.assertIsNone(rec_after["claim_token"])
        self.assertIsNone(rec_after.get("variant_worktrees"))
        self.assertIsNone(rec_after["task"].get("variant_worktrees"))
        self.assertIsNone(rec_after["task"].get("worktree"))
        retired_paths = [x["path"] for x in rec_after.get("retired_worktrees") or []]
        for p in old_vws:
            self.assertEqual(retired_paths.count(p), 1)

        # Rival claim reclaims expired lease on claim path with fresh generation/worktrees.
        # Set lease to past on disk to test claim_task's internal _reclaim_stale_unlocked.
        tp = pathlib.Path(str(self.life)) / "agents" / "tasks" / (tid + ".json")
        rec_now = json.loads(tp.read_text(encoding="utf-8"))
        rec_now["status"] = "claimed"
        rec_now["claim_token"] = tok1
        rec_now["generation"] = g1
        rec_now["lease_expires_epoch"] = time.time() - 10.0
        rec_now["variant_worktrees"] = list(old_vws)
        rec_now["worktree"] = old_vws[0]
        tp.write_text(json.dumps(rec_now), encoding="utf-8")

        c2 = SA.claim_task(str(self.life), task_id=tid, agent_session_id="w-second")
        self.assertIsNotNone(c2)
        self.assertGreater(c2["generation"], g1)  # monotonically advanced fencing generation
        self.assertNotEqual(c2["claim_token"], tok1)
        new_vws = c2["variant_worktrees"]
        self.assertEqual(len(new_vws), 2)
        self.assertNotEqual(set(pathlib.Path(p).resolve() for p in new_vws),
                           set(pathlib.Path(p).resolve() for p in old_vws))
        for p in new_vws:
            self.assertTrue(pathlib.Path(p).is_dir())
            self.assertEqual(_git("rev-parse", "HEAD", cwd=p), c2["worktree_base_sha"])
        self.assertEqual(c2["worktree_base_sha"], c1["worktree_base_sha"])

        # Old token / old generation cannot submit, renew or pass preflight claim check.
        cids = c2["variant_candidates"]
        out_old = self._make_out(cids, tag="stale", build_files=False)
        ok_old, errs_old = SA.submit_output(str(self.life), tid, out_old, claim_token=tok1, generation=g1)
        self.assertFalse(ok_old)
        self.assertFalse(SA.renew_lease(str(self.life), tid, tok1, 3600, generation=g1))
        pf_old = SA.preflight_task(str(self.life), tid, claim_token=tok1, generation=g1, variant_index=0)
        self.assertFalse(pf_old["claim_ok"])

    def test_12a_restart_after_submit_before_consume_lands_exactly_once(self):
        st = self._base_state()
        tid = self._dispatch_dual_evolve(st)
        L.save_state(st)  # durable pre-consume state on disk
        c = SA.claim_task(str(self.life), task_id=tid, agent_session_id="w-pre")
        cids = c["variant_candidates"]
        out = self._make_out(cids, tag="pre", build_files=True, c=c)
        ok, errs = SA.submit_output(str(self.life), tid, out, claim_token=c["claim_token"], generation=c["generation"])
        self.assertTrue(ok, errs)
        # Controller "restarts" from persisted state.json (not yet consumed).
        st2 = self._reload_state(st)
        self._init_live(st2)
        L._step_lane(st2, "A")
        self.assertIsNotNone(st2["lanes"]["A"].get("sibling_group"))
        nc2 = st2["candidates"][cids[0]]
        sc2 = st2["candidates"][cids[1]]
        sha0, sha1 = nc2["candidate_sha"], sc2["candidate_sha"]
        self.assertTrue(sha0 and sha1)
        self.assertTrue(st2["candidates"]["C299"]["postmortem_done"])
        # Further steps take sibling_group path; never re-commit or re-land.
        L._step_lane(st2, "A")
        self.assertEqual(nc2["candidate_sha"], sha0)
        self.assertEqual(sc2["candidate_sha"], sha1)

    def test_12b_restart_mid_10ep_reconciles_handles_without_duplicate_launch(self):
        st, nc, sc, cids, tid, c, out = self._land_default_pair("rst")
        self._use_fake_fixtures({(None, "10ep"): "fail"}, sleep_s=3.0)
        L._step_lane(st, "A")
        self.assertEqual(len(st["experiments"]), 2)
        L.save_state(st)
        n_exp_before = len(st["experiments"])

        # Simulate restart from persisted state.json with live processes running.
        st2 = self._reload_state(st)
        self._init_live(st2)
        L.reconcile_startup(st2)
        for h in st2["experiments"].values():
            self.assertNotEqual(h.get("state"), "QUARANTINED", h)

        done = self._drive_until(st2, lambda s: s["lanes"]["A"].get("sibling_group") is None, timeout=90)
        self.assertTrue(done, [(k, v.get("status")) for k, v in st2["candidates"].items()])
        self.assertEqual(len(st2["experiments"]), n_exp_before, "no duplicate handles launched on restart")
        for cid in cids:
            c_h = [h for h in st2["experiments"].values() if h["candidate_id"] == cid]
            self.assertEqual(len(c_h), 1, c_h)
            self.assertEqual(st2["candidates"][cid]["status"], "stage10_failed")
            self.assertEqual(st2["candidates"][cid]["stage10_summary"]["gate_verdict"], R.ALGORITHM_GATE_FAILED)

    def test_13_evolve_task_superseded_or_deleted_recovers_without_hang(self):
        st = self._base_state()
        tid = self._dispatch_dual_evolve(st)
        # Externally supersede the pending evolve task (e.g. admin intervention).
        self.assertTrue(SA.supersede_task(str(self.life), tid, reason="external admin"))
        L._step_lane(st, "A")
        nc = st["candidates"][st["lanes"]["A"]["current_candidate"]]
        self.assertIsNone(st["lanes"]["A"].get("evolve_task_id"))
        self.assertEqual(nc["status"], "agent_retry")
        nc["retry_after_epoch"] = time.time() - 1
        L._step_lane(st, "A")
        tid2 = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(tid2 and tid2 != tid)
        self.assertEqual(SA.task_status(str(self.life), tid2), "pending")

        # Now delete task JSON from disk while lane points to it -> recovers via agent_retry.
        tp = pathlib.Path(str(self.life)) / "agents" / "tasks" / (tid2 + ".json")
        tp.unlink()
        L._step_lane(st, "A")
        self.assertIsNone(st["lanes"]["A"].get("evolve_task_id"))
        self.assertEqual(nc["status"], "agent_retry")
        nc["retry_after_epoch"] = time.time() - 1
        L._step_lane(st, "A")
        tid3 = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(tid3 and tid3 not in (tid, tid2))
        self.assertEqual(SA.read_task(str(self.life), tid3)["task"]["algorithm_count"], 2)

    def test_14_identity_and_pins_invariant_under_root_switch_and_cross_worktree(self):
        st, nc, sc, cids, tid, c, out = self._land_default_pair("idn")
        sha0, sha1 = nc["candidate_sha"], sc["candidate_sha"]
        # ROOT main checkout is clean and detached at base_sha after landing.
        self.assertEqual(_git("status", "--porcelain", cwd=self.repo), "")
        self.assertEqual(_git("rev-parse", "HEAD", cwd=self.repo), nc["harness_sync_commit"])

        variant = C.CFG["candidate_variant"]
        i0_a, m0 = L._expected_experiment_identity(sha0, "10ep", variant, [0])
        # Switch ROOT main checkout to another commit (base parent without harness sync).
        _git("checkout", "--detach", "-q", self.base_sha, cwd=self.repo)
        i0_b, _ = L._expected_experiment_identity(sha0, "10ep", variant, [0])
        i1_b, _ = L._expected_experiment_identity(sha1, "10ep", variant, [0])
        self.assertEqual(i0_a["identity_hash"], i0_b["identity_hash"])
        # Compute identity in a separate subprocess with cwd=wt0 and H6_AR_ROOT=wt0 (as h6_verify child runs).
        code = (
            "import sys,json,os,pathlib; root=pathlib.Path(os.environ['H6_AR_ROOT']); "
            "sys.path.insert(0, str(root/'tools'/'autoresearch')); "
            "import h6_common as C, h6_verify as V; "
            "man=C.source_manifest_commit(sys.argv[1], repo=str(root)); "
            "print(json.dumps(V.experiment_identity(man,'10ep',sys.argv[2],[0],commit=sys.argv[1])['identity_hash']))"
        )
        wt0 = sc and st["candidates"][cids[0]].get("experiment_worktree")
        env = dict(os.environ)
        env["H6_AR_ROOT"] = str(wt0)
        env.pop("HTTP_PROXY", None)
        env.pop("HTTPS_PROXY", None)
        pr = subprocess.run([PY, "-c", code, sha0, variant], cwd=str(wt0), env=env,
                            capture_output=True, text=True, timeout=60)
        self.assertEqual(pr.returncode, 0, pr.stderr[-300:])
        child_ident_hash = json.loads(pr.stdout.strip().splitlines()[-1])
        self.assertEqual(child_ident_hash, i0_a["identity_hash"])

        # Prepromotion guard passes on candidate commit even while ROOT is on unrelated commit.
        pass_res = json.loads(pathlib.Path(self.fx[("10ep", "pass")]).read_text(encoding="utf-8"))
        pass_res["head"] = sha0
        pass_res["manifest_sha256"] = m0["manifest_sha256"]
        pass_res["experiment_identity_hash"] = i0_a["identity_hash"]
        gi = R.evaluate_gate("10ep", pass_res, L.C.CFG, policy="v3_strict")
        self.assertEqual(gi["verdict"], R.STAGE_PASSED)
        ok_g, checks = L.prepromotion_guard(nc, sha0, pass_res)
        names_ok = [ch["name"] for ch in checks if ch["ok"]]
        self.assertIn("identity_pins", names_ok, checks)
        self.assertIn("identity_pins_controller_match", names_ok, checks)
        self.assertIn("scope_paths", names_ok, checks)
        self.assertIn("algorithm_change_present", names_ok, checks)

    def test_15_parallel_both_pass_10ep_30ep_200ep_concurrently(self):
        """With parallel-capable runner + max_par=2, both siblings advance all
        stages concurrently (2 active handles at once) and the group closes cleanly."""
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2
        st, nc, sc, cids, tid, c, out = self._land_default_pair("pboth")
        self._use_fake_fixtures({
            ("A", "10ep"): "pass", ("A", "30ep"): "pass", ("A", "200ep"): "pass",
            ("B", "10ep"): "pass", ("B", "30ep"): "pass", ("B", "200ep"): "pass",
        }, sleep_s=0.35)
        peak_active = 0
        active_by_stage = {}

        def observe(s):
            nonlocal peak_active
            active = [h for h in s["experiments"].values()
                      if h.get("state") not in L._EXP_TERMINAL_STATES and not h.get("completion_handled")]
            peak_active = max(peak_active, len(active))
            for h in active:
                active_by_stage.setdefault(h.get("stage"), 0)
                active_by_stage[h["stage"]] = max(active_by_stage[h["stage"]], sum(
                    1 for x in active if x.get("stage") == h.get("stage")))
            return s.get("status") == "ACCEPTED" and not L._has_active_sibling_group(s)

        ok_done = self._drive_until(st, observe, timeout=180)
        self.assertTrue(ok_done, "both-pass parallel sibling group did not reach accepted in time")
        self.assertGreaterEqual(peak_active, 2, "parallel mode must run 2 handles concurrently")
        for stage in ("10ep", "30ep", "200ep"):
            self.assertGreaterEqual(active_by_stage.get(stage, 0), 2,
                                    "both siblings must run %s concurrently" % stage)
            self.assertLessEqual(active_by_stage.get(stage, 0), 2, "must never exceed max_par=2")
        for cand in (nc, sc):
            self.assertEqual(cand["status"], "accepted")
            for k in ("stage10_summary", "stage30_summary", "stage200_summary"):
                self.assertEqual((cand.get(k) or {}).get("gate_verdict"), R.STAGE_PASSED, (k, cand.get(k)))
        self.assertIsNone(st["lanes"]["A"].get("sibling_group"))
        self.assertIsNone(st["lanes"]["A"].get("pending_postmortem"))

    def test_16_parallel_one_infra_retry_does_not_block_sibling(self):
        """A in stage10_verify_retry backoff must NOT block B's parallel 10ep
        launch/progress (per-candidate single-flight, not group-wide stall)."""
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2
        st, nc, sc, cids, tid, c, out = self._land_default_pair("pinfra")
        # Put A into infra verify_retry backoff directly (as after a classified rc!=0).
        nc["status"] = "stage10_verify_retry"
        nc["retry_after_epoch"] = time.time() + 3600
        nc["infra_retry_count"] = 1
        self._use_fake_fixtures({("B", "10ep"): "pass", ("B", "30ep"): "pass",
                                 ("B", "200ep"): "pass"}, sleep_s=0.15)
        ok_b = self._drive_until(
            st, lambda s: sc["status"] in ("stage30_running", "stage30_failed", "accepted"), timeout=90)
        self.assertTrue(ok_b, "B must progress while A is in infra verify_retry backoff")
        self.assertEqual((sc.get("stage10_summary") or {}).get("gate_verdict"), R.STAGE_PASSED)
        self.assertEqual(nc["status"], "stage10_verify_retry", "A must stay in backoff, not be relaunched")
        a_handles = [h for h in st["experiments"].values() if h["candidate_id"] == nc["id"]]
        self.assertEqual(len(a_handles), 0, "A must not be relaunched before backoff expires")
        self.assertFalse(str(st.get("status", "")).startswith("PAUSED"), "A infra retry must not pause global")

    def test_17_parallel_restart_reconcile_two_live_handles(self):
        """Restart with TWO parallel 10ep handles in flight: startup reconciliation
        must recover both, harvest both results, and never double-launch either."""
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2
        st, nc, sc, cids, tid, c, out = self._land_default_pair("prst")
        self._use_fake_fixtures({(None, "10ep"): "fail"}, sleep_s=0.8)
        L._step_lane(st, "A")
        # Both handles launched concurrently.
        self.assertEqual(len(st["experiments"]), 2)
        L._poll_experiments(st)
        L.save_state(st)
        for h in st["experiments"].values():
            self.assertEqual(h.get("state"), "PROCESS_STARTED")
        # Simulate restart from disk.
        st2 = self._reload_state(st)
        self._init_live(st2)
        L.reconcile_startup(st2)
        self._use_fake_fixtures({(None, "10ep"): "fail"}, sleep_s=0.15)
        ok_done = self._drive_until(st2, lambda s: s["lanes"]["A"].get("sibling_group") is None, timeout=120)
        self.assertTrue(ok_done, "parallel handles did not reconcile to group completion")
        self.assertEqual(len(st2["experiments"]), 2, "restart must not double-launch either sibling")
        for cand in (nc, sc):
            c2 = st2["candidates"][cand["id"]]
            self.assertEqual(c2["status"], "stage10_failed")
            self.assertTrue((self.life / "verify" / c2["candidate_sha"][:12] / "result.json").is_file())
        self.assertEqual(st2["status"], "RUNNING")
        self.assertIsNone(st2["lanes"]["A"].get("sibling_group"))
        self.assertIn(st2["lanes"]["A"]["pending_postmortem"], cids)

    def test_18_candidate_runtime_crash_fails_fast_no_infra_retry(self):
        """A deterministic candidate-code exception (rc=77 / CANDIDATE_RUNTIME_ERROR
        marker in log) must fail the candidate terminally on 10ep, never enter
        stage10_verify_retry / INFRA_RETRYING, must not spawn a second attempt,
        and must let the sibling group finish + postmortem/evolve continue."""
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2
        st, nc, sc, cids, tid, c, out = self._land_default_pair("crash")
        crash_log = ("[h6_verify] ERROR: CANDIDATE_RUNTIME_ERROR: deterministic candidate-code exception\n"
                     "Traceback (most recent call last):\n"
                     "  File '.../src/approach/pgq_state.py', line 152, in safe_cholesky_pgq\n"
                     "torch._C._LinAlgError: not positive-definite\n")
        log_path = L.REPORTS / ("verify_10ep_%s.log" % nc["id"])
        log_path.write_text(crash_log, encoding="utf-8")

        rec = {"experiment_id": "EXP-CRASH-10ep-1", "candidate_id": nc["id"],
               "stage": "10ep", "state": "PROCESS_STARTED", "log_path": str(log_path)}
        st["experiments"]["EXP-CRASH-10ep-1"] = rec
        nc["active_experiment_id"] = "EXP-CRASH-10ep-1"
        st["lanes"]["A"]["active_experiment_ids"] = ["EXP-CRASH-10ep-1"]

        L._finish_stage10_experiment(st, nc, rec, 77, timed_out=False)
        self.assertEqual(nc["status"], "stage10_failed")
        self.assertEqual(nc["stage_status"], R.CANDIDATE_RUNTIME_ERROR)
        self.assertNotIn(nc["status"], ("stage10_verify_retry", "stage10_infra_retry", "stage10_paused"))
        self.assertIsNone(nc.get("retry_after_epoch"))
        self.assertEqual(nc["infra_retry_count"], 0)
        self.assertEqual(nc["postmortem_verdict"], R.CANDIDATE_RUNTIME_ERROR)
        self.assertTrue((nc.get("stage10_summary") or {}).get("candidate_runtime_error"))
        self.assertIn("CANDIDATE_RUNTIME_ERROR", nc["failure_reason"])
        self.assertEqual(rec["state"], "RESULT_INVALID")
        L.save_state(st)

        # No retry launched for the crashed candidate; sibling still completes.
        self._use_fake_fixtures({(None, "10ep"): "fail"}, sleep_s=0.15)
        ok_done = self._drive_until(st, lambda s: s["lanes"]["A"].get("sibling_group") is None, timeout=120)
        self.assertTrue(ok_done, "sibling group did not finish after candidate crash")
        crash_handles = [h for h in st["experiments"].values() if h["candidate_id"] == nc["id"]]
        self.assertEqual(len(crash_handles), 1, "crashed candidate must never be relaunched")
        self.assertEqual(st["status"], "RUNNING")
        self.assertIn(st["lanes"]["A"]["pending_postmortem"], cids)
        L._step_lane(st, "A")
        etid = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(etid, "postmortem/evolve must continue after crash")
        self.assertEqual(SA.read_task(str(self.life), etid)["task"]["algorithm_count"], 2)

    def test_19_github_outage_deferred_evidence_both_fail_group_continues(self):
        """Both siblings fail 10ep while GitHub is unreachable: Gate decisions are
        recorded on the locally-committed evidence bundles (sync_deferred=true,
        remote_verified=false), the sibling group completes, and the next fused
        evolve task is queued with two fresh variants."""
        st, nc, sc, cids, tid, c, out = self._land_default_pair("outage")
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2
        self._use_deferred_sync()
        self._use_fake_fixtures({(None, "10ep"): "fail"}, sleep_s=0.2)
        ok_done = self._drive_until(st, lambda s: s["lanes"]["A"].get("sibling_group") is None, timeout=120)
        self.assertTrue(ok_done, "GitHub outage must not block sibling group completion")
        for cand in (nc, sc):
            self.assertEqual(cand["status"], "stage10_failed")
            rec = st["evidence_archive"][cand["id"]]["10ep"]
            self.assertTrue(rec.get("sync_deferred"))
            self.assertFalse(rec.get("ok"))
            self.assertFalse(rec.get("remote_verified"))
            dec = L._live().has_decision(cand["id"], "10ep")
            self.assertIsNotNone(dec, "decision must be recorded on local evidence")
            self.assertTrue(dec["evidence_sync"]["sync_deferred"])
            self.assertFalse(dec["evidence_sync"]["remote_verified"])
            self.assertEqual(dec["evidence_sync"]["commit"], rec["commit"])
        self.assertEqual(st["status"], "RUNNING")
        pm_id = st["lanes"]["A"]["pending_postmortem"]
        self.assertIn(pm_id, cids)
        L._step_lane(st, "A")
        etid = st["lanes"]["A"].get("evolve_task_id")
        self.assertTrue(etid, "research must continue with the next evolve task")
        et = SA.read_task(str(self.life), etid)["task"]
        self.assertEqual(et["algorithm_count"], 2)
        self.assertEqual(len(et["variant_candidates"]), 2)

    def test_20_github_outage_deferred_evidence_full_acceptance(self):
        """Survivor passes 10ep/30ep/200ep while GitHub is unreachable: all three
        Gate decisions bind to local evidence commits and research reaches ACCEPTED."""
        st, nc, sc, cids, tid, c, out = self._land_default_pair("outagepass")
        L.C.CFG["dual_algorithm"]["max_parallel_experiments"] = 2
        self._use_deferred_sync()
        self._use_fake_fixtures({("A", "10ep"): "pass", ("A", "30ep"): "pass",
                                 ("A", "200ep"): "pass", ("B", "10ep"): "fail"}, sleep_s=0.2)
        ok_done = self._drive_until(
            st, lambda s: s.get("status") == "ACCEPTED" and not L._has_active_sibling_group(s), timeout=150)
        self.assertTrue(ok_done, "GitHub outage must not block promotion/acceptance")
        self.assertEqual(nc["status"], "accepted")
        for k in ("stage10_summary", "stage30_summary", "stage200_summary"):
            self.assertEqual((nc.get(k) or {}).get("gate_verdict"), R.STAGE_PASSED, k)
        for stage in ("10ep", "30ep", "200ep"):
            rec = st["evidence_archive"][nc["id"]][stage]
            self.assertTrue(rec.get("sync_deferred"), stage)
            self.assertFalse(rec.get("ok"), stage)
            self.assertFalse(rec.get("remote_verified"), stage)
            dec = L._live().has_decision(nc["id"], stage)
            self.assertIsNotNone(dec, stage)
            self.assertTrue(dec["gate_pass"], stage)
            self.assertTrue(dec["evidence_sync"]["sync_deferred"], stage)
            self.assertFalse(dec["evidence_sync"]["remote_verified"], stage)
            self.assertEqual(dec["evidence_sync"]["commit"], rec["commit"], stage)


if __name__ == "__main__":
    unittest.main(verbosity=2)
