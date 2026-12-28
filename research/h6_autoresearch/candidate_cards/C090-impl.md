# C090 — SPTR Implementation Card

- **candidate_id**: `C090` (variant_key **B**, `variant_worktrees[1]`)
- **base commit**: `a0337b1ed6ceb72d6ee62127c1325c2e5c2af1e9` (parent lineage C074 `3e2b5361`; source tree identical to C074)
- **kind**: evolve (failed reference C087; sibling C088; parent C074)
- **manual research**: `MR-20261228T064421Z-c19005` (binding; RGC-APG algorithm is Candidate A; B adopts the causal/version-binding discipline and staged verification)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR's boundary adapter `A` is fit on current-task image pairs and
extrapolated to stored old-class Gaussians. The parent refit anchors old-class
means but does not constrain local covariance dilation; C076's 200ep
diagnostics measured within-class scatter growth ~13x vs between-class ~1.6x
and old-class SNR 0.63 -> 0.19. SPTR adds a one-sided, scale-free support
SNR-preservation penalty to both boundary refit loops: compare Cholesky-probe
within-class covariance dilation `s_w,c` to mapped-mean between-class dilation
`s_b` (detached), penalize `relu(log(s_w,c / s_b))^2` weighted by current-task
feature variance. Identity/global-scale maps have ratio 1 and zero penalty;
contraction is not penalized; only excess within-class dilation receives
gradient.

## Code changes

- `src/approach/h6_c090_snr_transport.py` (new): flag, deterministic antithetic
  `probe_eps_bank`, rotating `select_classes`, `snr_penalty`.
- `src/approach/bicyc_lebt.py`: both `_adapt_unrouted_quadrature` and
  `_adapt_routed` add the penalty before `loss.backward()` when the H6-AR flag
  is on; accumulate per-task stats; emit `h6_c090_snr_transport` telemetry via
  `_apg_emit`.
- `src/approach/h6_invariant_ops.py`: appended-last flag
  `use_support_snr_transport_refit: bool = False`.
- `src/approach/glia61/config.py`: enables the flag on the stable `H6-AR`
  entry.
- `tests/test_h6_c090_snr_transport.py` (new): flag/config, deterministic
  antithetic probes, rotating class selection, identity/global-scale null,
  dilation penalty and gradient, one-sided contraction, invalid/Cholesky
  fail-open.

## Manual requirements

All 11 points of `MR-20261228T064421Z-c19005` are addressed in
`research/h6_autoresearch/variants/C090/research_spec.md` §7 and
`research_evidence.md` §1. Candidate B does not introduce a versioned window
or cache; it is independent from Candidate A's RGC-APG operator and does not
merge it. CPU tests are executed in this round; no 30ep/200ep run is
requested.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Repeated nonlinear boundary transport dilates stored old-class within-class covariance faster than between-class scatter, collapsing old-class SNR and thin-cell readout margins; a one-sided support SNR-preservation penalty comparing Cholesky-probe within-class dilation s_w,c to mapped-mean between-class dilation s_b during the boundary adapter refit should prevent excess relative dilation without changing the refit objective when no dilation occurs.", "falsifier": "Inert if c090_snr_events=0 on a cell; otherwise active telemetry with any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3), or c090_snr_ratio_mean never exceeding 1 (no relative dilation observed), or systematic thin-cell regression vs parent.", "activation_counts": ["apg"], "effect_counters": {"c090_snr_events": 1, "c090_snr_classes_sampled": 1}} -->
