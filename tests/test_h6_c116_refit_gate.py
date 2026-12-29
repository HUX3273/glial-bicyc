"""C116 HIBR: horizon-invariant convergence-gated boundary adapter refit.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry (params
      3/6/0.01/2) and honours the GLIA_H6_C116=0 environment override;
  V2  refit_epoch_budget: parent bound nepochs//2 (5/15/100) when disabled;
      fixed horizon-invariant cap 6 when enabled at every budget;
  V3  RefitStoppingGate: plateau stop after patience low-improvement epochs,
      min_epochs respected, max_epochs cap (never flagged as early stop),
      non-finite losses reset the streak and fail closed to the cap, invalid
      parameter combinations raise;
  V4  telemetry record fields (event name, numeric counters);
  V5  simulated refit loop: epoch-mean losses converging then plateauing stop
      at the plateau epoch; a still-improving loss runs to the fixed cap;
  V6  source wiring: both boundary refit loops (unrouted + routed) use the
      gated epoch budget, observe the epoch-mean loss and emit the record;
      glia61/config.py enables the flag on H6-AR only.
"""
import math
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c116_refit_gate as RG  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class TestC116RefitGate(unittest.TestCase):
    # ---- V1 ---------------------------------------------------------------
    def test_config_flag_only_on_h6_ar(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(ar.use_convergence_gated_refit))
        self.assertEqual((ar.refit_gate_min_epochs, ar.refit_gate_max_epochs,
                          ar.refit_gate_rel_tol, ar.refit_gate_patience),
                         (3, 6, 0.01, 2))
        self.assertFalse(H6InvariantConfig().use_convergence_gated_refit)
        for other in ("C003", "C015", "QMC-GC", "PGQ", "REF_PROBE"):
            cfg = candidate_h6_config(other)
            self.assertFalse(bool(getattr(cfg, "use_convergence_gated_refit", False)),
                             msg=other)
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_env_override(self):
        ar = candidate_h6_config("H6-AR")
        old = os.environ.get(RG.ENV_FLAG)
        try:
            os.environ[RG.ENV_FLAG] = "0"
            self.assertFalse(RG.flag_enabled(ar))
            self.assertIsNone(RG.build_gate(ar))
            os.environ[RG.ENV_FLAG] = "1"
            self.assertTrue(RG.flag_enabled(ar))
            self.assertIsInstance(RG.build_gate(ar), RG.RefitStoppingGate)
        finally:
            if old is None:
                os.environ.pop(RG.ENV_FLAG, None)
            else:
                os.environ[RG.ENV_FLAG] = old

    # ---- V2 ---------------------------------------------------------------
    def test_epoch_budget_horizon_invariant(self):
        for ne in (10, 30, 200):
            self.assertEqual(RG.refit_epoch_budget(ne, False), ne // 2)
            self.assertEqual(RG.refit_epoch_budget(ne, True), 6)
            self.assertEqual(RG.refit_epoch_budget(ne, True, 6), 6)
        self.assertEqual(RG.refit_epoch_budget(10, False), 5)
        self.assertEqual(RG.refit_epoch_budget(30, False), 15)
        self.assertEqual(RG.refit_epoch_budget(200, False), 100)

    # ---- V3 ---------------------------------------------------------------
    @staticmethod
    def _run(g, losses):
        """Feed losses until the gate stops (mimics the refit loop break)."""
        n = 0
        for x in losses:
            n += 1
            if g.observe(x):
                break
        return n

    def test_plateau_stop_after_patience(self):
        g = RG.RefitStoppingGate(min_epochs=3, max_epochs=8, rel_tol=0.01, patience=2)
        losses = [2.0, 1.5, 1.0, 0.995, 0.992, 0.99, 0.98, 0.97]
        n = self._run(g, losses)
        # epoch 4: rel = 0.005 < 0.01 -> streak 1; epoch 5: streak 2 -> stop
        self.assertEqual(n, 5)
        self.assertEqual(g.epochs_run, 5)
        self.assertTrue(g.stopped_early)
        self.assertAlmostEqual(g.rel_gain(), (2.0 - 0.992) / 2.0)

    def test_min_epochs_blocks_early_stop(self):
        g = RG.RefitStoppingGate(min_epochs=4, max_epochs=8, rel_tol=0.01, patience=2)
        n = self._run(g, [1.0] * 8)
        # streak only accumulates from epoch min_epochs onward: ep4 streak 1,
        # ep5 streak 2 -> stop at epoch 5
        self.assertEqual(n, 5)
        self.assertEqual(g.epochs_run, 5)
        self.assertTrue(g.stopped_early)

    def test_cap_never_flagged_early(self):
        g = RG.RefitStoppingGate(min_epochs=3, max_epochs=8, rel_tol=0.0, patience=5)
        n = self._run(g, [10.0 / (i + 1) for i in range(10)])
        self.assertEqual(n, 8)
        self.assertEqual(g.epochs_run, 8)
        self.assertFalse(g.stopped_early)

    def test_non_finite_loss_resets_streak_and_fails_closed(self):
        g = RG.RefitStoppingGate(min_epochs=2, max_epochs=8, rel_tol=0.5, patience=2)
        self.assertFalse(g.observe(1.0))           # ep1 (< min)
        self.assertFalse(g.observe(1.0))           # ep2 streak 1
        self.assertFalse(g.observe(float("nan")))  # ep3 resets the streak
        self.assertFalse(g.observe(1.0))           # ep4 prev is None -> streak 0
        self.assertFalse(g.observe(1.0))           # ep5 streak 1
        self.assertTrue(g.observe(1.0))            # ep6 streak 2 -> early stop
        self.assertTrue(g.stopped_early)

        g2 = RG.RefitStoppingGate(min_epochs=2, max_epochs=3, rel_tol=0.5, patience=1)
        self.assertFalse(g2.observe(float("inf")))
        self.assertFalse(g2.observe(float("nan")))
        self.assertTrue(g2.observe(float("nan")))  # cap reached, never early
        self.assertFalse(g2.stopped_early)

    def test_invalid_params_raise(self):
        with self.assertRaises(ValueError):
            RG.RefitStoppingGate(min_epochs=0, max_epochs=8)
        with self.assertRaises(ValueError):
            RG.RefitStoppingGate(min_epochs=9, max_epochs=8)
        with self.assertRaises(ValueError):
            RG.RefitStoppingGate(min_epochs=3, max_epochs=8, rel_tol=-1.0)
        with self.assertRaises(ValueError):
            RG.RefitStoppingGate(min_epochs=3, max_epochs=8, patience=0)

    # ---- V4 ---------------------------------------------------------------
    def test_telemetry_record(self):
        g = RG.RefitStoppingGate(min_epochs=3, max_epochs=6, rel_tol=0.01, patience=2)
        for x in (2.0, 1.5, 1.0, 0.995, 0.992):
            g.observe(x)
        rec = RG.telemetry_record(g, 6, task=3)
        self.assertTrue(str(rec["event"]).startswith("h6_"))
        for key in ("c116_gate_active", "c116_refit_epochs_run", "c116_refit_epochs_cap",
                    "c116_refit_stopped_early", "c116_refit_first_loss",
                    "c116_refit_last_loss", "c116_refit_best_loss", "c116_refit_rel_gain"):
            self.assertIsInstance(rec[key], (int, float))
        self.assertEqual(rec["c116_gate_active"], 1)
        self.assertEqual(rec["c116_refit_epochs_run"], 5)
        self.assertEqual(rec["c116_refit_epochs_cap"], 6)
        self.assertEqual(rec["c116_refit_stopped_early"], 1)
        self.assertGreater(rec["c116_refit_rel_gain"], 0.0)

    # ---- V5 ---------------------------------------------------------------
    def test_simulated_refit_loop(self):
        def run(loss_curve, cap=6):
            g = RG.RefitStoppingGate(min_epochs=3, max_epochs=cap, rel_tol=0.01, patience=2)
            ran = 0
            for i in range(cap):
                ran += 1
                if g.observe(loss_curve[i]):
                    break
            return ran, g.stopped_early

        # converging then flat: plateau stops early at epoch 5
        curve = [2.0, 1.0, 0.5, 0.4975, 0.4955, 0.49]
        ran, early = run(curve)
        self.assertEqual(ran, 5)
        self.assertTrue(early)
        # still improving: runs to the fixed cap
        curve2 = [4.0, 3.0, 2.2, 1.6, 1.2, 0.9]
        ran2, early2 = run(curve2)
        self.assertEqual((ran2, early2), (6, False))

    # ---- V6 ---------------------------------------------------------------
    def test_source_wiring(self):
        lebt = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertEqual(lebt.count("h6_c116_refit_gate.build_gate"), 2)
        self.assertEqual(lebt.count("h6_c116_refit_gate.telemetry_record"), 2)
        self.assertEqual(lebt.count("for epoch in range(_c116_epochs):"), 2)
        self.assertEqual(lebt.count("_c116_gate.observe(_c116_mean)"), 2)
        self.assertNotIn("for epoch in range(self.nepochs // 2):", lebt)
        self.assertIn('"H6-AR": dict(', cfg)
        ar_block = cfg.split('"H6-AR": dict(')[1].split("),\n")[0]
        self.assertIn("use_convergence_gated_refit=True", ar_block)


if __name__ == "__main__":
    unittest.main()
