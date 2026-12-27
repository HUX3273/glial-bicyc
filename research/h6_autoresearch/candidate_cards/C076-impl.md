# C076 — VMMP: View-Matched Mixture Prototypes (implementation card)

- **cid**: C076
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `3e2b536147e670a70c746673df5307fc30363518` (C074)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR pools the deterministic unflipped/flipped clean-view features of each
class into one unimodal Gaussian (`mu_pool=(mu+ + mu-)/2`,
`Sigma_pool=0.5(Sigma+ + Sigma-) + 0.25 d d^T`). C074's TTFC averages the
pooled quadratic over two query views but still scores a single pooled object
and transports only that pooled Gaussian. VMMP models each class as a
two-component view mixture, transports both components independently through
each boundary A-map, and scores a query by matching its unflipped/flipped
views to the corresponding components under the canonical normalized
Mahalanobis pipeline. The pooled H6-AR state and backbone training trajectory
are untouched; only the auxiliary view state and canonical readout change.

## Mathematical mechanism

For class `c`, view `s in {0=unflipped, 1=flipped}`:

```
(mu_c^s, Sigma_c^s) from F_s = f(x) / f(flip(x))
P_c^s = inv(norm_cov(sym(shrink_cov(Sigma_c^s, 3))))
m_c^s = normalize(mu_c^s)

transport at boundary:
  X_c^s = mu_c^s + Z L_c^s^T      (same deterministic QMC design)
  Y_c^s = A_g(X_c^s)
  mu_c^{s,new} = mean(Y_c^s), Sigma_c^{s,new} = shrink_cov(cov(Y_c^s), shrink)

readout for query x:
  s_c(x) = 0.5 * [ (u_+ - m_c^+)^T P_c^+ (u_+ - m_c^+)
                 + (u_- - m_c^-)^T P_c^- (u_- - m_c^-) ]
```

`u_+ = normalize(f(x))`, `u_- = normalize(f(flip(x)))`; prediction is
`argmin_c s_c(x)` (all classes for `tag`, current-task classes for `taw`).
Matched-view scoring removes the `±d/2` offset and the pooled flip-dispersion
term `0.25 d^T P_pool d`; when components/views coincide it reduces to the
parent quadratic. No task index, class count, protocol literal, replay or
future data enters; flag off is bit-identical.

## Code changes

- `src/approach/h6_c076_vmmp.py` (new): `flag_enabled`,
  `compute_view_moments`, `append_view_state`, `snapshot_old_views`,
  `build_view_precisions`, `parent_single_view_dist`,
  `two_view_mixture_dist`, `view_shift_stats`, `decision_change_stats`,
  `transport_view_moments`.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_two_view_mixture_prototypes: bool = False`.
- `src/approach/glia61/config.py`: H6-AR keeps inherited
  `use_two_view_flip_consistent_readout=True` (fallback) and adds
  `use_two_view_mixture_prototypes=True`; the VMMP branch precedes TTFC in
  `bicyc.Appr.eval` whenever view state is present.
- `src/approach/bicyc.py`: imports helper; `create_distributions` builds and
  appends per-view means/covs `[C,2,S]`/`[C,2,S,S]` while parent pooled
  arithmetic stays unchanged; `train_loop` builds `self._vmmp_prec` with the
  exact parent shrink/norm/inv pipeline; `eval` bayes branch uses the
  matched-view score (computing `model(flip(images))`) and accumulates
  query/changed/view-disagree counters; flag-off path unchanged.
- `src/approach/bicyc_lebt.py`: imports helper; both
  `_adapt_unrouted_quadrature` and `_adapt_routed` snapshot old view state and
  transport both components through the same `A_g` and QMC cloud after the
  parent old-class loop.
- `src/approach/bicyc_lebt_apg.py`: imports helper; `post_train_process` emits
  an `h6_c076_vmmp` record via `_apg_emit` with per-stage deltas and view-shift
  statistics.
- `tests/test_h6_c076_vmmp.py` (new): V1–V8 Verification Contract CPU tests.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's pooled single Gaussian conflates the deterministic unflipped/flipped view distributions; keeping a two-component view mixture, transporting both components through every boundary A-map and scoring each query view against its matched component with the canonical normalized Mahalanobis form removes the single-Gaussian flip-dispersion bias and tracks view-specific long-horizon drift without changing pooled state or backbone training.", "falsifier": "vmmp_active == 0 or zero view shift/decision change on all stages (inert), or active telemetry yet any of the six P0/P3 10ep/30ep signed deltas <= 0 or terminal coverage below 8/10 (P0) / 16/20 (P3), or systematic thin-cell/acquisition regression vs the C074 base.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## Verification contract summary

- V1 H6-AR has VMMP True (TTFC retained as fallback; VMMP precedes it);
  defaults false; `GLIA_H6_VMMP=0`
  kill switch.
- V2 per-view moments exact; shrink/diag honored; invalid shapes fail.
- V3 append/snapshot ordering and pooled-state fallback exact.
- V4 per-view precisions equal manual shrink/sym/norm/inv; finite SPD.
- V5 matched-view score exact normalized/unnormalized; parent reduction;
  view-swap symmetry; decision-change counting.
- V6 component-wise transport exact for identity/linear maps with
  deterministic cloud; no global RNG consumption; malformed input fails.
- V7 `bicyc.Appr.eval` integration on a flip-sensitive model: VMMP ON equals
  manual matched-view argmin, flag-off/kill-switch equal parent single-view,
  counters accumulate.
- V8 source wiring/config assertions.

## Falsifier summary

Inert (no active telemetry / zero view shift or decision change); active but
non-binding (six signed deltas not all positive or coverage shortfall);
harmful thin-cell/acquisition regression; one-protocol-only or 30ep/200ep
reversal. Formal 10ep seed0 screen, 30ep seed0 confirmation and 200ep seeds
[0,1] are Controller-owned.
