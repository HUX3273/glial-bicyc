from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch
from torch import nn

from approach.bicyc import Appr as B0Appr
from approach.bicyc_iusm_b0 import Appr as B0IUSMAppr
from approach.bicyc_iusm_b0 import BackboneOptimizerMemory, resolve_b0_backbone


class ToyBackbone(nn.Module):
    def __init__(self, width: int = 4, dtype=torch.float32):
        super().__init__()
        self.fc1 = nn.Linear(8, width, bias=False).to(dtype)
        self.fc2 = nn.Linear(width, 3, bias=False).to(dtype)


class ToyNet(nn.Module):
    def __init__(self, width: int = 4, dtype=torch.float32):
        super().__init__()
        self.model = ToyBackbone(width, dtype)
        self.head = nn.Linear(3, 2, bias=False).to(dtype)


class MissingBackbone(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(8, 4, bias=False)


def _fresh_net(seed: int = 0, width: int = 4, dtype=torch.float32):
    torch.manual_seed(seed)
    net = ToyNet(width=width, dtype=dtype)
    opt = torch.optim.SGD(
        list(net.model.parameters()) + list(net.head.parameters()),
        lr=0.1, momentum=0.9)
    return net, opt


def _stepped_net(seed: int = 0, width: int = 4, dtype=torch.float32):
    net, opt = _fresh_net(seed=seed, width=width, dtype=dtype)
    for p in net.parameters():
        p.grad = torch.ones_like(p)
    opt.step()
    return net, opt


class IUSMTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def memory(self, model, name):
        return BackboneOptimizerMemory(
            resolve_b0_backbone(model),
            audit_path=str(self.tmp / f"{name}.jsonl"),
            state_dir=str(self.tmp / f"{name}_states"),
        )

    def attach(self, memory, source):
        memory.last_state_file = source.last_state_file
        memory.last_file_sha256 = source.last_file_sha256
        memory.last_checksum = source.last_checksum
        return memory

    def test_task0_does_not_restore(self):
        net, opt = _stepped_net()
        mem = self.memory(net, "task0")
        self.assertFalse(mem.restore(opt, 0))
        recs = [json.loads(x) for x in
                (self.tmp / "task0.jsonl").read_text().splitlines()]
        self.assertTrue(any(r.get("event") == "restore_skipped" for r in recs))
        self.assertFalse(any(r.get("event") == "restore" for r in recs))

    def test_capture_and_restore_stable_momentum(self):
        net, opt = _stepped_net(seed=0)
        mem = self.memory(net, "save")
        payload = mem.capture(opt, 0)
        self.assertEqual(payload["n_state_tensors"],
                         len(list(net.model.parameters())))
        self.assertTrue(payload["checksum"])

        net2, opt2 = _fresh_net(seed=1)
        mem2 = self.attach(self.memory(net2, "load"), mem)
        self.assertTrue(mem2.restore(opt2, 1))
        for name, p in net.model.named_parameters():
            q = dict(net2.model.named_parameters())[name]
            a = opt.state[p]["momentum_buffer"]
            b = opt2.state[q]["momentum_buffer"]
            self.assertTrue(torch.equal(a.cpu(), b.cpu()))
        self.assertFalse(any(opt2.state.get(p) for p in net2.head.parameters()))

    def test_shape_mismatch_fails(self):
        net, opt = _stepped_net(width=4)
        mem = self.memory(net, "shape_save")
        mem.capture(opt, 0)
        net2, opt2 = _fresh_net(width=6)
        mem2 = self.attach(self.memory(net2, "shape_load"), mem)
        with self.assertRaisesRegex(RuntimeError, "shape mismatch"):
            mem2.restore(opt2, 1)

    def test_dtype_mismatch_fails(self):
        net, opt = _stepped_net(dtype=torch.float32)
        mem = self.memory(net, "dtype_save")
        mem.capture(opt, 0)
        net2, opt2 = _fresh_net(dtype=torch.float64)
        mem2 = self.attach(self.memory(net2, "dtype_load"), mem)
        with self.assertRaisesRegex(RuntimeError, "dtype mismatch"):
            mem2.restore(opt2, 1)

    def test_parameter_name_set_mismatch_fails(self):
        net, opt = _stepped_net()
        mem = self.memory(net, "name_save")
        mem.capture(opt, 0)
        model2 = MissingBackbone()
        for p in model2.parameters():
            p.grad = torch.ones_like(p)
        opt2 = torch.optim.SGD(model2.parameters(), lr=0.1, momentum=0.9)
        opt2.step()
        mem2 = BackboneOptimizerMemory(
            model2, audit_path=str(self.tmp / "name_load.jsonl"),
            state_dir=str(self.tmp / "name_load_states"))
        self.attach(mem2, mem)
        with self.assertRaisesRegex(RuntimeError,
                                    "parameter-name set mismatch"):
            mem2.restore(opt2, 1)

    def test_tampered_state_file_fails(self):
        net, opt = _stepped_net()
        mem = self.memory(net, "tamper")
        mem.capture(opt, 0)
        payload = torch.load(mem.last_state_file, map_location="cpu")
        first = sorted(payload["state"])[0]
        payload["state"][first] = payload["state"][first] + 1.0
        torch.save(payload, mem.last_state_file)
        mem.last_file_sha256 = hashlib.sha256(
            Path(mem.last_state_file).read_bytes()).hexdigest()
        net2, opt2 = _fresh_net(seed=2)
        mem2 = self.attach(self.memory(net2, "tamper_load"), mem)
        with self.assertRaisesRegex(RuntimeError, "checksum does not match"):
            mem2.restore(opt2, 1)

    def test_get_optimizer_calls_super_and_restores(self):
        net, opt = _stepped_net()
        called = {}

        def fake_super_get_optimizer(self, parameters, t, wd):
            called.update(t=int(t), wd=float(wd))
            return opt, object()

        class FakeMemory:
            def restore(self, optimizer, task):
                called["restore_task"] = int(task)
                return int(task) > 0

        with patch.object(B0Appr, "get_optimizer", fake_super_get_optimizer):
            obj = object.__new__(B0IUSMAppr)
            obj._b0_iusm = FakeMemory()
            obj._b0_optimizer = None
            obj._b0_optimizer_task = -1
            out_opt, _ = B0IUSMAppr.get_optimizer(obj, [], 2, 5e-4)
        self.assertIs(out_opt, opt)
        self.assertEqual(called, {"t": 2, "wd": 5e-4, "restore_task": 2})
        self.assertIs(obj._b0_optimizer, opt)
        self.assertEqual(obj._b0_optimizer_task, 2)

    def test_train_backbone_calls_super_then_captures(self):
        calls = {}

        def fake_super_train(self, t, trn_loader, val_loader, num_classes):
            calls["super_task"] = int(t)
            return {"ok": True}

        class FakeMemory:
            def capture(self, optimizer, task):
                calls["capture_task"] = int(task)
                return {}

        with patch.object(B0Appr, "train_backbone", fake_super_train):
            obj = object.__new__(B0IUSMAppr)
            obj._b0_iusm = FakeMemory()
            obj._b0_optimizer = object()
            obj._b0_optimizer_task = 3
            obj._b0_iusm_task = -1
            result = B0IUSMAppr.train_backbone(obj, 3, None, None, 10)
        self.assertEqual(result, {"ok": True})
        self.assertEqual(calls, {"super_task": 3, "capture_task": 3})
        self.assertEqual(obj._b0_iusm_task, 3)

    def test_real_b0_appr_mapping_and_cross_task_restore(self):
        import os

        with patch.dict(os.environ, {
            "GLIA_IUSM_B0": "1",
            "GLIA_IUSM_B0_AUDIT_PATH": str(self.tmp / "real_b0.jsonl"),
            "GLIA_IUSM_B0_STATE_DIR": str(self.tmp / "real_b0_states"),
        }, clear=False):
            appr = B0IUSMAppr(
                model=nn.Identity(), device="cpu", nepochs=1,
                lr=0.1, lr_min=1e-4, lr_factor=3, lr_patience=5,
                clipgrad=1, momentum=0.9, wd=5e-4, multi_softmax=False,
                wu_nepochs=0, wu_lr_factor=1, fix_bn=False,
                eval_on_train=False, num_tasks=10, nc_first_task=10,
                datasets="cifar100_icarl", logger=None,
                N=10000, alpha=1.0, lr_backbone=0.01, lr_adapter=0.01,
                beta=1.0, distillation="projected_bi", use_224=False,
                S=64, rotation=True, criterion="ce", lamb=5.0,
                adaptation_strategy="full", pretrained_net=False,
                normalize=True, shrink=0.0, multiplier=32,
                classifier="bayes", nnet="resnet18",
                lambda_bi=5.0, lambda_cycle=2.0, pair_preserve=True,
                lambda_pair=0.05,
            )
        self.assertIs(appr._b0_backbone, appr.model)
        named = dict(appr.model.named_parameters())
        self.assertGreater(len(named), 0)

        opt0, _ = appr.get_optimizer(list(appr.model.parameters()), 0, 5e-4)
        for p in appr.model.parameters():
            p.grad = torch.ones_like(p)
        opt0.step()
        payload = appr._b0_iusm.capture(opt0, 0)
        self.assertEqual(payload["n_state_tensors"], len(named))

        opt1, _ = appr.get_optimizer(list(appr.model.parameters()), 1, 5e-4)
        self.assertEqual(len(opt1.state), len(named))
        for name, p in appr.model.named_parameters():
            self.assertIn("momentum_buffer", opt1.state[p], name)
        self.assertEqual(
            appr._b0_iusm.last_task, 0)

    def test_direct_b0_inheritance_and_no_eval_override(self):
        self.assertIs(B0IUSMAppr.__mro__[1], B0Appr)
        self.assertNotIn("eval", B0IUSMAppr.__dict__)
        self.assertNotIn("train_loop", B0IUSMAppr.__dict__)


if __name__ == "__main__":
    unittest.main()
