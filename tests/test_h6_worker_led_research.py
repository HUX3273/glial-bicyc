"""Worker-led Research + Controller-led Governance responsibility boundaries."""
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "autoresearch"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import lifecycle as L  # noqa: E402
import research_memory as RM  # noqa: E402


class TestWorkerLedDirectionOwnership(unittest.TestCase):
    def test_task_marks_rotation_direction_as_non_binding_clue(self):
        cand = {"id": "C800", "direction": "transport_composition", "parent_sha": "a" * 40,
                "branch": "ar/C800-10ep"}
        with mock.patch.object(L.RM, "ensure_memory"), \
                mock.patch.object(L.RM, "load_memory", return_value={}), \
                mock.patch.object(L, "_compact_candidates_for_agent", return_value=[]), \
                mock.patch.object(L, "_gate_summary_for_agent", return_value={}):
            task = L.build_candidate_task({"candidates": {}, "state_summary": {}}, cand)
        self.assertEqual(task["research_decision_authority"], "worker")
        self.assertEqual(task["suggested_direction_clue"]["binding"], False)
        self.assertIn("independently", task["suggested_direction_clue"]["note"])

    def test_worker_chosen_pivot_recorded_in_direction_and_not_mislabeled_affine_B(self):
        state = {"candidates": {"C801": {"id": "C801", "direction": "transport_composition",
                                         "parent_sha": "a" * 40, "status": "agent_waiting"}},
                 "current_candidate": "C801"}
        cand = state["candidates"]["C801"]
        out = {
            "candidate_id": "C801", "status": "IMPLEMENTATION_READY",
            "scientific_hypothesis": "cross module readout geometry hypothesis with enough length",
            "mathematical_derivation": "d" * 30, "mechanism_design": "m" * 30,
            "implementation_summary": "i" * 30, "verification_plan": "v" * 30,
            "research_notes": "r" * 30,
            "predicted_effects": {"P0": "up", "P3": "up", "long_horizon": "up"},
            "falsification_conditions": ["coverage below threshold"],
            "changed_files": ["src/approach/x.py"],
            "knowledge_contribution": {"validated_facts": [], "new_hypotheses": [],
                                       "unresolved_questions": [], "do_not_repeat": []},
            # Worker explicitly pivoted away from Controller's C clue:
            "chosen_direction": "pivot: APG-readout x LEBT coupling",
            "followed_assigned_clue": False,
        }
        fake_live = mock.Mock()
        fake_live._current = {"controller_status": "IDLE"}
        with mock.patch.object(L, "commit_candidate_changes",
                               return_value=("b" * 40, {"names": ["src/approach/x.py"],
                                                        "card": "research/h6_autoresearch/candidate_cards/C801.md",
                                                        "mechanism_evidence": {}})), \
                mock.patch.object(L, "LIVE", fake_live), \
                mock.patch.object(L, "save_state"), \
                mock.patch.object(L, "write_candidate_report"), \
                mock.patch.object(L, "log_event"), \
                mock.patch.object(L, "log"), \
                mock.patch.object(L, "live_event"), \
                mock.patch.object(L, "live_transition"), \
                mock.patch.object(L, "live_sync_candidate"), \
                mock.patch.object(L, "live_card"), \
                mock.patch.object(L.RM, "append_initial_knowledge_from_candidate", return_value={"appended": False}):
            L.apply_agent_output(state, cand, out, {"session_id": "w"}, 1, meta={})
        # History/direction now reflects Worker's real research, clue kept separately for rotation stats.
        self.assertEqual(cand["direction"], "pivot: APG-readout x LEBT coupling")
        self.assertEqual(cand["assigned_direction_clue"], "transport_composition")
        self.assertEqual(cand["direction_source"], "worker_chosen")
        self.assertFalse(cand["followed_assigned_clue"])
        d = L.direction_for(state, cand)
        self.assertEqual(d["id"], "W")
        self.assertNotEqual(d["key"], "affine_support_anchor")

    def test_rotation_clue_stats_ignore_worker_pivot_label(self):
        state = {"candidates": {
            "C1": {"direction": "pivot: X", "assigned_direction_clue": "transport_composition"},
            "C2": {"direction": "pivot: Y", "assigned_direction_clue": "transport_composition"},
            "C3": {"direction": "a_map_continuity"},
        }}
        # If direction (pivot label) were counted, transport_composition would look 0-used;
        # since assigned_direction_clue is counted (C=2, A=1, D=0), C must NOT be picked.
        chosen = L.choose_next_direction(state)
        self.assertNotEqual(chosen["key"], "transport_composition")
        self.assertEqual(chosen["key"], "lebt_basis_geometry")

    def test_direction_block_and_failure_task_explicitly_non_directive(self):
        blk = L.direction_block({"id": "C", "name": "N", "hypothesis": "H", "evidence": "E",
                                 "code_paths": "P", "falsifier": "F"})
        self.assertIn("NON-BINDING", blk)
        self.assertNotIn("every edit must serve", blk)
        cand = {"id": "C802", "postmortem_stage": "10ep", "postmortem_verdict": "ALGORITHM_GATE_FAILED",
                "stage10_summary": {}, "failure_context": "coverage P3 14/20 < 16/20"}
        with mock.patch.object(L.RM, "load_memory", return_value={}):
            pm_task = L.build_postmortem_task({"evidence_archive": {}}, cand)
        self.assertEqual(pm_task["research_decision_authority"], "worker")
        self.assertIn("controller_gate_metrics_only", pm_task["failure_observation_source"])


