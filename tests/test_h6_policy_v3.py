"""Policy v3 tests: stage-dependent seed budget + mandatory GitHub evidence bundles.

CPU only; uses a temporary local bare git repo as remote fixture (no network),
and synthetic result fixtures without any GPU run.
"""
import copy
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "autoresearch"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_common as C
import h6_rules as R
import lifecycle as L
import evidence_sync as E
import h6_verify as V


def synth_result(stage, deltas_by_proto=None, cov=None, seeds=None):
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
    res = {
        "ok": True, "synthetic_fixture": True, "schema_version": 4, "stage": stage, "variant": C.CFG["candidate_variant"],
        "seeds": seeds, "seed_policy_version": "v3_stage_dependent",
        "evidence_scope": "single_seed_screening" if len(seeds) == 1 else "two_seed_confirmation",
        "head": "a" * 40, "candidate_sha": "a" * 40,
        "manifest_sha256": "b" * 64, "manifest_n_files": 50,
        "worktree": "/tmp/wt", "protocols": protocols, "search_score": 0.25,
        "gate_verdict": R.STAGE_PASSED, "gate_pass": True, "gate_verdict_10ep": R.STAGE_PASSED,
        "gate_pass_10ep": True, "gate_reasons": ["ok"], "gate_rule": "test",
        "gate_policy_version": "v2",
    }
    return res


class TestStageSeedPolicy(unittest.TestCase):
    def test_authoritative_mapping(self):
        self.assertEqual(R.seed_policy_for_stage("10ep", C.CFG), [0])
        self.assertEqual(R.seed_policy_for_stage("30ep", C.CFG), [0])
        self.assertEqual(R.seed_policy_for_stage("200ep", C.CFG), [0, 1])
        ok, errs = R.validate_seed_policy(C.CFG)
        self.assertTrue(ok, errs)
        self.assertEqual(C.CFG["stage_seed_policy"]["prohibited_seeds"], [2, 3])

    def test_expected_experiment_cells(self):
        self.assertEqual(2 * len(R.seed_policy_for_stage("10ep")), 2)
        self.assertEqual(2 * len(R.seed_policy_for_stage("30ep")), 2)
        self.assertEqual(2 * len(R.seed_policy_for_stage("200ep")), 4)
        # remote_runner is Linux-only (fcntl); verify its STAGES literal from source
        import re as _re
        src = (TOOLS / "remote_runner.py").read_text(encoding="utf-8")
        for st, exp in (("10ep", "[0]"), ("30ep", "[0]"), ("200ep", "[0, 1]")):
            m = _re.search(r'"%s": \{"epochs": \d+, "seeds": (\[[^\]]*\])' % st, src)
            self.assertIsNotNone(m, st)
            self.assertEqual(m.group(1), exp)

    def test_invalid_config_detected(self):
        bad = copy.deepcopy(C.CFG)
        bad["stages"]["10ep"]["seeds"] = [0, 1]
        ok, errs = R.validate_seed_policy(bad)
        self.assertFalse(ok)
        self.assertTrue(any("10ep" in e for e in errs))

    def test_10ep_30ep_do_not_wait_for_seed1(self):
        for stage in ("10ep", "30ep"):
            res = synth_result(stage)
            verdict = R.evaluate_gate(stage, res, C.CFG, recompute_canonical=False)
            self.assertEqual(verdict["verdict"], R.STAGE_PASSED, verdict)

    def test_200ep_requires_both_seeds_and_two_seed_mean(self):
        missing = synth_result("200ep", seeds=[0])
        self.assertEqual(R.evaluate_gate("200ep", missing, C.CFG, recompute_canonical=False)["verdict"],
                         R.EXPERIMENT_INCOMPLETE)
        ok = synth_result("200ep", seeds=[0, 1])
        # mean deltas stored are positive; must pass
        self.assertEqual(R.evaluate_gate("200ep", ok, C.CFG, recompute_canonical=False)["verdict"],
                         R.STAGE_PASSED)
        bad = synth_result("200ep", seeds=[0, 1],
                           deltas_by_proto={"P0": {"d_A_last": 0.5, "d_A_inc": 0.2, "d_F_last": 0.3},
                                            "P3": {"d_A_last": 0.4, "d_A_inc": 0.1, "d_F_last": -0.01}})
        self.assertEqual(R.evaluate_gate("200ep", bad, C.CFG, recompute_canonical=False)["verdict"],
                         R.ALGORITHM_GATE_FAILED)

    def test_prohibited_seed1_at_10ep_30ep(self):
        for stage in ("10ep", "30ep"):
            bad = synth_result(stage, seeds=[0, 1])
            self.assertEqual(R.evaluate_gate(stage, bad, C.CFG, recompute_canonical=False)["verdict"],
                             R.IDENTITY_INVALID)

    def test_b0_pairing_available_for_stage_seeds(self):
        for stage in ("10ep", "30ep", "200ep"):
            b0 = C.load_b0_reference(stage)
            for proto in ("P0", "P3"):
                for seed in R.seed_policy_for_stage(stage, C.CFG):
                    cell = b0[proto][str(seed)]
                    for m in ("A_last", "A_inc", "F_last"):
                        self.assertIn(m, cell)
                    self.assertIn("matrix", cell)

    def test_cached_two_seed_measurement_projects_seed0_only(self):
        cached = synth_result("10ep", seeds=[0, 1])
        # give seed1 different values so projection is observable
        for proto in ("P0", "P3"):
            per = cached["protocols"][proto]["per_seed"]
            per[1]["signed_deltas"] = {"d_A_last": 9.0, "d_A_inc": 9.0, "d_F_last": 9.0}
            per[1]["terminal_deltas"] = [0.9] * len(per[1]["terminal_deltas"])
            per[1]["terminal_coverage_count"] = 20
        out = V.project_cached_seeds(cached, [0])
        self.assertIsNotNone(out)
        self.assertEqual(out["seeds"], [0])
        self.assertEqual([int(x["seed"]) for x in out["protocols"]["P0"]["per_seed"]], [0])
        self.assertEqual(out["protocols"]["P0"]["mean_signed_deltas"]["d_A_last"], 0.5)
        self.assertEqual(out["protocols"]["P0"]["terminal_coverage_count"], 8)
        self.assertEqual(out["derived_from_seed_policy"]["original_seeds"], [0, 1])
        self.assertEqual(cached["seeds"], [0, 1])  # original untouched

    def test_reports_single_vs_final_caveat(self):
        r10 = synth_result("10ep")
        t10 = R.format_stage_report("t", r10, {"sha": "a" * 40})
        self.assertIn("Single-seed evidence", t10)
        self.assertNotIn("Two seeds (0, 1)", t10)
        r200 = synth_result("200ep")
        t200 = R.format_stage_report("t", r200, {"sha": "a" * 40})
        self.assertIn("Two seeds (0, 1)", t200)
        self.assertIn("broad statistical significance", t200)


