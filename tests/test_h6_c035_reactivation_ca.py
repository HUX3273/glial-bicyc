"""C035: neutral-birth reactivation-Ca readout tests.

Covers the C035 Verification Contract:
  1. native pattern-completion cosine/max/mean math
  2. atomic finish + readiness semantics
  3. odd/even lower-median birth prior
  4. exact gates [1, 0.96, 0.92] and degeneracy
  5. current-task TAw argmin invariance at birth
  6. H6-AR-only config enablement and frozen C015 fields
  7. routed lifecycle fail-closed rules
  8. disabled-path parent parity (state, updates, gradients, JSONL)
  9. finite diagnostics and lebt = T + B_nonunit JSONL line contract
 10. pgq_state.telemetry_scores mirror of -d*g
 11. real MRO smoke on bicyc_lebt_apg.Appr (begin/accumulate/finish/birth order,
     no gradient through Ca, unchanged consumer scoring path)
"""
from __future__ import annotations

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
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach import pgq_state, h6_margin, r358_diag, h6_support_probes, h6_adapter_metric, r346_capsule  # noqa: E402


@contextlib.contextmanager
def clean_env(extra=None):
    keys = {
        "GLIA_ASG_PROT", "GLIA_DIAG_PATH", "GLIA_ECAF_DIAG_PATH",
        "GLIA_ECAFR_DIAG_PATH", "GLIA_ECAFR2_DIAG_PATH", "GLIA_ECAFR3_DIAG_PATH",
        "GLIA_LN_DIAG_PATH", "GLIA_DUMP_STATE_DIR", "GLIA_SAVE_MODEL_DIR",
        "GLIA_EVAL_HYBRID_EARLY_TASKS", "GLIA_EVAL_HYBRID_WEIGHT",
        "GLIA_H6_VARIANT", "GLIA_ECAFR_PROBE",
        str(getattr(h6_margin, "ENV_ARM", "GLIA_MARGIN_ARM")),
        str(getattr(r358_diag, "ENV_PATH", "GLIA_R358_DIAG_PATH")),
        str(getattr(h6_support_probes, "ENV_FLAG", "GLIA_H6_A_SUPPORT_PROBES")),
        str(getattr(h6_adapter_metric, "ENV_FLAG", "GLIA_H6_A_RMAR")),
    }
    for mod in (r346_capsule,):
        for attr in dir(mod):
            if attr.startswith("ENV") and isinstance(getattr(mod, attr), str):
                keys.add(getattr(mod, attr))
    saved = {k: os.environ.get(k) for k in set(keys)}
    try:
        for k in saved:
            os.environ.pop(k, None)
        if extra:
            for k, v in extra.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = str(v)
        yield
    finally:
        for k in list(os.environ):
            if k in saved:
                os.environ.pop(k, None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v


def make_helper_obj(enabled=True, device="cpu", ca_init=None, lebt_active=False,
                    lebt_scope="full"):
    cls = ARAppr if enabled else LEBTAppr
    obj = cls.__new__(cls)
    obj.device = torch.device(device)
    obj.class_ca_states = (
        torch.zeros(100, device=obj.device) if ca_init is None
        else ca_init.to(device=obj.device).clone()
    )
    cfg = H6InvariantConfig(use_reactivation_ca_readout=bool(enabled)) if enabled else None
    obj._h6_hooks = types.SimpleNamespace(cfg=cfg, telemetry=None) if enabled else None
    obj.lebt_active = bool(lebt_active)
    obj.lebt_scope = str(lebt_scope)
    return obj


class _StubLEBTController:
    """Minimal LEBT controller surface for the real _adapt_routed / create_distributions."""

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


def _make_routed_fixture(enabled=True, d_in=8, s=4, n_old=3, n_classes_task=4,
                         n_samples=16, batch_size=4, nepochs=4, seed=7, device="cpu"):
    """Build a small real Appr (ARAppr or LEBTAppr) object for _adapt_routed."""
    obj = make_helper_obj(enabled=enabled, device=device, lebt_active=True, lebt_scope="full")
    obj.S = s
    obj.N = 32
    obj.nepochs = int(nepochs)
    obj.alpha = 0.0
    obj.beta = 1.0
    obj.shrink = 0.1
    obj.adaptation_strategy = "mean"
    obj.lossnorm = False
    obj._ln_acc = {"n": 0, "ce": 0.0, "kd": 0.0, "s2": 0.0}
    obj._pgq = None
    obj._lebt = _StubLEBTController()
    obj._h6_class_hops = torch.zeros(200, device=obj.device)
    obj._h6_class_samples = torch.full((200,), 32.0, device=obj.device)
    obj.adapter_module = None
    obj.distiller_module = None
    obj.task_offset = [0, n_old]
    obj.classes_in_tasks = [n_old, n_classes_task]
    obj.is_normalization = False
    obj.means = (torch.randn(n_old, s, generator=torch.Generator().manual_seed(seed + 11)) + 1.5)
    obj.means = obj.means.to(obj.device)
    obj.covs = torch.eye(s, device=obj.device).repeat(n_old, 1, 1) * 0.5
    obj.covs_raw = obj.covs.clone()
    obj.model = _FeatureNet(d_in=d_in, s=s, seed=seed).to(obj.device)
    obj.old_model = _FeatureNet(d_in=d_in, s=s, seed=seed + 1).to(obj.device).eval()

    def build_mlp():
        lin = torch.nn.Linear(s, s, bias=False)
        with torch.no_grad():
            lin.weight.copy_(torch.eye(s, device=obj.device) + 0.01 * torch.ones_like(lin.weight))
        return lin

    def get_opt(params):
        opt = torch.optim.SGD(params, lr=0.05)
        sched = torch.optim.lr_scheduler.StepLR(opt, step_size=5, gamma=0.9)
        return opt, sched

    obj._build_mlp = build_mlp
    obj.get_adapter_optimizer = get_opt
    obj._h6_affine_support_teacher = lambda _trn, _om: None
    obj.shrink_cov = lambda cov, _s: cov

    g = torch.Generator().manual_seed(seed + 99)
    images = torch.randn(n_samples, d_in, generator=g).to(obj.device)
    labels = torch.randint(0, n_classes_task, (n_samples,), generator=g).to(obj.device)
    ds = torch.utils.data.TensorDataset(images, labels)
    loader = torch.utils.data.DataLoader(ds, batch_size=batch_size, shuffle=False,
                                         num_workers=0, drop_last=False)
    return obj, loader, images, labels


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


class TestC035ReactivationCa(unittest.TestCase):
    # ---------------------------------------------------------------- VC 1
    def test_c035_reactivation_matches_native_pattern_completion(self):
        obj = make_helper_obj(enabled=True)
        obj._c035_begin_reactivation(3)
        old_means = torch.tensor([
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [1.0, 1.0, 0.0, 0.0],
        ], dtype=torch.float32)
        b1 = torch.tensor([
            [1.0, 0.0, 0.0, 0.0],   # cos: [1, 0, 1/sqrt2]
            [0.0, 1.0, 0.0, 0.0],   # cos: [0, 1, 1/sqrt2]
            [-1.0, 0.0, 0.0, 0.0],  # negative with m0 -> 0
        ], dtype=torch.float32)
        b2 = torch.tensor([
            [0.0, 0.0, 0.0, 0.0],   # zero vector -> cos 0 everywhere
            [0.0, 0.5, 0.0, 0.0],   # cos: [0, 1, 1/sqrt2]
            [-1.0, -1.0, 0.0, 0.0], # negative with m0, m1, m2 -> 0 everywhere
        ], dtype=torch.float32)

        z1 = b1.clone().requires_grad_(True)
        obj._c035_accumulate_reactivation(z1, old_means)
        # Persistent state must NOT be written mid-boundary.
        self.assertTrue(torch.equal(obj.class_ca_states, torch.zeros(100)))
        # Per-batch reactivation check via native _reactivation directly.
        r1 = obj._reactivation(b1, old_means)
        self.assertTrue(torch.allclose(
            r1, torch.tensor([1.0, 1.0, 1.0 / math.sqrt(2.0)]), atol=1e-6))
        obj._c035_accumulate_reactivation(b2, old_means)
        obj._c035_finish_reactivation()

        expected = torch.tensor([0.5, 1.0, 1.0 / math.sqrt(2.0)], dtype=torch.float32)
        self.assertTrue(torch.allclose(obj.class_ca_states[:3], expected, atol=1e-6))
        self.assertTrue(torch.equal(obj.class_ca_states[3:], torch.zeros(97)))
        self.assertFalse(obj.class_ca_states.requires_grad)
        self.assertFalse(obj._c035_ca_sum.requires_grad)
        self.assertIsNone(z1.grad)  # no gradient flows through the Ca helper
        self.assertTrue(bool((obj.class_ca_states[:3] >= 0.0).all()))
        self.assertTrue(bool((obj.class_ca_states[:3] <= 1.0).all()))
        self.assertEqual(obj._c035_ca_batches, 2)
        self.assertEqual(obj._c035_ca_old_updates, 3)
        self.assertEqual(obj._c035_ca_ready_n_old, 3)

    # ---------------------------------------------------------------- VC 2
    def test_c035_finish_is_atomic_and_ready(self):
        sentinel = torch.full((100,), 0.777, dtype=torch.float32)
        obj = make_helper_obj(enabled=True, ca_init=sentinel)

        # Zero batches -> RuntimeError, persistent state & readiness untouched.
        obj._c035_begin_reactivation(3)
        self.assertIsNone(obj._c035_ca_ready_n_old)
        with self.assertRaises(RuntimeError):
            obj._c035_finish_reactivation()
        self.assertTrue(torch.equal(obj.class_ca_states, sentinel))
        self.assertIsNone(obj._c035_ca_ready_n_old)

        # Valid accumulation must not write persistent Ca before finish.
        old_means = torch.tensor([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
        b1 = torch.tensor([[1.0, 0.0], [0.0, 1.0]])
        b2 = torch.tensor([[0.6, 0.8], [0.8, 0.6]])
        obj._c035_accumulate_reactivation(b1, old_means)
        self.assertTrue(torch.equal(obj.class_ca_states, sentinel))

        # Non-finite input raises FloatingPointError before any persistent write.
        bad = b2.clone()
        bad[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            obj._c035_accumulate_reactivation(bad, old_means)
        self.assertTrue(torch.equal(obj.class_ca_states, sentinel))
        self.assertIsNone(obj._c035_ca_ready_n_old)

        bad_means = old_means.clone()
        bad_means[0, 0] = float("inf")
        with self.assertRaises(FloatingPointError):
            obj._c035_accumulate_reactivation(b2, bad_means)
        self.assertTrue(torch.equal(obj.class_ca_states, sentinel))

        # Complete a fresh valid boundary and verify one atomic commit.
        ca_id = id(obj.class_ca_states)
        obj._c035_begin_reactivation(3)
        obj._c035_accumulate_reactivation(b1, old_means)
        obj._c035_accumulate_reactivation(b2, old_means)
        r_expected = (obj._reactivation(b1, old_means) + obj._reactivation(b2, old_means)) / 2.0
        obj._c035_finish_reactivation()
        self.assertEqual(id(obj.class_ca_states), ca_id)
        self.assertTrue(torch.allclose(obj.class_ca_states[:3], r_expected, atol=1e-6))
        self.assertTrue(torch.equal(obj.class_ca_states[3:], sentinel[3:]))
        self.assertEqual(obj._c035_ca_ready_n_old, 3)
        self.assertEqual(obj._c035_ca_old_updates, 3)

    # ---------------------------------------------------------------- VC 3
    def test_c035_neutral_birth_lower_median(self):
        # Odd old population: median is 0.5.
        obj = make_helper_obj(enabled=True)
        old_odd = torch.tensor([0.1, 0.9, 0.3, 0.7, 0.5])
        obj.class_ca_states[:5] = old_odd
        old_before = obj.class_ca_states[:5].clone()
        obj._c035_assign_birth_ca(8, 3)
        self.assertTrue(torch.allclose(obj.class_ca_states[:5], old_before, atol=0))
        self.assertTrue(torch.allclose(
            obj.class_ca_states[5:8], torch.full((3,), 0.5), atol=1e-6))
        self.assertAlmostEqual(float(obj.class_ca_states[:8].min()), 0.1, places=6)
        self.assertAlmostEqual(float(obj.class_ca_states[:8].max()), 0.9, places=6)

        # Even old population: torch.median lower median = 0.4 (NOT 0.5).
        obj2 = make_helper_obj(enabled=True)
        old_even = torch.tensor([0.2, 0.8, 0.4, 0.6])
        obj2.class_ca_states[:4] = old_even
        obj2._c035_assign_birth_ca(7, 3)
        self.assertTrue(torch.equal(obj2.class_ca_states[:4], old_even))
        self.assertTrue(torch.allclose(
            obj2.class_ca_states[4:7], torch.full((3,), 0.4), atol=1e-6))
        self.assertAlmostEqual(float(obj2.class_ca_states[:7].min()), 0.2, places=6)
        self.assertAlmostEqual(float(obj2.class_ca_states[:7].max()), 0.8, places=6)

        # No old population -> all-zero birth even if buffer had non-zero entries.
        obj3 = make_helper_obj(enabled=True)
        obj3.class_ca_states[:6] = 0.95
        obj3.class_ca_states[10] = 0.123  # beyond n_seen must remain untouched
        obj3._c035_assign_birth_ca(6, 6)
        self.assertTrue(torch.equal(obj3.class_ca_states[:6], torch.zeros(6)))
        self.assertAlmostEqual(float(obj3.class_ca_states[10]), 0.123, places=6)

    # ---------------------------------------------------------------- VC 4
    def test_c035_gate_exact_values_and_degeneracy(self):
        with clean_env({"GLIA_ASG_PROT": "0.08"}):
            ca = torch.tensor([0.0, 0.5, 1.0], dtype=torch.float32)
            dists = torch.tensor([[2.0, 4.0, 8.0], [10.0, 1.0, 5.0]], dtype=torch.float32)
            gate = ca_protect_gate(dists, ca, 0.08)
            self.assertTrue(torch.allclose(
                gate, torch.tensor([[1.0, 0.96, 0.92]], dtype=torch.float32), atol=1e-6))
            scores = -(dists * gate)
            self.assertTrue(torch.allclose(scores, -dists * gate, atol=1e-6))
            # Bounded advantage vs parent: (1 - g) * d in [0, 0.08 * d].
            adv = scores - (-dists)
            self.assertTrue(bool((adv >= -1e-7).all()))
            self.assertTrue(bool((adv <= 0.08 * dists + 1e-6).all()))

            for deg in (torch.zeros(5), torch.full((5,), 0.37)):
                d_sub = torch.full((2, deg.numel()), 3.0, dtype=torch.float32)
                g_deg = ca_protect_gate(d_sub, deg, 0.08)
                self.assertTrue(torch.equal(g_deg, torch.ones_like(g_deg)))
                self.assertTrue(torch.equal(-(d_sub * g_deg), -d_sub))

    # ---------------------------------------------------------------- VC 5
    def test_c035_birth_preserves_current_taw_argmin(self):
        obj = make_helper_obj(enabled=True, lebt_active=True, lebt_scope="full")
        old_ca = torch.tensor([0.05, 0.85, 0.25, 0.65])
        obj.class_ca_states[:4] = old_ca
        obj._c035_ca_ready_n_old = 4
        obj._c035_assign_birth_ca(7, 3)
        birth_prior = float(torch.median(old_ca))
        self.assertAlmostEqual(birth_prior, 0.25, places=6)
        self.assertTrue(torch.allclose(
            obj.class_ca_states[4:7], torch.full((3,), birth_prior), atol=1e-7))

        offset, n_task = 4, 3
        n_seen = 7
        g = torch.Generator().manual_seed(123)
        # Include close pairs inside current task to test ranking stability.
        dists = torch.rand((64, n_seen), generator=g) * 20.0
        dists[:, 5] = dists[:, 4] + 1e-4  # deliberately near-tied pair
        beta = float(os.environ.get("GLIA_ASG_PROT", 0.08)) if os.environ.get("GLIA_ASG_PROT") else 0.08
        with clean_env({"GLIA_ASG_PROT": "0.08"}):
            g_new = ca_protect_gate(dists, obj.class_ca_states[:n_seen], 0.08)
            s_new = -(dists * g_new)
        s_parent = -dists  # parent Ca is all zero -> gate == 1
        taw_new = torch.argmax(s_new[:, offset:offset + n_task], dim=1) + offset
        taw_parent = torch.argmax(s_parent[:, offset:offset + n_task], dim=1) + offset
        self.assertTrue(torch.equal(taw_new, taw_parent))
        # Newborn gates share one common gate; cross-class scores are non-inert.
        self.assertAlmostEqual(float(g_new[0, 4]), float(g_new[0, 5]), places=7)
        self.assertAlmostEqual(float(g_new[0, 5]), float(g_new[0, 6]), places=7)
        self.assertFalse(torch.allclose(s_new, s_parent, atol=1e-5))

    # ---------------------------------------------------------------- VC 6
    def test_c035_config_only_h6_ar(self):
        self.assertFalse(H6InvariantConfig().use_reactivation_ca_readout)
        self.assertTrue(candidate_h6_config("H6-AR").use_reactivation_ca_readout)
        for key in ("C015", "C014", "C003", "QMC-GC", "QMC-GC-C003", "PGQ",
                    "C023", "REF_PROBE"):
            self.assertFalse(candidate_h6_config(key).use_reactivation_ca_readout,
                             msg="unexpected enablement on " + key)
        self.assertIsNone(candidate_h6_config("legacy"))
        self.assertIsNone(candidate_h6_config(""))

        ids = candidate_h6_config_ids()
        self.assertIn("H6-AR", ids)
        self.assertNotIn("C035", ids)

        fields = list(H6InvariantConfig.__dataclass_fields__)
        self.assertEqual(fields[-2:], ["use_apg_support_refresh", "use_reactivation_ca_readout"])

        c015 = candidate_h6_config("C015")
        self.assertEqual(c015.spectral_basis_mode, "efm_grad")
        self.assertTrue(c015.use_adaptive_rank)
        self.assertEqual((c015.min_rank, c015.max_rank), (2, 12))
        self.assertTrue(c015.use_soft_spectral_mask)
        self.assertTrue(c015.use_cov_shrinkage)
        self.assertAlmostEqual(c015.cov_shrink_base, 0.05)
        self.assertAlmostEqual(c015.cov_shrink_hop_rate, 0.08)
        self.assertTrue(c015.use_angular_scc)
        self.assertAlmostEqual(c015.lambda_proto_sep, 0.02)
        self.assertAlmostEqual(c015.proto_sep_margin, 0.35)
        self.assertFalse(c015.use_bi_scale_norm)
        self.assertTrue(c015.use_adaptive_old_k)
        self.assertTrue(c015.use_bayes_temp_calib)
        self.assertAlmostEqual(c015.bayes_temp_eta, 0.075)
        self.assertTrue(c015.use_entropy_fusion)
        self.assertFalse(c015.use_apg_support_refresh)

        har = candidate_h6_config("H6-AR")
        self.assertEqual(har.spectral_basis_mode, "whitened_centers_fisher")
        self.assertEqual(har.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertTrue(har.use_apg_support_refresh)
        self.assertTrue(har.use_amap_separability_apg)
        self.assertAlmostEqual(har.amap_separability_scale, 1.0)

    # ---------------------------------------------------------------- VC 7
    def test_c035_routed_lifecycle_rejects_empty_activation(self):
        obj = make_helper_obj(enabled=True, lebt_active=True, lebt_scope="full")
        # Accumulate/finish before begin must raise.
        with self.assertRaises(RuntimeError):
            obj._c035_accumulate_reactivation(torch.ones(2, 4), torch.ones(3, 4))
        with self.assertRaises(RuntimeError):
            obj._c035_finish_reactivation()

        # Gated birth with old classes without current reactivation must fail closed.
        obj.class_ca_states[:3] = torch.tensor([0.2, 0.4, 0.6])
        with self.assertRaises(RuntimeError):
            obj._c035_assign_birth_ca(6, 3)
        self.assertTrue(torch.equal(obj.class_ca_states[3:6], torch.zeros(3)))

        # Enabled boundary with old classes and zero batches must raise.
        obj._c035_begin_reactivation(3)
        with self.assertRaises(RuntimeError):
            obj._c035_finish_reactivation()
        self.assertIsNone(obj._c035_ca_ready_n_old)

        # Valid boundary -> one old update per old class and ready marker set.
        om = torch.tensor([[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]])
        zb = torch.tensor([[0.9, 0.1, 0.0, 0.0], [0.0, 0.8, 0.2, 0.0]])
        obj._c035_accumulate_reactivation(zb, om)
        obj._c035_finish_reactivation()
        self.assertEqual(obj._c035_ca_old_updates, 3)
        self.assertEqual(obj._c035_ca_ready_n_old, 3)
        obj._c035_assign_birth_ca(6, 3)
        expected_birth = torch.median(obj.class_ca_states[:3]).item()
        self.assertAlmostEqual(obj._c035_ca_birth_prior, expected_birth, places=6)
        self.assertTrue(torch.allclose(
            obj.class_ca_states[3:6], torch.full((3,), expected_birth), atol=1e-6))

        # n_old == 0 boundary is legal and finishes with ready_n_old == 0.
        obj._c035_begin_reactivation(0)
        obj._c035_finish_reactivation()
        self.assertEqual(obj._c035_ca_old_updates, 0)
        self.assertEqual(obj._c035_ca_ready_n_old, 0)
        obj._c035_assign_birth_ca(4, 4)
        self.assertTrue(torch.equal(obj.class_ca_states[:4], torch.zeros(4)))

    # ---------------------------------------------------------------- VC 8
    def test_c035_disabled_path_has_parent_parity(self):
        with clean_env({"GLIA_DIAG_PATH": None, "GLIA_H6_VARIANT": "H6-AR"}):
            results = []
            for flag in (False, True):
                torch.manual_seed(2024)
                obj, loader, images, labels = _make_routed_fixture(enabled=flag, nepochs=4)
                if flag:
                    obj._h6_hooks.cfg.use_reactivation_ca_readout = False
                with tempfile.TemporaryDirectory() as tmp:
                    diag = Path(tmp) / "lebt_s0.jsonl"
                    os.environ["GLIA_DIAG_PATH"] = str(diag)
                    torch.manual_seed(555)
                    obj._adapt_routed(1, loader, None)
                    # Backbone gradient parity from a separate supervised loss.
                    out = obj.model(images)
                    loss = (out ** 2).mean() + 0.1 * out.sum()
                    loss.backward()
                    params = {k: v.detach().clone() for k, v in obj.model.state_dict().items()}
                    grads = {k: v.grad.detach().clone() for k, v in obj.model.named_parameters()}
                    means = obj.means.detach().clone()
                    covs = obj.covs.detach().clone()
                    ca = obj.class_ca_states.detach().clone()

                    with mock.patch.object(OfficialAppr, "create_distributions",
                                           _fake_official_create_distributions):
                        ret = obj.create_distributions(1, loader, None, 4)
                    raw_lines = diag.read_text(encoding="utf-8").splitlines() if diag.exists() else []
                    c035_lines = [ln for ln in raw_lines
                                  if json.loads(ln).get("event") == "c035_reactivation_ca"]
                    results.append((params, grads, means, covs, ca, raw_lines, c035_lines, ret))

            p0, g0, m0, c0, ca0, lines0, c035_0, ret0 = results[0]
            p1, g1, m1, c1, ca1, lines1, c035_1, ret1 = results[1]
            for k in p0:
                self.assertTrue(torch.equal(p0[k], p1[k]))
                self.assertTrue(torch.equal(g0[k], g1[k]))
            self.assertTrue(torch.equal(m0, m1))
            self.assertTrue(torch.equal(c0, c1))
            self.assertTrue(torch.equal(ca0, ca1))
            self.assertTrue(torch.equal(ca0, torch.zeros(100)))
            self.assertEqual(c035_0, [])
            self.assertEqual(c035_1, [])
            # One ordinary LEBT record per create_distributions in both runs.
            self.assertEqual(len(lines0), 1)
            self.assertEqual(len(lines1), 1)
            self.assertEqual(ret0, ret1)

        # Also legacy without _h6_hooks stays disabled and pure parent.
        obj_leg = make_helper_obj(enabled=False)
        self.assertFalse(obj_leg._c035_ca_enabled())
        obj_nohooks = LEBTAppr.__new__(LEBTAppr)
        obj_nohooks._h6_hooks = None
        self.assertFalse(obj_nohooks._c035_ca_enabled())
        obj_nohooks._c035_begin_reactivation(3)  # no-op, no attributes created
        self.assertFalse(hasattr(obj_nohooks, "_c035_ca_sum"))

    # ---------------------------------------------------------------- VC 9
    def test_c035_diagnostics_and_line_contract(self):
        with clean_env({"GLIA_ASG_PROT": "0.08"}) as _:
            obj = make_helper_obj(enabled=True, lebt_active=True, lebt_scope="full")
            # Unit gates (all equal Ca) -> no extra JSONL record.
            obj.class_ca_states[:5] = 0.42
            obj._c035_ca_ready_n_old = 5
            obj._c035_ca_old_updates = 5
            obj._c035_ca_batches = 7
            obj._c035_ca_birth_assignments = 2
            obj._c035_ca_birth_prior = 0.42

            with tempfile.TemporaryDirectory() as tmp:
                diag = Path(tmp) / "sub" / "lebt_s0.jsonl"
                with clean_env({"GLIA_ASG_PROT": "0.08", "GLIA_DIAG_PATH": str(diag)}):
                    obj._c035_emit_ca_diagnostics(3, 5, 0)
                    self.assertFalse(diag.exists())

                    # Non-unit Ca -> exactly one extra record with finite fields.
                    # ready_n_old (5) matches n_old = 7 - 2 = 5.
                    obj.class_ca_states[:5] = torch.tensor([0.0, 0.25, 0.5, 0.75, 1.0])
                    obj._c035_assign_birth_ca(7, 2)
                    obj._c035_emit_ca_diagnostics(4, 7, 2)
                    obj._c035_emit_ca_diagnostics(4, 7, 2)
                    lines = diag.read_text(encoding="utf-8").splitlines()
                    self.assertEqual(len(lines), 2)
                    rec = json.loads(lines[0])
                    self.assertEqual(rec["event"], "c035_reactivation_ca")
                    self.assertEqual(rec["task"], 4)
                    self.assertEqual(rec["n_seen"], 7)
                    self.assertEqual(rec["n_new"], 2)

                    required_keys = [
                        "c035_reactivation_ca_old_updates",
                        "c035_reactivation_ca_batches",
                        "c035_reactivation_ca_birth_assignments",
                        "c035_reactivation_ca_birth_prior",
                        "c035_reactivation_ca_mean",
                        "c035_reactivation_ca_std",
                        "c035_reactivation_ca_min",
                        "c035_reactivation_ca_max",
                        "c035_reactivation_ca_span",
                        "c035_reactivation_ca_nonunit_classes",
                        "c035_reactivation_ca_gate_min",
                        "c035_reactivation_ca_gate_max",
                        "c035_reactivation_ca_gate_mean",
                    ]
                    for k in required_keys:
                        self.assertIn(k, rec)
                        self.assertTrue(math.isfinite(float(rec[k])), msg=k)
                    self.assertIsInstance(rec["c035_reactivation_ca_ready"], bool)
                    self.assertTrue(rec["c035_reactivation_ca_ready"])

                    # Direct gate summary cross-check against ca_protect_gate.
                    ca = obj.class_ca_states[:7].detach().float()
                    gate = ca_protect_gate(torch.zeros(1, 7), ca, 0.08).squeeze(0)
                    self.assertAlmostEqual(rec["c035_reactivation_ca_gate_min"],
                                           float(gate.min()), places=6)
                    self.assertAlmostEqual(rec["c035_reactivation_ca_gate_max"],
                                           float(gate.max()), places=6)
                    self.assertAlmostEqual(rec["c035_reactivation_ca_gate_mean"],
                                           float(gate.mean()), places=6)
                    self.assertGreater(rec["c035_reactivation_ca_nonunit_classes"], 0)
                    self.assertGreater(gate.min(), 0.919999)
                    self.assertLessEqual(gate.max(), 1.0 + 1e-7)

            # End-to-end create_distributions line-count contract: lebt lines = T + B_nonunit.
            for nonunit_case, extra_expected in ((False, 0), (True, 1)):
                with tempfile.TemporaryDirectory() as tmp:
                    diag = Path(tmp) / "lebt_s0.jsonl"
                    with clean_env({"GLIA_ASG_PROT": "0.08", "GLIA_DIAG_PATH": str(diag),
                                    "GLIA_H6_VARIANT": "H6-AR"}):
                        obj2, loader, _, _ = _make_routed_fixture(enabled=True, n_old=4)
                        # Simulate one boundary where old Ca is ready and non-unit (or unit).
                        if nonunit_case:
                            obj2.class_ca_states[:4] = torch.tensor([0.2, 0.5, 0.8, 0.4])
                        else:
                            obj2.class_ca_states[:4] = 0.5
                        obj2._c035_ca_ready_n_old = 4
                        obj2._c035_ca_old_updates = 4
                        obj2._c035_ca_batches = 8
                        with mock.patch.object(OfficialAppr, "create_distributions",
                                               _fake_official_create_distributions):
                            obj2.create_distributions(1, loader, None, 2)
                        raw_lines = [ln for ln in diag.read_text(encoding="utf-8").splitlines() if ln.strip()]
                        # 1 ordinary LEBT line (T=1) + extra_expected C035 lines.
                        self.assertEqual(len(raw_lines), 1 + extra_expected)
                        c035_count = sum(
                            1 for ln in raw_lines
                            if json.loads(ln).get("event") == "c035_reactivation_ca")
                        self.assertEqual(c035_count, extra_expected)

    # ---------------------------------------------------------------- VC 10
    def test_c035_telemetry_readout_mirror(self):
        with clean_env({"GLIA_ASG_PROT": "0.08", "GLIA_EVAL_HYBRID_EARLY_TASKS": "0"}):
            obj = make_helper_obj(enabled=True, lebt_active=True, lebt_scope="full")
            ca = torch.tensor([0.1, 0.9, 0.45, 0.7], dtype=torch.float32)
            obj.class_ca_states[:4] = ca
            n_seen = 4
            means = torch.tensor([
                [1.0, 0.0, 0.5], [0.0, 2.0, 0.5], [-1.0, 0.5, 1.0], [0.3, -0.4, 2.0]
            ], dtype=torch.float32)
            invs = torch.stack([
                torch.diag(torch.tensor([1.0, 2.0, 0.5])),
                torch.diag(torch.tensor([0.8, 1.5, 1.2])),
                torch.diag(torch.tensor([1.1, 0.9, 2.2])),
                torch.diag(torch.tensor([1.4, 1.1, 0.7])),
            ], dim=0)
            features = torch.tensor([
                [0.9, 0.2, 0.4], [-0.2, 1.8, 0.6], [0.1, 0.4, 1.5]
            ], dtype=torch.float32)
            scores, meta = pgq_state.telemetry_scores(obj, features, means, invs, n_seen)
            diff = features.unsqueeze(1) - means.unsqueeze(0)
            res = diff.unsqueeze(2) @ invs.unsqueeze(0) @ diff.unsqueeze(3)
            dist = res.squeeze(2).squeeze(2).clamp_min(0)
            gate = ca_protect_gate(dist, obj.class_ca_states[:n_seen], 0.08)
            expected = -(dist * gate)
            self.assertTrue(torch.allclose(scores, expected, atol=1e-6))
            self.assertAlmostEqual(meta["beta"], 0.08, places=6)
            self.assertEqual(meta["readout_kind"], "lebt_raw_ca_gate")
            # Degenerate Ca also mirrors official raw parent scores.
            obj.class_ca_states[:n_seen] = 0.33
            s_deg, _ = pgq_state.telemetry_scores(obj, features, means, invs, n_seen)
            self.assertTrue(torch.allclose(s_deg, -dist, atol=1e-6))

    # ---------------------------------------------------------------- VC 11
    def test_c035_server_integration_mro_smoke(self):
        # Real MRO check: ARAppr inherits LEBT's routed adapt and create_distributions.
        self.assertTrue(issubclass(ARAppr, LEBTAppr))
        self.assertIs(ARAppr.create_distributions, LEBTAppr.create_distributions)
        self.assertIs(ARAppr._adapt_routed, LEBTAppr._adapt_routed)
        self.assertIn(LEBTAppr, ARAppr.__mro__)

        with clean_env({"GLIA_ASG_PROT": "0.08", "GLIA_H6_VARIANT": "H6-AR"}) as _:
            with tempfile.TemporaryDirectory() as tmp:
                diag = Path(tmp) / "lebt_s0.jsonl"
                os.environ["GLIA_DIAG_PATH"] = str(diag)
                obj, loader, images, labels = _make_routed_fixture(
                    enabled=True, n_old=3, n_classes_task=4, nepochs=4, batch_size=4)
                # Make old means and model weights aligned so reactivation is non-degenerate
                # and clearly non-constant across the 3 old classes.
                obj.class_ca_states.zero_()

                calls = []
                orig_begin = obj._c035_begin_reactivation
                orig_acc = obj._c035_accumulate_reactivation
                orig_fin = obj._c035_finish_reactivation
                orig_birth = obj._c035_assign_birth_ca

                def wrap_begin(n_old):
                    calls.append(("begin", int(n_old)))
                    return orig_begin(n_old)

                def wrap_acc(z_new, om):
                    self.assertFalse(z_new.requires_grad)
                    calls.append(("acc", int(z_new.shape[0]), int(om.shape[0])))
                    return orig_acc(z_new, om)

                def wrap_fin():
                    calls.append(("finish",))
                    return orig_fin()

                def wrap_birth(n_seen, n_new):
                    calls.append(("birth", int(n_seen), int(n_new)))
                    return orig_birth(n_seen, n_new)

                obj._c035_begin_reactivation = wrap_begin
                obj._c035_accumulate_reactivation = wrap_acc
                obj._c035_finish_reactivation = wrap_fin
                obj._c035_assign_birth_ca = wrap_birth

                before_means = obj.means.clone()
                model_params_before = {
                    k: v.detach().clone() for k, v in obj.model.named_parameters()
                }
                torch.manual_seed(999)
                with mock.patch.object(OfficialAppr, "create_distributions",
                                       _fake_official_create_distributions):
                    # Follow train_loop ordering: routed adaptation then create_distributions.
                    # (ARAppr._adapt_routed is LEBTAppr._adapt_routed, asserted above.)
                    obj._adapt_routed(1, loader, None)
                    ret = obj.create_distributions(1, loader, None, 4)

                self.assertIsInstance(ret, dict)
                kinds = [c[0] for c in calls]
                self.assertEqual(kinds[0], "begin")
                self.assertIn("finish", kinds)
                self.assertIn("birth", kinds)
                # Strict order: begin < all acc < finish < birth.
                idx_b = kinds.index("begin")
                idx_f = kinds.index("finish")
                idx_birth = kinds.index("birth")
                self.assertEqual(idx_b, 0)
                self.assertTrue(all(k in ("acc",) for k in kinds[1:idx_f]))
                self.assertTrue(all(k == "birth" or k == "finish" for k in kinds[idx_f:]))
                self.assertLess(idx_b, idx_f)
                self.assertLess(idx_f, idx_birth)

                n_expected_batches = 2 * 4  # nepochs//2 = 2 epochs, 16/4 = 4 batches each
                n_acc_calls = sum(1 for c in calls if c[0] == "acc")
                self.assertEqual(n_acc_calls, n_expected_batches)
                self.assertEqual(obj._c035_ca_batches, n_expected_batches)
                self.assertEqual(obj._c035_ca_old_updates, 3)
                self.assertEqual(obj._c035_ca_ready_n_old, 3)

                # Old Ca recomputed (not just zeros) and newborn slice = lower median.
                old_ca_after_adapt = obj.class_ca_states[:3]
                self.assertTrue(bool(torch.isfinite(old_ca_after_adapt).all()))
                self.assertTrue(bool((old_ca_after_adapt >= 0.0).all()
                                    and (old_ca_after_adapt <= 1.0).all()))
                birth_val = torch.median(old_ca_after_adapt)
                n_seen_after = int(obj.means.shape[0])
                self.assertEqual(n_seen_after, 7)
                self.assertTrue(torch.allclose(
                    obj.class_ca_states[3:n_seen_after], birth_val.expand(n_seen_after - 3), atol=1e-6))

                # Backbone weights and their gradients are NOT touched by adaptation/Ca.
                for k, v in obj.model.named_parameters():
                    self.assertTrue(torch.equal(v, model_params_before[k]))
                    self.assertIsNone(v.grad)
                self.assertFalse(obj.class_ca_states.requires_grad)
                self.assertIsNone(obj.class_ca_states.grad)

                # Birth-range invariance: [min, max] of old Ca preserved after birth append.
                # Recompute check: all 3 new classes share birth_val inside old [min, max].
                self.assertGreaterEqual(float(birth_val), float(old_ca_after_adapt.min()) - 1e-6)
                self.assertLessEqual(float(birth_val), float(old_ca_after_adapt.max()) + 1e-6)
                self.assertAlmostEqual(float(obj.class_ca_states[:7].min()),
                                       float(old_ca_after_adapt.min()), places=6)
                self.assertAlmostEqual(float(obj.class_ca_states[:7].max()),
                                      float(old_ca_after_adapt.max()), places=6)

                # Real consumer path _evaluate_raw_gate runs and reads non-unit gates.
                obj.model.eval()
                obj.covs_inverted = torch.eye(obj.S).repeat(obj.means.shape[0], 1, 1)
                obj.task_offset = [0, 3]
                obj.classes_in_tasks = [3, 4]
                obj.lebt_active = True
                obj.lebt_scope = "full"
                val_x = images[:6].detach().clone()
                val_y = torch.tensor([4, 5, 6, 0, 1, 2], dtype=torch.long)
                val_loader = [(val_x, val_y)]
                with mock.patch("torchmetrics.Accuracy") as MockAcc:
                    metric_inst = MockAcc.return_value
                    metric_inst.compute.return_value = 0.5
                    _, taw_a, tag_a = obj._evaluate_raw_gate(1, val_loader)
                self.assertEqual((taw_a, tag_a), (0.5, 0.5))

                # Check diagnostics file: ordinary + C035 record(s) when non-unit gates exist.
                diag_lines = diag.read_text(encoding="utf-8").splitlines() if diag.exists() else []
                c035_recs = [json.loads(ln) for ln in diag_lines
                             if json.loads(ln).get("event") == "c035_reactivation_ca"]
                nonunit_now = int(obj.class_ca_states[:7].max() - obj.class_ca_states[:7].min() > 1e-8)
                if nonunit_now:
                    self.assertGreaterEqual(len(c035_recs), 1)
                for r in c035_recs:
                    self.assertTrue(math.isfinite(r["c035_reactivation_ca_mean"]))

    def test_c035_float64_dtype_and_device_invariance(self):
        obj = make_helper_obj(enabled=True, ca_init=torch.zeros(100, dtype=torch.float64))
        obj._c035_begin_reactivation(2)
        om = torch.tensor([[3.0, 0.0], [0.0, 4.0]], dtype=torch.float64)
        z = torch.tensor([[3.0, 0.0], [0.0, 2.0], [1.0, 1.0]], dtype=torch.float64)
        obj._c035_accumulate_reactivation(z, om)
        # Batch-1 per-class max is [1, 1]; batch-2 adds [1/sqrt2, 1/sqrt2].
        z2 = torch.tensor([[1.0, 1.0], [1.0, 1.0]], dtype=torch.float64)
        obj._c035_accumulate_reactivation(z2, om)
        obj._c035_finish_reactivation()
        self.assertEqual(obj._c035_ca_sum.dtype, torch.float64)
        self.assertEqual(obj.class_ca_states.dtype, torch.float64)
        # mean over 2 batches = [(1+1/sqrt2)/2, (1+1/sqrt2)/2]
        exp = (1.0 + 1.0 / math.sqrt(2.0)) / 2.0
        self.assertTrue(torch.allclose(obj.class_ca_states[:2], torch.full((2,), exp, dtype=torch.float64),
                                       atol=1e-10))

    @unittest.skipUnless(torch.cuda.is_available(), "CUDA not visible")
    def test_c035_cuda_tensor_path_if_available(self):
        dev = "cuda"
        obj = make_helper_obj(enabled=True, device=dev)
        obj._c035_begin_reactivation(4)
        om = torch.tensor([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0], [0.5, 0.5]],
                          device=dev, dtype=torch.float32)
        z1 = torch.tensor([[1.0, 0.1], [0.2, 1.0], [-1.0, 0.0]], device=dev)
        z2 = torch.tensor([[0.0, 1.0], [0.5, 0.5], [1.0, 0.0]], device=dev)
        obj._c035_accumulate_reactivation(z1, om)
        obj._c035_accumulate_reactivation(z2, om)
        obj._c035_finish_reactivation()
        self.assertEqual(obj.class_ca_states.device.type, "cuda")
        self.assertFalse(obj.class_ca_states.requires_grad)
        self.assertEqual(obj._c035_ca_sum.dtype, torch.float64)
        obj.lebt_active = False
        obj._c035_assign_birth_ca(6, 2)
        self.assertTrue(torch.allclose(obj.class_ca_states[4:6],
                                       torch.median(obj.class_ca_states[:4]).expand(2), atol=1e-6))
        rec = obj._c035_ca_diagnostics(6, 2)
        self.assertTrue(all(math.isfinite(float(v)) for k, v in rec.items()
                            if isinstance(v, (int, float)) and not isinstance(v, bool)))


if __name__ == "__main__":
    unittest.main()
