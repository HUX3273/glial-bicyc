import hashlib
import json
import os
import tempfile
import unittest

import numpy as np

from selector61 import as_percent, check_10ep, check_30ep, check_200ep, select_10ep, select_30ep
from run_manager import make_run_id, reserve_run_dir
from pipeline_fsccl61 import run, verify_baseline


def row(arm="R61-M01", a_last=53.0, a_inc=60.0, forget=7.0,
        mean_final=None, task_end=None, seed_final=None,
        runtime_identity_ok=True, mechanism_active=True,
        fixed_base_behavior_delta=0.1, functional_prediction_valid=True,
        state_conditioned=True):
    mean_final = list(mean_final if mean_final is not None else [50.0] * 10)
    task_end = list(task_end if task_end is not None else [70.0] * 10)
    seed_final = seed_final or {}
    seeds = {}
    for s in ("0", "1", "2"):
        seeds[s] = {"final": list(seed_final.get(s, mean_final)),
                    "task_end": list(task_end)}
    return {"arm": arm, "A_last": a_last, "A_inc": a_inc, "Forget": forget,
            "mean_final": mean_final, "seeds": seeds,
            "runtime_identity_ok": runtime_identity_ok,
            "mechanism_active": mechanism_active,
            "fixed_base_behavior_delta": fixed_base_behavior_delta,
            "functional_prediction_valid": functional_prediction_valid,
            "state_conditioned": state_conditioned}


BASE = row("H6", a_last=53.0, a_inc=60.0, forget=7.0)


class SelectorTest(unittest.TestCase):
    def test_percent(self):
        self.assertEqual(as_percent(0.345), 34.5)
        self.assertEqual(as_percent(34.5), 34.5)

    def test_10ep_pass(self):
        ok, why = check_10ep(row(), BASE)
        self.assertTrue(ok, why)

    def test_10ep_metrics(self):
        for kw in ({"a_last": 52.6}, {"a_inc": 59.6}, {"forget": 7.6}):
            ok, why = check_10ep(row(**kw), BASE)
            self.assertFalse(ok, (kw, why))

    def test_10ep_task(self):
        ok, why = check_10ep(row(mean_final=[48.9] + [50.0] * 9), BASE)
        self.assertFalse(ok)
        self.assertEqual(why["checks"]["per_task_final"], "below_-1.0pp")

    def test_10ep_inactive_and_no_fixedbase(self):
        self.assertFalse(check_10ep(row(mechanism_active=False), BASE)[0])
        self.assertFalse(check_10ep(row(fixed_base_behavior_delta=0.0), BASE)[0])

    def test_empty_is_valid(self):
        keep, reasons = select_10ep([row(a_last=40.0)], BASE)
        self.assertEqual(keep, [])
        self.assertFalse(reasons["R61-M01"]["pass"])

    def test_30ep_pass(self):
        c = row()
        c["mean_final"][2] = 50.3
        for s in ("0", "1", "2"):
            c["seeds"][s]["final"][2] = 50.3
            c["seeds"][s]["task_end"][2] = 70.3
        ok, why = check_30ep(c, BASE)
        self.assertTrue(ok, why)

    def test_30ep_single_seed(self):
        c = row()
        c["seeds"]["0"]["final"] = [51.0] * 10
        c["seeds"]["1"]["final"] = [49.0] * 10
        c["seeds"]["2"]["final"] = [49.0] * 10
        ok, why = check_30ep(c, BASE)
        self.assertFalse(ok)
        self.assertEqual(why["checks"]["single_seed_support"], "only_one_seed")

    def test_30ep_short_task(self):
        ok, why = check_30ep(row(), BASE)
        self.assertFalse(ok)
        self.assertEqual(why["checks"]["short_task_improvement"], "none")

    def test_200ep(self):
        c = row(mean_final=[51.0] * 10)
        o = row(mean_final=[50.0] * 10)
        for s in ("0", "1", "2"):
            c["seeds"][s]["final"] = [51.0] * 10
            o["seeds"][s]["final"] = [50.0] * 10
        ok, why = check_200ep(c, o)
        self.assertTrue(ok, why)
        c["mean_final"][3] = 49.0
        for s in ("0", "1", "2"):
            c["seeds"][s]["final"][3] = 49.0
        ok, why = check_200ep(c, o)
        self.assertFalse(ok)
        self.assertFalse(why["tasks"]["3"]["mean_ok"])


class RunManagerTest(unittest.TestCase):
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            rid = make_run_id("R61-M01", 0, "a" * 40, "b" * 64, "t")
            p = reserve_run_dir(d, rid)
            self.assertTrue(os.path.isdir(p))
            with self.assertRaises(FileExistsError):
                reserve_run_dir(d, rid)


class PipelineTest(unittest.TestCase):
    def test_missing_baseline(self):
        with self.assertRaises(FileNotFoundError):
            verify_baseline("/no/such/baseline.json")

    def test_baseline_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "base.json")
            with open(p, "w") as f:
                json.dump({"config_hash": "bad"}, f)
            with self.assertRaises(ValueError):
                verify_baseline(p, "good")

    def test_no_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            s = os.path.join(d, "summary.json")
            b = os.path.join(d, "base.json")
            o = os.path.join(d, "out.json")
            with open(s, "w") as f:
                json.dump({"arms": {"R61-M01": {
                    "A_last": 40.0, "A_inc": 40.0, "Forget": 20.0,
                    "mean_final": [10.0] * 10, "seeds": {}, "action": {"mean_abs": [0.1]}}}}, f)
            with open(b, "w") as f:
                json.dump({"A_last": 53.0, "A_inc": 60.0, "Forget": 7.0,
                           "mean_final": [50.0] * 10, "seeds": {}, "config_hash": "h"}, f)
            out = run("10ep", s, b, o, expected_baseline_hash="h")
            self.assertEqual(out["keep"], [])
            self.assertFalse(out["fallback_used"])


if __name__ == "__main__":
    unittest.main()
