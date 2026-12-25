"""C036: eval-only Mahalanobis self-distance gauge on the readout covariance.

Covers the C036 Verification Contract:
  1. identity gauge when S_c == Sigma_c (g_c ~ 1, calibrated == uncalibrated)
  2. exact repair of a known scale distortion (tr(inv_cal @ Sigma) == D)
  3. clamp to [0.25, 4.0] and fallback to 1.0 for degenerate g_c
  4. readout argmin follows the calibrated inverse only when the flag is on
  5. default-off bit-identical parent path and H6-AR-only config enablement
  6. stored covs/covs_inverted/means untouched (eval-only isolation)
  7. static no-forbidden-conditioning check on the gauge builder
  8. H6-AR boundary + readout dispatch smoke with JSONL diagnostics
"""
from __future__ import annotations

import ast
import contextlib
import json
import math
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.bicyc import Appr as OfficialAppr  # noqa: E402
from approach.bicyc_lebt import Appr as LEBTAppr, ca_protect_gate  # noqa: E402
from approach.bicyc_lebt_apg import Appr as ARAppr  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


_ENV_KEYS = (
    "GLIA_ASG_PROT", "GLIA_DIAG_PATH", "GLIA_LN_DIAG_PATH",
    "GLIA_DUMP_STATE_DIR", "GLIA_SAVE_MODEL_DIR",
    "GLIA_EVAL_HYBRID_EARLY_TASKS", "GLIA_EVAL_HYBRID_WEIGHT",
    "GLIA_H6_VARIANT", "GLIA_PGQ_DIAG_PATH", "GLIA_PGQ_EVAL_DIAG_PATH",
)


