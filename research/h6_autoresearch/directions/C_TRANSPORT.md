### C. Composition-aware Gaussian transport (key `transport_composition`)

- Evidence: QMC-GC (R344) 30ep seed means: P3 F gap −0.373, P0 A_last +0.233;
  R368 foundation still fails P3 F_last at 10ep (−0.23); transport operations
  grow from 450 (P0) to 950 (P3) (R358).
- Starting hypothesis: each moment closure projects a non-Gaussian
  intermediate back to a Gaussian, and the closure residuals compound across
  boundaries; a composition-aware closure (accumulated Jacobian / second-order
  residual accumulator) should reduce old-class decision drift.
- Code paths: `src/approach/pgq_state.py` (`qmc_gaussian_closure`),
  `src/approach/bicyc_lebt.py`, `src/approach/h6_invariant_ops.py`.
- Falsifier: lower closure residual with unchanged or worse old-class routing
  accuracy / terminal coverage.

- Historical failures note:/n- R371 SGCP: 200ep A_last dropped (−1.247 P0, −0.220 P3) despite lower
  F_last; compressing the F gap alone is not success.
- R376 LBMT: 30ep A_inc degradation.
- R369/R370: P3 F_last slightly negative at 10ep.
- C001/C002: affine-anchor gains did not survive 30ep.
- C003: 30ep validation under the old 3-seed rule was aborted when the 2-seed
  policy took effect; the mechanism lead is handled by the direction rotation
  above, not by scheduling
