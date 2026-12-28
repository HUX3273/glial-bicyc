# C097 — SGNA: feature-scale-gauge-normalised stability anchor (implementation card)

- **cid**: C097
- **variant_key**: A (`variant_worktrees[0]`)
- **base**: `66990c50ac4bf5587551da3dc63d6db2dc59eadd` (C074 `3e2b5361` + harness sync)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **failed reference / sibling**: C095 (`e8212189`, MRAA-CC) / C096 (`33bb31f1`, fixed-unit control), both
  10ep seed0 `ALGORITHM_GATE_FAILED` on `coverage P3 seed0 15/20 < 16/20` only.

## Core hypothesis

The only KD term whose gradient reaches the backbone is the new→old anchor
`L_new2old = MSE(D_g(z_new), z_old)` with the frozen `lambda_bi = 2.95`. It is a **raw-coordinate** MSE
while the canonical readout (L2-normalised queries and prototypes, `P_c` scale-free via `norm_cov`) and the
CE term are invariant to a global positive rescaling of the feature frame: the anchor scales as `alpha^2`.
Every LEBT boundary pushes the stored Gaussians through `A_g` and dilates the feature/covariance scale
~1.09–1.15× per hop (P3 10ep: within-class energy 160.79 at t5 → 1078.25 at t19 = 6.7×). The anchor's
stiffness relative to CE therefore drifts upward along the chain — and much more on P3 (15 LEBT hops) than
on P0 (5 hops) — over-constraining late-task acquisition (P0 t9, P3 t14/t19) and the long-horizon
late-task acquisition collapse.

## Mathematical mechanism

```
s_t^2   = mean_{i,d} z_old[i,d]^2                  (frozen teacher batch, detached)
s_ref^2 = s_{t0}^2                                 (first LEBT-routed batch of the run)
f_t     = min(1, s_ref^2 / max(s_t^2, eps))        in [MIN_FACTOR, 1]
L_new2old' = f_t * L_new2old                       (only L_new2old is rescaled)
```

- `f_t = 1` at the onset batch (bit-identical parent there); never exceeds 1; monotone non-increasing in
  `s_t^2`; floor `MIN_FACTOR = 0.05` is a numerical guard only (observed range ≈ [0.15, 1.0] at 10ep).
- **Gauge invariance**: `L'(alpha z) = alpha^2 L(alpha z) * s_ref^2/(alpha^2 s_t^2) = L(z) s_ref^2/s_t^2`
  (unit-tested), so the anchor-to-CE gradient ratio `~ alpha^2` is restored to its onset value at every hop.
- `L_old2new`, `L_cycle_new`, `L_cycle_old` and the cosine `L_pair` train adapter/distiller only and are
  left untouched so the boundary transport fit is not slowed down.
- No task index, protocol literal, class count, future information or old sample enters; only the frozen
  teacher tensor `z_old` of the current batch is read (no gradient through the factor).

## Files

| file | change |
|---|---|
| `src/approach/h6_c097_sgna.py` (new) | `flag_enabled`, `feature_power`, `AnchorScaleGauge` (`observe`, `growth_max`, `stats`) |
| `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_scale_gauge_normalized_anchor: bool = False` (appended last) |
| `src/approach/glia61/config.py` | `use_scale_gauge_normalized_anchor=True` on the `H6-AR` entry only |
| `src/approach/bicyc_lebt_apg.py` | construct `self._sgna` iff flag enabled; `post_train_process` emits `h6_c097_sgna` telemetry |
| `src/approach/bicyc_lebt.py` | `_distill_routed`: `L_new2old = L_new2old * _sgna.observe(z_old)` when `_sgna` is not None |
| `tests/test_h6_c097_sgna.py` (new) | 7 contract tests V1–V7 |

Telemetry (`h6_c097_sgna`, max-aggregated into diag_counts): `c097_sgna_active`, `c097_sgna_batches`,
`c097_sgna_ref2`, `c097_sgna_s2_last`, `c097_sgna_growth_max`, `c097_sgna_factor_last`,
`c097_sgna_factor_min`, `c097_sgna_factor_mean`, `c097_sgna_weaken_max`.

## Verification (CPU only)

- Local: AST/import OK; `test_h6_c097_sgna` 7/7 OK; related regression subset 53/53 OK.
- Server CPU: fresh exact-named directory, base `git archive` + payload SHA256 verified, new tests and
  related regression modules on CPU, directory removed afterwards (details in the bundle `research_notes`).
- Forbidden-pattern scan of all added lines: 0 hits. `FROZEN_H6_EFF` hash unchanged (`2d93f81d…b287`).

## Falsifiers

1. Inert: `c097_sgna_growth_max <= 1.0001` on both protocols.
2. Active but non-binding: `growth_max > 1.05`, `weaken_max > 0.05` yet any of six signed deltas ≤ 0 or
   coverage < 8/10 (P0) / < 16/20 (P3).
3. Wrong direction: late acquisition cells (P0 t9, P3 t14/t19) do not improve or `F_last` collapses.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The raw-coordinate new->old anchor L_new2old is not invariant to the feature-scale gauge (it scales as alpha^2) while the readout and CE are; the stored covariance trace dilates ~1.09-1.15x per LEBT hop, so the frozen lambda_bi over-anchors late tasks, more on P3 (15 hops) than P0 (5 hops). Normalising L_new2old by f_t = min(1, s_ref^2/s_t^2) with the frozen teacher batch feature power restores a gauge-invariant anchor dose.", "falsifier": "c097_sgna_growth_max <= 1.0001 on both protocols (inert), or active telemetry (growth_max > 1.05, weaken_max > 0.05) with any of the six 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3), or late acquisition cells not improving / F_last collapsing.", "activation_counts": ["lebt", "apg"], "effect_counters": {"c097_sgna_batches": 1, "c097_sgna_growth_max": 1.0001}} -->
