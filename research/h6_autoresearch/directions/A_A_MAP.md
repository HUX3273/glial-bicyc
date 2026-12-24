### A. Boundary-local A-map dynamics / optimizer-state continuity (key `a_map_continuity`)

- Evidence: R358 forensics — 30ep A optimizer steps per boundary 255 (P0) vs
  120 (P3); boundaries 9 vs 19; total A steps ~2295/2280; transport ops 450 vs
  950; APG routed batches 2040 vs 3360. The total optimization work is nearly
  the same while the boundary segmentation differs by 2x, yet the outcomes
  differ. This points to the reset of the A-map optimizer/scheduler at every
  task boundary as a candidate cause of accumulated composition mismatch.
- Starting hypothesis: carrying A-map optimizer momentum/scheduler state
  across boundaries (or making the boundary-local update contraction-aware in
  the sense of its sequence composition) reduces the accumulated mismatch
  without suppressing current-task fitting.
- Code paths: `src/approach/bicyc_lebt.py` (A-map creation, optimizer,
  scheduler, `_adapt_routed`), `src/approach/h6_affine_support.py` (A anchor),
  `src/approach/h6_invariant_ops.py`.
- Telemetry to record: A optimizer creation/reset counters, effective A
  optimization steps per boundary, A parameter/update norms, scheduler state
  at boundary entry/exit.
- Falsifier: no measurable change in A-step continuity/update norms or
  old-Gaussian mean displacement vs baseline, or A_last/A_inc degrade while
  F_last improves on the 10ep 2-seed screen.

- Historical failures note:/n- R371 SGCP: 200ep A_last dropped (−1.247 P0, −0.220 P3) despite lower
  F_last; compressing the F gap alone is not success.
- R376 LBMT: 30ep A_inc degradation.
- R369/R370: P3 F_last slightly negative at 10ep.
- C001/C002: affine-anchor gains did not survive 30ep.
- C003: 30ep validation under the old 3-seed rule was aborted when the 2-seed
  policy took effect; the mechanism lead is handled by the direction rotation
  above, not by scheduling
