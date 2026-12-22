# C004 30ep — v2 counterfactual evaluation (informational only)

- **Candidate**: C004, SHA `729086197652917edeeb7d821258cc67f4f8bb2f`
- **Source**: archived 30ep raw result `autoresearch-lifecycle/validation/C004/30ep/result.json` (4 cells, seeds 0/1, P0/P3)
- **Original verdict (kept unchanged)**: `legacy_v1` → `ALGORITHM_GATE_FAILED` (`False`); reasons: P0.d_A_last; P0.d_F_last; coverage P0=0.50 < 0.70; coverage P3=0.65 < 0.70
- **v2 30ep rule**: integrity OK + no catastrophic degradation + >=4/6 mean deltas >0 + coverage >=50% on both protocols
- **v2 vector (signed improvement, higher better)**:
- `P0.d_A_inc`: +0.0035
- `P0.d_A_last`: -0.3000
- `P0.d_F_last`: -0.6400
- `P3.d_A_inc`: +0.3722
- `P3.d_A_last`: +0.8550
- `P3.d_F_last`: +0.0950
- **v2 metrics positive**: 4/6
- **coverage**: P0 0.50, P3 0.65
- **Counterfactual verdict**: **STAGE_PASSED** — integrity OK, not catastrophic, sufficient positive signal
- **Label**: **COUNTERFACTUAL_V2_PASS**

This recomputation uses only archived raw matrices/metrics; it does **not** alter the historical legacy failure, ledger, Pareto parent, or the running C005 lifecycle. It shows that under the repaired v2 30ep confirmation gate, C004 would have been retained for 200ep (4/6 positive, no catastrophic degradation, coverage exactly at the 50% floor on P0). Recommended use: retain as a historical research candidate / source of mechanism knowledge; do not relaunch it automatically while C005 is active.
