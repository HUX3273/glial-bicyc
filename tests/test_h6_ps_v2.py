"""H6-PS v2 Stage 0 CPU certification (13 mandatory test groups)."""
from __future__ import annotations

import inspect
import json
import math
import os
import sys
import tempfile
import unittest
from unittest import mock

import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from approach import bicyc, bicyc_lebt, h6_plasticity_sidecar as h6ps
from approach.glia61.config import FROZEN_H6_EFF, candidate_h6_config, candidate_h6_config_ids


class _Toy(Dataset):
    def __init__(self, n=6, offset=0):
        g = torch.Generator().manual_seed(2)
        self.images = torch.rand(n, 3, 32, 32, generator=g)
        self.labels = [offset + (i % 2) for i in range(n)]

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, i):
        return self.images[i], self.labels[i]


def _stub_appr(n_classes=4, bank=None, normalize=True, classifier="bayes"):
    obj = object.__new__(bicyc.Appr)
    g = torch.Generator().manual_seed(11)
    obj.model = nn.Sequential(nn.Flatten(), nn.Linear(3 * 32 * 32, 64))
    obj.means = torch.randn(n_classes, 64, generator=g)
    obj.covs_inverted = torch.stack([torch.eye(64) * (1.0 + 0.1 * i)
                                     for i in range(n_classes)])
    obj.classes_in_tasks = [n_classes]
    obj.task_offset = [0]
    obj.is_normalization = bool(normalize)
    obj.classifier = classifier
    obj.pseudo_head = None
    obj.device = torch.device("cpu")
    obj._h6ps_bank_v2 = bank
    return obj


def _manual_official_dist(features, means, covs_inverted, normalize):
    if normalize:
        diff = torch.nn.functional.normalize(features.unsqueeze(1), p=2, dim=-1) \
            - torch.nn.functional.normalize(means.unsqueeze(0), p=2, dim=-1)
    else:
        diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)


def _make_sc(class_ids, seed=3, valid=(True, True)):
    sc = h6ps.TaskSidecar()
    sc.class_ids = list(class_ids)
    sc.prototypes = torch.eye(len(class_ids), h6ps.EMBED_DIM)
    sc.b = torch.full((len(class_ids),), -10.0)
    sc.q = torch.full((len(class_ids),), -9.0)
    sc.valid = torch.tensor(list(valid), dtype=torch.bool)
    sc.frozen = True
    sc.train_meta = {"nepochs": 1, "seed": int(seed)}
    return sc


