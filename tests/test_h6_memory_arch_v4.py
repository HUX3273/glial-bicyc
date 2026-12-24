"""Memory architecture v4: bounded curated core + lossless per-candidate archives,
direction briefs, full-hash snapshots with core hashes, and Layer-2 task refs."""
import hashlib
import json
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
import native_agent as NA  # noqa: E402
import research_memory as RM  # noqa: E402


def _make_legacy_knowledge(n_cands=25):
    parts = [
        "# H6 Research Knowledge (accumulated, append-only increments)\n",
        "## Baseline knowledge (from frozen historical candidates C001-C005)\n",
        "### Verified experimental facts (historical policies, do not relabel)\n",
        "- C005 momentum carry improved 10ep but failed 30ep coverage.\n",
        "### Do not repeat\n",
        "- Do not repeat plain affine anchor re-parameterization.\n",
        "## Research Brain historical synthesis (R338-R376)\n",
        "- R371 SGCP lowered forgetting while hurting 200ep A_last.\n",
    ]
    expected_blocks = {}
    for i in range(1, n_cands + 1):
        cid = "C%03d" % i
        block = (
            "<!-- H6_KNOWLEDGE_INCREMENT candidate=%s stage=10ep verdict=ALGORITHM_GATE_FAILED sha=abc123 -->"
            "\n## %s — 10ep: ALGORITHM_GATE_FAILED\n\n**Analysis summary:** summary %s %s\n\n"
            "### Lessons\n  - unique_lesson_%s %s\n"
            "### Validated facts / experimental observations\n  - unique_fact_%s\n"
        ) % (cid, cid, cid, ("payload" + str(i)) * 600, cid, ("detail" + str(i)) * 120, cid)
        expected_blocks[cid] = block
        parts.append(block)
        if i % 2 == 0:
            parts.append(
                "<!-- H6_KNOWLEDGE_DESIGN candidate=%s sha=abc123 -->\n"
                "## %s design\n### New hypotheses (unvalidated)\n  - UNVALIDATED_HYP_%s secret hypothesis token\n"
                % (cid, cid, cid))
    return "\n".join(parts), expected_blocks


