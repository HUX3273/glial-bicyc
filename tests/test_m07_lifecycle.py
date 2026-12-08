"""FSCCL-68-FIX1: M07 controller lifecycle integration tests.

These tests exercise the real main_incremental() control flow with a fake
approach, and the real Glia61Controller.close() audit path.  They do not run
CIFAR training and they do not fabricate M07 diagnostics for SHUF.
"""
import argparse
import copy
import hashlib
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
for _p in (os.path.join(REPO, "src"), os.path.join(REPO, "fsccl61", "pipeline"),
           os.path.join(REPO, "runners")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# CI installs torch/numpy/pytest only.  The production main_incremental
# imports torchvision-backed loader/network modules; those are irrelevant to
# the lifecycle contract and are stubbed here.  Real controller code below is
# never stubbed.
if "networks" not in sys.modules:
    _networks = types.ModuleType("networks")
    _networks.tvmodels = []
    _networks.allmodels = ["resnet32"]
    _networks.set_tvmodel_head_var = lambda model: None
    _networks.resnet32 = lambda pretrained=False: object()
    sys.modules["networks"] = _networks
if "networks.network" not in sys.modules:
    _netmod = types.ModuleType("networks.network")
    _netmod.LLL_Net = object
    _netmod.ExtractorEnsemble = object
    sys.modules["networks.network"] = _netmod
    _networks.network = _netmod
if "datasets.data_loader" not in sys.modules:
    _dl = types.ModuleType("datasets.data_loader")
    _dl.get_loaders = lambda *a, **k: None
    sys.modules["datasets.data_loader"] = _dl
if "datasets.exemplars_dataset" not in sys.modules:
    _ex = types.ModuleType("datasets.exemplars_dataset")
    _ex.ExemplarsDataset = object
    sys.modules["datasets.exemplars_dataset"] = _ex
if "last_layer_analysis" not in sys.modules:
    _lla = types.ModuleType("last_layer_analysis")
    _lla.last_layer_analysis = lambda *a, **k: ([], [])
    sys.modules["last_layer_analysis"] = _lla

import main_incremental
from approach.glia61.action_schema import SCALAR_KEYS, bank_sha256, schema_fingerprint
from approach.glia61.controller import Glia61Controller
from approach.incremental_learning import Inc_Learning_Appr
from run_t05_autoresearch import collect_m07_diagnostics

ENV_PREFIX = "GLIA_FSCCL61_"


def _clear_env():
    for key in list(os.environ):
        if key.startswith(ENV_PREFIX):
            del os.environ[key]


def _write_actions(path, vectors):
    with open(path, "w", encoding="utf-8") as handle:
        for i, vec in enumerate(vectors, 1):
            handle.write(json.dumps({
                "n": i, "task": 0,
                "action": {k: float(v) for k, v in zip(SCALAR_KEYS, vec[:3])},
                "layer_scales": [float(v) for v in vec[3:]],
                "neutral": False, "schema": schema_fingerprint(),
            }, sort_keys=True) + "\n")


def _make_controller(tmp, arm, source=None):
    run_dir = os.path.join(tmp, arm.replace("/", "_"))
    os.makedirs(run_dir, exist_ok=True)
    action_log = os.path.join(run_dir, "actions.jsonl")
    transition_log = os.path.join(run_dir, "transitions61.jsonl")
    env = {
        "GLIA_FSCCL61_ARM": arm,
        "GLIA_FSCCL61_MECHANISM_JSON": json.dumps({
            "GLIA_FSCCL61_MECHANISM_ID": "M07",
            "GLIA_FSCCL61_LR": "0.02",
            "GLIA_FSCCL61_EPS": "0.35",
            "GLIA_FSCCL61_GRAD_EVERY": "4",
            "GLIA_FSCCL61_STATE_CONDITIONED": "1",
        }),
        "GLIA_FSCCL61_RUN_DIR": run_dir,
        "GLIA_FSCCL61_ACTION_LOG": action_log,
        "GLIA_FSCCL61_TRANSITION_LOG": transition_log,
        "GLIA_FSCCL61_REPO": REPO,
        "GLIA_FSCCL61_RUNTIME_COMMIT": "cpu-lifecycle-test",
    }
    if source:
        env["GLIA_FSCCL61_SHUFFLE_SOURCE"] = source
    with mock.patch.dict(os.environ, env, clear=False):
        controller = Glia61Controller(arm=arm, seed=0, log_path="")
    return controller, run_dir, action_log, transition_log


class TestM07ControllerLifecycle(unittest.TestCase):
    def setUp(self):
        _clear_env()

    def tearDown(self):
        _clear_env()

    def _valid_m07(self, tmp):
        controller, run_dir, action_log, transition_log = _make_controller(
            tmp, "R61-M07")
        _write_actions(action_log, [
            [1.00, 0.20, 1.00, 1.0, 1.0, 1.0, 1.0],
            [1.00, 0.10, 1.00, 1.0, 1.0, 1.0, 1.0],
        ])
        with open(transition_log, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"n": 1}) + "\n")
            handle.write(json.dumps({"n": 2}) + "\n")
        controller.act_count = 2
        controller.observe_count = 2
        controller.transition_count = 2
        controller.action_log_count = 2
        controller.hook_counts["causal_micro_intervention"] = 1
        policy = controller.policy
        policy.credit_queued = 2
        policy.credit_updates = 1
        policy.last_applied_probe = {"dim": 0}
        policy.pending_probe = None
        return controller, run_dir

    def test_b_m07_close_writes_valid_diagnostics(self):
        """B: a normal M07 close writes a schema/identity/accounting-valid file."""
        with tempfile.TemporaryDirectory() as tmp:
            controller, run_dir = self._valid_m07(tmp)
            controller.close()
            path = os.path.join(run_dir, "m07_diagnostics.json")
            self.assertTrue(os.path.isfile(path))
            data = json.loads(open(path, encoding="utf-8").read())
            self.assertEqual(data["schema"], "m07_runtime_diagnostics_v1")
            self.assertEqual(data["runtime_commit"], controller.runtime_commit)
            self.assertEqual(data["config_hash"], controller.identity["config_hash"])
            self.assertEqual(data["act_count"], 2)
            self.assertEqual(data["observe_count"], 2)
            self.assertEqual(data["transition_count"], 2)
            acct = data["credit_accounting"]
            self.assertTrue(acct["accounting_valid"])
            self.assertEqual(acct["queued_actions"], 2)
            self.assertEqual(acct["credited_actions"], 1)
            self.assertEqual(acct["right_censored_actions"], 1)
            self.assertEqual(acct["actions_not_yet_observed"], 0)
            response = data["response_model"]
            self.assertIn("prequential_calibration", response)
            self.assertEqual(
                set(response["prequential_calibration"]["by_contrast"]),
                {"0", "1", "2"})

            record = collect_m07_diagnostics(
                "R61-M07", run_dir, controller.runtime_commit,
                controller.identity["config_hash"])
            self.assertTrue(record["applicable"])
            self.assertEqual(record["reason"], "applicable")
            with open(path, "rb") as handle:
                expected_sha = hashlib.sha256(handle.read()).hexdigest()
            self.assertEqual(record["sha256"], expected_sha)
            self.assertEqual(
                record["prequential_calibration"],
                response["prequential_calibration"])

    def test_c_shuf_close_has_no_m07_diagnostics(self):
        """C: SHUF closes through the generic audit without M07 diagnostics."""
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "source.jsonl")
            vectors = [
                [1.00, 0.14, 1.00, 1.2, 1.1, 0.9, 0.8],
                [1.02, 0.18, 0.98, 0.8, 1.2, 1.1, 0.9],
            ]
            _write_actions(source, vectors)
            controller, run_dir, _, _ = _make_controller(
                tmp, "R61-M07-SHUF", source=source)
            for _ in range(2):
                controller.act(None, None)
            self.assertEqual(controller.act_count, 2)
            self.assertEqual(controller.action_log_count, 2)
            controller.observe_count = 2
            controller.transition_count = 2
            controller.close()

            self.assertFalse(os.path.exists(
                os.path.join(run_dir, "m07_diagnostics.json")))
            self.assertEqual(controller.policy.source, os.path.abspath(source))
            self.assertEqual(controller.policy.bank_sha256, bank_sha256(vectors))
            record = collect_m07_diagnostics(
                "R61-M07-SHUF", run_dir, controller.runtime_commit,
                controller.identity["config_hash"])
            self.assertFalse(record["applicable"])
            self.assertEqual(record["reason"],
                             "not_applicable_shuffled_control")
            self.assertEqual(record["path"], "")
            self.assertEqual(record["sha256"], "")

            # A fabricated diagnostics file on a SHUF arm must fail closed.
            fake = os.path.join(run_dir, "m07_diagnostics.json")
            with open(fake, "w", encoding="utf-8") as handle:
                handle.write("{}\n")
            with self.assertRaises(RuntimeError):
                collect_m07_diagnostics(
                    "R61-M07-SHUF", run_dir, controller.runtime_commit,
                    controller.identity["config_hash"])

    def test_d_invalid_accounting_fails_closed(self):
        """D: invalid credit accounting must fail close and never validate."""
        with tempfile.TemporaryDirectory() as tmp:
            controller, run_dir = self._valid_m07(tmp)
            controller.policy.credit_updates = 0
            controller.policy.last_applied_probe = None
            with self.assertRaises(Exception):
                controller.close()
            path = os.path.join(run_dir, "m07_diagnostics.json")
            self.assertTrue(os.path.isfile(path))
            data = json.loads(open(path, encoding="utf-8").read())
            self.assertFalse(data["credit_accounting"]["accounting_valid"])
            with self.assertRaises(RuntimeError):
                collect_m07_diagnostics(
                    "R61-M07", run_dir, controller.runtime_commit,
                    controller.identity["config_hash"])

    def test_e_plain_approach_uses_inherited_noop_close(self):
        """E: an approach without a controller still closes through the base."""
        self.assertTrue(hasattr(Inc_Learning_Appr, "close"))
        self.assertIsNone(Inc_Learning_Appr.close(object.__new__(Inc_Learning_Appr)))