class TestMemoryEpistemicBoundary(unittest.TestCase):
    def test_design_notes_not_promoted_and_diagnosis_attributed_not_directive(self):
        with tempfile.TemporaryDirectory() as tmp:
            life = pathlib.Path(tmp) / "life"
            # Pre-experiment design notes must stay in archive, never core Do-not-repeat/open questions.
            RM.append_initial_knowledge_from_candidate(
                life, {"id": "C900", "candidate_sha": "a" * 40},
                {"knowledge_contribution": {
                    "validated_facts": [], "new_hypotheses": ["UNVERIFIED_THEORY_ZZZ"],
                    "unresolved_questions": ["DESIGN_OPEN_Q_ZZZ"], "do_not_repeat": ["DESIGN_BAN_ZZZ"]}})
            core1 = (life / "memory" / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
            self.assertNotIn("DESIGN_BAN_ZZZ", core1)
            self.assertNotIn("DESIGN_OPEN_Q_ZZZ", core1)
            self.assertNotIn("UNVERIFIED_THEORY_ZZZ", core1)
            arch = (life / "memory" / "knowledge_archive" / "C900.md").read_text(encoding="utf-8")
            self.assertIn("DESIGN_BAN_ZZZ", arch)

            # Postmortem appends attributed diagnosis & evidence-linked observations, never directive wording.
            RM.append_knowledge_increment(
                life, {"id": "C901", "candidate_sha": "b" * 40}, "10ep", "ALGORITHM_GATE_FAILED",
                {"analysis_summary": "Worker observes early-task forgetting dominates C901; could be geometry or noise.",
                 "validated_facts": ["P3 terminal coverage was 14/20 on seed0 in C901 run"],
                 "falsified_hypotheses": ["specific reset of K suffices for coverage"],
                 "lessons": ["measure task-age deltas before choosing mechanism"],
                 "unresolved_questions": ["is it geometry or optimizer state?"],
                 "do_not_repeat": ["do not repeat exact K reset alone without new causal observable"]})
            core2 = (life / "memory" / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
            self.assertIn("Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C901 10ep", core2)
            self.assertIn("Worker observes early-task forgetting dominates C901", core2)
            self.assertIn("Provenance:", core2)
            self.assertIn("Controller only archives/indexes", core2)
            self.assertIn("do not repeat exact K reset alone without new causal observable", core2)


if __name__ == "__main__":
    unittest.main()
