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
from torch.utils.data import BatchSampler, DataLoader, Dataset, RandomSampler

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


# --- Review-2 fixtures: worker-local RNG + probe-encoded batch order --------
class _WorkerRngDataset(Dataset):
    """Top-level picklable dataset drawing from worker-local RNG on __getitem__."""
    worker_seed = 12345

    def __init__(self, n=16, offset=0):
        self.n = n
        self.offset = offset
        g = torch.Generator().manual_seed(2 + offset)
        self.images = torch.rand(n, 3, 32, 32, generator=g)
        self.labels = [offset + (i % 2) for i in range(n)]

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        draw = float(torch.rand(()).item())
        return self.images[i], self.labels[i], i, draw


def _worker_init_fn(worker_id):
    import random as _r
    seed = int(_WorkerRngDataset.worker_seed) + worker_id * 1009
    torch.manual_seed(seed)
    _r.seed(seed)


def _collate_with_probe(batch):
    """Keep (images, targets) contract while encoding sample index + worker RNG draw."""
    images = torch.stack([b[0] for b in batch])
    labels = torch.tensor([b[1] for b in batch])
    indices = torch.tensor([b[2] for b in batch], dtype=torch.float32)
    draws = torch.tensor([b[3] for b in batch], dtype=torch.float32)
    images[:, 0, 0, 0] = indices
    images[:, 0, 0, 1] = draws
    return images, labels


def _decode_probe_batches(loader):
    out = []
    for images, _ in loader:
        out.append((images[:, 0, 0, 0].tolist(), images[:, 0, 0, 1].tolist()))
    return out


