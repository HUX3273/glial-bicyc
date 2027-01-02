# C144 BTCD — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary transport refit increases the alignment between stored old prototypes and the current task's class centroids beyond the old model's own alignment, dragging old prototypes toward the newborn cluster and producing the late-hop newborn acquisition deficit; a one-sided self-calibrated hinge on this alignment increase damps the crowding at its source.", "falsifier": "If btcd_hinge > 0 on the LEBT boundaries yet the late-hop newborn diagonal does not improve over the C131 parent, or if d_F_last degrades by more than 1.0 pp at 30ep, the hypothesis is falsified.", "activation_counts": ["btcd_active", "btcd_batches", "btcd_pairs", "btcd_hinge"], "effect_counters": {"btcd_align_old": -1.0, "btcd_align_new": -1.0, "btcd_hinge": 1e-09}} -->

## Hypothesis
The boundary transport refit is free to increase the alignment between stored old prototypes
and the current task's class centroids beyond the old model's own alignment, dragging old
prototypes toward the newborn cluster and producing the late-hop newborn acquisition deficit
(old-newborn cosine 0.677 vs old-old 0.593; capture 121/250).

## Mechanism
Add the one-sided self-calibrated hinge
`L_BTCD = relu(mean_{j,k} cos(A_g(mu_j), C_k^new) - mean_{j,k} cos(mu_j, C_k^old))` (weight 1.0)
to the adapter refit loss in both `bicyc_lebt._adapt_routed` and
`_adapt_unrouted_quadrature` before `loss.backward()`, with both centroid targets detached and
degenerate batches returning zero. New module `src/approach/h6_c144_btcd.py`; H6-AR flag
`use_c144_transport_competition_damping`; env kill-switch `GLIA_H6_C144_BTCD=0`; telemetry
`h6_c144_btcd` via `_apg_emit` after each refit loop.

## Why it can generalise across protocols
The hinge is a scale-free cosine difference averaged over `n_old*K` prototype/class pairs and
applied at every boundary of every task, so its damping compounds with the number of hops
without any task-id, task-count or protocol parameter; it is zero unless the fit actually
increases old/new alignment.

## Tests and verification
`tests/test_h6_c144_btcd.py` (8 tests: TestFlag, TestPenalty, TestTelemetryAndWiring). Server CPU
run in fresh exact-named `/tmp/h6_c144task_c144_r*` with SHA256-verified payload, new tests +
17-module related regression; formal 10ep/30ep/200ep Controller-scheduled. Read `btcd_*` telemetry
and per-task diagonal/terminal profiles.
