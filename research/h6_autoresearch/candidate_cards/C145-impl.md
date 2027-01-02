# C145 AGO — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The residual 200ep late-hop newborn acquisition deficit of the C122/C131 lineage is carried by the boundary adapter gate P_A of A_g = x + (A(x)-x) P_A: after C131 MGO frees the backbone, the boundary transport must track a larger frame drift, but at late hops P_A is a near-uniform ~0.60 damping (M_A_mean 0.605, P_A trace 38.7/64 at P3 t19) because the old-memory consolidation profile flattens; the damped adapter cannot represent the pair map, so transported old-class Gaussians lag and the post-birth recovery (+5..+11 pp) of late newborn classes is capped. Opening the gate itself after CE mastery, P_A^(m) = (1-m) P_A + m I, restores the free-MLP boundary adapter at m=1 and is an exact no-op while D <= 10 mastery-epochs (10ep).", "falsifier": "ago_active == 0 or ago_boundaries_delta == 0 anywhere; or ago_m_last_delta == 0 on every 200ep LEBT-active task; or gate open at 200ep (ago_m_last_delta >= 0.9) without late-task newborn-diagonal / post-birth-recovery improvement relative to C131/C144; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or d_F_last <= 0 at 30ep/200ep.", "activation_counts": ["ago_active", "lebt"], "effect_counters": {"ago_boundaries_delta": 1.0, "ago_pa_trace_delta": 1.0}} -->

## Hypothesis

Evolve round after C144 (BTCD) failed the 200ep gate on **coverage only**
(P0 `[6,7]/10`, P3 `[12,12]/20`, all six 2-seed mean deltas positive) and
sibling C143 (CRB) failed the 30ep confirmation gate with `d_F_last`
-4.67/-7.71.  C131 MGO — already in the development-parent stack — opened the
*distiller* gate `P_D` after mastery (`mgo_open_frac` 0.91-0.92, `mgo_m_mean`
0.837) and lifted coverage from `[6,6]/[8,11]` (C122) to `[8,7]/[13,11]`.
The other routed map is still gated: the boundary adapter
`A_g(x) = x + (A(x) - x) P_A` with `M_A = 0.15 + 0.85 ca_new`.

At late hops `C_slow` whitens and the consolidation profile flattens, so the
gate becomes a near-uniform damping: LEBT diag P3 s0 reports `M_A_mean`
0.625 -> 0.605 and `tr(P_A)` 40.0 -> 38.7 of 64 across t5..t19, i.e.
`P_A ~ 0.60 I`.  With the backbone released by MGO, the boundary refit has to
represent the largest frame motion of the sequence through a map whose
residual is damped 40 % in every direction.  A damped map lags; the
transported old-class Gaussians are misplaced; and the post-birth recovery of
a newborn class — measured this round at +5..+11 pp one boundary after birth
in P3 (C144 s0 t14 43.4 -> 51.4 -> 53.2, t18 40.0 -> 49.6) while B0 decays
-2..-9 pp — is the channel that decides late-task terminal coverage.

**Mechanism:** after the task's CE mastery is established, open the adapter
gate itself, `P_A^(m) = (1-m) P_A + m I`, which turns `A_g` into the official
free-MLP boundary adapter at `m = 1` and is an exact no-op while `D <= 10`
mastery-epochs (10ep).

## Mechanism

```
l_ref = mean CE of the task's first epoch (frozen after B batches)
l_ema <- 0.95 l_ema + 0.05 l_b
mu_b  = clamp(1 - l_ema / l_ref, 0, 1)
D     = sum_b mu_b / B                       (mastery-integrated epochs)
m(D)  = clamp((D - 10) / 20, 0, 1)^2         (dead zone D <= 10, full at 30)
P_A^(m)   = (1 - m) P_A + m I
A_g^(m)(x)= x + (A(x) - x) P_A^(m)
```

`m == 0` returns `ctl.wrap(adapter, "A")` (the parent cached wrapper,
bit-identical).  A typical 10ep task accumulates at most 9 mastery-epochs, so
10ep is an exact no-op; at 30ep `D ~ 16-18` gives `m ~ 0.1-0.16`; at 200ep
`m = 1` for every LEBT boundary.  The refit loop, the support anchor input
and the QMC transport write all use this single `A_g` object.

## Code changes

- `src/approach/h6_c145_ago.py` (new): `flag_enabled`, `open_fraction`,
  `current_mastery`, `bypass_dimension`, `gate_trace_delta`,
  `GateOpenedAdapter`, `open_adapter_map`, `telemetry_record`.
- `src/approach/bicyc_lebt.py`: import; `_adapt_routed` builds `A_g` through
  `open_adapter_map` when the flag is on and `m > 0`, and emits the
  `h6_c145_ago` record through `self._apg_emit`.
- `src/approach/h6_invariant_ops.py`: `use_c145_boundary_adapter_gate_opening`
  (appended last, default False).
- `src/approach/glia61/config.py`: flag enabled on `H6-AR` only.
- `tests/test_h6_c145_ago.py` (new): T1-T7.
- Development parent ported verbatim from `ar/C131-10ep`: `h6_c122_avp.py`,
  `h6_c131_mgo.py`, their `bicyc_lebt` / `bicyc_apg` wiring,
  `use_alternating_varpro` / `varpro_alt_rounds` /
  `use_mastery_gated_distiller_gate` fields and `H6-AR` entries,
  `tests/test_h6_c122_avp.py`, `tests/test_h6_c131_mgo.py`.

## Verification

* Local: AST/import clean; new tests 7/7; 20-module regression 141 tests OK.
* Server CPU (fresh `/tmp/h6_c145task_c145_t1`, base `391d29f6c`, 9 payload
  files SHA256 0 mismatches, remote AST rc=0, dir removed): new tests 7/7,
  19-module regression 119/119.
* Formal 10ep / 30ep / 200ep experiments: Controller-owned; gate semantics
  per live `task.gates` (v4 dual channel).
