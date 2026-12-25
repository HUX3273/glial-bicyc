#!/usr/bin/env python3
"""Cross-window research continuity regression tests (frontier, snapshots, freshness, intents).

Hermetic: uses temporary lifecycle directories (no production queue/state touched).
"""
import copy
import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import research_memory as RM  # noqa: E402
import session_agent as SA  # noqa: E402


def _state_with_candidates():
    return {
        "candidates": {
            "C039": {
                "status": "stage10_failed", "candidate_sha": "a" * 40,
                "hypothesis": "scalar gain inflation on P3",
                "mechanism_design": "multiply readout by scalar",
                "failure_reason": "coverage P3 15/20 < 16/20",
                "postmortem": {
                    "falsified_hypotheses": ["uniform scalar gain inflation"],
                    "do_not_repeat": ["renamed scalar gain with different coefficient"],
                    "unresolved_questions": ["why does P3 terminal coverage saturate?"],
                    "new_hypotheses": ["state-dependent modulation"],
                },
            },
            "C040": {
                "status": "stage10_failed", "candidate_sha": "b" * 40,
                "mechanism_fingerprint": {
                    "failure_source": "P0/P3 terminal coverage shortfall",
                    "core_hypothesis": "state-gated readout improves coverage",
                    "intervened_mechanism": "H6 read gate modulated by running error",
                    "key_math_change": "gate = sigmoid(-k * err_ema)",
                    "expected_path": "higher terminal coverage on both protocols",
                    "falsifying_prediction": "no coverage gain on seed0",
                    "verification_result": "10ep gate failed",
                },
                "stage10_summary": {"gate_verdict": "ALGORITHM_GATE_FAILED"},
            },
            "C041": {
                "status": "agent_running", "candidate_sha": None,
                "hypothesis": "cross-protocol invariant regularizer",
                "mechanism_design": "penalize protocol-specific state drift",
            },
        }
    }


