"""H6-PS v2 Stage 0 integration tests (T1 official parity, T9 formal fusion, T10 lifecycle)."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from unittest import mock

import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from approach import bicyc, bicyc_lebt_apg, h6_plasticity_sidecar as h6ps
from approach.h6_invariant_ops import H6InvariantConfig


class _Toy(Dataset):
    def __init__(self, n=6, offset=0):
        g = torch.Generator().manual_seed(2)
        self.images = torch.rand(n, 3, 32, 32, generator=g)
        self.labels = [offset + (i % 2) for i in range(n)]

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, i):
        return self.images[i], self.labels[i]


def _stub_appr(n_classes=4, bank=None, normalize=False):
    obj = object.__new__(bicycl.Appr)
    obj.model = nn.Sequential(nn.Flatten(), nn.Linear(3 * 32 * 32, 64))
    obj.means = torch.randn(n_classes, 64)
    obj.covs_inverted = torch.stack([torch.eye(64) * (1.0 + 0.1 * i)
                                     for i in range(n_classes)])
    obj.is_normalization = bool(normalize)
    obj.classifier = "bayes"
    obj.classes_in_tasks = [n_classes]
    obj.task_offset = [0]
    obj.device = torch.device("cpu")
    obj._h6ps_bank_v2 = bank
    return obj


class TestH6PSIntegration(unittest.TestCase):
    # T1 — default-off exact parity on official base eval
    def test_T1_default_off_exact_parity(self):
        torch.manual_seed(4)
        obj = _stub_appr(n_classes=4, bank=None)
        loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
        preds, tgts = [], []
        with torch.no_grad():
            for image_batch, target_batch in loader:
                feat = obj.model(image_batch)
                dist = h6ps.official_distance(feat, obj.means, obj.covs_inverted,
                                              obj.is_normalization)
                preds.append(torch.argmin(dist, dim=1))
                tgts.append(target_batch)
        expected_acc = float((torch.cat(preds) == torch.cat(tgts)).float().mean())
        _, taw, tag = bicyc.Appr.eval(obj, 0, loader)
        self.assertAlmostEqual(float(tag), expected_acc, places=6)
        self.assertEqual(float(taw), float(tag))
        self.assertFalse(H6InvariantConfig().use_plasticity_sidecar)
        self.assertIsNone(obj._h6ps_bank_v2)

    # T9 — formal official readout fusion
    def test_T9_formal_readout_fusion(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            sc = h6ps.TaskSidecar()
            sc.class_ids = [0, 1]
            sc.prototypes = torch.eye(2, h6ps.EMBED_DIM)
            sc.b = torch.tensor([-1.0, -1.0]); sc.q = torch.tensor([0.5, 0.5])
            sc.valid = torch.tensor([True, True]); sc.frozen = True
            bank.add_sidecar(sc)
            bank.gate_state[bank._key(sc.class_ids)] = {
                "schema_version": 2, "alpha": -100.0,
                "gamma_by_class": {"0": -50.0, "1": -50.0},
                "valid_by_class": {"0": True, "1": True},
                "A": 2.0, "valid": True, "reason": None}
            obj = _stub_appr(n_classes=4, bank=bank)
            loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
            preds, tgts = [], []
            with torch.no_grad():
                for image_batch, target_batch in loader:
                    feat = obj.model(image_batch)
                    dist = h6ps.official_distance(feat, obj.means, obj.covs_inverted,
                                                  obj.is_normalization)
                    delta = bank.residual_official(image_batch, dist, 4)
                    fused = -dist + delta
                    self.assertTrue(torch.all(delta[:, 2:] == 0))
                    self.assertTrue(torch.all(delta[:, :2] >= 0))
                    self.assertTrue(torch.equal(fused[:, 2:], (-dist)[:, 2:]))
                    preds.append(fused.argmax(1))
                    tgts.append(target_batch)
            expected_tag = float((torch.cat(preds) == torch.cat(tgts)).float().mean())
            out = bicyc.Appr.eval(obj, 0, loader)
            self.assertEqual(len(out), 3)
            self.assertAlmostEqual(float(out[2]), expected_tag, places=6)
            self.assertAlmostEqual(float(out[1]), expected_tag, places=6)

    # T10 — lifecycle wrapper clears val_loader even on exception
    def test_T10_train_wrapper_lifecycle(self):
        obj = object.__new__(bicyc_lebt_apg.Appr)
        obj._h6ps_current_val_loader = None
        fake_val = object()
        def fake_super_train(self, t, trn, val, all_val_loader=None):
            self.assert_val = self._h6ps_current_val_loader
            raise RuntimeError("boom")
        with mock.patch.object(bicyc_lebt_apg.Appr.__mro__[1], "train", fake_super_train):
            with self.assertRaises(RuntimeError):
                bicyc_lebt_apg.Appr.train(obj, 0, object(), fake_val)
        self.assertIs(obj.assert_val, fake_val)
        self.assertIsNone(obj._h6ps_current_val_loader)

    def test_T10_post_train_calls_super_once(self):
        obj = object.__new__(bicyc_lebt_apg.Appr)
        obj._h6ps_bank_v2 = None
        calls = []
        def fake_post(self, t, trn):
            calls.append(t)
        with mock.patch.object(bicyc_lebt_apg.Appr.__mro__[1], "post_train_process", fake_post):
            bicyc_lebt_apg.Appr.post_train_process(obj, 2, object())
        self.assertEqual(calls, [2])


if __name__ == "__main__":
    unittest.main(verbosity=2)
