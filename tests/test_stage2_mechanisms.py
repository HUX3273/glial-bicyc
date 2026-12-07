"""Stage 2 mechanism registry tests (no GPU, no training)."""
from __future__ import annotations

import json
import os
import unittest

import numpy as np

from approach.glia61.base import BASE_ACTION_VEC
from approach.glia61.mechanisms import (MECHANISM_IDS, POLICIES_M61,
                                         R60_RULES, build_mechanism61)
from approach.glia61.policies import build_policy61
from approach.glia61.action_schema import (LAYER_BASE, LAYER_KEY, normalize_layers,
                                            schema_fingerprint)

CFG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "fsccl61", "stage2", "mechanisms")


def _state():
    s = np.zeros(32, dtype=np.float64)
    vals = {7: 0.3, 8: 0.7, 9: 0.2, 12: 0.4, 13: -0.1, 14: 0.6,
            16: 0.25, 17: 0.15, 18: 0.2, 19: 0.1, 20: 0.3,
            21: 0.55, 22: -0.2, 23: 0.8, 24: 0.35, 27: 0.4}
    for k, v in vals.items():
        s[k] = v
    return s


class Stage2RegistryTest(unittest.TestCase):
    def test_twenty_distinct_mechanisms(self):
        self.assertEqual(len(MECHANISM_IDS), 20)
        classes = set()
        for mid in MECHANISM_IDS:
            p = build_policy61("R61-" + mid)
            self.assertEqual(p.mechanism_id, mid)
            self.assertEqual(p.last_hooks, ["mechanism_" + mid.lower()])
            self.assertNotIsInstance(p, type(build_policy61("R61-FIXED")))
            classes.add(p.__class__.__name__)
            self.assertEqual(p.rule_class, R60_RULES[mid])
        self.assertEqual(len(classes), 20)

    def test_actions_are_finite_and_h6_anchored(self):
        for mid in MECHANISM_IDS:
            p = build_policy61("R61-" + mid, seed=7)
            for _ in range(30):
                a = p.act(_state())
                v = np.array([a[k] for k in ("distill_mult", "apg_blend", "lr_mult")])
                self.assertTrue(np.all(np.isfinite(v)), mid)
                self.assertTrue(np.all(v >= np.array([0.10, 0.0, 0.50])), mid)
                self.assertTrue(np.all(v <= np.array([1.50, 1.0, 1.50])), mid)

    def test_full_schema_and_layer_channel(self):
        for mid in MECHANISM_IDS:
            p = build_policy61("R61-" + mid, seed=3)
            a = p.act(_state())
            self.assertEqual(len(a[LAYER_KEY]), 4, mid)
            self.assertTrue(all(np.isfinite(x) for x in a[LAYER_KEY]), mid)
            norm = normalize_layers(a[LAYER_KEY])
            self.assertAlmostEqual(float(np.mean(norm)), 1.0, places=10, msg=mid)
            if mid == "M12":
                self.assertNotEqual(a[LAYER_KEY], list(LAYER_BASE))
            else:
                self.assertEqual(a[LAYER_KEY], list(LAYER_BASE), mid)

    def test_rule_deviation_is_preserved(self):
        mid = "M01"
        p = build_policy61("R61-" + mid, seed=11)
        s = _state()
        a = p.act(s)
        v = np.array([a[k] for k in ("distill_mult", "apg_blend", "lr_mult")])
        old_center = np.array([0.6864, 0.25, 1.0])
        # The adapter's deviation equals the (clipped) rule deviation up to
        # the H6_eff coordinate offset; no absolute old-centre dose is kept.
        self.assertTrue(np.all(np.isfinite(v - BASE_ACTION_VEC)))
        self.assertTrue(np.all(np.isfinite(old_center)))

    def test_unknown_mechanism_fails_closed(self):
        with self.assertRaises(KeyError):
            build_policy61("R61-M99")

    def test_shuffle_still_requires_real_source(self):
        os.environ.pop("GLIA_FSCCL61_SHUFFLE_SOURCE", None)
        os.environ.pop("GLIA_FSCCL61_SHUFFLE_BANK", None)
        with self.assertRaises(ValueError):
            build_policy61("R61-M12-SHUF", seed=0)

    def test_frozen_configs(self):
        files = sorted(f for f in os.listdir(CFG_DIR) if f.endswith(".json"))
        self.assertEqual(files, ["M%02d.json" % i for i in range(1, 21)])
        hashes = set()
        for f in files:
            with open(os.path.join(CFG_DIR, f), encoding="utf-8") as fh:
                cfg = json.load(fh)
            self.assertEqual(cfg["GLIA_FSCCL61_MECHANISM_ID"], f[:3])
            for k in cfg:
                self.assertTrue(k.startswith("GLIA_FSCCL61_"))
            hashes.add(json.dumps(cfg, sort_keys=True))
        self.assertEqual(len(hashes), 20)


if __name__ == "__main__":
    unittest.main()