class TestEvidenceBundleAndSync(unittest.TestCase):
    def _tmp_repo(self):
        base = ROOT / "autoresearch-lifecycle" / ("test_evidence_fixture_" + str(abs(hash(self.id())) % 100000))
        repo = base / "repo"
        remote = base / "remote.git"
        repo.mkdir(parents=True, exist_ok=True)
        if not (repo / ".git").is_dir():
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "test@h6.local"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "H6 Test"], cwd=repo, check=True)
        if not remote.exists():
            subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        return repo, remote

    def test_bundle_contents_and_validation(self):
        res = synth_result("200ep")
        files = E.bundle_from_result("T001", "200ep", res)
        self.assertEqual(E.validate_bundle(files), [])
        for req in ("result.json", "report.md", "manifest.json",
                    "per_seed/P0/seed0/metrics.json", "per_seed/P0/seed0/acc_tag_matrix.json",
                    "per_seed/P0/seed0/b0_acc_tag_matrix.json",
                    "per_seed/P0/seed1/metrics.json", "per_seed/P3/seed0/metrics.json",
                    "per_seed/P3/seed1/metrics.json", "mechanism_diagnostics/diag_counts.json"):
            self.assertIn(req, files)
        man = json.loads(files["manifest.json"])
        for key in ("code_sha", "code_source_manifest_sha256", "stage_config_sha256",
                    "evaluator", "frozen_base_hash", "seeds", "gate_verdict"):
            self.assertIn(key, man)
        self.assertEqual(man["seeds"], [0, 1])
        # historical 10ep bundle (C005-style) can still carry its original two-seed data
        hist = synth_result("10ep", seeds=[0, 1])
        hfiles = E.bundle_from_result("C005", "10ep", hist, meta={"historical_seed_policy": "two_seed_v2"})
        self.assertEqual(E.validate_bundle(hfiles), [])
        self.assertEqual(json.loads(hfiles["manifest.json"])["historical_seed_policy"], "two_seed_v2")

    def test_sync_and_remote_readback_with_fixture(self):
        repo, remote = self._tmp_repo()
        res = synth_result("200ep")
        rec = E.sync_stage_bundle("T001", "200ep", result=res, repo=repo,
                                  remote_url=str(remote), branch="test-evidence", verify=True)
        self.assertTrue(rec["ok"], rec)
        self.assertEqual(rec["status"], "SYNCED")
        self.assertTrue(rec["remote_verified"])
        self.assertEqual(rec["file_count"], len(rec["files"]))
        # remote branch contains the verified commit and byte-identical manifest
        out = subprocess.run(["git", "--git-dir", str(remote), "rev-parse", "refs/heads/test-evidence"],
                             stdout=subprocess.PIPE, text=True, check=True).stdout.strip()
        self.assertEqual(out, rec["remote_commit"])
        path = "research/h6_autoresearch/candidates/T001/200ep/manifest.json"
        blob = subprocess.run(["git", "--git-dir", str(remote), "show",
                               "refs/heads/test-evidence:" + path],
                              stdout=subprocess.PIPE, check=True).stdout
        self.assertEqual(E.sha256_bytes(blob), rec["files"]["manifest.json"])
        # local audit copy preserved
        self.assertTrue((repo / "autoresearch-lifecycle" / "evidence" / "T001" / "200ep" / "manifest.json").is_file())
        self.assertTrue((repo / "autoresearch-lifecycle" / "evidence" / "T001" / "200ep" / "sync_record.json").is_file())

    def test_second_stage_appends_without_overwriting_previous(self):
        repo, remote = self._tmp_repo()
        r10 = synth_result("10ep")
        r30 = synth_result("30ep")
        a = E.sync_stage_bundle("T002", "10ep", result=r10, repo=repo,
                                remote_url=str(remote), branch="test-evidence-2", verify=True)
        b = E.sync_stage_bundle("T002", "30ep", result=r30, repo=repo,
                                remote_url=str(remote), branch="test-evidence-2", verify=True)
        self.assertTrue(a["ok"] and b["ok"], (a, b))
        listing = subprocess.run(["git", "--git-dir", str(remote), "ls-tree", "-r", "--name-only",
                                  "refs/heads/test-evidence-2"], stdout=subprocess.PIPE, text=True,
                                 check=True).stdout
        self.assertIn("research/h6_autoresearch/candidates/T002/10ep/manifest.json", listing)
        self.assertIn("research/h6_autoresearch/candidates/T002/30ep/manifest.json", listing)

    def test_failure_bundle_sync_pending_keeps_local_artifacts(self):
        repo, _ = self._tmp_repo()
        bad_remote = repo.parent / "does_not_exist.git"
        rec = E.sync_stage_bundle("T003", "30ep", result=None,
                                  failure={"failure_class": "EXPERIMENT_INCOMPLETE", "reason": "worker crashed"},
                                  cand={"candidate_sha": "c" * 40, "parent_sha": "d" * 40,
                                        "gate_policy": "v2"},
                                  repo=repo, remote_url=str(bad_remote), branch="test-evidence-3", verify=True)
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["status"], "SYNC_PENDING")
        self.assertTrue(rec["error"])
        base = repo / "autoresearch-lifecycle" / "evidence" / "T003" / "30ep"
        self.assertTrue((base / "failure.json").is_file())
        self.assertTrue((base / "report.md").is_file())
        self.assertTrue((base / "manifest.json").is_file())
        self.assertEqual(json.loads((base / "sync_record.json").read_text())["status"], "SYNC_PENDING")

    def test_lifecycle_sync_pending_marker_and_retry(self):
        from unittest import mock
        state = {"current_candidate": "C900"}
        cand = {"id": "C900", "status": "stage10_running", "stage_status": "10ep_screening"}
        pending = {"ok": False, "status": "SYNC_PENDING", "error": "network", "remote_verified": False}
        okrec = {"ok": True, "status": "SYNCED", "remote_verified": True, "remote_commit": "f" * 40}
        with mock.patch.object(L, "save_state"), mock.patch.object(L, "log_event"), \
             mock.patch.object(L, "log"), mock.patch.object(L, "write_heartbeat"), \
             mock.patch.object(L.time, "sleep", lambda s: None), \
             mock.patch.object(E, "sync_stage_bundle", side_effect=[pending, okrec]):
            rec1 = L.sync_stage_evidence(state, cand, "10ep", res=synth_result("10ep"))
            self.assertFalse(rec1["ok"])
            self.assertEqual(state["evidence_archive"]["C900"]["10ep"]["status"], "SYNC_PENDING")
            rec2 = L.sync_stage_evidence_blocking(state, cand, "10ep", res=synth_result("10ep"))
            self.assertTrue(rec2["ok"])
            self.assertEqual(state["evidence_archive"]["C900"]["10ep"]["status"], "SYNCED")


if __name__ == "__main__":
    unittest.main()
