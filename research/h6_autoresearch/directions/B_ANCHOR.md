### B. Affine/support anchor (key `affine_support_anchor`) — already explored

C001–C004 all belong to this family (paired-data ridge-affine anchor on old
class centres, its covariance-aware extension). C001 kept the anchor at 10ep
seed-0 (`search_score` 1.0803) but failed 30ep (P0 A_last −0.233, coverage
4/10); C002/C003 also failed 30ep or were superseded by the 2-seed amendment.
Revisit only with a materially new mathematical idea or as a controlled
ablation, and record the reason in the candidate card.

## Historical failures (do not repeat verbatim)

- R371 SGCP: 200ep A_last dropped (−1.247 P0, −0.220 P3) despite lower
  F_last; compressing the F gap alone is not success.
- R376 LBMT: 30ep A_inc degradation.
- R369/R370: P3 F_last slightly negative at 10ep.
- C001/C002: affine-anchor gains did not survive 30ep.
- C003: 30ep validation under the old 3-seed rule was aborted when the 2-seed
  policy took effect; the mechanism lead is handled by the direction rotation
  above, not by scheduling seed 2.

## Candidate card requirements

Each iteration still writes a candidate card
(`research/h6_autoresearch/candidate_cards/<cid>-iterNN-<slug>.md`) with the
template in `tools/autoresearch/WORKER_GUIDE.md`, and explicitly lists the
direction key it belongs to.

- Historical failures note:/n- R371 SGCP: 200ep A_last dropped (−1.247 P0, −0.220 P3) despite lower
  F_last; compressing the F gap alone is not success.
- R376 LBMT: 30ep A_inc degradation.
- R369/R370: P3 F_last slightly negative at 10ep.
- C001/C002: affine-anchor gains did not survive 30ep.
- C003: 30ep validation under the old 3-seed rule was aborted when the 2-seed
  policy took effect; the mechanism lead is handled by the direction rotation
  above, not by scheduling