class TestResearchFrontier(unittest.TestCase):

    def test_frontier_deterministic_bounded_and_covers_fingerprint_fields(self):
        st = _state_with_candidates()
        a = RM.render_research_frontier_markdown(st)
        b = RM.render_research_frontier_markdown(copy.deepcopy(st))
        self.assertEqual(a, b)
        self.assertLessEqual(len(a), RM.FRONTIER_BUDGET + 200)
        self.assertIn(RM._FRONTIER_BEGIN, a)
        self.assertIn(RM._FRONTIER_END, a)
        self.assertIn("CURRENT_RESEARCH_FRONTIER", a)
        self.assertIn("state-gated readout", a)
        self.assertIn("uniform scalar gain inflation", a)
        self.assertIn("why does P3 terminal coverage saturate?", a)
        self.assertIn("C041", a)

    def test_insert_or_replace_is_idempotent_and_preserves_content(self):
        body = "# H6 Research Knowledge\n\n## Verified findings\n- fact A\n"
        f = RM.render_research_frontier_markdown(_state_with_candidates())
        once = RM.insert_or_replace_frontier_block(body, f)
        twice = RM.insert_or_replace_frontier_block(once, f)
        self.assertEqual(once, twice)
        self.assertIn("- fact A", once)
        self.assertEqual(RM.extract_frontier_block(once), f)
        # Replacing with a different frontier keeps exactly one block.
        f2 = RM.render_research_frontier_markdown({"candidates": {}})
        thrice = RM.insert_or_replace_frontier_block(once, f2)
        self.assertEqual(thrice.count(RM._FRONTIER_BEGIN), 1)
        self.assertIn("- fact A", thrice)

    def test_curated_rerender_preserves_frontier_and_snapshot_bundles_fingerprints(self):
        with tempfile.TemporaryDirectory() as td:
            life = pathlib.Path(td)
            st = _state_with_candidates()
            ms = RM.write_memory_snapshot(str(life), state=st)
            kp = life / "memory" / "RESEARCH_KNOWLEDGE.md"
            text = kp.read_text(encoding="utf-8")
            self.assertEqual(RM.extract_frontier_block(text), RM.render_research_frontier_markdown(st))
            fp_file = pathlib.Path(ms["mechanism_fingerprints_path"])
            self.assertTrue(fp_file.is_file())
            fps = json.loads(fp_file.read_text(encoding="utf-8"))
            self.assertEqual(set(fps), set(st["candidates"]))
            self.assertEqual(fps["C040"]["core_hypothesis"], "state-gated readout improves coverage")
            self.assertEqual(fps["C039"]["failure_source"], "coverage P3 15/20 < 16/20")
            manifest = json.loads(pathlib.Path(ms["manifest_path"]).read_text(encoding="utf-8"))
            self.assertEqual(manifest["frontier_sha256"], ms["frontier_sha256"])
            self.assertIn("mechanism_fingerprints.json", manifest["files"])
            # Re-render curated knowledge WITHOUT state must preserve the frontier.
            store = RM._load_curated_store(str(life))
            RM._write_curated_knowledge(str(life), store)
            self.assertEqual(RM.extract_frontier_block(kp.read_text(encoding="utf-8")),
                             RM.render_research_frontier_markdown(st))
            # Re-render WITH state refreshes the frontier deterministically.
            st["candidates"]["C042"] = {"status": "agent_waiting", "hypothesis": "new path"}
            RM._write_curated_knowledge(str(life), store, state_candidates=st["candidates"])
            self.assertIn("C042", RM.extract_frontier_block(kp.read_text(encoding="utf-8")))

    def test_pending_refresh_is_atomic_and_never_touches_claimed(self):
        with tempfile.TemporaryDirectory() as td:
            life = pathlib.Path(td)
            st = _state_with_candidates()
            ms = RM.write_memory_snapshot(str(life), state=st)
            p_pending = {"task_id": "evolve_P_01_aaaaaaaa", "status": "pending",
                         "generation": 3, "task": {"kind": "evolve", "algorithm_count": 2}}
            p_claimed = {"task_id": "evolve_C_01_bbbbbbbb", "status": "claimed",
                         "generation": 5, "claim_token": "tok123",
                         "lease_expires_epoch": 9999999999, "heartbeat_count": 2,
                         "task": {"memory_snapshot_id": "ms_old", "frontier_sha256": "old"}}
            SA._atomic_write(SA._task_path(str(life), p_pending["task_id"]), p_pending)
            SA._atomic_write(SA._task_path(str(life), p_claimed["task_id"]), p_claimed)
            patch = {"memory_snapshot_id": ms["snapshot_id"],
                     "memory_hashes": ms["memory_hashes"],
                     "frontier_sha256": ms["frontier_sha256"],
                     "research_frontier": RM.extract_frontier_block(
                         (life / "memory" / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")),
                     "status": "claimed", "generation": 99, "claim_token": "HACK"}
            refreshed = SA.refresh_pending_task_context(str(life), context_builder=lambda _r: patch)
            self.assertEqual(refreshed, [p_pending["task_id"]])
            after_p = SA.read_task(str(life), p_pending["task_id"])
            after_c = SA.read_task(str(life), p_claimed["task_id"])
            self.assertEqual(after_p["status"], "pending")
            self.assertEqual(after_p["generation"], 3)
            self.assertEqual(after_p["task"]["memory_snapshot_id"], ms["snapshot_id"])
            self.assertEqual(after_c, p_claimed)
            # Claim-time freshness: matches snapshot right after writing, stale after frontier changes.
            fresh = SA._claim_memory_freshness(str(life), after_p)
            self.assertFalse(fresh["stale"], fresh)
            st["candidates"]["C043"] = {"status": "agent_waiting", "hypothesis": "later result"}
            RM.write_memory_snapshot(str(life), state=st)
            stale = SA._claim_memory_freshness(str(life), after_p)
            self.assertTrue(stale["stale"])
            self.assertIn("CURRENT_RESEARCH_FRONTIER", stale["stale_reason"])

    def test_mechanism_fingerprint_synthesis(self):
        fp = RM.extract_candidate_fingerprint({
            "failure_source": "P0 coverage", "scientific_hypothesis": "H",
            "mechanism_design": "M", "mathematical_derivation": "D",
            "falsification_conditions": "F",
        })
        self.assertEqual(set(fp), set(RM._FP_KEYS))
        self.assertEqual(fp["failure_source"], "P0 coverage")
        self.assertEqual(fp["core_hypothesis"], "H")
        self.assertEqual(fp["key_math_change"], "D")
        self.assertEqual(fp["falsifying_prediction"], "F")


if __name__ == "__main__":
    unittest.main()
