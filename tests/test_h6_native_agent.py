"""Executor-native migration (ENM-1) lightweight tests.

Covers the migration contract without GPU/network/real model calls:
  * native Agent CLI discovery + headless invocation contract (fake CLI)
  * structured input prompt context and structured output validation
  * timeout / auth / malformed output / schema violation handling
  * Controller-side diff validation (scope, pins, forbidden patterns, card spec)
  * candidate lifecycle via native agent (commit identity, state machine events)
  * 10ep verification path, gate pass/fail, retry same candidate, evidence ordering
  * postmortem knowledge append + persistent research memory sync (local bare remote)
  * restart recovery, duplicate-controller prevention
"""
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
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "autoresearch"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_common as C
import h6_rules as R
import native_agent as NA
import research_memory as RM
import evidence_sync as E
import state_machine as SM
import lifecycle as L

FAKE_AGENT = str(ROOT / "tests" / "fake_native_agent.py")


def _git(cwd, *args, check=True):
    p = subprocess.run(["git"] + list(args), cwd=str(cwd), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)
    if check and p.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), p.stderr.decode("utf-8", "replace")[:500]))
    return p.stdout.decode("utf-8", "replace")


def _init_repo(base):
    repo = pathlib.Path(base) / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@h6.local")
    _git(repo, "config", "user.name", "H6 Test")
    (repo / ".gitignore").write_text(
        "autoresearch-lifecycle/\nautoresearch-results/\n__pycache__/\n*.pyc\n", encoding="utf-8")
    (repo / "src" / "approach").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "approach" / "example.py").write_text("# foundation approach module\nVALUE = 0\n", encoding="utf-8")
    shutil.copy2(TOOLS / ".." / ".." / "src" / "official_metrics.py", repo / "src" / "official_metrics.py")
    (repo / "tools" / "autoresearch").mkdir(parents=True, exist_ok=True)
    pins = {"files": {
        "src/official_metrics.py": hashlib.sha256(
            (repo / "src" / "official_metrics.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    }}
    (repo / "tools" / "autoresearch" / "identity_pins.json").write_text(
        json.dumps(pins, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (repo / "research" / "h6_autoresearch" / "candidate_cards").mkdir(parents=True, exist_ok=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "synthetic foundation")
    return repo


def _synth_result(sha, verdict="pass"):
    protocols = {}
    for proto, n, cov in (("P0", 10, 8), ("P3", 20, 16)):
        matrix = [[0.0] * n for _ in range(n)]
        cm = C.official_metrics(matrix, C.protocol_class_counts(proto))
        cm3 = {m: float(cm[m]) for m in ("A_last", "A_inc", "F_last")}
        deltas = {d: (0.5 if verdict == "pass" else -0.5)
                  for d in ("d_A_last", "d_A_inc", "d_F_last")}
        protocols[proto] = {
            "seeds": [0],
            "per_seed": [{
                "seed": 0, "matrix": matrix,
                "candidate_metrics": cm3,
                "b0_metrics": {"A_last": 0.0, "A_inc": 0.0, "F_last": 0.0},
                "signed_deltas": deltas,
                "terminal_deltas": [0.1] * cov + [-0.1] * (n - cov),
                "terminal_coverage_count": cov,
                "diag_counts": {"pgq": 3, "pgq_eval": 2, "lebt": 1, "apg": 1},
                "identity_audit_subset": {
                    "frozen_base_hash": C.CFG["frozen_base_hash"],
                    "candidate_keys": {"GLIA_H6_VARIANT": C.CFG["candidate_variant"]},
                },
                "acc_tag_sha256": "ab" * 32, "run_dir": "/tmp/fake",
            }],
            "mean_signed_deltas": deltas,
            "mean_candidate_metrics": cm3,
            "terminal_coverage_count": cov,
        }
    man = C.source_manifest_commit(sha)
    return {
        "ok": True, "synthetic_fixture": True, "schema_version": 4, "stage": "10ep",
        "variant": C.CFG["candidate_variant"], "seeds": [0],
        "seed_policy_version": "v3_stage_dependent",
        "evidence_scope": "single_seed_screening",
        "head": sha, "candidate_sha": sha,
        "manifest_sha256": man["manifest_sha256"], "manifest_n_files": man["n_files"],
        "worktree": "/tmp/wt", "protocols": protocols, "search_score": 0.5,
        "gate_verdict": R.STAGE_PASSED if verdict == "pass" else R.ALGORITHM_GATE_FAILED,
        "gate_pass": verdict == "pass",
        "gate_reasons": ["ok"] if verdict == "pass" else ["positive signal missing"],
        "gate_rule": "synthetic test", "gate_policy_version": "v2",
    }


class NativeFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="h6_enm_test_")
        self.base = pathlib.Path(self.tmp.name)
        self.repo = _init_repo(self.base)
        self.lifecycle = self.repo / "autoresearch-lifecycle"
        self.lifecycle.mkdir(parents=True, exist_ok=True)
        RM.ensure_memory(self.lifecycle)
        self.fake_log = self.base / "fake_agent.jsonl"
        self.env_patch = mock.patch.dict(os.environ, {
            "H6_NATIVE_AGENT_BIN": FAKE_AGENT,
            "H6_FAKE_AGENT_LOG": str(self.fake_log),
            "H6_FAKE_AGENT_MODE": "candidate",
            "H6_FAKE_AGENT_BEHAVIOR": "valid",
        })
        self.env_patch.start()
        self.cfg_patch = mock.patch.dict(C.CFG.get("research_memory") or {}, {"sync_enabled": False})
        self.cfg_patch.start()

    def tearDown(self):
        self.cfg_patch.stop()
        self.env_patch.stop()
        self.tmp.cleanup()


class TestNativeAgentAdapter(NativeFixture):
    def test_discovery_prefers_env_and_reports_no_codex(self):
        info = NA.discover_agent_command(C.CFG)
        self.assertTrue(info["found"])
        self.assertEqual(info["binary"], FAKE_AGENT)
        self.assertEqual(info["command"][0], sys.executable)
        self.assertEqual(info["command"][1], FAKE_AGENT)
        rep = NA.environment_report()
        self.assertTrue(rep["adapter_kind"])
        self.assertFalse(rep["codex_required"])

    def test_host_auth_handover_child_env_and_probe(self):
        cfg = json.loads(json.dumps(C.CFG))
        cfg.setdefault("native_agent", {})["config_dir"] = str(self.base / "cli-profile")
        cfg["native_agent"]["auth_file_path"] = str(self.base / "cli-profile" / "auth.info")
        adapter = NA.NativeAgent(self.repo, self.lifecycle, cfg=cfg,
                                 env={"H6_NATIVE_AGENT_BIN": FAKE_AGENT,
                                      "CODEBUDDY_API_KEY_HELPER_DISABLED": "1",
                                      "CODEBUDDY_API_KEY_DISABLED": "1"})
        env = adapter.child_env()
        self.assertEqual(env["CODEBUDDY_CONFIG_DIR"], str(self.base / "cli-profile"))
        self.assertEqual(env["CODEBUDDY_AUTH_FILE_PATH"], str(self.base / "cli-profile" / "auth.info"))
        self.assertNotIn("CODEBUDDY_API_KEY_HELPER_DISABLED", env)
        self.assertNotIn("CODEBUDDY_API_KEY_DISABLED", env)
        self.assertEqual(env["H6_NATIVE_AGENT_BIN"], FAKE_AGENT)
        # auth probe uses the same child env and reports auth failure safely
        os.environ["H6_FAKE_AGENT_MODE"] = "auth_error"
        probe = NA.auth_probe(repo_root=self.repo, lifecycle_dir=self.lifecycle, cfg=cfg, timeout=20)
        self.assertEqual(probe["status"], NA.AGENT_AUTH_REQUIRED)
        self.assertFalse(probe["ok"])
        self.assertNotIn("sk-", json.dumps(probe))  # no credential-like value in the report
        os.environ["H6_FAKE_AGENT_MODE"] = "candidate"

    def test_bundled_cli_discovery_returns_real_path(self):
        # Remove override to test host discovery (path exists on this machine; never invokes a model)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("H6_NATIVE_AGENT_BIN", None)
            cfg = json.loads(json.dumps(C.CFG))
            info = NA.discover_agent_command(cfg)
            self.assertTrue(info["found"], info)
            self.assertTrue(pathlib.Path(info["binary"]).is_file())
            self.assertIn("codebuddy", pathlib.Path(info["binary"]).name)

    def test_candidate_invocation_structured_io_and_archive(self):
        adapter = NA.NativeAgent(self.repo, self.lifecycle, cfg=C.CFG)
        task = {
            "candidate_id": "C700", "parent_sha": "a" * 40, "parent_candidate": "foundation",
            "direction_id": "C", "direction_name": "Composition-aware transport",
            "branch": "ar/C700-10ep", "worktree": str(self.repo), "failure_context": None,
            "gates": L._gate_summary_for_agent(), "state_summary": {"best_checkpoint": {"sha": "a" * 40}},
            "memory": RM.load_memory(self.lifecycle),
            "history": [{"candidate_id": "C005", "status": "stage30_failed"}],
        }
        out, meta, rec = adapter.invoke_candidate(task, attempt=1)
        self.assertEqual(out["candidate_id"], "C700")
        self.assertEqual(out["status"], "IMPLEMENTATION_READY")
        self.assertTrue(rec["ok"])
        self.assertTrue((pathlib.Path(rec["attempt_dir"]) / "prompt.txt").is_file())
        self.assertTrue((pathlib.Path(rec["attempt_dir"]) / "stdout.log").is_file())
        self.assertTrue((pathlib.Path(rec["attempt_dir"]) / "run_record.json").is_file())
        prompt_text = (pathlib.Path(rec["attempt_dir"]) / "prompt.txt").read_text(encoding="utf-8")
        for needle in ("RESEARCH_CONSTITUTION", "RESEARCH_KNOWLEDGE", "H6_CURRENT_ARCHITECTURE",
                       "C700", "P0", "P3", "seed", "task_id dependence",
                       "H6_MECHANISM_EVIDENCE", "changed_files", "falsification_conditions",
                       "C005"):
            self.assertIn(needle, prompt_text, needle)
        entries = [json.loads(x) for x in self.fake_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(entries), 1)
        e = entries[0]
        self.assertEqual(e["output_format"], "json")
        self.assertTrue(e["json_schema_present"])
        self.assertFalse(e["resume"])
        self.assertGreater(e["stdin_len"], 2000)
        argv = e["argv"]
        for flag in ("-p", "--output-format", "--json-schema", "--add-dir", "--permission-mode",
                     "--dangerously-skip-permissions", "--max-turns", "--setting-sources",
                     "--strict-mcp-config", "--session-id"):
            self.assertIn(flag, argv, flag)

    def test_timeout_classified_and_process_cleaned(self):
        os.environ["H6_FAKE_AGENT_MODE"] = "timeout"
        adapter = NA.NativeAgent(self.repo, self.lifecycle, cfg=C.CFG)
        task = {"candidate_id": "C700", "parent_sha": "a" * 40, "parent_candidate": "foundation",
                "direction_id": "C", "direction_name": "t", "branch": "b", "worktree": str(self.repo)}
        t0 = time.time()
        with self.assertRaises(NA.NativeAgentError) as cm:
            adapter.invoke_candidate(task, attempt=1, timeout=1)
        self.assertEqual(cm.exception.kind, NA.AGENT_TIMEOUT)
        self.assertLess(time.time() - t0, 15)
        rec = cm.exception.record
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["error_kind"], NA.AGENT_TIMEOUT)

    def test_auth_and_exit_and_protocol_and_schema_failures(self):
        adapter = NA.NativeAgent(self.repo, self.lifecycle, cfg=C.CFG)
        task = {"candidate_id": "C700", "parent_sha": "a" * 40, "parent_candidate": "foundation",
                "direction_id": "C", "direction_name": "t", "branch": "b", "worktree": str(self.repo)}
        os.environ["H6_FAKE_AGENT_MODE"] = "auth_error"
        with self.assertRaises(NA.NativeAgentError) as cm:
            adapter.invoke_candidate(task, attempt=1, timeout=20)
        self.assertEqual(cm.exception.kind, NA.AGENT_AUTH_REQUIRED)
        os.environ["H6_FAKE_AGENT_MODE"] = "exit_error"
        with self.assertRaises(NA.NativeAgentError) as cm:
            adapter.invoke_candidate(task, attempt=1, timeout=20)
        self.assertEqual(cm.exception.kind, NA.AGENT_EXIT_ERROR)
        os.environ["H6_FAKE_AGENT_MODE"] = "invalid_json"
        with self.assertRaises(NA.NativeAgentError) as cm:
            adapter.invoke_candidate(task, attempt=1, timeout=20)
        self.assertEqual(cm.exception.kind, NA.AGENT_PROTOCOL_ERROR)
        os.environ["H6_FAKE_AGENT_MODE"] = "invalid_schema"
        with self.assertRaises(NA.NativeAgentError) as cm:
            adapter.invoke_candidate(task, attempt=1, timeout=20)
        self.assertEqual(cm.exception.kind, NA.AGENT_OUTPUT_INVALID)

    def test_parse_formats(self):
        struct = {"candidate_id": "C1", "status": "IMPLEMENTATION_READY"}
        variants = [
            json.dumps([{"type": "result", "result": json.dumps(struct), "session_id": "s1"}]),
            json.dumps([{"type": "result", "structured_output": struct, "session_id": "s2"}]),
            json.dumps([{"type": "assistant"}, {"type": "result", "result": {"candidate_id": "C1"}}]),
            json.dumps({"candidate_id": "C1", "status": "IMPLEMENTATION_READY"}),
        ]
        for raw in variants:
            out, meta = NA.parse_agent_stdout(raw)
            self.assertEqual(out["candidate_id"], "C1")
        with self.assertRaises(NA.NativeAgentError):
            NA.parse_agent_stdout("not json")

    def test_validate_output_distinguishes_facts_and_requires_reasoning(self):
        base = {
            "candidate_id": "C700", "status": "IMPLEMENTATION_READY",
            "scientific_hypothesis": "A sufficiently specific causal hypothesis about transport drift.",
            "mathematical_derivation": "A derivation with expectation signs and bounds.",
            "mechanism_design": "Specific mechanism hooked into QMC-GC transport state.",
            "predicted_effects": {"P0": "positive", "P3": "positive", "long_horizon": "stable"},
            "falsification_conditions": ["if deltas are non-positive"],
            "implementation_summary": "changes in src/approach/example.py",
            "changed_files": ["src/approach/example.py"],
            "verification_plan": "10ep then 30ep then 200ep",
            "research_notes": "notes and risks",
            "knowledge_contribution": {"validated_facts": [], "new_hypotheses": [],
                                       "unresolved_questions": [], "do_not_repeat": []},
        }
        ok, errs = NA.validate_candidate_output(base, "C700")
        self.assertTrue(ok, errs)
        bad = dict(base)
        bad.pop("mathematical_derivation")
        ok, errs = NA.validate_candidate_output(bad, "C700")
        self.assertFalse(ok)
        self.assertTrue(any("mathematical_derivation" in e for e in errs))
        bad2 = dict(base, predicted_effects={"P0": "x"})
        self.assertFalse(NA.validate_candidate_output(bad2, "C700")[0])


class TestResearchMemory(NativeFixture):
    def test_memory_seed_and_knowledge_increment_idempotent(self):
        d = RM.ensure_memory(self.lifecycle)
        for name in RM.MEMORY_FILES:
            self.assertTrue((d / name).is_file(), name)
        cand = {"id": "C900", "candidate_sha": "a" * 40}
        pm = {"analysis_summary": "summary text long enough",
              "validated_facts": ["fact1"], "falsified_hypotheses": ["hyp1"],
              "lessons": ["lesson1"], "unresolved_questions": ["q1"],
              "recommended_next_directions": ["dir1"], "do_not_repeat": ["bad1"]}
        r1 = RM.append_knowledge_increment(self.lifecycle, cand, "10ep", R.ALGORITHM_GATE_FAILED, pm)
        self.assertTrue(r1["appended"])
        r2 = RM.append_knowledge_increment(self.lifecycle, cand, "10ep", R.ALGORITHM_GATE_FAILED, pm)
        self.assertFalse(r2["appended"])
        self.assertTrue(r2["duplicate"])
        text = (d / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text), RM.CORE_KNOWLEDGE_BUDGET)
        arch = (d / "knowledge_archive" / "C900.md").read_text(encoding="utf-8")
        self.assertEqual(arch.count("H6_KNOWLEDGE_INCREMENT candidate=C900 stage=10ep"), 1)
        self.assertIn("lesson1", text)

    def test_memory_branch_sync_remote_verified_and_append_only(self):
        bare = self.base / "memory_remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
        d = RM.ensure_memory(self.lifecycle)
        RM.append_knowledge_increment(self.lifecycle, {"id": "C901", "candidate_sha": "b" * 40},
                                      "30ep", R.ALGORITHM_GATE_FAILED,
                                      {"analysis_summary": "long enough summary for postmortem",
                                       "lessons": ["lesson million"]})
        with mock.patch.object(E, "_load_token", return_value=""):
            rec = RM.sync_memory_branch(self.lifecycle, self.repo, remote_url=str(bare),
                                        branch="autoresearch-memory-test", require_remote_readback=True)
        self.assertTrue(rec["ok"], rec)
        self.assertTrue(rec["remote_verified"])
        branch = "autoresearch-memory-test"
        listing = subprocess.run(["git", "--git-dir", str(bare), "ls-tree", "-r", "--name-only",
                                  "refs/heads/" + branch], stdout=subprocess.PIPE, text=True,
                                 check=True).stdout
        for name in RM.MEMORY_FILES:
            self.assertIn("research/h6_autoresearch/" + name, listing)
        blob = subprocess.run(["git", "--git-dir", str(bare), "show",
                               "refs/heads/%s:research/h6_autoresearch/RESEARCH_KNOWLEDGE.md" % branch],
                              stdout=subprocess.PIPE, check=True).stdout.decode("utf-8")
        self.assertIn("lesson million", blob)
        # second sync without changes is idempotent (no new commit)
        with mock.patch.object(E, "_load_token", return_value=""):
            rec2 = RM.sync_memory_branch(self.lifecycle, self.repo, remote_url=str(bare),
                                         branch=branch, require_remote_readback=True)
        self.assertEqual(rec2["commit"], rec["commit"])
        self.assertTrue(rec2.get("unchanged"))


class TestLifecycleNative(NativeFixture):
    """Integration of the native agent with Controller lifecycle on a temp repo."""

    def setUp(self):
        super().setUp()
        self._saved = {k: getattr(L, k) for k in (
            "ROOT", "LIFECYCLE", "STATE_PATH", "LOGS", "REPORTS", "LEDGER", "EVENTS",
            "HEARTBEAT", "HERE", "LIVE", "ACTIVE_STATE")}
        self._saved_croot = C.ROOT
        self._saved_cfg = C.CFG
        C.CFG = json.loads(json.dumps(C.CFG))
        C.CFG.setdefault("native_agent", {})["agent_mode"] = "cli"  # legacy CLI-mode tests
        L.ROOT = self.repo
        L.LIFECYCLE = self.lifecycle
        L.STATE_PATH = self.lifecycle / "state.json"
        L.LOGS = self.lifecycle / "logs"
        L.REPORTS = self.lifecycle / "reports"
        L.LEDGER = self.lifecycle / "LEDGER.md"
        L.EVENTS = self.lifecycle / "events.jsonl"
        L.HEARTBEAT = self.lifecycle / "heartbeat.json"
        # separate controller harness checkout (mirrors production: controller
        # code checkout differs from the research working tree)
        ctrl_tools = self.base / "controller" / "tools" / "autoresearch"
        ctrl_tools.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.repo / "tools" / "autoresearch" / "identity_pins.json",
                     ctrl_tools / "identity_pins.json")
        (ctrl_tools / "harness_probe_v4.txt").write_text("current controller harness v4\n", encoding="utf-8")
        L.HERE = ctrl_tools
        L.LIVE = None
        L.ACTIVE_STATE = None
        C.ROOT = self.repo

    def tearDown(self):
        L.LIVE = None
        L.ACTIVE_STATE = None
        C.ROOT = self._saved_croot
        C.CFG = self._saved_cfg
        for k, v in self._saved.items():
            setattr(L, k, v)
        super().tearDown()

    def _state(self, cid="C700"):
        cand = {
            "id": cid, "parent_sha": _git(self.repo, "rev-parse", "HEAD").strip(),
            "parent_candidate": "foundation", "gate_policy": "v2",
            "direction": "transport_composition",
            "hypothesis": "initial placeholder hypothesis",
            "status": "new", "stage_status": "10ep_screening",
            "branch": "ar/%s-10ep" % cid, "trials_seen": [], "trials": [],
            "launch_attempts": 0, "infra_retry_count": 0,
            "failure_context": "Previous candidate C005 failed 30ep with P0 coverage 4/10.",
            "created_at": L.utc(), "updated_at": L.utc(),
            "lineage": {"foundation_sha": "f" * 40, "parent_sha": "a" * 40,
                        "new_mechanism": "placeholder"},
        }
        state = {
            "schema_version": 3, "gate_policy_version": "v2",
            "policy_version": "v4_executor_native_enm1",
            "status": "RUNNING", "controller": {"run_id": "run-test", "pid": os.getpid()},
            "current_candidate": cid, "candidates": {cid: cand},
            "foundation_checkpoint": {"sha": "f" * 40, "candidate_id": "foundation",
                                      "kind": "foundation", "vector": {}},
            "best_checkpoint": {"sha": "a" * 40, "search_score": 0.8,
                                "candidate_id": "foundation", "vector": {}},
            "development_parent": {"sha": "a" * 40, "candidate_id": "foundation", "vector": {}},
            "pareto_archive": [], "evidence_archive": {}, "next_index": int(cid[1:]) + 1,
            "accepted": None, "last_failed_candidate": None, "pending_postmortem": None,
        }
        L._live().attach_state(state)
        L.live_transition(state, "IDLE")
        return state, cand

    def _patch_sync(self):
        def fake_sync(state, cand, stage, res=None, failure=None, report_path=None, meta_extra=None):
            # mirror sync_stage_evidence's on_progress callbacks without touching the network
            L.live_evidence("LOCAL_VALIDATED", cand, stage)
            L.live_evidence("PUSHED", cand, stage, commit="e" * 40)
            L.live_evidence("REMOTE_VERIFIED", cand, stage, commit="e" * 40)
            rec = {"ok": True, "status": "SYNCED", "remote_verified": True,
                   "remote_commit": "e" * 40, "branch": "autoresearch-evidence",
                   "bundle_root": "research/h6_autoresearch/candidates/%s/%s/" % (cand["id"], stage),
                   "file_count": 38, "files": {}}
            state.setdefault("evidence_archive", {}).setdefault(cand["id"], {})[stage] = rec
            return rec
        return mock.patch.object(L, "sync_stage_evidence", side_effect=fake_sync)

    def _fake_measurement(self, verdict):
        def _exec(cid, sha, log_path, timeout):
            res = _synth_result(sha, verdict)
            _ident, _man = L._expected_experiment_identity(sha, "10ep", res.get("variant"), res.get("seeds") or [0])
            res["manifest_sha256"] = _man["manifest_sha256"]
            res["experiment_identity_hash"] = _ident["identity_hash"]
            art = L.LIFECYCLE / "verify" / sha[:12]
            art.mkdir(parents=True, exist_ok=True)
            (art / "result.json").write_text(json.dumps(res, indent=1, sort_keys=True), encoding="utf-8")
            (art / "report.md").write_text("# synthetic 10ep report\n", encoding="utf-8")
            return 0, False
        return _exec

    def test_native_candidate_agent_commit_and_stage10_pass(self):
        state, cand = self._state("C700")
        base_sha = cand["parent_sha"]
        L.run_agent_candidate(state, cand)
        sha = cand["candidate_sha"]
        self.assertNotEqual(sha, base_sha)
        self.assertEqual(sha, _git(self.repo, "rev-parse", "HEAD").strip())
        self.assertEqual(cand["status"], "stage10_running")
        self.assertEqual(cand["agent_result"]["candidate_commit"], sha)
        self.assertNotEqual(sha, "deadbeef" * 5)  # self-reported commit is not trusted
        # harness sync is its own baseline commit; candidate diff is measured from it
        hsync = cand.get("harness_sync_commit")
        self.assertTrue(hsync)
        harness_changed = sorted(x.strip() for x in
                                 _git(self.repo, "diff", "--name-only", base_sha, hsync).splitlines() if x.strip())
        self.assertTrue(all(x.startswith("tools/autoresearch/") for x in harness_changed), harness_changed)
        changed = sorted(x.strip() for x in _git(self.repo, "diff", "--name-only", hsync, sha).splitlines() if x.strip())
        self.assertEqual(changed, ["research/h6_autoresearch/candidate_cards/C700.md", "src/approach/example.py"])
        self.assertEqual(sorted(cand["changed_files"]), changed)
        self.assertTrue(cand["mechanism_evidence"]["falsifier"])
        self.assertEqual(cand["candidate_card"], "research/h6_autoresearch/candidate_cards/C700.md")
        self.assertEqual(_git(self.repo, "rev-parse", "refs/ar/trials/" + sha[:12]).strip(), sha)
        # staged/clean working tree, agent ran in repo cwd
        self.assertEqual(_git(self.repo, "status", "--porcelain").strip(), "")
        self.assertTrue((self.lifecycle / "agents" / "C700" / "candidate_attempt01" / "prompt.txt").is_file())
        live_events = [e["event"] for e in L.LIVE.events()]
        self.assertIn("AGENT_STARTED", live_events)
        self.assertIn("AGENT_OUTPUT_RECEIVED", live_events)
        self.assertIn("CANDIDATE_CODE_COMMITTED", live_events)

        with mock.patch.object(L, "_execute_10ep_measurement",
                               side_effect=self._fake_measurement("pass")), \
             self._patch_sync():
            L.run_stage10_verification(state, cand)
        self.assertEqual(cand["status"], "stage30_running")
        self.assertEqual(cand["stage_status"], "30ep_confirmation")
        self.assertTrue(cand["stage10_summary"]["gate_pass"])
        self.assertEqual(cand["stage10_summary"]["gate_verdict"], R.STAGE_PASSED)
        decs = SM._read_jsonl(L.LIVE.decisions_path)
        self.assertEqual([(d["candidate_id"], d["stage"], d["verdict"]) for d in decs],
                         [("C700", "10ep", R.STAGE_PASSED)])
        self.assertEqual(cand["cells"]["10ep"]["P0_s0"]["state"], "ARCHIVED")
        self.assertEqual(cand["cells"]["10ep"]["P3_s0"]["state"], "ARCHIVED")
        ev_names = [e["event"] for e in L.LIVE.events()]
        for n in ("STAGE_STARTED", "CELL_STARTED", "CELL_COMPLETED", "STAGE_FINALIZED",
                  "EVIDENCE_REMOTE_VERIFIED", "EVIDENCE_ARCHIVED", "GATE_EVALUATED",
                  "DECISION_RECORDED", "GATE_PASSED", "CANDIDATE_PROMOTED"):
            self.assertIn(n, ev_names, n)
        self.assertLess(ev_names.index("EVIDENCE_ARCHIVED"), ev_names.index("GATE_EVALUATED"))

    def test_agent_rejections_retry_same_candidate_and_keep_clean_tree(self):
        # Mechanical/scope/card/self-report issues are auto-sanitized and MUST land.
        for i, behavior in enumerate(("bad_scope", "missing_card", "mismatch")):
            with self.subTest(behavior="auto_sanitized_" + behavior):
                state, cand = self._state("C72%d" % i)
                os.environ["H6_FAKE_AGENT_BEHAVIOR"] = behavior
                os.environ["H6_FAKE_AGENT_MODE"] = "candidate"
                L.run_agent_candidate(state, cand)
                self.assertEqual(cand["status"], "stage10_running", behavior)
                self.assertTrue(cand.get("candidate_sha"), behavior)
        # Genuine scientific-integrity failures are still rejected cleanly.
        for i, behavior in enumerate(("forbidden", "no_changes")):
            with self.subTest(behavior=behavior):
                state, cand = self._state("C73%d" % i)
                os.environ["H6_FAKE_AGENT_BEHAVIOR"] = behavior
                os.environ["H6_FAKE_AGENT_MODE"] = "candidate"
                base_sha = cand["parent_sha"]
                L.run_agent_candidate(state, cand)
                self.assertEqual(cand["status"], "agent_retry", behavior)
                self.assertFalse(cand.get("candidate_sha"))
                # adapter-level invalid output (empty changed_files) or Controller diff rejection
                self.assertTrue(cand.get("agent_feedback") or cand.get("last_agent_error"), behavior)
                # only the harness sync baseline commit may be ahead of base; no candidate commit
                ahead = [x.strip() for x in _git(self.repo, "diff", "--name-only", base_sha, "HEAD").splitlines() if x.strip()]
                self.assertTrue(all(x.startswith("tools/autoresearch/") for x in ahead), ahead)
                self.assertEqual(_git(self.repo, "status", "--porcelain").strip(), "")
                self.assertEqual(L._live().events()[-1]["event"], "AGENT_OUTPUT_REJECTED")
                # retry same candidate with valid behavior
                os.environ["H6_FAKE_AGENT_BEHAVIOR"] = "valid"
                cand["status"] = "new"
                cand.pop("retry_after_epoch", None)
                L.run_agent_candidate(state, cand)
                self.assertEqual(cand["status"], "stage10_running")
                self.assertEqual(cand["agent_attempts"], 2)

    def test_agent_auth_and_not_found_pause_safely(self):
        state, cand = self._state("C720")
        os.environ["H6_FAKE_AGENT_MODE"] = "auth_error"
        L.run_agent_candidate(state, cand)
        self.assertEqual(state["status"], "PAUSED_AGENT_BLOCKED")
        self.assertEqual(cand["status"], "agent_paused")
        self.assertIn("AGENT_AUTH_REQUIRED", state["pause_reason"])
        self.assertFalse(cand.get("candidate_sha"))
        self.assertIn("AGENT_BLOCKED", [e["event"] for e in L._live().events()])
        # missing binary also pauses, never converts into algorithm failure
        state2, cand2 = self._state("C721")
        os.environ["H6_FAKE_AGENT_MODE"] = "candidate"
        os.environ["H6_NATIVE_AGENT_BIN"] = str(self.base / "does_not_exist_agent")
        L.run_agent_candidate(state2, cand2)
        self.assertEqual(state2["status"], "PAUSED_AGENT_BLOCKED")
        self.assertIn("AGENT_NOT_FOUND", state2["pause_reason"])
        self.assertEqual(cand2["status"], "agent_paused")

    def test_agent_exit_error_retries_then_success(self):
        state, cand = self._state("C725")
        os.environ["H6_FAKE_AGENT_MODE"] = "exit_error"
        L.run_agent_candidate(state, cand)
        self.assertEqual(cand["status"], "agent_retry")
        self.assertEqual(cand["agent_attempts"], 1)
        self.assertIn("retry_after_epoch", cand)
        self.assertEqual(state["status"], "RUNNING")
        os.environ["H6_FAKE_AGENT_MODE"] = "candidate"
        cand["status"] = "new"
        cand.pop("retry_after_epoch", None)
        L.run_agent_candidate(state, cand)
        self.assertEqual(cand["status"], "stage10_running")
        self.assertEqual(cand["agent_attempts"], 2)

    def test_verification_failure_retries_same_candidate_not_new_candidate(self):
        state, cand = self._state("C730")
        L.run_agent_candidate(state, cand)
        sha = cand["candidate_sha"]
        calls = {"n": 0}

        def flaky(cid, sha_, log_path, timeout):
            calls["n"] += 1
            if calls["n"] == 1:
                return 3, False  # simulated verify script failure
            res = _synth_result(sha_, "pass")
            _ident, _man = L._expected_experiment_identity(sha_, "10ep", res.get("variant"), res.get("seeds") or [0])
            res["manifest_sha256"] = _man["manifest_sha256"]
            res["experiment_identity_hash"] = _ident["identity_hash"]
            art = L.LIFECYCLE / "verify" / sha_[:12]
            art.mkdir(parents=True, exist_ok=True)
            (art / "result.json").write_text(json.dumps(res), encoding="utf-8")
            (art / "report.md").write_text("# report\n", encoding="utf-8")
            return 0, False

        os.environ["H6_FAKE_AGENT_MODE"] = "candidate"
        with mock.patch.object(L, "_execute_10ep_measurement", side_effect=flaky), self._patch_sync():
            L.run_stage10_verification(state, cand)
            self.assertEqual(cand["status"], "stage10_verify_retry")
            self.assertEqual(cand["candidate_sha"], sha)
            self.assertEqual(cand["infra_retry_count"], 1)
            self.assertEqual(state.get("current_candidate"), "C730")
            self.assertFalse(state.get("pending_postmortem"))
            # retry same candidate
            cand["status"] = "stage10_running"
            L.run_stage10_verification(state, cand)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(cand["status"], "stage30_running")
        self.assertEqual(cand["candidate_sha"], sha)
        self.assertEqual(cand["agent_attempts"], 1)  # agent was NOT re-invoked for infra retry

    def test_gate_failure_archives_then_postmortem_updates_knowledge_and_next_candidate(self):
        state, cand = self._state("C740")
        L.run_agent_candidate(state, cand)
        sha = cand["candidate_sha"]
        with mock.patch.object(L, "_execute_10ep_measurement",
                               side_effect=self._fake_measurement("fail")), \
             self._patch_sync():
            L.run_stage10_verification(state, cand)
        self.assertEqual(cand["status"], "stage10_failed")
        self.assertEqual(cand["stage_status"], R.ALGORITHM_GATE_FAILED)
        self.assertIsNone(state["current_candidate"])
        self.assertEqual(state["pending_postmortem"], "C740")
        self.assertEqual(cand["postmortem_stage"], "10ep")
        decs = SM._read_jsonl(L.LIVE.decisions_path)
        self.assertEqual(decs[-1]["verdict"], R.ALGORITHM_GATE_FAILED)
        ev_names = [e["event"] for e in L.LIVE.events()]
        self.assertIn("CANDIDATE_ARCHIVED", ev_names)
        # postmortem extracts lessons into persistent knowledge
        os.environ["H6_FAKE_AGENT_MODE"] = "postmortem"
        self.assertTrue(L.maybe_run_postmortem(state))
        self.assertIsNone(state["pending_postmortem"])
        self.assertTrue(cand["postmortem_done"])
        knowledge = (self.lifecycle / "memory" / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
        arch_k = (self.lifecycle / "memory" / "knowledge_archive" / "C740.md").read_text(encoding="utf-8")
        self.assertIn("H6_KNOWLEDGE_INCREMENT candidate=C740 stage=10ep", arch_k)
        self.assertIn("residual-only correction", knowledge)
        self.assertIn("POSTMORTEM_RECORDED", [e["event"] for e in L.LIVE.events()])
        # next candidate context contains accumulated knowledge + failure context
        history = RM.load_memory(self.lifecycle)
        self.assertIn("residual-only correction", history["RESEARCH_KNOWLEDGE.md"])
        os.environ["H6_FAKE_AGENT_MODE"] = "candidate"
        state["last_failed_candidate"] = "C740"
        nxt = L.pick_next_from_failure(state)
        self.assertEqual(nxt["id"], "C741")
        self.assertIn("C740", nxt["failure_context"])
        task = L.build_candidate_task(state, nxt)
        prompt = NA.build_candidate_prompt(task)
        self.assertIn("residual-only correction", prompt)
        self.assertIn("C741", prompt)
        self.assertEqual(L.LIVE.events()[-1]["event"], "CANDIDATE_CREATED")

    def test_adopt_existing_work_branch_with_harness_sync(self):
        # simulate pre-native C006-style branch: one commit with card + code on parent
        state, cand = self._state("C750")
        base = cand["parent_sha"]
        _git(self.repo, "checkout", "-q", "-b", "ar/C750-10ep", base)
        card = self.repo / "research" / "h6_autoresearch" / "candidate_cards" / "C750-iter01.md"
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_text("# C750 legacy unfinished card\n\n<!-- H6_MECHANISM_EVIDENCE "
                        '{"hypothesis":"h sufficiently long","activation_counts":["pgq"],'
                        '"effect_counters":{"pgq":1},"falsifier":"if no gain"} -->\n', encoding="utf-8")
        src = self.repo / "src" / "approach" / "example.py"
        src.write_text(src.read_text(encoding="utf-8") + "\n# legacy unfinished candidate change\nVALUE = 2\n", encoding="utf-8")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "legacy unfinished C750")
        legacy_sha = _git(self.repo, "rev-parse", "HEAD").strip()
        _git(self.repo, "checkout", "-q", base)
        cand["status"] = "new"
        cand["resume_existing"] = True
        cand["resume_existing_sha"] = legacy_sha
        cand["scope_base_sha"] = base
        L._live()  # initialize temp live state
        L.adopt_existing_candidate(state, cand)
        self.assertEqual(cand["status"], "stage10_running")
        self.assertTrue(cand["adopted_existing_work"])
        self.assertEqual(cand["candidate_sha"], _git(self.repo, "rev-parse", "HEAD").strip())
        self.assertNotEqual(cand["candidate_sha"], legacy_sha)
        self.assertTrue(cand.get("harness_sync_commit"))
        self.assertIn("tools/autoresearch/harness_probe_v4.txt", cand.get("harness_managed_files") or [])
        self.assertTrue((self.repo / "tools" / "autoresearch" / "harness_probe_v4.txt").is_file())
        self.assertEqual(_git(self.repo, "rev-parse", legacy_sha).strip(), legacy_sha)
        ev_names = [e["event"] for e in L.LIVE.events()]
        self.assertIn("AGENT_SKIPPED_RESUME_EXISTING", ev_names)
        self.assertIn("CANDIDATE_CODE_COMMITTED", ev_names)
        self.assertEqual(cand["candidate_card"], "research/h6_autoresearch/candidate_cards/C750-iter01.md")

    def test_restart_recovery_and_duplicate_controller_detection(self):
        state, cand = self._state("C760")
        L.run_agent_candidate(state, cand)
        # simulate crash while verification was running
        cand["status"] = "stage10_running"
        cand["cells"] = {"10ep": {"P0_s0": {"protocol": "P0", "seed": 0, "state": "RUNNING", "stage": "10ep"},
                                  "P3_s0": {"protocol": "P3", "seed": 0, "state": "QUEUED", "stage": "10ep"}}}
        state["controller"] = {"run_id": "run-live", "pid": os.getpid()}
        L.write_heartbeat(state)
        obs = L.reconcile_startup(state)
        self.assertEqual(obs["reconcile"], "verification_interrupted_retry_same_candidate")
        self.assertEqual(cand["status"], "stage10_verify_retry")
        # cells recovered from interrupted RUNNING/QUEUED -> FAILED -> RETRYING
        self.assertEqual(cand["cells"]["10ep"]["P0_s0"]["state"], "RETRYING")
        # duplicate controller prevention
        L.HEARTBEAT.write_text(json.dumps({"controller_run_id": "run-live", "last_heartbeat": L.utc()}),
                               encoding="utf-8")
        live, why = L.detect_live_controller(state)
        self.assertTrue(live, why)
        dead_state = {"controller": {"run_id": "r2", "pid": 99999999}}
        live, why = L.detect_live_controller(dead_state)
        self.assertFalse(live)
        self.assertEqual(why, "pid_dead")
        stale = {"controller": {"run_id": "run-old", "pid": os.getpid()}}
        L.HEARTBEAT.write_text(json.dumps({"controller_run_id": "run-old",
                                          "last_heartbeat": "2020-01-01T00:00:00Z"}), encoding="utf-8")
        # A live PID always blocks a second controller; stale heartbeat is a
        # diagnostic reason, never permission to start a duplicate process.
        live, why = L.detect_live_controller(stale)
        self.assertTrue(live)
        self.assertEqual(why, "pid_alive_stale_heartbeat")

    def test_agent_running_recovery_resets_same_candidate(self):
        state, cand = self._state("C770")
        cand["status"] = "agent_running"
        cand["agent_attempts"] = 1
        obs = L.reconcile_startup(state)
        self.assertEqual(obs["reconcile"], "agent_interrupted_retry_same_candidate")
        self.assertEqual(cand["status"], "new")
        self.assertIn("interrupted", cand["agent_feedback"])
        self.assertEqual(cand["id"], "C770")


if __name__ == "__main__":
    unittest.main()
