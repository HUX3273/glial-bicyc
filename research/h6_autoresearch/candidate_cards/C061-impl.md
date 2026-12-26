<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Gating the old->new transport map A_g in the same consolidated old-space discriminative basis U_old as the new->old map D_g (U_new := U_old, so ca_new = ca_old, M_A = floor_A + (1-floor_A) ca_old, P_A = U_old diag(M_A) U_old^T, W_cyc_new = W_cyc) restores spectral reciprocity of the two LEBT transport maps and reduces per-hop prototype misalignment and cross-task interference.", "falsifier": "If every LEBT-active boundary records c061_reciprocal_basis=true, c061_reciprocal_applied=true, c061_ca_new_minus_ca_old_max <= 1e-6 and c061_pa_minus_reciprocal_max <= 1e-4, yet 10ep seed0 fails any of the six signed deltas or terminal coverage (P0 < 8/10, P3 < 16/20), or 30ep/200ep gates fail, the hypothesis is falsified. Missing c061_* telemetry means the mechanism did not execute and the test is invalid rather than falsified.", "activation_counts": ["lebt", "apg", "pgq"], "effect_counters": {}} -->

# C061 — Reciprocal LEBT routing basis (RRB)

- **Candidate ID:** C061 (variant A, `variant_candidates[0]`, `variant_worktrees[0]`)
- **Base:** `d7dbe41fac218d1867ecbde38b1081034fa0ddba` (C015 `7dfec3241f23` + harness sync)
- **Direction:** D — discriminative LEBT routing-basis dynamics, refined to the A/D routing-basis reciprocity defect.
- **Changed files (9):** `src/approach/h6_invariant_ops.py`, `src/approach/glia61/config.py`,
  `src/approach/lebt_controller.py`, `tests/test_h6_c061_reciprocal_routing_basis.py`,
  `research/h6_autoresearch/variants/C061/{research_spec.md,research_pseudocode.md,research_evidence.md,scientific_fields.json}`,
  `research/h6_autoresearch/candidate_cards/C061-impl.md`.

## Problem

C015 (H6-AR) passes the 10ep screen but its terminal-coverage failures come from
cross-task interference: within-task `taw` gains are positive on all tasks (mean dtaw
+2.35 P0 / +3.98 P3) while the cross-task gap change `dgap` is negative (mean -0.91 P0 /
-2.04 P3), cancelling gains on P0 t5/t9 and P3 t8/t13/t14/t19; 30ep fails (P0 5/10,
P3 13/20). Source audit of `LEBTController.build()` shows the two LEBT transport maps are
spectrally gated in different bases:

* `D_g(x) = x + (D(x) - x) P_D`, `P_D = U_old diag(M_D) U_old^T`, with `U_old` the
  eigenbasis of the stored old-class mean scatter `S_b` and `M_D` from `ca_old`
  (`core = ca_old (1-ov_old)`, `bridge = ca_old ov_old`).
* `A_g(x) = x + (A(x) - x) P_A`, `P_A = U_new diag(M_A) U_new^T`, with `U_new` an
  unsupervised hypergraph co-activation basis of current-task features (variance ordered)
  and `M_A = floor_A + (1-floor_A) ca_new`, `ca_new` from `diag(U_new^T C_slow U_new)`.

`D_g`'s identity bypass `(I - P_D)` anchors the backbone to the old frame outside the
consolidated modes, so the frame may move only along the consolidated old-space modes.
Because `A_g` is gated in the unrelated rotation `U_new`, old prototypes are transported in
directions that do not coincide with where the frame moves, and the cycle residual
`A_g(D_g(x)) - x` is projected onto `U_new` (weighted by `W_cyc_new`) instead of `U_old`.

## Hypothesis

Making `A_g` spectrally reciprocal to `D_g` — setting `U_new := U_old` (hence
`v_new = v_old`, `ca_new = ca_old`, `M_A = floor_A + (1-floor_A) ca_old`,
`P_A = U_old diag(M_A) U_old^T`, `W_cyc_new = W_cyc`) — aligns transport with frame
movement and lets the cycle close on the consolidated subspace. Per-hop prototype
misalignment shrinks, and since it compounds with the number of LEBT hops (P3 has 15,
P0 has 5) this should reduce cross-task interference (`dgap`) and lift terminal coverage
on both protocols with one shared configuration.

## Mathematics