class FakeDataset:
    transform = object()
    class_indices = {0: 0, 1: 1}


class FakeLoader:
    def __init__(self):
        self.dataset = FakeDataset()


class FakeLLLNet:
    def __init__(self, init_model, taskcla, remove_existing_head=True):
        self.heads = []
        self.taskcla = taskcla

    def add_head(self, n):
        self.heads.append(n)

    def to(self, device):
        return self

    def state_dict(self):
        return {}


class FakeLogger:
    def __init__(self, results_path, full_exp_name, loggers=None, save_models=None):
        self.exp_path = os.path.join(results_path, full_exp_name)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class FakeApproachBase(Inc_Learning_Appr):
    instances = []

    @staticmethod
    def extra_parser(args):
        return argparse.Namespace(), args

    @staticmethod
    def exemplars_dataset_class():
        return None

    def __init__(self, model, device, **kwargs):
        self.model = model
        self.device = device
        self.events = []
        self.close_calls = 0
        FakeApproachBase.instances.append(self)

    def train(self, t, trn_loader, val_loader, all_val_loader=None):
        self.events.append(("train", t))

    def eval(self, t, loader):
        self.events.append(("eval", t))
        return 0.0, 0.5, 0.5


class LifecycleApproach(FakeApproachBase):
    close_path = None

    def close(self):
        self.close_calls += 1
        self.events.append(("close", -1))
        if self.close_path:
            with open(self.close_path, "w", encoding="utf-8") as handle:
                handle.write("closed")


