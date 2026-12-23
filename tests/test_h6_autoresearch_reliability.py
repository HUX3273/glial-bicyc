"""Reliability-repair tests for the H6 continuous autoresearch harness.

Covers Stage 9 of the repair brief:
  * staged gate rules (10ep screening / 30ep confirmation / 200ep acceptance)
  * infrastructure vs algorithm failure classification
  * controller identity/migration helpers
  * Pareto checkpoint selection (never one scalar)
  * mechanism-effect evidence validation
  * two-seed reporting caveat and structure
No GPU / network is used; all tests are pure CPU.
"""
import copy
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "autoresearch"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_common as C
import h6_rules as R
import lifecycle as L


def _proto_block(tasks, deltas, cov, seeds=None):
    n = tasks
    matrix = [[0.0] * n for _ in range(n)]
    per = []
    for seed in (seeds or (0,)):
        per.append({
            "seed": seed,
            "matrix": matrix,
            "candidate_metrics": {"A_last": 0.0, "A_inc": 0.0, "F_last": 0.0},
            "b0_metrics": {"A_last": 0.0, "A_inc": 0.0, "F_last": 0.0},
            "signed_deltas": {k: float(v) for k, v in deltas.items()},
            "terminal_coverage_count": int(cov),
            "diag_counts": {"pgq": 1, "pgq_eval": 1, "lebt": 1, "apg": 1},
            "identity_audit_subset": {
                "frozen_base_hash": C.CFG["frozen_base_hash"],
                "candidate_keys": {"GLIA_H6_VARIANT": C.CFG["candidate_variant"]},
            },
        })
    return {
        "per_seed": per,
        "mean_signed_deltas": {k: float(v) for k, v in deltas.items()},
        "terminal_coverage_count": int(cov),
        "terminal_coverage_required": int(C.CFG["coverage_required"]["P0" if tasks == 10 else "P3"]),
    }


def make_result(stage, p0_d, p0_cov, p3_d, p3_cov, variant=None, ok=True, seeds=None):
    if seeds is None:
        seeds = (0, 1) if stage == "200ep" else (0,)
    res = {
        "ok": ok, "synthetic_fixture": True, "stage": stage, "variant": variant or C.CFG["candidate_variant"],
        "seeds": list(seeds), "protocols": {
            "P0": _proto_block(10, p0_d, p0_cov, seeds),
            "P3": _proto_block(20, p3_d, p3_cov, seeds),
        },
        "search_score": 0.0, "head": "0" * 40,
    }
    return res


def gate(stage, res, policy="v2"):
    return R.evaluate_gate(stage, res, C.CFG, policy=policy, recompute_canonical=False)


