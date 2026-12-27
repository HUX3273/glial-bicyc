# C070 — GACC: Gauge-Fixed Angular Cycle Closure at the Boundary A-Refit (implementation card)

- **cid**: C070
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `14e1fdc2d40255765476832fdd9e8fb461056d5a`
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

The boundary A-map refit (`_adapt_routed`) optimises only current-task pair MSE
plus a tiny affine support anchor (weight `n_centres/n_pairs` ~ 0.01–0.04) and
drops the joint objective's cycle terms, so the map that transports every
stored old-class Gaussian is unconstrained on the old-class support. The
canonical readout is L2-normalised and correlation-normalised, so prototype
**directions** are the consumed coordinate: per-hop angular drift of
transported prototypes degrades the cross-task decision competition
(dgap < 0 with dtaw > 0) while leaving within-task accuracy intact.

C058 (OSCC) attempted this object with a raw-coordinate penalty
`||D_g(A_g(u)) − u||^2` and crashed deterministically by radial inflation
(`CANDIDATE_RUNTIME_ERROR`, Cholesky non-PD at t7, trace 435x). Per §5B this
is not falsification; GACC is the root-cause-repaired re-run.

## Mathematical mechanism

`L_GACC = w * mean_c [1 − cos(D_g(A_g(mu_c)), mu_c)]`, frozen routed
distiller `D_g(v) = v + (d(v) − v) P_D` (params frozen, input Jacobian kept),
stored old-class means `mu_c`, dose `w = lambda_cycle / lambda_bi = 2.0/2.95`.

- exact positive-scale invariance: `cos(s w, u) = cos(w, u)` -> `L(s w) = L(w)`;
- gradient orthogonal to output: `∂[1−cos(w,u)]/∂w = −(1/||w||)[û − cos·ŵ]`,
  `<∂L/∂w, ŵ> = 0` identically — the C058 radial descent direction is removed,
  not clamped;
- acts on the means only; covariance write, cloud pushforward, optimizer,
  masks, losses and readout untouched.

## Code changes

- `src/approach/h6_c070_gacc.py` (new): `flag_enabled`, `route_cycle`,
  `angular_cycle_loss`, `angular_cycle_metrics`, `freeze_parameters`,
  `GACCTracker`.
- `src/approach/bicyc_lebt.py`: import; GACC context right after
  `A_g = ctl.wrap(adapter, "A")` (freeze distiller, `_gacc_before`); penalty
  inside the refit loop after the affine-anchor term; `_gacc_after` + flag
  restore after the loop; `h6_c070_gacc` record emitted via `_apg_emit` after
  the state write (incl. covariance trace ratio crash monitor).
- `src/approach/h6_invariant_ops.py`: `use_gacc_angular_cycle_closure: bool =
  False` appended last.
- `src/approach/glia61/config.py`: `use_gacc_angular_cycle_closure=True` on the
  `H6-AR` entry only.
- `tests/test_h6_c070_gacc.py` (new): Verification Contract V1–V9.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary A-map refit drops the cycle terms of the joint objective and leaves A_g unconstrained on the old-class support (anchor weight n_centres/n_pairs ~ 0.01-0.04), so transported old-prototype directions drift per hop and degrade the cross-task decision competition (dgap < 0 with dtaw > 0). Replacing C058's crashed raw-coordinate cycle penalty by the exact scale-free angular closure w*mean_c[1 - cos(D_g(A_g(mu_c)), mu_c)] with the frozen routed distiller and w = lambda_cycle/lambda_bi closes the radial descent path identically (gradient orthogonal to output) and pins the transported prototype directions to the distiller-consistent ray.", "falsifier": "gacc_calls == 0 on routed boundaries (inert), or gacc_ang_before ~ 0, or active telemetry (gacc_calls > 0, gacc_classes == n_old, gacc_ang_after < gacc_ang_before) yet any of the six P0/P3 10ep signed deltas <= 0 or terminal coverage below 8/10 (P0) / 16/20 (P3); or gacc_old_trace_ratio_mean / gacc_probe_norm_ratio_after explode (gauge fix failed).", "activation_counts": ["gacc_calls", "gacc_classes"], "effect_counters": ["gacc_ang_before", "gacc_ang_after", "gacc_ang_improved_frac", "gacc_probe_norm_ratio_before", "gacc_probe_norm_ratio_after", "gacc_old_trace_ratio_mean"]} -->

## Falsifier summary

Inert (gacc_calls == 0 or gacc_ang_before ~ 0); active-but-non-binding
(verified activation and angle reduction yet six signed deltas not all > 0 or
coverage below 8/10 / 16/20); gauge-fix failure (norm/trace ratio explosion);
harmful (consistent thin-cell regression vs the C015 parent). Formal
10ep/30ep/200ep Gate verdicts are Controller-owned.
