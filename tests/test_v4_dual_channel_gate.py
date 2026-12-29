"""Unit tests for v4 dual-channel budget promotion and Tail Advantage.

Pure CPU tests using frozen real C101 artifacts and synthetic fixtures; no GPU
or network.  v3_strict remains frozen for historical re-judgement.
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

LIFE = ROOT / "autoresearch-lifecycle"
C101 = {
    "10ep": LIFE / "evidence" / "C101" / "10ep" / "result.json",
    "30ep": LIFE / "validation" / "C101" / "30ep" / "result.json",
    "200ep": LIFE / "validation" / "C101" / "200ep" / "result.json",
}


def load_real(stage):
    return json.loads(C101[stage].read_text(encoding="utf-8"))


def synthetic_v4(stage, p0_d, p0_i, p3_d, p3_i, deltas, cov=(8, 16)):
    """Build a minimal synthetic fixture with explicit per-task D/I arrays."""
    res = {"ok": True, "stage": stage, "variant": C.CFG["candidate_variant"],
           "seeds": [0] if stage != "200ep" else [0, 1],
           "synthetic_fixture": True, "protocols": {}}
    seeds = res["seeds"]
    for proto, k, d_arr, i_arr, cov_count in (("P0", 10, p0_d, p0_i, cov[0]),
                                              ("P3", 20, p3_d, p3_i, cov[1])):
        assert len(d_arr) == k and len(i_arr) == k
        per = []
        for seed in seeds:
            bm = [[0.0] * k for _ in range(k)]
            cm = [[0.0] * k for _ in range(k)]
            for t in range(k):
                cm[t][t] = i_arr[t]
                cm[-1][t] = d_arr[t]
            per.append({
                "seed": seed, "matrix": cm, "b0_matrix": bm,
                "candidate_metrics": {"A_last": 0.0, "A_inc": 0.0, "F_last": 0.0},
                "b0_metrics": {"A_last": 0.0, "A_inc": 0.0, "F_last": 0.0},
                "signed_deltas": deltas[proto],
                "terminal_coverage_count": cov_count,
                "identity_audit_subset": {
                    "frozen_base_hash": C.CFG["frozen_base_hash"],
                    "candidate_keys": {"GLIA_H6_VARIANT": C.CFG["candidate_variant"]},
                },
            })
        res["protocols"][proto] = {
            "per_seed": per,
            "mean_signed_deltas": deltas[proto],
            "terminal_coverage_count": cov_count,
        }
    return res


class TestV4DualChannel(unittest.TestCase):
    def test_policy_spec_is_canonical_and_distinct(self):
        s4 = R.gate_policy_spec("30ep", C.CFG, policy="v4_dual_channel")
        s3 = R.gate_policy_spec("30ep", C.CFG, policy="v3_strict")
        self.assertEqual(s4["policy_version"], "v4_dual_channel")
        self.assertIn("channel_B", s4["aggregation"])
        self.assertEqual(s4["aggregation"]["channel_B"]["tail_coverage_min_fraction"], 2.0 / 3.0)
        self.assertNotEqual(s4["spec_sha256"], s3["spec_sha256"])

    def test_c101_10ep_formal_channel_A(self):
        g = R.evaluate_gate("10ep", load_real("10ep"), C.CFG, policy="v4_dual_channel")
        self.assertEqual(g["verdict"], R.STAGE_PASSED)
        self.assertEqual(g["channel"], "A_formal_performance")
        self.assertIsNotNone(g["tail_advantage"])

    def test_c101_30ep_tail_exploration_channel_B(self):
        old = R.evaluate_gate("30ep", load_real("30ep"), C.CFG, policy="v3_strict")
        new = R.evaluate_gate("30ep", load_real("30ep"), C.CFG, policy="v4_dual_channel")
        self.assertEqual(old["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertEqual(new["verdict"], R.STAGE_PASSED)
        self.assertEqual(new["channel"], "B_tail_exploration")
        self.assertTrue(new["strict_reasons"])
        tail = new["tail_advantage"]["protocols"]
        self.assertGreater(tail["P0"]["mean"]["TailD"], 0)
        self.assertGreater(tail["P3"]["mean"]["TailD"], 0)
        self.assertGreater(tail["P0"]["mean"]["TailI"], 0)
        self.assertGreater(tail["P3"]["mean"]["TailI"], 0)
        self.assertEqual(tail["P0"]["mean"]["TailCoverage"], 1.0)
        self.assertEqual(tail["P3"]["mean"]["TailCoverage"], 1.0)

    def test_c101_200ep_strict_and_research_asset_retention(self):
        g = R.evaluate_gate("200ep", load_real("200ep"), C.CFG, policy="v4_dual_channel")
        self.assertEqual(g["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertEqual(g["channel"], "A_formal_performance_failed")
        self.assertEqual(g["research_asset"]["class"], "RESEARCH_ASSET_RETENTION")
        tail = g["tail_advantage"]["protocols"]
        self.assertLess(tail["P0"]["mean"]["TailD"], 0)
        self.assertLess(tail["P3"]["mean"]["TailD"], 0)
        self.assertLess(tail["P0"]["mean"]["TailI"], 0)
        self.assertLess(tail["P3"]["mean"]["TailI"], 0)
        self.assertGreater(tail["P3"]["mean"]["TailR"], 0)

    def test_channel_B_10ep_rejects_low_tail_coverage(self):
        pos_d = [2.0] * 10
        pos_i = [1.0] * 10
        pos_d3 = [2.0] * 20
        pos_i3 = [1.0] * 20
        bad_d = [0.0] * 7 + [5.0, -1.0, -2.0]  # only 1/3 tail tasks >=0
        res = synthetic_v4("10ep", bad_d, pos_i, pos_d3, pos_i3,
                           {"P0": {"d_A_last": 0.5, "d_A_inc": 0.5, "d_F_last": -0.5},
                            "P3": {"d_A_last": 0.5, "d_A_inc": 0.5, "d_F_last": -0.5}})
        g = R.evaluate_gate("10ep", res, C.CFG, policy="v4_dual_channel", recompute_canonical=False)
        self.assertEqual(g["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertTrue(any("TailCoverage" in x for x in g["channel_b_reasons"]))

    def test_channel_B_30ep_requires_tail_acquisition_and_forget_noninferiority(self):
        pos_d = [2.0] * 10
        pos_i = [1.0] * 10
        pos_d3 = [2.0] * 20
        pos_i3 = [1.0] * 20
        bad_i = [-3.0] * 10  # TailD from future retention only, TailI negative
        res = synthetic_v4("30ep", pos_d, bad_i, pos_d3, pos_i3,
                           {"P0": {"d_A_last": 0.5, "d_A_inc": 0.5, "d_F_last": -2.0},
                            "P3": {"d_A_last": 0.5, "d_A_inc": 0.5, "d_F_last": 0.2}})
        g = R.evaluate_gate("30ep", res, C.CFG, policy="v4_dual_channel", recompute_canonical=False)
        self.assertEqual(g["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertTrue(any("TailI" in x for x in g["channel_b_reasons"]))
        self.assertTrue(any("non-inferiority" in x for x in g["channel_b_reasons"]))

    def test_channel_B_never_applies_to_200ep(self):
        pos_d = [2.0] * 10
        pos_i = [1.0] * 10
        pos_d3 = [2.0] * 20
        pos_i3 = [1.0] * 20
        res = synthetic_v4("200ep", pos_d, pos_i, pos_d3, pos_i3,
                           {"P0": {"d_A_last": 0.5, "d_A_inc": 0.5, "d_F_last": -0.5},
                            "P3": {"d_A_last": 0.5, "d_A_inc": 0.5, "d_F_last": -0.5}})
        g = R.evaluate_gate("200ep", res, C.CFG, policy="v4_dual_channel", recompute_canonical=False)
        self.assertEqual(g["verdict"], R.ALGORITHM_GATE_FAILED)
        self.assertNotIn(g["channel"], ("B_tail_exploration", "A_formal_performance_passed"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