def _run_h6_two_tasks(h6ps_on: bool, extra_shared_iter: bool = False):
    """Run 2 task epochs on a persistent-worker loader with independent sampler.generator."""
    import random as _r
    torch.manual_seed(2027)
    _r.seed(2027)
    ds = _WorkerRngDataset(n=16, offset=0)
    g_sampler = torch.Generator().manual_seed(777)
    trn = DataLoader(
        ds, batch_size=4,
        sampler=RandomSampler(ds, generator=g_sampler),
        num_workers=2, persistent_workers=True,
        worker_init_fn=_worker_init_fn, collate_fn=_collate_with_probe,
    )
    val = DataLoader(_Toy(6), batch_size=3, shuffle=False)
    t0 = _decode_probe_batches(trn)
    if h6ps_on:
        sc = h6ps.TaskSidecar(seed=42)
        sc.train_task(trn, val, [0, 1], 1, 42, torch.device("cpu"))
    if extra_shared_iter:
        # Falsifiability control: what a naive Sidecar that iterates the shared
        # loader would do to worker-local RNG / sampler order.
        _decode_probe_batches(trn)
    t1 = _decode_probe_batches(trn)
    gen_state = g_sampler.get_state().clone()
    return t0, t1, gen_state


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
        bank_calls = []
        lebt_calls = []

        class _FakeBank:
            def residual_official(self, images, dist, seen_classes):
                bank_calls.append(tuple(dist.shape))
                return torch.zeros_like(dist)

        class _PatchedLEBT(bicyc_lebt.Appr):
            lebt_active = False
            _official_history = []
            lebt_scope = "full"

            def snapshot(self, tag):
                pass

        def counted_lebt(self, t, val_loader):
            lebt_calls.append(t)
            return original(self, t, val_loader)

        obj = object.__new__(_PatchedLEBT)
        obj.__dict__.update(_stub_appr(n_classes=4, bank=_FakeBank()).__dict__)
        obj._lebt = obj
        obj._h6ps_bank_v2 = _FakeBank()
        loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
        bicyc_lebt.Appr.eval = counted_lebt
        try:
            R.patch_eval_official()
            obj.lebt_active = False
            out_off = bicyc_lebt.Appr.eval(obj, 0, loader)
            self.assertEqual(len(lebt_calls), 1)
            self.assertEqual(len(bank_calls), 2)
            obj.lebt_active = True
            out_on = bicyc_lebt.Appr.eval(obj, 0, loader)
            self.assertEqual(len(lebt_calls), 1)  # patched super() bypasses LEBT eval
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
            dist[:, 2:] = 30.0  # u = min over non-owned [2,3] = 30 > alpha -> g_0 = 1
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
            bank.recalibrate_official(means, P, 4, covs=covs)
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
            bank.recalibrate_official(means[:4], covs[:4], 4, covs=covs[:4])
            bank.recalibrate_official(means, covs, 6, covs=covs)
            now = sc.payload()
            for k, v in snap.items():
                self.assertTrue(torch.equal(v, now[k]))
            self.assertEqual(bank.gate_state[bank._key([0, 1])]["seen_classes"], 6)

    # 10 — persistence and v1 schema rejection
    def test_10_persistence_v2_and_v1_rejection(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3, is_normalization=False)
            bank.add_sidecar(_make_sc([0, 1]))
            bank.recalibrate_official(torch.randn(4, 64), torch.stack([torch.eye(64)] * 4), 4, covs=torch.stack([torch.eye(64)] * 4))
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
            bank.recalibrate_official(means, P, 4, covs=P)
            bank.residual_official(imgs_probe, torch.zeros(2, 4), 4)
            self.assertTrue(torch.equal(s0, torch.get_rng_state()))

    # 13 — resource budget
    def test_13_resource_budget(self):
        p = sum(x.numel() for x in h6ps.TinySidecarCNN().parameters())
        self.assertLessEqual(p, h6ps.MAX_SIDECAR_PARAMS)
        self.assertLessEqual(20 * p, 8_000_000)
        self.assertEqual(h6ps.LAMBDA_PS, 0.5)
        self.assertEqual(h6ps.SCHEMA_VERSION, 2)


    # 14 — non-isotropic diagonal covariance: samples must match covs, not precision
    def test_14_non_isotropic_diagonal_sampling(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            bank.add_sidecar(_make_sc([0, 1]))
            d = torch.tensor([0.1, 0.5, 2.0, 4.0] + [0.3] * 60)
            covs = torch.diag(d).unsqueeze(0).repeat(4, 1, 1)
            precision = torch.diag(1.0 / d).unsqueeze(0).repeat(4, 1, 1)
            mu = torch.zeros(4, 64)
            mu[0, 0] = 3.0; mu[1, 1] = 3.0
            gen = torch.Generator().manual_seed(999)
            zs = h6ps._safe_sample_gaussian(mu[0], covs[0], 20000, gen)
            emp = torch.cov(zs.T)
            err_cov = float((emp - covs[0]).norm() / covs[0].norm())
            err_prec = float((emp - precision[0]).norm() / covs[0].norm())
            self.assertLess(err_cov, 0.05)
            self.assertGreater(err_prec, 0.5)
            bank.recalibrate_official(mu, precision, 4, covs=covs)
            st = bank.gate_state[bank._key([0, 1])]
            self.assertTrue(math.isfinite(st["alpha"]) and math.isfinite(st["A"]))
            self.assertIn("gamma_by_class", st)
            bank.recalibrate_official(mu, precision, 4, covs=covs)
            self.assertEqual(st, bank.gate_state[bank._key([0, 1])])

    # 15 — full SPD non-diagonal covariance
    def test_15_full_spd_non_diagonal_sampling(self):
        g = torch.Generator().manual_seed(31)
        A = torch.randn(4, 64, 64, generator=g)
        covs = torch.bmm(A, A.transpose(1, 2)) / 64.0 + 0.2 * torch.eye(64)
        precision = torch.stack([torch.linalg.inv(c) for c in covs])
        mu = torch.randn(4, 64, generator=g)
        gen = torch.Generator().manual_seed(888)
        zs = h6ps._safe_sample_gaussian(mu[0], covs[0], 20000, gen)
        emp = torch.cov(zs.T)
        self.assertLess(float((emp - covs[0]).norm() / covs[0].norm()), 0.06)
        self.assertGreater(float((emp - precision[0]).norm() / covs[0].norm()), 0.5)
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            bank.add_sidecar(_make_sc([0, 1]))
            bank.recalibrate_official(mu, precision, 4, covs=covs)
            self.assertIn("gamma_by_class", bank.gate_state[bank._key([0, 1])])

    # 16 — missing sample covs fails closed (no precision fallback)
    def test_16_missing_covs_fail_closed(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            bank.add_sidecar(_make_sc([0, 1]))
            P = torch.stack([torch.eye(64)] * 4)
            bank.recalibrate_official(torch.randn(4, 64), P, 4, covs=None)
            st = bank.gate_state[bank._key([0, 1])]
            self.assertFalse(st["valid"])
            self.assertEqual(st["A"], 0.0)
            self.assertIn("missing_sample_covs", st["reason"])
            delta = bank.residual_official(torch.rand(2, 3, 32, 32), torch.zeros(2, 4), 4)
            self.assertTrue(bool((delta == 0).all()))

    # 17 — sampling uses covs and scoring uses precision (regression)
    def test_17_precision_vs_covariance_regression(self):
        with tempfile.TemporaryDirectory() as rd:
            bank = h6ps.SidecarBank(rd, run_seed=3)
            bank.add_sidecar(_make_sc([0, 1]))
            d = torch.tensor([0.1, 0.5, 2.0, 4.0] + [0.3] * 60)
            covs = torch.diag(d).unsqueeze(0).repeat(4, 1, 1)
            precision = torch.diag(1.0 / d).unsqueeze(0).repeat(4, 1, 1)
            mu = torch.zeros(4, 64)
            orig_sample = h6ps._safe_sample_gaussian
            orig_dist = h6ps.official_distance
            seen_cov = []
            seen_prec = []
            def spy_sample(mean, cov, n, gen):
                seen_cov.append(cov.clone())
                return orig_sample(mean, cov, n, gen)
            def spy_dist(z, means, P, norm):
                seen_prec.append(P.clone())
                return orig_dist(z, means, P, norm)
            with mock.patch.object(h6ps, "_safe_sample_gaussian", spy_sample), \
                 mock.patch.object(h6ps, "official_distance", spy_dist):
                bank.recalibrate_official(mu, precision, 4, covs=covs)
            self.assertTrue(all(torch.equal(c, covs[0]) for c in seen_cov))
            self.assertTrue(all(torch.equal(p, precision) for p in seen_prec))

    # 18 — full Sidecar lifecycle RNG isolation
    def test_18_sidecar_lifecycle_rng_isolation(self):
        import random
        try:
            import numpy as np
            np_state = np.random.get_state()
            np_state = (np_state[0], np_state[1].copy(), *np_state[2:])
        except Exception:
            np_state = None
        py_state = random.getstate()
        torch_state = torch.get_rng_state().clone()
        cuda_states = ([torch.cuda.get_rng_state(i).clone() for i in range(torch.cuda.device_count())]
                       if torch.cuda.is_available() else None)
        trn = DataLoader(_Toy(8), batch_size=4, shuffle=True,
                         generator=torch.Generator().manual_seed(7))
        val = DataLoader(_Toy(6), batch_size=3, shuffle=False)
        loader_gen_before = trn.generator.get_state().clone()
        g_probe = torch.Generator().manual_seed(555)
        mu_probe = torch.randn(4, 64, generator=g_probe)
        imgs_probe = torch.rand(2, 3, 32, 32, generator=g_probe)
        with tempfile.TemporaryDirectory() as rd:
            sc = h6ps.TaskSidecar(seed=42)
            sc.train_task(trn, val, [0, 1], 1, 42, torch.device("cpu"))
            bank = h6ps.SidecarBank(rd, run_seed=42)
            bank.add_sidecar(sc)
            covs = torch.stack([torch.eye(64)] * 4)
            bank.recalibrate_official(mu_probe, covs, 4, covs=covs)
            bank.residual_official(imgs_probe, torch.zeros(2, 4), 4)
            sc2 = h6ps.TaskSidecar(seed=42)
            sc2.train_task(trn, val, [0, 1], 1, 42, torch.device("cpu"))
            sc3 = h6ps.TaskSidecar(seed=43)
            sc3.train_task(trn, val, [0, 1], 1, 43, torch.device("cpu"))
        # global RNG byte-identical across full Sidecar construction, training,
        # prototype extraction, margin calibration, and official calibration
        self.assertEqual(py_state, random.getstate())
        if np_state is not None:
            now = np.random.get_state()
            self.assertEqual(np_state[0], now[0])
            self.assertTrue(np.array_equal(np_state[1], now[1]))
            self.assertEqual(np_state[2:], now[2:])
        self.assertTrue(torch.equal(torch_state, torch.get_rng_state()))
        if cuda_states is not None:
            for i, st in enumerate(cuda_states):
                self.assertTrue(torch.equal(st, torch.cuda.get_rng_state(i)))
        self.assertTrue(torch.equal(loader_gen_before, trn.generator.get_state()))
        # same seed -> identical Sidecar; different seed -> different init
        for k in sc.encoder.state_dict():
            self.assertTrue(torch.equal(sc.encoder.state_dict()[k], sc2.encoder.state_dict()[k]))
        self.assertTrue(torch.equal(sc.prototypes, sc2.prototypes))
        self.assertTrue(torch.equal(sc.b, sc2.b))
        self.assertTrue(torch.equal(sc.q, sc2.q))
        self.assertFalse(torch.equal(sc.encoder.state_dict()["stem.0.weight"],
                                     sc3.encoder.state_dict()["stem.0.weight"]))
        # H6 next-task RNG draws identical whether Sidecar work ran or was skipped
        torch.manual_seed(2027)
        expected_draws = torch.randn(10)
        torch.manual_seed(2027)
        with tempfile.TemporaryDirectory() as rd:
            sc4 = h6ps.TaskSidecar(seed=99)
            sc4.train_task(trn, val, [0, 1], 1, 99, torch.device("cpu"))
        self.assertTrue(torch.equal(expected_draws, torch.randn(10)))

    # 19 — independent sampler.generator and nested batch_sampler.sampler.generator
    def test_19_independent_sampler_generator_isolation(self):
        import random
        ds = _Toy(8, offset=0)
        g_samp = torch.Generator().manual_seed(31337)
        g_nested = torch.Generator().manual_seed(4242)
        trn = DataLoader(ds, batch_size=4,
                         sampler=RandomSampler(ds, generator=g_samp), num_workers=0)
        nested = DataLoader(ds, batch_sampler=BatchSampler(
            RandomSampler(ds, generator=g_nested), batch_size=4, drop_last=False),
            num_workers=0)
        val = DataLoader(_Toy(6), batch_size=3, shuffle=False)
        self.assertIsNone(trn.generator)
        self.assertIsNone(nested.generator)
        self.assertIs(trn.sampler.generator, g_samp)
        self.assertIs(nested.batch_sampler.sampler.generator, g_nested)
        self.assertEqual(len(h6ps._loader_rng_objects((trn, nested, val))), 2)
        py_state = random.getstate()
        try:
            import numpy as np
            np_state = np.random.get_state()
            np_state = (np_state[0], np_state[1].copy(), *np_state[2:])
        except Exception:
            np_state = None
        torch_state = torch.get_rng_state().clone()
        s_samp = g_samp.get_state().clone()
        s_nested = g_nested.get_state().clone()
        sc = h6ps.TaskSidecar(seed=42)
        sc.train_task(trn, val, [0, 1], 1, 42, torch.device("cpu"))
        sc2 = h6ps.TaskSidecar(seed=43)
        sc2.train_task(nested, val, [0, 1], 1, 43, torch.device("cpu"))
        self.assertEqual(py_state, random.getstate())
        if np_state is not None:
            now = np.random.get_state()
            self.assertEqual(np_state[0], now[0])
            self.assertTrue(np.array_equal(np_state[1], now[1]))
            self.assertEqual(np_state[2:], now[2:])
        self.assertTrue(torch.equal(torch_state, torch.get_rng_state()))
        self.assertTrue(torch.equal(s_samp, g_samp.get_state()))
        self.assertTrue(torch.equal(s_nested, g_nested.get_state()))
        self.assertTrue(sc.train_meta["isolated_loaders"])
        self.assertEqual(sc.train_meta["shared_loaders_iterated"], 0)

    # 20 — persistent workers: worker-local RNG untouched + next-task actual order
    def test_20_persistent_workers_and_next_task_order_identical(self):
        t0_off, t1_off, gen_off = _run_h6_two_tasks(False)
        t0_on, t1_on, gen_on = _run_h6_two_tasks(True)
        self.assertEqual(t0_off, t0_on)
        self.assertEqual(t1_off, t1_on)
        self.assertTrue(torch.equal(gen_off, gen_on))
        # Non-vacuity: worker-local RNG genuinely advances across tasks,
        # and the falsifiability control (iterating the shared loader) changes it.
        self.assertNotEqual(t0_off, t1_off)
        _, t1_buggy, gen_buggy = _run_h6_two_tasks(True, extra_shared_iter=True)
        self.assertNotEqual(t1_off, t1_buggy)
        self.assertFalse(torch.equal(gen_off, gen_buggy))

    # 21 — combined guard: loader.generator + sampler.generator + dataset.generator
    def test_21_combined_explicit_generator_guard(self):
        import random
        ds = _Toy(8, offset=0)
        gen_ds = torch.Generator().manual_seed(11)
        ds.generator = gen_ds
        g_loader = torch.Generator().manual_seed(22)
        g_sampler = torch.Generator().manual_seed(33)
        trn = DataLoader(ds, batch_size=4, generator=g_loader,
                         sampler=RandomSampler(ds, generator=g_sampler), num_workers=0)
        val = DataLoader(_Toy(6), batch_size=3, shuffle=False)
        self.assertEqual(len(h6ps._loader_rng_objects((trn, val))), 3)
        py_state = random.getstate()
        torch_state = torch.get_rng_state().clone()
        s_ds = gen_ds.get_state().clone()
        s_ld = g_loader.get_state().clone()
        s_samp = g_sampler.get_state().clone()
        sc = h6ps.TaskSidecar(seed=77)
        sc.train_task(trn, val, [0, 1], 2, 77, torch.device("cpu"))
        self.assertEqual(py_state, random.getstate())
        self.assertTrue(torch.equal(torch_state, torch.get_rng_state()))
        self.assertTrue(torch.equal(s_ds, gen_ds.get_state()))
        self.assertTrue(torch.equal(s_ld, g_loader.get_state()))
        self.assertTrue(torch.equal(s_samp, g_sampler.get_state()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
