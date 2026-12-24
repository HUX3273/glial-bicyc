"""ENM-2 reliability regression tests: atomic claims, leases, attempts, Gate chain."""
import concurrent.futures
import json
import pathlib
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "autoresearch"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402
import session_agent as SA  # noqa: E402
import remote_runner as RR  # noqa: E402


def _candidate_output(cid):
    return {
        "candidate_id": cid, "status": "IMPLEMENTATION_READY",
        "scientific_hypothesis": "A coherent hypothesis long enough for validation.",
        "mathematical_derivation": "A derivation with sufficient content for validation.",
        "mechanism_design": "A concrete mechanism design description.",
        "predicted_effects": {"P0": "improve", "P3": "improve", "long_horizon": "stable"},
        "falsification_conditions": ["No positive signal."],
        "implementation_summary": "Implemented the mechanism in the candidate branch.",
        "changed_files": ["src/approach/example.py"],
        "verification_plan": "Run the registered 10ep screen.",
        "knowledge_contribution": {"validated_facts": ["fact"], "new_hypotheses": ["hyp"],
                                   "unresolved_questions": ["q"], "do_not_repeat": ["x"]},
        "research_notes": "Reliability fixture.",
    }


class TestTaskLeaseSafety(unittest.TestCase):
    def setUp(self):
        self._saved_infra = dict(C.CFG.get("infra_policy") or {})
        C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False
        self.tmp = tempfile.TemporaryDirectory()
        self.life = pathlib.Path(self.tmp.name) / "lifecycle"

    def tearDown(self):
        C.CFG["infra_policy"] = self._saved_infra
        self.tmp.cleanup()

    def test_concurrent_claims_only_one_wins(self):
        rec = SA.write_task(self.life, {"kind": "candidate"}, kind="candidate",
                            candidate_id="C900", attempt=1)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda i: SA.claim_task(self.life, task_id=rec["task_id"],
                                        agent_session_id="agent-%d" % i), range(2)))
        winners = [r for r in results if r]
        self.assertEqual(len(winners), 1)
        self.assertTrue(winners[0]["claim_token"])
        self.assertEqual(SA.list_pending(self.life), [])

    def test_renew_blocks_reclaim_and_long_task_not_stale(self):
        rec = SA.write_task(self.life, {"kind": "candidate"}, kind="candidate",
                            candidate_id="C901", attempt=1, ttl=1)
        claim = SA.claim_task(self.life, task_id=rec["task_id"], agent_session_id="agent-A")
        token = claim["claim_token"]
        self.assertTrue(SA.renew_lease(self.life, rec["task_id"], token, extend_seconds=7200))
        # one hour later: still leased because the Agent renewed
        self.assertEqual(SA.reclaim_stale(self.life, now=time.time() + 3600), [])
        ok, errs = SA.submit_output(self.life, rec["task_id"], _candidate_output("C901"), claim_token=token)
        self.assertTrue(ok, errs)

    def test_expired_claim_reclaim_invalidates_old_token(self):
        rec = SA.write_task(self.life, {"kind": "candidate"}, kind="candidate",
                            candidate_id="C902", attempt=1, ttl=1)
        claim = SA.claim_task(self.life, task_id=rec["task_id"], agent_session_id="agent-A")
        old_token = claim["claim_token"]
        self.assertIn(rec["task_id"], SA.reclaim_stale(self.life, now=time.time() + 10))
        ok, errs = SA.submit_output(self.life, rec["task_id"], _candidate_output("C902"), claim_token=old_token)
        self.assertFalse(ok)
        self.assertTrue(any("token" in e or "claimed" in e for e in errs))
        fresh = SA.claim_task(self.life, task_id=rec["task_id"], agent_session_id="agent-B")
        self.assertIsNotNone(fresh)
        self.assertNotEqual(fresh["claim_token"], old_token)
        ok, errs = SA.submit_output(self.life, rec["task_id"], _candidate_output("C902"),
                                    claim_token=fresh["claim_token"])
        self.assertTrue(ok, errs)

    def test_concurrent_submit_and_no_overwrite(self):
        rec = SA.write_task(self.life, {"kind": "candidate"}, kind="candidate",
                            candidate_id="C903", attempt=1)
        claim = SA.claim_task(self.life, task_id=rec["task_id"], agent_session_id="agent-A")
        token = claim["claim_token"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda _: SA.submit_output(self.life, rec["task_id"], _candidate_output("C903"),
                                           claim_token=token), range(2)))
        self.assertEqual(sum(1 for ok, _ in results if ok), 1)
        ok, errs = SA.submit_output(self.life, rec["task_id"], _candidate_output("C903"), claim_token=token)
        self.assertFalse(ok)
        self.assertTrue(errs)
        self.assertEqual(len(list(SA.tasks_dir(self.life).glob("*.output.json"))), 1)


class TestAttemptRecovery(unittest.TestCase):
    def test_attempt_numbering_ignores_logs_and_uses_max_directory(self):
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            (d / "attempt1").mkdir()
            (d / "attempt1.log").write_text("x", encoding="utf-8")
            (d / "attempt2").mkdir()
            (d / "attempt2.log").write_text("x", encoding="utf-8")
            (d / "attempt9.tmp").write_text("x", encoding="utf-8")
            self.assertEqual(RR.next_attempt_number(str(d), 12), 3)
            (d / "attempt7").mkdir()
            self.assertEqual(RR.next_attempt_number(str(d), 12), 8)
            self.assertEqual(RR.next_attempt_number(str(d), 5), 5)


class TestGateDeltaChain(unittest.TestCase):
    def test_tampered_mean_delta_is_rejected(self):
        ref = R._b0_reference("10ep")
        protocols = {}
        for proto in R.PROTOCOLS:
            matrix = ref[proto]["0"]["matrix"]
            cm = C.official_metrics(matrix, C.protocol_class_counts(proto))
            protocols[proto] = {
                "seeds": [0],
                "per_seed": [{
                    "seed": 0, "matrix": matrix,
                    "candidate_metrics": {m: float(cm[m]) for m in ("A_last", "A_inc", "F_last")},
                    "b0_metrics": {m: float(cm[m]) for m in ("A_last", "A_inc", "F_last")},
                    "signed_deltas": {d: 0.0 for d in R.DELTA_KEYS},
                    # matrix == matched B0 matrix -> every final task accuracy
                    # ties B0 (>= counts as covered per strict coverage definition)
                    "terminal_coverage_count": len(matrix),
                    "identity_audit_subset": {
                        "frozen_base_hash": C.CFG["frozen_base_hash"],
                        "candidate_keys": {"GLIA_H6_VARIANT": C.CFG["candidate_variant"]},
                    },
                }],
                "mean_signed_deltas": {d: 0.0 for d in R.DELTA_KEYS},
                "terminal_coverage_count": len(matrix),
            }
        result = {"ok": True, "stage": "10ep", "variant": C.CFG["candidate_variant"],
                  "seeds": [0], "protocols": protocols}
        good = R.evaluate_gate("10ep", result, C.CFG)
        self.assertNotIn(good["verdict"], (R.RESULT_INVALID, R.IDENTITY_INVALID))
        protocols["P0"]["mean_signed_deltas"]["d_A_last"] = 1.0
        bad = R.evaluate_gate("10ep", result, C.CFG)
        self.assertEqual(bad["verdict"], R.RESULT_INVALID)
        self.assertTrue(any("recomputed matrix chain" in r for r in bad["reasons"]))


if __name__ == "__main__":
    unittest.main()
