### D. Discriminative LEBT geometry (key `lebt_basis_geometry`)

- Evidence: C003 class-centre basis (R368) gives 10ep seed-0 A_last 18.86/8.84
  (P0/P3) with deltas +1.33/+1.42, but P3 F_last is −0.23 and basis
  rank/eigenvalue drift across boundaries has not been controlled.
- Starting hypothesis: old/new class separability degrades because the basis
  rotates and loses rank as new class centres are appended; rank-stabilised or
  rotation-damped basis updates should keep routing geometry aligned.
- Code paths: `src/approach/lebt_controller.py` (C003 basis, `efm_grad`),
  `src/approach/bicyc_lebt.py`, `src/approach/bicyc_lebt_apg.py`.
- Falsifier: basis rank/eigenvalue spectrum unchanged or worse old-class
  routing accuracy; gains only on the newest tasks with terminal coverage loss.

- Historical failures note:/n- R371 SGCP: 200ep A_last dropped (−1.247 P0, −0.220 P3) despite lower
  F_last; compressing the F gap alone is not success.
- R376 LBMT: 30ep A_inc degradation.
- R369/R370: P3 F_last slightly negative at 10ep.
- C001/C002: affine-anchor gains did not survive 30ep.
- C003: 30ep validation under the old 3-seed rule was aborted when the 2-seed
  policy took effect; the mechanism lead is handled by the direction rotation
  above, not by scheduling
