"""C115 SGAT: stored-class-state gated activation of LEBT and APG.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry (thresholds
      50/60) and honours the GLIA_H6_C115=0 environment override;
  V2  stored-class-state activation sequences: P0 (10 classes/task) opens LEBT
      at t=5 and APG at t=6 exactly like the frozen index rule, P3 (5
      classes/task) opens at t=10 and t=12 (the same stored-class state);
  V3  threshold boundaries (49 vs 50, 59 vs 60), lebt_mode off, apg end_task;
  V4  P0 bit-identity: state gate equals the legacy index gate on every P0
      task; P3 defers exactly tasks 5..9 (LEBT) and 6..11 (APG);
  V5  telemetry record fields (event name, numeric activation/effect counters);
  V6  integration through bicyc_lebt.Appr.pre_train_process and
      bicyc_lebt_apg.Appr._apg_gate_open on a lightweight stand-in object:
      flag ON follows stored state, flag OFF follows the parent index rule;
  V7  source wiring: bicyc_lebt consults the state gate, bicyc_lebt_apg
      overrides the APG gate and emits h6_c115_state_gate, glia61/config.py
      enables the flag on H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c115_state_gate as SG  # noqa: E402
from approach.bicyc_apg import apg_gate_open  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _FakeLebt:
    def __init__(self):
        self.builds = []

    def build(self, t, appr, trn_loader):
        self.builds.append(int(t))
        return True


def _make_lebt_appr(n_old, cfg):
    """Real bicyc_lebt.Appr instance without __init__ (no model/GPU)."""
    from approach.bicyc_lebt import Appr as LEBTAppr
    appr = object.__new__(LEBTAppr)
    appr.warmup_epochs = 0
    appr.apg_mode = "off"
    appr._bh = None
    appr._h6_hooks = SimpleNamespace(cfg=cfg)
    appr.means = torch.zeros((int(n_old), 4))
    appr.covs = torch.eye(4).unsqueeze(0).repeat(max(1, int(n_old)), 1, 1)
    appr.covs_raw = None
    appr.lebt_mode = True
    appr.lebt_onset = "fixed"
    appr.lebt_start_task = 5
    appr.lebt_active = False
    appr._lebt_ready_log = []
    appr._old_energy = 0.0
    appr._lebt = _FakeLebt()
    return appr


def _run_lebt_pre_train(appr, t):
    appr.pre_train_process(int(t), None)


def _make_apg_appr(n_old, cfg):
    """Real bicyc_lebt_apg.Appr instance without __init__ (no model/GPU)."""
    from approach.bicyc_lebt_apg import Appr as LAPGAppr
    appr = object.__new__(LAPGAppr)
    appr._h6_hooks = SimpleNamespace(cfg=cfg)
    appr.apg_onset = "fixed"
    appr.apg_start_task = 6
    appr.apg_end_task = 999999
    appr.means = torch.zeros((int(n_old), 4))
    return appr


def _run_apg_gate(appr, t):
    return appr._apg_gate_open(int(t))


class TestC115StateGate(unittest.TestCase):
    # ---- V1 ---------------------------------------------------------------
    def test_config_flag_only_on_h6_ar(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(ar.use_state_gated_activation))
        self.assertEqual((ar.state_gate_lebt_classes, ar.state_gate_apg_classes),
                         (50, 60))
        # defaults off
        self.assertFalse(H6InvariantConfig().use_state_gated_activation)
        for other in ("C003", "C015", "QMC-GC", "PGQ", "REF_PROBE"):
            cfg = candidate_h6_config(other)
            self.assertFalse(bool(getattr(cfg, "use_state_gated_activation", False)),
                             msg=other)
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_env_override(self):
        ar = candidate_h6_config("H6-AR")
        old = os.environ.get(SG.ENV_FLAG)
        try:
            os.environ[SG.ENV_FLAG] = "0"
            self.assertFalse(SG.flag_enabled(ar))
            os.environ[SG.ENV_FLAG] = "1"
            self.assertTrue(SG.flag_enabled(ar))
        finally:
            if old is None:
                os.environ.pop(SG.ENV_FLAG, None)
            else:
                os.environ[SG.ENV_FLAG] = old

    # ---- V2 ---------------------------------------------------------------
    def test_lebt_state_threshold_sequences(self):
        def first_active(cpt, k):
            for t in range(k):
                if SG.lebt_active_by_state(t * cpt, True, 50):
                    return t
            return None
        self.assertEqual(first_active(10, 10), 5)   # P0 == frozen index 5
        self.assertEqual(first_active(5, 20), 10)   # P3 opens at the same state
        # P0 identity against the frozen index rule on every task
        for t in range(10):
            self.assertEqual(SG.lebt_active_by_state(10 * t, True, 50),
                             t >= 5, msg=f"P0 t={t}")

    def test_apg_state_threshold_sequences(self):
        def first_open(cpt, k):
            for t in range(k):
                if SG.apg_gate_by_state(t * cpt, 60, t, 10 ** 6):
                    return t
            return None
        self.assertEqual(first_open(10, 10), 6)     # P0 == frozen index 6
        self.assertEqual(first_open(5, 20), 12)     # P3 opens at the same state
        for t in range(10):
            self.assertEqual(SG.apg_gate_by_state(10 * t, 60, t, 10 ** 6),
                             apg_gate_open(10 * t, 60, 10 ** 6, t),
                             msg=f"P0 t={t}")

    # ---- V3 ---------------------------------------------------------------
    def test_boundaries_and_modes(self):
        self.assertFalse(SG.lebt_active_by_state(49, True, 50))
        self.assertTrue(SG.lebt_active_by_state(50, True, 50))
        self.assertFalse(SG.lebt_active_by_state(50, False, 50))
        self.assertFalse(SG.apg_gate_by_state(59, 60, 20, 10 ** 6))
        self.assertTrue(SG.apg_gate_by_state(60, 60, 20, 10 ** 6))
        self.assertFalse(SG.apg_gate_by_state(60, 60, 21, 20))
        self.assertTrue(SG.apg_gate_by_state(60, 60, 20, 20))

    # ---- V4 ---------------------------------------------------------------
    def test_p3_deferred_counts(self):
        lebt_def = sum(1 for t in range(20)
                       if (not SG.lebt_active_by_state(5 * t, True, 50)) and t >= 5)
        apg_def = sum(1 for t in range(20)
                      if (not SG.apg_gate_by_state(5 * t, 60, t, 10 ** 6)) and t >= 6)
        self.assertEqual(lebt_def, 5)   # tasks 5..9
        self.assertEqual(apg_def, 6)    # tasks 6..11
        # P0 never defers
        self.assertEqual(sum(1 for t in range(10)
                             if (not SG.lebt_active_by_state(10 * t, True, 50)) and t >= 5), 0)
        self.assertEqual(sum(1 for t in range(10)
                             if (not SG.apg_gate_by_state(10 * t, 60, t, 10 ** 6)) and t >= 6), 0)

    # ---- V5 ---------------------------------------------------------------
    def test_gate_record(self):
        rec = SG.gate_record(t=6, n_old=30, lebt_on=True, apg_on=False,
                             lebt_threshold=50, apg_threshold=60,
                             lebt_fixed_start=5, apg_fixed_start=6)
        self.assertTrue(str(rec["event"]).startswith("h6_"))
        for key in ("c115_gate_active", "c115_n_old", "c115_lebt_on", "c115_apg_on",
                    "c115_lebt_state_threshold", "c115_apg_state_threshold",
                    "c115_lebt_deferred", "c115_apg_deferred"):
            self.assertIsInstance(rec[key], int)
        self.assertEqual(rec["c115_gate_active"], 1)
        self.assertEqual(rec["c115_lebt_on"], 1)
        self.assertEqual(rec["c115_apg_on"], 0)
        self.assertEqual(rec["c115_apg_deferred"], 1)
        self.assertEqual(rec["c115_lebt_deferred"], 0)
        rec_p0 = SG.gate_record(t=6, n_old=60, lebt_on=True, apg_on=True,
                                lebt_threshold=50, apg_threshold=60,
                                lebt_fixed_start=5, apg_fixed_start=6)
        self.assertEqual((rec_p0["c115_lebt_deferred"], rec_p0["c115_apg_deferred"]), (0, 0))

    # ---- V6 ---------------------------------------------------------------
    def test_lebt_pre_train_integration(self):
        ar = candidate_h6_config("H6-AR")
        old = os.environ.get(SG.ENV_FLAG)
        try:
            # flag ON: P3 task 6 (30 old classes) stays closed; task 10 (50) opens
            appr = _make_lebt_appr(n_old=30, cfg=ar)
            _run_lebt_pre_train(appr, 6)
            self.assertFalse(appr.lebt_active)
            self.assertEqual(appr._lebt.builds, [])
            appr = _make_lebt_appr(n_old=50, cfg=ar)
            _run_lebt_pre_train(appr, 10)
            self.assertTrue(appr.lebt_active)
            self.assertEqual(appr._lebt.builds, [10])
            # P0 task 5 (50 old classes) opens exactly as the reference
            appr = _make_lebt_appr(n_old=50, cfg=ar)
            _run_lebt_pre_train(appr, 5)
            self.assertTrue(appr.lebt_active)
            self.assertEqual(appr._lebt.builds, [5])
            # flag OFF: the parent index rule governs
            os.environ[SG.ENV_FLAG] = "0"
            appr = _make_lebt_appr(n_old=30, cfg=ar)
            _run_lebt_pre_train(appr, 6)
            self.assertTrue(appr.lebt_active)
            self.assertEqual(appr._lebt.builds, [6])
        finally:
            if old is None:
                os.environ.pop(SG.ENV_FLAG, None)
            else:
                os.environ[SG.ENV_FLAG] = old

    def test_apg_gate_integration(self):
        ar = candidate_h6_config("H6-AR")
        f = _make_apg_appr(n_old=30, cfg=ar)   # P3 t=6: 30 classes
        self.assertFalse(_run_apg_gate(f, 6))
        f = _make_apg_appr(n_old=60, cfg=ar)   # P0 t=6 / P3 t=12: 60 classes
        self.assertTrue(_run_apg_gate(f, 12))
        self.assertTrue(_run_apg_gate(f, 6))
        # flag off -> parent index rule: t=6 opens with 30 classes
        old = os.environ.get(SG.ENV_FLAG)
        try:
            os.environ[SG.ENV_FLAG] = "0"
            f = _make_apg_appr(n_old=30, cfg=ar)
            self.assertTrue(_run_apg_gate(f, 6))
        finally:
            if old is None:
                os.environ.pop(SG.ENV_FLAG, None)
            else:
                os.environ[SG.ENV_FLAG] = old

    # ---- V7 ---------------------------------------------------------------
    def test_source_wiring(self):
        lebt = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        apg = (ROOT / "src/approach/bicyc_lebt_apg.py").read_text(encoding="utf-8")
        cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertIn("h6_c115_state_gate.lebt_active_by_state", lebt)
        self.assertIn("h6_c115_state_gate.flag_enabled", lebt)
        self.assertIn("def _apg_gate_open", apg)
        self.assertIn("h6_c115_state_gate.apg_gate_by_state", apg)
        self.assertIn("h6_c115_state_gate.gate_record", apg)
        self.assertIn('"H6-AR": dict(', cfg)
        ar_block = cfg.split('"H6-AR": dict(')[1].split("),\n")[0]
        self.assertIn("use_state_gated_activation=True", ar_block)


if __name__ == "__main__":
    unittest.main()
