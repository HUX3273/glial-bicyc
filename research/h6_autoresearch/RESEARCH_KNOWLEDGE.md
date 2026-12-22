# H6 Research Knowledge (accumulated, append-only increments)

This document records scientific knowledge, not raw experimental data.  Every
claim must distinguish verified fact, derivation, experimental observation,
hypothesis and unresolved question.  Raw matrices remain on
`autoresearch-evidence`.

## Baseline knowledge (from frozen historical candidates C001-C005)

### Verified experimental facts (historical policies, do not relabel)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed
  30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003,
  F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372,
  F_last +0.095 (coverage 13/20).  Affine anchor re-parameterization did not
  produce protocol-general long-horizon gains.
- C005 (A-map continuity / momentum-carry family, v2 policy, historical 2-seed):
  10ep PASSED (P0/P3 all six mean deltas positive, coverage 7/10 and 15/20);
  30ep FAILED confirmation: P0 mean A_last -0.290, A_inc +0.022, F_last -0.590,
  coverage 4/10 (0.40 < 0.50); P3 mean A_last +0.960, A_inc +0.358,
  F_last +0.035, coverage 13/20.  Lesson: short-horizon screening gain did not
  survive 30ep; P0 long-horizon degradation and terminal coverage loss are the
  bottleneck, not P3.
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6
  positive and no catastrophic metric threshold, but P0 coverage 50% exactly;
  demonstrates coverage/terminal stability is a recurring failure axis.
- C005 mechanism telemetry: momentum-carry counters were non-zero on all cells
  (restored buffers / optimizer steps), so activation alone is not sufficient
  evidence of benefit.

### Falsified or unsupported hypotheses
- "Re-parameterizing affine support anchors repeatedly" is not a path to
  protocol-general improvement (C001-C004).
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005).

### Unresolved scientific questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and
  F_last without terminal coverage collapse?
- How to measure composition error of Gaussian transport chains directly
  (optimizer continuity vs transport composition vs expressive basis)?
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap,
  long-horizon update-direction drift)?

### Directions worth pursuing
- A: boundary-local A-map optimizer continuity (beyond C005 carry).
- C: composition-aware Gaussian transport and moment-closure error control.
- D: discriminative LEBT/LEBT basis geometry.
- E: APG long-horizon diagnostics/interaction.
- B: affine support-extrapolation anchoring (lowest priority; family largely
  exhausted unless a materially new argument appears).

### Do not repeat
- Do not repeat plain affine anchor re-parameterization without new mechanism.
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere.
- Do not describe single-seed screening as cross-seed robustness.

## Knowledge increments (appended by Controller from validated agent postmortems)