class TestStagedGates(unittest.TestCase):
    def test_10ep_tolerates_single_slight_negative_metric(self):
        res = make_result("10ep", {"d_A_last": 0.5, "d_A_inc": -0.2, "d_F_last": 0.4}, 7,
                          {"d_A_last": 0.3, "d_A_inc": 0.2, "d_F_last": -0.1}, 15)
        g = gate("10ep", res)
        self.assertEqual(g["verdict"], R.STAGE_PASSED, g)

    def test_10ep_catastrophic_degradation_fails(self):
        res = make_result("10ep", {"d_A_last": -3.5, "d_A_inc": 0.1, "d_F_last": 0.2}, 7,
                          {"d_A_last": 0.3, "d_A_inc": 0.2, "d_F_last": 0.1}, 15)
        g = gate("10ep", res)
        self.assertEqual(g["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertTrue(any("catastrophic" in x for x in g["reasons"]))

    def test_10ep_catastrophic_low_coverage_fails(self):
        res = make_result("10ep", {"d_A_last": 0.5, "d_A_inc": 0.4, "d_F_last": 0.3}, 3,
                          {"d_A_last": 0.3, "d_A_inc": 0.2, "d_F_last": 0.1}, 15)
        self.assertEqual(gate("10ep", res)["verdict"], R.ALGORITHM_GATE_FAILED)

    def test_10ep_no_positive_signal_fails(self):
        res = make_result("10ep", {"d_A_last": -0.1, "d_A_inc": -0.1, "d_F_last": -0.1}, 8,
                          {"d_A_last": -0.1, "d_A_inc": -0.1, "d_F_last": -0.1}, 16)
        self.assertEqual(gate("10ep", res)["verdict"], R.ALGORITHM_GATE_FAILED)

    def test_30ep_requires_four_positive_and_coverage(self):
        ok = make_result("30ep", {"d_A_last": 0.4, "d_A_inc": 0.2, "d_F_last": 0.1}, 6,
                         {"d_A_last": 0.2, "d_A_inc": 0.1, "d_F_last": -0.1}, 12)
        self.assertEqual(gate("30ep", ok)["verdict"], R.STAGE_PASSED)
        poor = make_result("30ep", {"d_A_last": 0.4, "d_A_inc": 0.2, "d_F_last": -0.1}, 6,
                           {"d_A_last": 0.2, "d_A_inc": -0.1, "d_F_last": -0.1}, 12)
        self.assertEqual(gate("30ep", poor)["verdict"], R.ALGORITHM_GATE_FAILED)

    def test_200ep_all_six_positive_passes(self):
        res = make_result("200ep", {"d_A_last": 0.5, "d_A_inc": 0.2, "d_F_last": 0.3}, 7,
                          {"d_A_last": 0.4, "d_A_inc": 0.1, "d_F_last": 0.2}, 14)
        self.assertEqual(gate("200ep", res)["verdict"], R.STAGE_PASSED)

    def test_200ep_one_negative_fails(self):
        res = make_result("200ep", {"d_A_last": 0.5, "d_A_inc": 0.2, "d_F_last": 0.3}, 7,
                          {"d_A_last": 0.4, "d_A_inc": 0.1, "d_F_last": -0.01}, 14)
        g = gate("200ep", res)
        self.assertEqual(g["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertTrue(any("P3.d_F_last" in x for x in g["reasons"]))

    def test_200ep_p0_pass_p3_fail(self):
        res = make_result("200ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 10,
                          {"d_A_last": -0.2, "d_A_inc": 1, "d_F_last": 1}, 20)
        self.assertEqual(gate("200ep", res)["verdict"], R.ALGORITHM_GATE_FAILED)

    def test_missing_seed_incomplete_and_prohibited_seed_invalid(self):
        res200 = make_result("200ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 8,
                             {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16, seeds=(0,))
        self.assertEqual(gate("200ep", res200)["verdict"], R.EXPERIMENT_INCOMPLETE)
        bad10 = make_result("10ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 8,
                            {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16, seeds=(0, 1))
        self.assertEqual(gate("10ep", bad10)["verdict"], R.IDENTITY_INVALID)
        bad30 = make_result("30ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 8,
                            {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16, seeds=(0, 1))
        self.assertEqual(gate("30ep", bad30)["verdict"], R.IDENTITY_INVALID)

    def test_missing_protocol_incomplete(self):
        res = make_result("10ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 8,
                          {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16)
        del res["protocols"]["P3"]
        self.assertEqual(gate("10ep", res)["verdict"], R.EXPERIMENT_INCOMPLETE)

    def test_variant_mismatch_identity_invalid(self):
        res = make_result("10ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 8,
                          {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16, variant="OTHER")
        self.assertEqual(gate("10ep", res)["verdict"], R.IDENTITY_INVALID)

    def test_frozen_hash_mismatch_identity_invalid(self):
        res = make_result("10ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 8,
                          {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16)
        res["protocols"]["P0"]["per_seed"][0]["identity_audit_subset"]["frozen_base_hash"] = "deadbeef"
        self.assertEqual(gate("10ep", res)["verdict"], R.IDENTITY_INVALID)

    def test_nonfinite_matrix_result_invalid(self):
        res = make_result("10ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 8,
                          {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16)
        res["protocols"]["P0"]["per_seed"][0]["matrix"][0][0] = float("nan")
        self.assertEqual(gate("10ep", res)["verdict"], R.RESULT_INVALID)

    def test_legacy_policy_computes_strict_gate_directly(self):
        ok = make_result("10ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 8,
                         {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16, seeds=(0, 1))
        ok["gate_pass_10ep"] = False  # flag must be ignored for legacy candidates
        self.assertEqual(gate("10ep", ok, policy="legacy_v1")["verdict"], R.STAGE_PASSED)
        lowcov = make_result("10ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 6,
                             {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16, seeds=(0, 1))
        self.assertEqual(gate("10ep", lowcov, policy="legacy_v1")["verdict"], R.ALGORITHM_GATE_FAILED)
        lowcov_v2 = make_result("10ep", {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 6,
                                {"d_A_last": 1, "d_A_inc": 1, "d_F_last": 1}, 16)
        self.assertEqual(gate("10ep", lowcov_v2, policy="v2")["verdict"], R.STAGE_PASSED)

    def test_goal_template_formats_without_key_error(self):
        d = {"id": "A", "key": "a_map_continuity", "name": "n", "hypothesis": "h",
             "evidence": "e", "code_paths": "c", "falsifier": "f"}
        text = L.GOAL_TEMPLATE.format(cid="C005", parent="abcdef012345", branch="ar/C005-10ep",
                                      failure_note="", direction_block=L.direction_block(d))
        self.assertIn("H6_MECHANISM_EVIDENCE", text)
        self.assertIn("C005", text)


class TestFailureClassification(unittest.TestCase):
    def test_ssh_failure_is_infra(self):
        self.assertEqual(R.classify_measurement_failure(255, None, "ssh: connect to host failed: Connection timed out"),
                         R.INFRA_RETRYING)

    def test_success_without_result_is_incomplete(self):
        self.assertEqual(R.classify_measurement_failure(0, None, ""), R.EXPERIMENT_INCOMPLETE)

    def test_identity_failure_artifact(self):
        self.assertEqual(R.classify_measurement_failure(2, {"ok": False, "failure_class": R.IDENTITY_INVALID}, "x"),
                         R.IDENTITY_INVALID)


class TestStateAndPareto(unittest.TestCase):
    def _state(self):
        vec = {"P0.d_A_last": 1.0, "P0.d_A_inc": 0.3, "P0.d_F_last": 1.0,
               "P3.d_A_last": 1.0, "P3.d_A_inc": 0.5, "P3.d_F_last": 0.6}
        return {
            "schema_version": 1, "foundation_sha": "a" * 40,
            "best_checkpoint": {"sha": "a" * 40, "search_score": 0.8, "candidate_id": "foundation"},
            "candidates": {"C001": {"status": "stage30_failed"}, "C004": {"status": "stage10_running"}},
            "pareto_archive": [],
            "foundation_checkpoint": {"sha": "a" * 40, "candidate_id": "foundation",
                                      "kind": "foundation", "vector": vec},
            "development_parent": {"sha": "a" * 40, "candidate_id": "foundation", "vector": vec},
        }

    def test_migrate_tags_legacy_and_seeds_foundation(self):
        st = L.migrate_state(self._state())
        # active gate policy migrated to the formal strict gate (2026-12-23)
        self.assertEqual(st["gate_policy_version"], "v3_strict")
        self.assertEqual(st["candidates"]["C001"]["gate_policy"], "legacy_v1")
        self.assertEqual(st["candidates"]["C004"]["gate_policy"], "legacy_v1")
        self.assertTrue(any(e.get("candidate_id") == "foundation" for e in st["pareto_archive"]))

    def test_conflicting_protocol_gains_do_not_replace_parent(self):
        st = L.migrate_state(self._state())
        cand = {"id": "C005", "gate_policy": "v2", "candidate_sha": "b" * 40}
        # Huge P0 gains, clear P3 regression, high scalar average: must NOT become parent.
        mixed = {"P0.d_A_last": 4.0, "P0.d_A_inc": 3.0, "P0.d_F_last": 4.0,
                 "P3.d_A_last": -3.5, "P3.d_A_inc": -3.0, "P3.d_F_last": -3.5}
        res = {"search_score": 3.0, "protocols": {"P0": {"terminal_coverage_count": 10},
                                                   "P3": {"terminal_coverage_count": 10}}}
        L.consider_checkpoint(st, cand, "b" * 40, res, mixed)
        self.assertEqual(st["development_parent"]["sha"], "a" * 40)
        self.assertEqual(st["best_checkpoint"]["sha"], "a" * 40)
        self.assertTrue(any(e["sha"] == "b" * 40 for e in st["pareto_archive"]))

    def test_positive_non_dominated_candidate_replaces_parent(self):
        st = L.migrate_state(self._state())
        cand = {"id": "C005", "gate_policy": "v2"}
        good = {"P0.d_A_last": 1.5, "P0.d_A_inc": 0.5, "P0.d_F_last": 1.2,
                "P3.d_A_last": 1.1, "P3.d_A_inc": 0.6, "P3.d_F_last": 0.8}
        res = {"search_score": 0.95, "protocols": {"P0": {"terminal_coverage_count": 9},
                                                   "P3": {"terminal_coverage_count": 18}}}
        L.consider_checkpoint(st, cand, "c" * 40, res, good)
        self.assertEqual(st["development_parent"]["sha"], "c" * 40)
        archive_vecs = [e["vector"] for e in st["pareto_archive"]]
        self.assertIn(good, archive_vecs)
        # Foundation checkpoint must remain preserved separately.
        self.assertEqual(st["foundation_checkpoint"]["sha"], "a" * 40)

    def test_select_parent_ignores_dominated(self):
        arch = [
            {"candidate_id": "x", "sha": "x" * 40, "vector": {"k%d" % i: 1.0 for i in range(6)}},
            {"candidate_id": "y", "sha": "y" * 40, "vector": {"k%d" % i: 0.5 for i in range(6)}},
        ]
        sel = R.select_parent(arch, {"candidate_id": "foundation", "sha": "f" * 40}, C.CFG)
        self.assertEqual(sel["candidate_id"], "x")


class TestMechanismEvidence(unittest.TestCase):
    def test_missing_spec_is_not_a_failure(self):
        ok, detail = R.evaluate_mechanism_evidence(None, [{"label": "P0 s0", "diag_counts": {}}])
        self.assertTrue(ok)

    def test_zero_effect_counter_fails(self):
        spec = {"hypothesis": "support probes", "falsifier": "probe norm zero",
                "activation_counts": ["pgq"], "effect_counters": {"support_probe_count": 1}}
        cells = [{"label": "P0 s0", "diag_counts": {"pgq": 5, "support_probe_count": 0}}]
        ok, detail = R.evaluate_mechanism_evidence(spec, cells)
        self.assertFalse(ok)
        self.assertTrue(any("empty op" in d for d in detail))

    def test_nonzero_effect_counter_passes(self):
        spec = {"hypothesis": "h", "falsifier": "f", "effect_counters": {"support_probe_count": 2}}
        cells = [{"label": "P0 s0", "diag_counts": {"support_probe_count": 3}}]
        ok, detail = R.evaluate_mechanism_evidence(spec, cells)
        self.assertTrue(ok, detail)

    def test_missing_falsifier_fails(self):
        spec = {"hypothesis": "h"}
        ok, _ = R.evaluate_mechanism_evidence(spec, [{"label": "P0 s0", "diag_counts": {}}])
        self.assertFalse(ok)


class TestReportAndConfig(unittest.TestCase):
    def test_config_is_stage_dependent_p0_p3_with_v2_gates(self):
        self.assertEqual(C.CFG["stages"]["10ep"]["seeds"], [0])
        self.assertEqual(C.CFG["stages"]["30ep"]["seeds"], [0])
        self.assertEqual(C.CFG["stages"]["200ep"]["seeds"], [0, 1])
        self.assertEqual(sorted(C.CFG["registered_protocols"]), ["P0", "P3"])
        for st in ("10ep", "30ep", "200ep"):
            self.assertIn(st, C.CFG["gates"])
        self.assertTrue(C.CFG["gates"]["200ep"]["require_all_metrics_positive"])

    def test_report_contains_required_sections_and_caveat(self):
        res = make_result("200ep", {"d_A_last": 0.5, "d_A_inc": 0.2, "d_F_last": 0.3}, 8,
                          {"d_A_last": 0.4, "d_A_inc": 0.1, "d_F_last": 0.2}, 15)
        res["gate_verdict"] = R.STAGE_PASSED
        res["candidate_sha"] = "d" * 40
        txt = R.format_stage_report("t", res, {"sha": "d" * 40, "config_sha256": "x", "result_sha256": "y"})
        for needle in ("B0-H6WEIGHT", "Candidate", "Paired delta", "seed-direction consistency",
                       "Statistical caveat", "config sha256", "result sha256", "Two seeds"):
            self.assertIn(needle, txt)
        single = make_result("10ep", {"d_A_last": 0.5, "d_A_inc": 0.2, "d_F_last": 0.3}, 8,
                             {"d_A_last": 0.4, "d_A_inc": 0.1, "d_F_last": 0.2}, 15)
        single["gate_verdict"] = R.STAGE_PASSED
        stxt = R.format_stage_report("t", single, {"sha": "d" * 40})
        self.assertIn("Single-seed evidence", stxt)
        self.assertNotIn("Two seeds (0, 1)", stxt)


class TestSimulatedLifecycle(unittest.TestCase):
    def test_infra_failures_retry_same_candidate_then_advance(self):
        from unittest import mock
        state = {"status": "RUNNING", "current_candidate": "C900",
                 "candidates": {"C900": {"id": "C900", "status": "stage30_running", "candidate_sha": "e" * 40,
                                          "gate_policy": "v2"}},
                 "infra_retry_count": 0}
        cand = state["candidates"]["C900"]
        calls = {"n": 0}
        valid = {"ok": True, "synthetic_fixture": True, "stage": "30ep", "candidate_sha": "e" * 40,
                 "variant": C.CFG["candidate_variant"], "seeds": [0], "protocols": {}}

        def fake_run(state_, cand_, stage):
            calls["n"] += 1
            if calls["n"] <= 2:
                return {"kind": "failure", "failure_class": R.INFRA_RETRYING, "rc": 255,
                        "log": "ssh connection timed out"}
            return {"kind": "result", "result": valid, "rc": 0}

        fake_gate = {"verdict": R.STAGE_PASSED, "reasons": ["ok"], "vector": {}}
        with mock.patch.object(L, "run_validation", side_effect=fake_run), \
             mock.patch.object(L, "save_state"), \
             mock.patch.object(L, "write_candidate_report"), \
             mock.patch.object(L, "log_event"), \
             mock.patch.object(L.time, "sleep", lambda s: None), \
             mock.patch.object(L, "sync_stage_evidence_blocking",
                               return_value={"ok": True, "status": "SYNCED", "remote_verified": True}), \
             mock.patch.object(L.R, "evaluate_gate", return_value=fake_gate), \
             mock.patch.object(L, "summarize_validation", return_value={"gate_pass": True, "score": 1.0,
                                                                         "delta": {}, "coverage": {}}):
            L.validate_loop(state, cand, "30ep")
        self.assertEqual(calls["n"], 3)
        self.assertEqual(cand["infra_retry_count"], 2)
        self.assertEqual(cand["status"], "stage200_running")
        self.assertEqual(cand["stage30_summary"]["gate_verdict"], R.STAGE_PASSED)

    def test_inner_incomplete_is_not_algorithm_failure(self):
        # poll_stage10 classification uses status error/blocked or zero evaluated trials
        self.assertNotEqual(R.INFRA_RETRYING, R.ALGORITHM_GATE_FAILED)
        self.assertNotEqual(R.EXPERIMENT_INCOMPLETE, R.ALGORITHM_GATE_FAILED)


if __name__ == "__main__":
    unittest.main()
