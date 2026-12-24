### E. APG long-horizon readout exposure (key `apg_long_horizon`)

- Evidence: R358 APG routed batches 2040 (P0) vs 3360 (P3) at 30ep; R374 arms
  not differentiated at 30ep; R371 SGCP 200ep A_last dropped −1.247/−0.220.
- Starting hypothesis: APG refresh recalibration progressively overrides
  directions protected by old-class transport; state-aware refresh protection
  should stabilise old-task readout without disabling native APG.
- Code paths: `src/approach/bicyc_lebt_apg.py`, `src/approach/bicyc_lebt.py`,
  `src/approach/pgq_state.py`.
- Falsifier: APG refresh counters unchanged per stride, or performance changes
  disappear when APG is frozen (ON/OFF ablation).

- Historical failures note:/n- R371 SGCP: 200ep A_last dropped (−1.247 P0, −0.220 P3) despite lower
  F_last; compressing the F gap alone is not success.
- R376 LBMT: 30ep A_inc degradation.
- R369/R370: P3 F_last slightly negative at 10ep.
- C001/C002: affine-anchor gains did not survive 30ep.
- C003: 30ep validation under the old 3-seed rule was aborted when the 2-seed
  policy took effect; the mechanism lead is handled by the direction rotation
  above, not by scheduling
