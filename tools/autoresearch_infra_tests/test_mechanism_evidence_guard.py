#!/usr/bin/env python3
"""Mechanism-evidence schema/guard regression tests (hermetic; no GPU, no network).

Covers the C082 10ep GUARD_FAILED root cause: a Worker card declared
``effect_counters`` as a JSON list of counter names, which crashed
``evaluate_mechanism_evidence`` with ``'list' object has no attribute 'items'``
after the candidate had already passed the canonical 10ep gate.
"""
import json
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_rules as R  # noqa: E402
import lifecycle as L  # noqa: E402
import remote_runner as RR  # noqa: E402

C082_SPEC = {
    "hypothesis": "Per-class covariance gauge removal fixes active cross-class averages.",
    "falsifier": "gbls_gauge_cv ~ 0 or active telemetry yet nonpositive deltas.",
    "activation_counts": ["lebt", "apg", "gbls_sites_total"],
    "effect_counters": ["gbls_gauge_cv", "gbls_sw_delta_rel",
                        "gbls_conf_site_calls", "gbls_slow_ca_site_calls"],
}
C082_CELLS = [
    {"label": "P0 s0", "diag_counts": {
        "pgq": 19, "pgq_eval": 55, "lebt": 10, "apg": 368,
        "gbls_active": 1.0, "gbls_classes": 100.0, "gbls_gauge_cv": 0.16547,
        "gbls_sw_delta_rel": 0.79005, "gbls_conf_site_calls": 9.0,
        "gbls_slow_ca_site_calls": 4.0, "gbls_sites_total": 13.0}},
    {"label": "P3 s0", "diag_counts": {
        "pgq": 39, "pgq_eval": 210, "lebt": 20, "apg": 738,
        "gbls_active": 1.0, "gbls_classes": 100.0, "gbls_gauge_cv": 0.21,
        "gbls_sw_delta_rel": 0.84, "gbls_conf_site_calls": 19.0,
        "gbls_slow_ca_site_calls": 14.0, "gbls_sites_total": 33.0}},
]


class MechanismEvidenceGuardTests(unittest.TestCase):
    def test_normalize_legacy_list_effect_counters(self):
        spec, err = L._normalize_mechanism_spec(C082_SPEC)
        self.assertIsNone(err)
        self.assertEqual(spec["activation_counts"], ["lebt", "apg", "gbls_sites_total"])
        self.assertEqual(spec["effect_counters"], {
            "gbls_gauge_cv": 1e-9, "gbls_sw_delta_rel": 1e-9,
            "gbls_conf_site_calls": 1e-9, "gbls_slow_ca_site_calls": 1e-9})

    def test_normalize_canonical_dict_and_bad_types(self):
        spec, err = L._normalize_mechanism_spec({
            "hypothesis": "h", "falsifier": "f",
            "activation_counts": ["lebt"], "effect_counters": {"gbls_gauge_cv": 0.01}})
        self.assertIsNone(err)
        self.assertEqual(spec["effect_counters"], {"gbls_gauge_cv": 0.01})
        for bad in ({"hypothesis": "h", "falsifier": "f", "effect_counters": 123},
                    {"hypothesis": "h", "falsifier": "f", "effect_counters": {"x": "nan"}},
                    {"hypothesis": "h", "falsifier": "f", "activation_counts": 5},
                    {"hypothesis": "h", "falsifier": "f", "effect_counters": [1, 2]}):
            norm, err = L._normalize_mechanism_spec(bad)
            self.assertIsNone(norm)
            self.assertTrue(err)

    def test_c082_card_block_parses_and_evaluates_without_crash(self):
        card = "# C082\n\n<!-- H6_MECHANISM_EVIDENCE %s -->\n" % json.dumps(C082_SPEC)
        spec, err = L._parse_card_spec(card)
        self.assertIsNone(err)
        # List form coerces to strictly-positive (1e-9), so ratio stats and
        # integer counters both pass when active.
        ok, details = R.evaluate_mechanism_evidence(spec, C082_CELLS)
        self.assertTrue(ok, details)
        # Inert candidate (no custom counters) must still fail cleanly, not crash.
        ok2, details2 = R.evaluate_mechanism_evidence(
            spec, [{"label": "P0 s0", "diag_counts": {"pgq": 19, "pgq_eval": 55,
                                                     "lebt": 10, "apg": 368}}])
        self.assertFalse(ok2)
        self.assertTrue(any("gbls_sites_total=0" in d for d in details2))

    def test_synthesize_mechanism_spec_canonicalizes_list(self):
        spec = L._synthesize_mechanism_spec(
            {"id": "C082"},
            {"mechanism_evidence": {"activation_counts": ["lebt", "apg"],
                                    "effect_counters": ["gbls_gauge_cv", "gbls_sites_total"]}})
        self.assertIsInstance(spec["effect_counters"], dict)
        self.assertEqual(spec["effect_counters"], {"gbls_gauge_cv": 1e-9, "gbls_sites_total": 1e-9})

    def test_diag_counts_collects_h6_custom_counters(self):
        with tempfile.TemporaryDirectory() as td:
            diag = pathlib.Path(td) / "diag"
            diag.mkdir()
            (diag / "pgq_s0.jsonl").write_text("{}\n{}\n", encoding="utf-8")
            (diag / "pgq_eval_s0.jsonl").write_text("{}\n", encoding="utf-8")
            (diag / "lebt_s0.jsonl").write_text("{}\n", encoding="utf-8")
            (diag / "apg_s0.jsonl").write_text(
                "\n".join([
                    json.dumps({"event": "h6_c082_gbls", "task": 0, "rho": 0.99,
                                "gbls_active": 1, "gbls_gauge_cv": 0.093,
                                "gbls_sites_total": 1}),
                    "not-json",
                    json.dumps({"event": "h6_c082_gbls", "task": 1, "rho": 0.98,
                                "gbls_active": 1, "gbls_gauge_cv": 0.165,
                                "gbls_sites_total": 13}),
                    json.dumps({"event": "other", "gbls_gauge_cv": 999.0}),
                ]) + "\n", encoding="utf-8")
            counts = RR.diag_counts(td, 0)
            self.assertEqual(counts["pgq"], 2)
            self.assertEqual(counts["pgq_eval"], 1)
            self.assertEqual(counts["lebt"], 1)
            self.assertEqual(counts["apg"], 4)
            self.assertAlmostEqual(counts["gbls_gauge_cv"], 0.165)
            self.assertEqual(counts["gbls_sites_total"], 13.0)
            self.assertNotIn("rho", counts)
            self.assertNotIn("task", counts)
            self.assertNotIn("event", counts)


if __name__ == "__main__":
    unittest.main(verbosity=2)
