# C109 — H6-AR-SCC (Symmetric Conflict-Component Removal) — Implementation Card

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Removing only the mutually opposing components of the CE and KD feature gradients symmetrically (with original-sum norm restoration and fail-closed degeneracy) eliminates destructive cancellation without the norm-ratio CE/KD reweighting of C099's Pareto merge.", "falsifier": "Active SCC batches with valid algebra (removed ratios equal |cos|, norm ratio 1, positive post-merge dots) yet any 10ep P0/P3 signed delta <= 0 or coverage < 8/10 / 16/20; or scc_active never activating on a protocol.", "activation_counts": ["apg", "scc_active"], "effect_counters": {"scc_norm_ratio": 0.5, "scc_merged_norm": 1e-08}} -->

- **Candidate ID**: C109 (variant index 0 / A)
- **Manual target**: C101 H6-AR-SCC, branch `candidate/H6-AR-SymmetricConflict`,
  commit `57dd9d829f077b90cc83b89af66510c5b863b66c`
- **Config**: `H6-AR-SCC` (exact alias of the enabled `H6-AR` production entry)
- **New module**: `src/approach/h6_symmetric_conflict.py`
  (`symmetric_conflict_merge`, blob `8ffcdeea…`)
- **Telemetry event**: `h6_symmetric_conflict` (per-batch `scc_*` fields via `_apg_emit`)
- **Tests**: `tests/test_h6_symmetric_conflict.py` (11 tests)
- **Parent base**: `1981cd9b` (C074 `3e2b5361` + harness sync)

## Mechanism

At the shared 64-D feature tensor `z`, H6-AR's backbone receives the APG-routed CE
gradient `g_c = P^T ∂L_CE/∂(Pz)` and the identity-path KD gradient
`g_k = ∂L_new2old/∂z` (only `L_new2old` carries KD gradient into the backbone).
When `d = <g_c, g_k> < 0`, SCC removes only the component of each objective pointing
against the other:

```
g_c^⊥ = g_c - (d / ||g_k||^2) g_k
g_k^⊥ = g_k - (d / ||g_c||^2) g_c
g_s   = g_c^⊥ + g_k^⊥
g_SCC = g_s * ||g_c + g_k|| / ||g_s||
```

Removed fraction of each objective equals `|cos(g_c, g_k)|`; norm is restored to the
original sum norm; near-antiparallel/zero/degenerate cases fail closed to the original
sum. A feature-tensor hook returns `incoming - g_c - g_k + g_SCC`, so AC and all
parameter gradients (classifier, distiller, adapter) stay on the original autograd
paths. No coefficient, no task/protocol literal, no replay.

## Wiring note (Controller convention)

The Controller evaluates every candidate through `--h6-variant H6-AR`
(`stage_config.candidate_variant="H6-AR"`). The manual branch's single switch
`use_symmetric_conflict_merge` is therefore enabled on the registered `H6-AR` entry and
`H6-AR-SCC` is an identical alias; `pgq_state.VARIANT_TO_MODE` and
`fsccl74/run_h6_reset.py` allowlists include `H6-AR-SCC` so the manual alias is also
runnable. Helper module and APG hook are byte-identical to the manual branch blobs.
