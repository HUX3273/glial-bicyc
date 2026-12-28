# C099 — Norm-Preserving Pareto Feature Merge (implementation card)

- **cid**: C099
- **variant_key**: A (`variant_worktrees[0]`)
- **base**: `d7f2b93ca2feb7b62e087da5393352b91561f9f3` (C074 + harness)
- **upstream**: `candidate/H6-AR-ParetoFeature` @ `7bad8da9ab5cac79670f4a56499e4bc390668376`
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR adds `g_CE = dL_CE/dz` (APG-routed plastic channel) and
`g_KD = dL_KD/dz` (identity KD channel; only `L_new2old` reaches the backbone)
at the shared 64-D feature tensor `z`. When `<g_CE, g_KD> < 0`, the sum
cancels descent directions for one or both objectives (KD feature-gradient
norm dominates CE by ~8-12x on LEBT tasks). C099 replaces the conflicting sum
with the minimum-norm convex combination (two-objective MGDA direction),
rescaled to the norm of the original sum, so both objectives retain a
non-negative first-order dot product at unchanged combined norm budget.
Non-conflicting batches are an exact identity; private (distiller/adapter)
and classifier parameter gradients, `loss_ac`, losses, weights, masks,
transport, readout and the global clip are untouched.

## Mathematical mechanism

```
g_c = dL_CE/dz,  g_k = dL_KD/dz
if <g_c,g_k> >= 0: g_new = g_c + g_k
else:
  a = (<g_k,g_k> - <g_c,g_k>) / ||g_c - g_k||^2   (0<a<1)
  g_p = a g_c + (1-a) g_k
  <g_p,g_c> = <g_p,g_k> = ||g_p||^2 > 0
  g_new = g_p * ||g_c + g_k|| / ||g_p||           (norm preserved)
feature hook: g_in -> g_in - g_c - g_k + g_new     (aux/AC preserved)
```

Degenerate/near-antiparallel (`||g_p|| <= 1e-6 ||g_c+g_k||` or negative
post-merge dot) fails closed to `g_c + g_k`; non-finite raises
`FloatingPointError`; shape mismatch raises `ValueError`; missing
differentiable CE/KD raises `RuntimeError`.

## Code changes

- `src/approach/h6_pareto_feature.py` (new; upstream byte-identical):
  `pareto_feature_merge`, stats dict.
- `src/approach/bicyc_apg.py`: import; `train_backbone` Pareto block after
  AC term (t>0, flag, differentiable CE/KD, autograd.grad on `features`,
  feature hook installed only when active and removed in the existing
  `finally`); per-batch `h6_pareto_feature` JSONL event; Pareto fields in the
  APG batch record (`probe_cls`).
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_pareto_feature_merge: bool = False`.
- `src/approach/glia61/config.py`: flag True on stable `H6-AR` entry plus
  `H6-AR-PARETO` alias entry and id; original `FROZEN_H6_EFF` hash unchanged.
- `src/approach/pgq_state.py`: `H6-AR-PARETO -> qmc_gaussian_closure`.
- `tests/test_h6_pareto_feature.py`: 10 CPU tests (algebra V1–V5, hook
  preservation/removal V6, wiring/config/frozen-hash V7).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The routed CE and identity-path KD feature gradients meet additively at the shared feature tensor in H6-AR; when their inner product is negative the raw sum partially cancels descent directions for one or both objectives. Replacing the conflicting sum by the norm-preserving minimum-norm convex combination (two-objective MGDA direction) restores non-negative first-order descent for both CE and KD at the same combined feature-gradient norm without touching private/classifier parameter gradients, losses, masks, transport, readout or the global clip.", "falsifier": "pareto_active == 0 on both protocols (conflict never occurs, untested); or active merges with norm_ratio approx 1 and non-negative post-merge dots yet any of the six P0/P3 10ep/30ep seed0 signed deltas <= 0 or terminal coverage below 8/10 (P0) / 16/20 (P3); or active merges worsen P3 t8/t13 relative retention or d_F_last vs the parent profile without lifting t14/t19/P0 t9 acquisition.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## Verification contract summary

- V1 non-conflict exact identity (`torch.equal`) and active=0.
- V2 conflict -> active merge, cos<0, norm preserved, both post-merge dots >0.
- V3 swap symmetry; V4 antiparallel/zero fail closed; V5 shape/finite raise.
- V6 hook preserves auxiliary AC and classifier/private parameter gradients,
  removed after backward; fresh graph uses parent path.
- V7 production wiring, `H6-AR` flag True, `H6-AR-PARETO` alias resolves,
  QMC map intact, `FROZEN_H6_EFF` hash `2d93f81d...b287`.
- Server CPU: 16-module related regression; numbers in
  `research_evidence.md` §5 and bundle `verification_plan`.

## Falsifier summary

Inert conflict rate; active but non-binding (any signed delta <= 0 or
coverage shortfall); wrong direction (weak-task diagonals do not improve or
t8/t13 relative retention / F_last regresses); protocol-specific or
long-horizon reversal. Formal 10ep seed0 screen, 30ep seed0 confirmation and
200ep seeds [0,1] are Controller-owned.