class TestMemoryArchitectureV4(unittest.TestCase):
    def _mk_life(self, tmp):
        life = pathlib.Path(tmp) / "life"
        life.mkdir(parents=True, exist_ok=True)
        return life

    def test_legacy_migration_is_lossless_and_core_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            life = self._mk_life(tmp)
            mdir = life / "memory"
            mdir.mkdir(parents=True)
            big, blocks = _make_legacy_knowledge(25)
            self.assertGreater(len(big), 150000)
            (mdir / "RESEARCH_KNOWLEDGE.md").write_text(big, encoding="utf-8")

            state = {"candidates": {"C%03d" % i: {"id": "C%03d" % i, "status": "stage10_failed"} for i in range(1, 26)}}
            info = RM.ensure_knowledge_architecture(life, state=state, repo_root=str(ROOT))
            self.assertTrue(info["migrated"])
            core = (mdir / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
            self.assertLessEqual(len(core), RM.CORE_KNOWLEDGE_BUDGET)
            for heading in ("## Current scientific bottleneck", "## Verified findings",
                            "## Falsified mechanisms", "## Cross-experiment lessons",
                            "## Open questions", "## Do-not-repeat", "## Evidence index"):
                self.assertIn(heading, core)
            # Nothing lost: every unique legacy block body survives verbatim in its candidate archive.
            for cid, block in blocks.items():
                arch = (mdir / "knowledge_archive" / (cid + ".md")).read_text(encoding="utf-8")
                self.assertIn(block.strip(), arch)
                self.assertIn("UNVALIDATED_HYP_" + cid, arch) if ("UNVALIDATED_HYP_" + cid) in block else None
            self.assertIn("R371 SGCP lowered forgetting",
                          (mdir / "knowledge_archive" / "legacy_baseline_and_brain_synthesis.md").read_text(encoding="utf-8"))
            # Curated core should NOT contain unvalidated hypotheses as verified findings.
            self.assertNotIn("UNVALIDATED_HYP_C002 secret hypothesis token", core)

            # Constitution tightened & Gate principle-only; Architecture reading discipline; History refs.
            const = (mdir / "RESEARCH_CONSTITUTION.md").read_text(encoding="utf-8")
            self.assertLessEqual(len(const), 3100)
            self.assertIn("sole authority", const)
            self.assertIn("plasticity–stability".replace("–", "-")[:12], const)
            arch_doc = (mdir / "H6_CURRENT_ARCHITECTURE.md").read_text(encoding="utf-8")
            self.assertIn("Reading discipline:", arch_doc)
            hist = (mdir / "CANDIDATE_HISTORY.md").read_text(encoding="utf-8")
            self.assertIn("Knowledge ref", hist)
            self.assertIn("knowledge_archive/C001.md", hist)

            # Direction briefs generated and bounded.
            for fn in ("INDEX.md", "A_A_MAP.md", "C_TRANSPORT.md", "D_LEBT.md", "E_APG.md", "F_OPEN_DIRECTION.md", "B_ANCHOR.md", "LONG_HORIZON_BRIEF.md"):
                p = mdir / "directions" / fn
                self.assertTrue(p.is_file(), fn)
                self.assertLessEqual(len(p.read_text(encoding="utf-8")), 3200)

            # Idempotent migration: does not duplicate blocks on second call.
            info2 = RM.ensure_knowledge_architecture(life, state=state, repo_root=str(ROOT))
            self.assertFalse(info2["migrated"])
            arch1 = (mdir / "knowledge_archive" / "C001.md").read_text(encoding="utf-8")
            self.assertEqual(arch1.count("H6_KNOWLEDGE_INCREMENT candidate=C001"), 1)

    def test_repeated_appends_never_grow_core_knowledge_unbounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            life = self._mk_life(tmp)
            for i in range(40):
                cid = "C%03d" % (900 + i)
                cand = {"id": cid, "candidate_sha": "a" * 40}
                pm = {"analysis_summary": "summary " + ("x" * 400),
                      "validated_facts": ["fact item %d %s" % (i, "y" * 300)] * 3,
                      "falsified_hypotheses": ["falsified %d %s" % (i, "z" * 200)],
                      "lessons": ["latest_distinct_lesson_%d" % i],
                      "unresolved_questions": ["question %d" % i],
                      "do_not_repeat": ["do_not_repeat %d" % i]}
                r1 = RM.append_knowledge_increment(life, cand, "10ep", "ALGORITHM_GATE_FAILED", pm)
                self.assertTrue(r1["appended"])
                r2 = RM.append_knowledge_increment(life, cand, "10ep", "ALGORITHM_GATE_FAILED", pm)
                self.assertFalse(r2["appended"])
                self.assertTrue(r2["duplicate"])
                core = (life / "memory" / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
                self.assertLessEqual(len(core), RM.CORE_KNOWLEDGE_BUDGET)
            # Latest lessons are in core; unvalidated design hypotheses stay out of core verified section.
            core_final = (life / "memory" / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
            self.assertIn("latest_distinct_lesson_39", core_final)
            RM.append_initial_knowledge_from_candidate(
                life, {"id": "C999", "candidate_sha": "b" * 40},
                {"knowledge_contribution": {"validated_facts": [], "new_hypotheses": ["ZZZ_SECRET_UNVALIDATED_HYP"],
                                            "unresolved_questions": [], "do_not_repeat": []}})
            core_after = (life / "memory" / "RESEARCH_KNOWLEDGE.md").read_text(encoding="utf-8")
            self.assertNotIn("ZZZ_SECRET_UNVALIDATED_HYP", core_after)
            self.assertIn("ZZZ_SECRET_UNVALIDATED_HYP", (life / "memory" / "knowledge_archive" / "C999.md").read_text(encoding="utf-8"))
            lm = RM.load_memory(life)
            self.assertLessEqual(len(lm["RESEARCH_KNOWLEDGE.md"]), RM.CORE_KNOWLEDGE_BUDGET + 10)

    def test_snapshot_manifest_hashes_and_task_layer_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            life = pathlib.Path(tmp) / "life"
            with mock.patch.object(L, "LIFECYCLE", life):
                state = {"candidates": {"C001": {"id": "C001", "status": "stage10_failed"}},
                         "controller_state": "IDLE"}
                task = {"kind": "evolve",
                        "candidate": {"candidate_id": "C002", "direction_id": "D",
                                      "direction_name": "LEBT", "memory": {"a": "x" * 30000},
                                      "history": [{"id": "C001"}] * 200},
                        "postmortem": {"candidate_id": "C001", "stage": "10ep", "verdict": "ALGORITHM_GATE_FAILED",
                                       "memory": {"a": "x" * 30000}}}
                before = len(json.dumps(task))
                L.prepare_task_refs(task, state)
                after = len(json.dumps(task))
                self.assertLess(after, before / 4)
                sdir = pathlib.Path(task["memory_snapshot_dir"])
                manifest = json.loads(pathlib.Path(task["memory_manifest_path"]).read_text(encoding="utf-8"))
                # Every file in manifest.files exists in snapshot and sha256 matches (streaming check).
                for rel, expected_sha in manifest["files"].items():
                    fp = sdir / rel
                    self.assertTrue(fp.is_file(), rel)
                    h = hashlib.sha256()
                    with open(fp, "rb") as fh:
                        for chunk in iter(lambda: fh.read(65536), b""):
                            h.update(chunk)
                    self.assertEqual(h.hexdigest(), expected_sha, rel)
                # Core hashes in task match core entries.
                for k, v in task["memory_hashes"].items():
                    self.assertEqual(manifest["files"][k], v)
                    self.assertEqual(manifest["core_hashes"][k], v)
                # Direction brief for D exists and points inside snapshot; long horizon brief exists.
                self.assertTrue(task["direction_brief_path"].endswith("D_LEBT.md"))
                self.assertTrue(pathlib.Path(task["direction_brief_path"]).is_file())
                self.assertTrue(pathlib.Path(task["long_horizon_brief_path"]).is_file())
                # Native prompt formatter does not duplicate full text.
                mt = NA._format_memory_for_task(task, task["candidate"].get("memory") or {})
                self.assertLess(len(mt), 800)


if __name__ == "__main__":
    unittest.main()