Parent: `v_old = diag(U_old^T C_slow U_old)`, `v_new = diag(U_new^T C_slow U_new)`,
`ca_old = Consolidation(v_old/sum)`, `ca_new = Consolidation(v_new/sum)`,
`M_A = floor_A + (1-floor_A) ca_new`, `P_A = U_new diag(M_A) U_new^T`,
`M_D = floor_D + (1-floor_D) ca_old(1-ov_old) + bridge_D ca_old ov_old`,
`P_D = U_old diag(M_D) U_old^T`.

C061: `U_new := U_old` => `v_new = v_old` => `ca_new = ca_old` => `P_A` and `P_D`
simultaneously diagonal in `U_old` with
`M_A - M_D = (1-floor_A) ca_old - [(1-floor_D) ca_old (1-ov_old) + bridge_D ca_old ov_old] = 0.30 ca_old ov_old >= 0`
for the frozen `floor_A = floor_D = 0.15`, `bridge_D = 0.55`; so `P_A >= P_D` (Loewner)
and both spectra lie in `[0.15, 1]`. On consolidated modes (`ca_old -> 1`, `ov_old -> 0`)
both maps act fully (`D_g = D_mlp`, `A_g = A_mlp`); on the plastic complement both reduce
to `0.85 x + 0.15 MLP(x)`. No new hyper-parameter, no task/protocol information.

## Implementation

* `src/approach/h6_invariant_ops.py`: `H6InvariantConfig.use_reciprocal_routing_basis: bool = False`
  (appended last).
* `src/approach/glia61/config.py`: `H6-AR` entry sets `use_reciprocal_routing_basis=True`;
  `FROZEN_H6_EFF` untouched (hash `2d93f81d...b287`).
* `src/approach/lebt_controller.py` `LEBTController.build()`: after
  `U_new, _ = self._hypergraph_basis(Z, self.k_act)`, when the flag is on compute the
  parent-basis overlap diagnostic and set `U_new = U_old`; record
  `c061_reciprocal_basis`, `c061_reciprocal_applied`, `c061_parent_basis_overlap`,
  `c061_ca_new_minus_ca_old_max`, `c061_pa_minus_reciprocal_max` in `self.records` and
  copy them into `glial_diag(t)` JSONL. Flag off -> bit-identical parent arithmetic.
* `tests/test_h6_c061_reciprocal_routing_basis.py`: 5 CPU tests (config/H6-AR-only/frozen
  hash; reciprocal identity; parent parity off; `P_A >= P_D`; telemetry).

## Verification contract

Local CPU: 5/5 OK. Server CPU: independent fresh directory with base `git archive` +
payload, per-file SHA256, AST, new tests + 13 related regression modules. Formal
10ep/30ep/200ep v3_strict experiments are scheduled and adjudicated only by Controller
(Worker runs no GPU training).

## Falsification conditions

1. Any LEBT-active boundary lacks `c061_reciprocal_basis=true` /
   `c061_reciprocal_applied=true`, or `c061_ca_new_minus_ca_old_max > 1e-6`, or
   `c061_pa_minus_reciprocal_max > 1e-4`, or `c061_parent_basis_overlap` missing
   (invalid test, not falsification).
2. 10ep seed0 v3_strict fails: any of six signed deltas <= 0, P0 coverage < 8/10, or
   P3 coverage < 16/20.
3. 30ep seed0 fails any signed delta or either coverage threshold; 200ep two-seed mean
   has any signed delta <= 0 or either seed coverage < 80%.
4. Diagnostic: reciprocal basis active but old-cohort terminal deltas / dgap not improved
   vs C015 profile -> transport-misalignment causal chain rejected.

## Predicted effects

* **P0:** less negative dgap, old-cohort terminal deltas improve over C015's
  `[3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0]`, six deltas > 0, coverage >= 8/10.
* **P3:** larger effect (15 hops vs 5): dgap less negative on t8/t13/t14/t19, coverage
  >= 16/20, six deltas > 0.
* **Long horizon:** slower 30ep erosion of early cohorts (C015 30ep P0 5/10, P3 13/20,
  30ep P3 t1..t5 dgap -1.0..-4.0); keep A_last/A_inc/F_last > 0 at 30ep and 200ep seeds [0,1].

## Research notes

First test of A/D spectral reciprocity: no prior candidate in C001–C060 modified `U_new`,
`P_A`, `ca_new` or `W_cyc_new`; the old-space basis/profile/polarity edits (C007, C012,
C017, C022, C049, C050), the A-mask overlap attenuation (C010) and the bypass-detach (C045)
are distinct objects. Sibling C062 is an independent mechanism on the D-side routing-basis
geometry (U_old statistic), so A and B have different causal explanations, math, falsifiers
and channels (A-map mask vs old-space basis / D-map). Formal Gate results pending
Controller.