class TestH6PSV2(unittest.TestCase):
    # 1 — official runner reachability (patch_eval_official both branches)
    def test_01_official_runner_reachability(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "fsccl74"))
        import run_h6_reset as R
        original = bicyc_lebt.Appr.eval
        base_calls = []
        lebt_calls = []
        bank_calls = []

        class _FakeBank:
            def residual_official(self, images, dist, seen_classes):
                bank_calls.append(tuple(dist.shape))
                return torch.zeros_like(dist)

        class _PatchedLEBT(bicyc.Appr):
            lebt_active = False
            _h6ps_bank_v2 = _FakeBank()
            _official_history = []
            lebt_scope = "full"

            def eval(self, t, val_loader):
                lebt_calls.append(t)
                return original(self, t, val_loader)

            def snapshot(self, tag):
                pass

        obj = object.__new__(_PatchedLEBT)
        obj.__dict__.update(_stub_appr(n_classes=4, bank=_FakeBank()).__dict__)
        obj._lebt = obj
        obj._h6ps_bank_v2 = _FakeBank()
        loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
        with mock.patch.object(bicyc_lebt.Appr, "eval"):
            R.patch_eval_official()
            try:
                obj.lebt_active = False
                out_off = bicyc_lebt.Appr.eval(obj, 0, loader)
                self.assertEqual(len(lebt_calls), 1)
                self.assertEqual(len(bank_calls), 2)
                obj.lebt_active = True
                out_on = bicyc_lebt.Appr.eval(obj, 0, loader)
                self.assertEqual(len(lebt_calls), 1)  # bypassed
                self.assertEqual(len(bank_calls), 4)  # one per batch
            finally:
                bicyc_lebt.Appr.eval = original
        self.assertEqual(len(out_off), 3)
        self.assertEqual(len(out_on), 3)

    # 2 — default-off bit parity
    def test_02_default_off_bit_parity(self):
        obj = _stub_appr(n_classes=4, bank=None)
        loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
        preds, tgts = [], []
        with torch.no_grad():
            for images, target in loader:
                feat = obj.model(images)
                dist = _manual_official_dist(feat, obj.means, obj.covs_inverted, obj.is_normalization)
                preds.append(torch.argmin(dist, dim=1))
                tgts.append(target)
        expected = float((torch.cat(preds) == torch.cat(tgts)).float().mean())
        _, taw, tag = bicyc.Appr.eval(obj, 0, loader)
        self.assertAlmostEqual(float(tag), expected, places=6)
        self.assertAlmostEqual(float(taw), expected, places=6)
        self.assertIsNone(obj._h6ps_bank_v2)
        self.assertFalse(getattr(candidate_h6_config("legacy"), "use_plasticity_sidecar", False))

    # 3 — official distance exactness
    def test_03_official_distance_correctness(self):
        torch.manual_seed(7)
        z = torch.randn(5, 64)
        means = torch.randn(4, 64)
        P = torch.stack([torch.eye(64) * (1 + 0.2 * i) for i in range(4)])
        for norm in (True, False):
            expected = _manual_official_dist(z, means, P, norm)
            got = h6ps.official_distance(z, means, P, norm)
            self.assertTrue(torch.equal(expected, got))

    # 4 — fusion placement and identical fused logits for both predictions
    def test_04_fusion_placement(self):
        with tempfile.TemporaryDirectory() as rd:
            obj = _stub_appr(n_classes=4, bank=None)
            bank = h6ps.SidecarBank(rd, run_seed=3)
            sc = _make_sc([0, 1])
            bank.add_sidecar(sc)
            bank.gate_state[bank._key([0, 1])] = {
                "schema_version": 2, "alpha": -100.0,
                "gamma_by_class": {"0": -50.0, "1": -50.0},
                "valid_by_class": {"0": True, "1": True},
                "A": 2.0, "valid": True, "reason": None}
            obj._h6ps_bank_v2 = bank
            loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
            image_batch, target_batch = next(iter(loader))
            with torch.no_grad():
                feat = obj.model(image_batch)
                dist = _manual_official_dist(feat, obj.means, obj.covs_inverted, obj.is_normalization)
                delta = bank.residual_official(image_batch, dist, 4)
                fused = -dist + delta
            expected_tag = float((fused.argmax(1) == target_batch).float().mean())
            expected_taw = float((fused[:, :4].argmax(1) == target_batch).float().mean())
            out = bicyc.Appr.eval(obj, 0, loader)
            self.assertEqual(len(out), 3)
            self.assertAlmostEqual(float(out[2]), expected_tag, places=6)
            self.assertAlmostEqual(float(out[1]), expected_taw, places=6)

    # 5 — no task ID, all sidecars run, residual only on owned columns
    def test_05_no_task_id_and_owned_only(self):
        sig = inspect.signature(h6ps.SidecarBank.residual_official)
        self.assertNotIn("t", sig.parameters)
        self.assertNotIn("task_id", sig.parameters)
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            bank.add_sidecar(_make_sc([0, 1]))
            bank.add_sidecar(_make_sc([2, 3]))
            for cids in ([0, 1], [2, 3]):
                bank.gate_state[bank._key(cids)] = {
                    "schema_version": 2, "alpha": -100.0,
                    "gamma_by_class": {str(c): -50.0 for c in cids},
                    "valid_by_class": {str(c): True for c in cids},
                    "A": 2.0, "valid": True, "reason": None}
            imgs = torch.rand(4, 3, 32, 32)
            dist = torch.rand(4, 4) * 0.01
            delta = bank.residual_official(imgs, dist, 4)
            self.assertEqual(tuple(delta.shape), (4, 4))
            self.assertTrue(bool((delta > 0).all()))

    # 6 — class-specific fail-closed
    def test_06_class_specific_gate(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            bank.add_sidecar(_make_sc([0, 1], valid=(True, True)))
            bank.gate_state[bank._key([0, 1])] = {
                "schema_version": 2, "alpha": 10.0,
                "gamma_by_class": {"0": 20.0, "1": 5.0},
                "valid_by_class": {"0": True, "1": False},
                "A": 2.0, "valid": True, "reason": None}
            imgs = torch.rand(3, 3, 32, 32)
            dist = torch.zeros(3, 4)
            dist[:, 2] = 15.0  # u = 0 for non-owned [2,3] -> g_0=0; use u high
            dist[:, 2] = 30.0  # u = 30 > alpha -> g_0 = 1
            delta = bank.residual_official(imgs, dist, 4)
            self.assertTrue(bool((delta[:, 0] > 0).all()))
            self.assertTrue(bool((delta[:, 1] == 0).all()))
            self.assertTrue(bool((delta[:, 2:] == 0).all()))

    # 7 — official-geometry calibration and determinism
    def test_07_official_geometry_calibration(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3, is_normalization=True)
            bank.add_sidecar(_make_sc([0, 1]))
            g = torch.Generator().manual_seed(13)
            means = torch.randn(4, 64, generator=g)
            covs = torch.stack([torch.eye(64) * (0.5 + 0.2 * i) for i in range(4)])
            P = torch.stack([torch.inverse(c) for c in covs])
            rng_before = torch.get_rng_state().clone()
            bank.recalibrate_official(means, P, 4, task_index=0, covs=covs, covs_raw=covs)
            self.assertTrue(torch.equal(rng_before, torch.get_rng_state()))
            st = bank.gate_state[bank._key([0, 1])]
            self.assertEqual(st["schema_version"], 2)
            self.assertIn("gamma_by_class", st)
            self.assertIn("covariance_telemetry", st)
            self.assertTrue(st["covariance_telemetry"]["spd"])
            alpha, gammas, A = st["alpha"], dict(st["gamma_by_class"]), st["A"]
            bank.recalibrate_official(means, P, 4, task_index=0, covs=covs, covs_raw=covs)
            st2 = bank.gate_state[bank._key([0, 1])]
            self.assertEqual(alpha, st2["alpha"])
            self.assertEqual(gammas, st2["gamma_by_class"])
            self.assertEqual(A, st2["A"])
            self.assertGreater(A, 0)

    # 8 — official score scale A_t and numerical fail-closed
    def test_08_official_score_scale_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            bank.add_sidecar(_make_sc([0, 1]))
            g = torch.Generator().manual_seed(17)
            means = torch.randn(4, 64, generator=g)
            covs = torch.stack([torch.eye(64) for _ in range(4)])
            P = covs.clone()
            bank.recalibrate_official(means, P, 4)
            st = bank.gate_state[bank._key([0, 1])]
            self.assertGreater(st["A"], 0)
            # deterministic reproduction with the exact local generator progression
            gen = torch.Generator().manual_seed(3 ^ 1000003 ^ 9176)
            spreads = []
            for j in range(4):
                zs = h6ps._safe_sample_gaussian(means[j], covs[j], 128, gen)
                if j in (0, 1):
                    ell_H = -h6ps.official_distance(zs, means, P, bank.is_normalization)
                    spreads.append(float(torch.median(
                        torch.quantile(ell_H, 0.90, dim=0) - torch.quantile(ell_H, 0.10, dim=0))))
            self.assertAlmostEqual(st["A"], float(torch.median(torch.tensor(spreads))), places=5)
            # non-finite precision -> fail closed
            P_bad = P.clone(); P_bad[0, 0, 0] = float("nan")
            bank.recalibrate_official(means, P_bad, 4, covs=covs)
            st_bad = bank.gate_state[bank._key([0, 1])]
            self.assertFalse(st_bad["valid"])
            self.assertEqual(st_bad["A"], 0.0)
            delta = bank.residual_official(torch.rand(2, 3, 32, 32), torch.zeros(2, 4), 4)
            self.assertTrue(bool((delta == 0).all()))

    # 9 — freeze and no replay
    def test_09_freeze_and_gate_only_recalibration(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            sc = _make_sc([0, 1])
            bank.add_sidecar(sc)
            snap = {k: v.clone() for k, v in sc.payload().items()
                    if isinstance(v, torch.Tensor)}
            g = torch.Generator().manual_seed(19)
            means = torch.randn(6, 64, generator=g)
            covs = torch.stack([torch.eye(64) for _ in range(6)])
            bank.recalibrate_official(means[:4], covs[:4], 4)
            bank.recalibrate_official(means, covs, 6)
            now = sc.payload()
            for k, v in snap.items():
                self.assertTrue(torch.equal(v, now[k]))
            self.assertEqual(bank.gate_state[bank._key([0, 1])]["seen_classes"], 6)

    # 10 — persistence and v1 schema rejection
    def test_10_persistence_v2_and_v1_rejection(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3, is_normalization=False)
            bank.add_sidecar(_make_sc([0, 1]))
            bank.recalibrate_official(torch.randn(4, 64), torch.stack([torch.eye(64)] * 4), 4)
            man = bank.save("deadbeef", "cfg", "manifest")
            self.assertEqual(man["schema_version"], 2)
            loaded = h6ps.SidecarBank.load(rd)
            self.assertEqual(loaded.gate_state, bank.gate_state)
            self.assertEqual(loaded.is_normalization, False)
            # simulate v1 manifest
            p = os.path.join(rd, "h6_ps", "manifest.json")
            d = json.load(open(p, encoding="utf-8"))
            d["schema_version"] = 1
            json.dump(d, open(p, "w", encoding="utf-8"))
            with self.assertRaises(RuntimeError):
                h6ps.SidecarBank.load(rd)

    # 11 — config and identity isolation
    def test_11_identity_config_isolation(self):
        self.assertTrue(candidate_h6_config("H6_PS").use_plasticity_sidecar)
        for name in candidate_h6_config_ids():
            if name != "H6_PS":
                self.assertFalse(getattr(candidate_h6_config(name), "use_plasticity_sidecar", False), name)
        self.assertEqual(FROZEN_H6_EFF["GLIA_EVAL_PRIMARY"], "official")
        self.assertFalse(candidate_h6_config("H6_PS").use_two_view_flip_consistent_readout)

    # 12 — local RNG no global perturbation
    def test_12_local_rng_no_global_perturbation(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            bank.add_sidecar(_make_sc([0, 1]))
            means = torch.randn(4, 64)
            P = torch.stack([torch.eye(64)] * 4)
            torch.manual_seed(101)
            imgs_probe = torch.rand(2, 3, 32, 32)
            s0 = torch.get_rng_state().clone()
            bank.recalibrate_official(means, P, 4)
            bank.residual_official(imgs_probe, torch.zeros(2, 4), 4)
            self.assertTrue(torch.equal(s0, torch.get_rng_state()))

    # 13 — resource budget
    def test_13_resource_budget(self):
        p = sum(x.numel() for x in h6ps.TinySidecarCNN().parameters())
        self.assertLessEqual(p, h6ps.MAX_SIDECAR_PARAMS)
        self.assertLessEqual(20 * p, 8_000_000)
        self.assertEqual(h6ps.LAMBDA_PS, 0.5)
        self.assertEqual(h6ps.SCHEMA_VERSION, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