@contextlib.contextmanager
def clean_env(extra=None):
    saved = {k: os.environ.get(k) for k in _ENV_KEYS}
    try:
        for k in _ENV_KEYS:
            os.environ.pop(k, None)
        for k, v in (extra or {}).items():
            os.environ[k] = str(v)
        yield
    finally:
        for k in _ENV_KEYS:
            os.environ.pop(k, None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v


def _spd(D, seed=0, scale=1.0):
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(D, D, generator=g) / math.sqrt(D)
    return (A @ A.T + 0.5 * torch.eye(D)) * float(scale)


class _FakeAccuracy:
    """Deterministic stand-in for torchmetrics.Accuracy (multiclass)."""

    def __init__(self, *args, **kwargs):
        self._correct = 0
        self._total = 0

    def update(self, preds, target):
        self._correct += int((preds == target).sum().item())
        self._total += int(target.numel())

    def compute(self):
        return torch.tensor(self._correct / max(self._total, 1), dtype=torch.float32)


def _empty_diag():
    return {
        "enabled": False, "classes": 0, "g_mean": 0.0, "g_min": 0.0,
        "g_max": 0.0, "g_std": 0.0, "clipped": 0, "fallback": 0,
        "logit_shift_absmean": 0.0,
    }


def _make_readout_obj(flag, means, covs, covs_inverted, *,
                      classes_in_tasks=None, task_offset=None,
                      ca_states=None):
    obj = ARAppr.__new__(ARAppr)
    obj.device = torch.device("cpu")
    obj.model = torch.nn.Identity()
    obj.means = means
    obj.covs = covs
    obj.covs_inverted = covs_inverted
    obj.covs_inverted_readout = None
    obj._c036_diag = _empty_diag()
    obj._h6_hooks = types.SimpleNamespace(
        cfg=H6InvariantConfig(use_readout_selfdist_gauge=bool(flag)),
        telemetry=None)
    n = int(means.shape[0])
    obj.classes_in_tasks = list(classes_in_tasks or [n])
    obj.task_offset = list(task_offset or [0])
    obj.class_ca_states = (
        torch.zeros(100) if ca_states is None else ca_states)
    obj.lebt_active = True
    obj.lebt_scope = "full"
    obj._lebt = None
    return obj


class _StubLEBTController:
    def __init__(self):
        self.shadow_enabled = False
        self.shadow = {}
        self.ecafr = False
        self.ecafr_aeng = False
        self.ecafr2 = False
        self.ecafr2_dist = False
        self.ecafr3 = False
        self.ecafr3_pair = False
        self.ecafr_leng = 0.0
        self.ecaf_leng = 0.0
        self.P_A = None
        self.P_D = None
        self.r1_arm = "off"
        self.ecaf = False
        self.transport_drift = None

    def wrap(self, module, _kind):
        return module

    def ecaf_engram_loss(self, _A_g):
        return None

    def probe(self, *_args, **_kwargs):
        pass

    def glial_diag(self, t):
        return {"task": int(t), "event": "stub_lebt_ordinary"}


class _FeatureNet(torch.nn.Module):
    def __init__(self, d_in=8, s=4, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.weight = torch.nn.Parameter(torch.randn(s, d_in, generator=g) * 0.3)

    def forward(self, x):
        return x @ self.weight.t()


def _fake_official_create_distributions(self, t, trn_loader, val_loader, num_classes_in_t):
    offset = int(self.task_offset[-1]) if self.task_offset else 0
    dev = self.device
    new_m = torch.arange(1, num_classes_in_t + 1, device=dev, dtype=torch.float32)
    new_m = new_m.unsqueeze(1).expand(num_classes_in_t, self.S).clone() + 10.0 + offset
    new_c = torch.eye(self.S, device=dev).repeat(num_classes_in_t, 1, 1) * 0.4
    self.means = torch.cat([self.means, new_m.to(self.means.dtype)], dim=0)
    self.covs = torch.cat([self.covs, new_c.to(self.covs.dtype)], dim=0)
    self.covs_raw = torch.cat([self.covs_raw, new_c.to(self.covs_raw.dtype)], dim=0)
    self.task_offset = list(self.task_offset) + [offset + num_classes_in_t]
    return {"created": int(num_classes_in_t), "t": int(t)}


class TestC036ReadoutSelfdistGauge(unittest.TestCase):

    def test_c036_gauge_identity_when_calibrated(self):
        D, C = 4, 3
        covs = torch.stack([_spd(D, seed=10 + i) for i in range(C)])
        covs_inverted = torch.linalg.inv(covs)
        obj = _make_readout_obj(True, torch.zeros(C, D), covs, covs_inverted)
        with clean_env():
            obj._c036_build_readout_cov()
        self.assertTrue(obj._c036_diag["enabled"])
        self.assertEqual(obj._c036_diag["classes"], C)
        self.assertEqual(obj._c036_diag["clipped"], 0)
        self.assertEqual(obj._c036_diag["fallback"], 0)
        self.assertAlmostEqual(obj._c036_diag["g_mean"], 1.0, places=4)
        self.assertAlmostEqual(obj._c036_diag["g_min"], 1.0, places=4)
        self.assertAlmostEqual(obj._c036_diag["g_max"], 1.0, places=4)
        self.assertAlmostEqual(obj._c036_diag["g_std"], 0.0, places=5)
        self.assertAlmostEqual(obj._c036_diag["logit_shift_absmean"], 0.0, places=5)
        self.assertTrue(torch.allclose(
            obj.covs_inverted_readout, covs_inverted, atol=1e-4, rtol=1e-4))

    def test_c036_gauge_repairs_scale_distortion(self):
        D, C = 4, 2
        sigma = torch.stack([_spd(D, seed=20 + i) for i in range(C)])
        inv_sigma = torch.linalg.inv(sigma)
        for k in (0.5, 2.0):
            obj = _make_readout_obj(
                True, torch.zeros(C, D), sigma.clone(), (inv_sigma / k).clone())
            with clean_env():
                obj._c036_build_readout_cov()
            self.assertAlmostEqual(obj._c036_diag["g_mean"], 1.0 / k, places=4)
            self.assertEqual(obj._c036_diag["clipped"], 0)
            self.assertEqual(obj._c036_diag["fallback"], 0)
            cal = obj.covs_inverted_readout
            self.assertTrue(torch.allclose(cal, inv_sigma, atol=1e-4, rtol=1e-4))
            for c in range(C):
                self_distance = float(torch.trace(cal[c] @ sigma[c]))
                self.assertAlmostEqual(self_distance, float(D), delta=1e-4 * D)

    def test_c036_gauge_clamp_and_fallback(self):
        D = 3
        base = _spd(D, seed=30)
        inv_base = torch.linalg.inv(base)
        covs = base.unsqueeze(0).repeat(4, 1, 1).clone()
        covs_inverted = inv_base.unsqueeze(0).repeat(4, 1, 1).clone()
        covs_inverted[0] = inv_base * 10.0   # g = 10  -> clamp 4.0
        covs_inverted[1] = inv_base * 0.01   # g = 0.01 -> clamp 0.25
        covs_inverted[2] = -inv_base         # g = -1  -> fallback 1.0
        covs[3, 0, 0] = float("nan")         # g non-finite -> fallback 1.0
        obj = _make_readout_obj(
            True, torch.zeros(4, D), covs, covs_inverted)
        with tempfile.TemporaryDirectory() as tmp:
            diag = Path(tmp) / "lebt_s0.jsonl"
            with clean_env({"GLIA_DIAG_PATH": str(diag)}):
                obj._c036_build_readout_cov()
            self.assertEqual(obj._c036_diag["clipped"], 2)
            self.assertEqual(obj._c036_diag["fallback"], 2)
            self.assertAlmostEqual(obj._c036_diag["g_min"], 0.25, places=6)
            self.assertAlmostEqual(obj._c036_diag["g_max"], 4.0, places=6)
            self.assertAlmostEqual(
                obj._c036_diag["g_mean"], (4.0 + 0.25 + 1.0 + 1.0) / 4.0, places=6)
            cal = obj.covs_inverted_readout
            self.assertTrue(torch.allclose(
                cal[0], covs_inverted[0] / 4.0, atol=1e-5, rtol=1e-5))
            self.assertTrue(torch.allclose(
                cal[1], covs_inverted[1] / 0.25, atol=1e-5, rtol=1e-5))
            self.assertTrue(torch.allclose(
                cal[2], covs_inverted[2], atol=1e-5, rtol=1e-5))
            self.assertTrue(torch.allclose(
                cal[3], covs_inverted[3], atol=1e-5, rtol=1e-5))
            self.assertTrue(bool(torch.isfinite(cal).all()))
            lines = diag.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            rec = json.loads(lines[0])
            self.assertEqual(rec.get("event"), "c036_selfdist_gauge")
            self.assertTrue(rec.get("c036_selfdist_gauge_enabled"))
            self.assertEqual(rec.get("c036_selfdist_gauge_classes"), 4)
            self.assertEqual(rec.get("c036_selfdist_gauge_clipped"), 2)
            self.assertEqual(rec.get("c036_selfdist_gauge_fallback"), 2)
            for key in ("g_mean", "g_min", "g_max", "g_std", "logit_shift_absmean"):
                val = rec["c036_selfdist_gauge_" + key]
                self.assertTrue(math.isfinite(float(val)))

    def _readout_fixture(self):
        D = 2
        means = torch.tensor([[0.0, 0.0], [2.0, 0.0]])
        covs = torch.eye(D).unsqueeze(0).repeat(2, 1, 1)
        covs_inverted = torch.stack([torch.eye(D), 10.0 * torch.eye(D)])
        X = torch.tensor([[1.5, 0.0], [1.5, 0.0]])
        y = torch.tensor([1, 1], dtype=torch.long)
        return means, covs, covs_inverted, [(X, y)], y

    def test_c036_readout_uses_calibrated_inverse(self):
        means, covs, covs_inverted, loader, _ = self._readout_fixture()
        on = _make_readout_obj(
            True, means.clone(), covs.clone(), covs_inverted.clone(),
            classes_in_tasks=[2], task_offset=[0])
        with clean_env(), mock.patch("torchmetrics.Accuracy", _FakeAccuracy):
            _, taw_on, tag_on = ARAppr._evaluate_raw_gate(on, 0, loader)
        self.assertIsNotNone(on.covs_inverted_readout)
        # g_1 = 10 -> clamp 4 -> inv_cal[1] = 2.5 I: dist_1 = 0.625 < dist_0 = 2.25
        self.assertAlmostEqual(tag_on, 1.0, places=6)
        self.assertAlmostEqual(taw_on, 1.0, places=6)

        off = _make_readout_obj(
            False, means.clone(), covs.clone(), covs_inverted.clone(),
            classes_in_tasks=[2], task_offset=[0])
        with clean_env(), mock.patch("torchmetrics.Accuracy", _FakeAccuracy):
            _, taw_off, tag_off = ARAppr._evaluate_raw_gate(off, 0, loader)
        # raw inverse: dist_1 = 2.5 > dist_0 = 2.25 -> predicts class 0
        self.assertIsNone(off.covs_inverted_readout)
        self.assertAlmostEqual(tag_off, 0.0, places=6)
        self.assertAlmostEqual(taw_off, 0.0, places=6)

    def test_c036_default_off_bit_identical(self):
        self.assertFalse(H6InvariantConfig().use_readout_selfdist_gauge)
        self.assertFalse(candidate_h6_config("QMC-GC").use_readout_selfdist_gauge)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_readout_selfdist_gauge)
        self.assertTrue(candidate_h6_config("H6-AR").use_readout_selfdist_gauge)

        means, covs, covs_inverted, loader, y = self._readout_fixture()
        off = _make_readout_obj(
            False, means.clone(), covs.clone(), covs_inverted.clone(),
            classes_in_tasks=[2], task_offset=[0])
        with clean_env(), mock.patch("torchmetrics.Accuracy", _FakeAccuracy):
            _, taw_off, tag_off = ARAppr._evaluate_raw_gate(off, 0, loader)
        self.assertIsNone(off.covs_inverted_readout)
        with torch.no_grad():
            X = loader[0][0]
            features = off.model(X)
            diff = features.unsqueeze(1) - off.means.unsqueeze(0)
            res = diff.unsqueeze(2) @ off.covs_inverted.unsqueeze(0)
            dist = (res @ diff.unsqueeze(3)).squeeze(2).squeeze(2).clamp_min(0)
            gate = ca_protect_gate(dist, off.class_ca_states[:2], 0.08)
            preds = torch.argmax(-(dist * gate), dim=1)
            expected = float((preds == y).float().mean())
        self.assertAlmostEqual(tag_off, expected, places=7)
        self.assertAlmostEqual(taw_off, expected, places=7)
        # Disabled build is a strict no-op on the readout buffer.
        with clean_env():
            off._c036_build_readout_cov()
        self.assertIsNone(off.covs_inverted_readout)

    def test_c036_training_state_untouched(self):
        D, C = 4, 3
        covs = torch.stack([_spd(D, seed=40 + i) for i in range(C)])
        covs_inverted = torch.linalg.inv(covs) * 0.5
        means = torch.randn(C, D, generator=torch.Generator().manual_seed(41))
        covs0, inv0, means0 = covs.clone(), covs_inverted.clone(), means.clone()
        obj = _make_readout_obj(True, means, covs, covs_inverted)
        with clean_env():
            obj._c036_build_readout_cov()
        self.assertAlmostEqual(obj._c036_diag["g_mean"], 0.5, places=4)
        self.assertTrue(torch.equal(obj.covs, covs0))
        self.assertTrue(torch.equal(obj.covs_inverted, inv0))
        self.assertTrue(torch.equal(obj.means, means0))
        self.assertIsNot(obj.covs_inverted_readout, obj.covs_inverted)
        self.assertFalse(obj.covs_inverted_readout.requires_grad)
        self.assertFalse(obj.covs.requires_grad)

    def test_c036_no_forbidden_conditioning(self):
        src_path = ROOT / "src" / "approach" / "bicyc_lebt.py"
        text = src_path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        wanted = ("_c036_build_readout_cov", "_c036_selfdist_gauge_enabled")
        funcs = {}
        builder = None
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in wanted:
                funcs[node.name] = ast.get_source_segment(text, node)
                if node.name == "_c036_build_readout_cov":
                    builder = node
        self.assertEqual(set(funcs), set(wanted))
        forbidden = ("task_id", "task_position", "protocol", "epoch",
                     "num_tasks", "exemplar", "TinyImageNet")
        for name, src in funcs.items():
            for tok in forbidden:
                self.assertNotIn(tok, src, msg="%s references %s" % (name, tok))
        attrs = set()
        for node in ast.walk(builder):
            if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                    and node.value.id == "self"):
                attrs.add(node.attr)
        allowed = {"covs", "covs_inverted", "covs_inverted_readout", "_c036_diag",
                   "_h6_hooks", "_c036_emit_diagnostics",
                   "_c036_selfdist_gauge_enabled"}
        self.assertTrue(attrs.issubset(allowed), msg=str(sorted(attrs - allowed)))

    def test_c036_dispatch_smoke_jsonl_record(self):
        # Real MRO: ARAppr inherits LEBTAppr's create_distributions/readout.
        self.assertIs(ARAppr.create_distributions, LEBTAppr.create_distributions)
        self.assertIs(ARAppr._evaluate_raw_gate, LEBTAppr._evaluate_raw_gate)

        with clean_env() as _:
            with tempfile.TemporaryDirectory() as tmp:
                diag = Path(tmp) / "lebt_s0.jsonl"
                os.environ["GLIA_DIAG_PATH"] = str(diag)
                d_in, s, n_old, n_new = 8, 4, 3, 4
                obj = ARAppr.__new__(ARAppr)
                obj.device = torch.device("cpu")
                obj.S = s
                obj.N = 32
                obj.nepochs = 2
                obj.alpha = 0.0
                obj.beta = 1.0
                obj.shrink = 0.1
                obj.adaptation_strategy = "mean"
                obj.lossnorm = False
                obj._ln_acc = {"n": 0, "ce": 0.0, "kd": 0.0, "s2": 0.0}
                obj._pgq = None
                obj._lebt = _StubLEBTController()
                obj._h6_class_hops = torch.zeros(200)
                obj._h6_class_samples = torch.full((200,), 32.0)
                obj.adapter_module = None
                obj.distiller_module = None
                obj.task_offset = [0, n_old]
                obj.classes_in_tasks = [n_old, n_new]
                obj.is_normalization = False
                obj.means = torch.randn(
                    n_old, s, generator=torch.Generator().manual_seed(51)) + 1.5
                obj.covs = torch.eye(s).repeat(n_old, 1, 1) * 0.5
                obj.covs_raw = obj.covs.clone()
                obj.covs_inverted = None
                obj.covs_inverted_readout = None
                obj._c036_diag = _empty_diag()
                obj.class_ca_states = torch.zeros(100)
                obj.model = _FeatureNet(d_in=d_in, s=s, seed=7)
                obj.old_model = _FeatureNet(d_in=d_in, s=s, seed=8).eval()
                obj._h6_hooks = types.SimpleNamespace(
                    cfg=candidate_h6_config("H6-AR"), telemetry=None)
                obj.shrink_cov = lambda cov, _s: cov
                obj.lebt_active = True
                obj.lebt_scope = "full"

                g = torch.Generator().manual_seed(77)
                images = torch.randn(16, d_in, generator=g)
                labels = torch.randint(0, n_new, (16,), generator=g)
                loader = torch.utils.data.DataLoader(
                    torch.utils.data.TensorDataset(images, labels),
                    batch_size=4, shuffle=False, num_workers=0, drop_last=False)

                with mock.patch.object(OfficialAppr, "create_distributions",
                                       _fake_official_create_distributions):
                    ret = obj.create_distributions(1, loader, None, n_new)
                self.assertIsInstance(ret, dict)
                n_seen = int(obj.means.shape[0])
                self.assertEqual(n_seen, n_old + n_new)
                # Boundary invalidates the eval-only buffer until the protected
                # train_loop has refreshed covs_inverted.
                self.assertIsNone(obj.covs_inverted_readout)

                # Mirror the protected train_loop covs_inverted block.
                covs = obj.covs.clone()
                for i in range(covs.shape[0]):
                    covs[i] = obj._symmetrize(obj.shrink_cov(covs[i], 3))
                obj.covs_inverted = torch.linalg.inv(covs)

                lines_before = (diag.read_text(encoding="utf-8").splitlines()
                                if diag.exists() else [])
                self.assertEqual(len(lines_before), 1)  # stub generic lebt record
                val_y = torch.tensor([0, 1, 2, 3, 0, 1], dtype=torch.long)
                val_loader = [(images[:6].detach().clone(), val_y)]
                with mock.patch("torchmetrics.Accuracy", _FakeAccuracy):
                    _, taw, tag = ARAppr._evaluate_raw_gate(obj, 1, val_loader)
                self.assertTrue(0.0 <= float(tag) <= 1.0)
                self.assertTrue(0.0 <= float(taw) <= 1.0)

                lines_after = diag.read_text(encoding="utf-8").splitlines()
                self.assertEqual(len(lines_after), 2)
                recs = [json.loads(ln) for ln in lines_after]
                c036 = [r for r in recs if r.get("event") == "c036_selfdist_gauge"]
                self.assertEqual(len(c036), 1)
                rec = c036[0]
                self.assertTrue(rec.get("c036_selfdist_gauge_enabled"))
                self.assertEqual(rec.get("c036_selfdist_gauge_classes"), n_seen)
                self.assertGreaterEqual(int(rec.get("c036_selfdist_gauge_clipped", -1)), 0)
                self.assertGreaterEqual(int(rec.get("c036_selfdist_gauge_fallback", -1)), 0)
                for key in ("g_mean", "g_min", "g_max", "g_std", "logit_shift_absmean"):
                    val = float(rec["c036_selfdist_gauge_" + key])
                    self.assertTrue(math.isfinite(val))


if __name__ == "__main__":
    unittest.main()