class PlainApproach(FakeApproachBase):
    """Ordinary approach: inherited no-op close must keep working."""


def _fake_approach_module(appr_cls):
    module = types.ModuleType("approach.bicyc_lebt_apg")
    module.Appr = appr_cls
    return module


class TestM07MainLifecycle(unittest.TestCase):
    def setUp(self):
        _clear_env()
        FakeApproachBase.instances = []

    def tearDown(self):
        _clear_env()

    def _run_main(self, appr_cls):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(
                    main_incremental, "get_loaders",
                    return_value=([FakeLoader()], [FakeLoader()],
                                  [FakeLoader()], [(0, 2)])), \
                 mock.patch.object(main_incremental, "MultiLogger", FakeLogger), \
                 mock.patch("networks.network.LLL_Net", FakeLLLNet), \
                 mock.patch("networks.resnet32",
                            lambda pretrained=False: object()), \
                 mock.patch.object(main_incremental, "tvmodels", []), \
                 mock.patch.dict(sys.modules, {
                     "approach.bicyc_lebt_apg": _fake_approach_module(appr_cls),
                 }):
                main_incremental.main([
                    "--num-tasks", "1",
                    "--stop-at-task", "1",
                    "--datasets", "cifar100_icarl",
                    "--network", "resnet32",
                    "--approach", "bicyc_lebt_apg",
                    "--nepochs", "1",
                    "--batch-size", "1",
                    "--num-workers", "0",
                    "--gpu", "0",
                    "--results-path", tmp,
                    "--exp-name", "unittest",
                    "--log", "disk",
                ])
            return copy.deepcopy(FakeApproachBase.instances[-1])

    def test_a_normal_training_calls_close_exactly_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            sentinel = os.path.join(tmp, "closed.sentinel")
            LifecycleApproach.close_path = sentinel
            result = self._run_main(LifecycleApproach)
            self.assertEqual(result.close_calls, 1)
            self.assertTrue(os.path.isfile(sentinel))
            self.assertEqual(result.events[-1][0], "close")
            self.assertTrue(all(e[0] != "close" for e in result.events[:-1]))
            self.assertLess(
                max(i for i, e in enumerate(result.events) if e[0] == "eval"),
                next(i for i, e in enumerate(result.events) if e[0] == "close"))

    def test_e_plain_approach_lifecycle_is_compatible(self):
        result = self._run_main(PlainApproach)
        self.assertEqual(result.close_calls, 0)
        self.assertEqual(result.events[-1][0], "eval")
