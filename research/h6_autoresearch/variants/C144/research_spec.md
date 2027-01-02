# C144 BTCD — boundary transport competition damping

## 0. Candidate card markers
- candidate_id: C144 (variant B, variant_index 1)
- kind: evolve (task attempt 2 after Controller rejection of attempt 1 for non-numeric `effect_counters` in candidate cards; science, code and tests re-implemented in the fresh attempt-2 worktree)
- failed reference: C142 (TRI), sibling: C141 (PRN); both 30ep seed0 ALGORITHM_GATE_FAILED
- parent / development base: worktree_base `f891b292a349df6fb075b4d0cf00d4db6b33f56c` (tree-identical to C120 `5012e8776c` + harness `24678f06be47`); C131 development stack (C122 AVP + C131 MGO) ported verbatim from `ar/C131-10ep` `32e8ad6e7`
- binding manual research requirements: none (`task.manual_research` is null)
- direction clue followed: false (`task.direction_id = C` is binding false and was not used to choose this mechanism)

## 1. Problem and failure context
C142 (TRI) and sibling C141 (PRN) both passed 10ep and failed the 30ep seed-0 confirmation gate with negative `d_F_last` (C142 P0 +1.198/+1.340/-2.250 coverage 8/10, P3 +1.483/+1.960/-3.010 coverage 11/20; C141 P0 -3.680/-0.310/-10.810 coverage 7/10, P3 -1.183/+1.020/-9.880 coverage 11/20). The shared premise (the aged radial tolerance is a pure readout bias) is falsified, and the 200ep lineage failure is a hop-growing newborn acquisition deficit: the stored old prototypes are crowded against the newborn cohort (old-old cosine 0.593, old-newborn 0.677; 121/250 newborn validation queries captured by old classes; median decision margin 0.006; per-boundary old-prototype rotation ~46 degrees, relative displacement 0.795).

## 2. Core hypothesis
The boundary transport refit is fitted only on the current task's pairs, which lie inside the old-class support because the frozen old model maps new-task images into old-class regions. The refit is therefore free to increase the alignment between stored old prototypes (mapped through `A_g`) and the current task's class centroids beyond the alignment the old model already had, dragging old prototypes toward the newborn cluster. A one-sided self-calibrated hinge on this alignment increase damps the crowding at its source without touching the pair fit, the distiller, the state write or the readout.

## 3. Mathematical derivation
For stored old prototypes mu_j (j=1..n_old) and current-task classes k=1..K let M_j = mu_j/||mu_j||, C_k^new = normalize(mean_{i:y_i=k} z_new_i), C_k^old = normalize(mean_{i:y_i=k} z_old_i) (both detached), P_j = normalize(A_g(mu_j)) (differentiable through A_g). Define align_new = (1/(n_old K)) sum_{j,k} P_j . C_k^new and align_old = (1/(n_old K)) sum_{j,k} M_j . C_k^old (old model's own alignment, a detached boundary constant). L_BTCD = relu(align_new - align_old) is added to the adapter refit loss with dimensionless weight 1.0. Its gradient on P_j is (1/(n_old K)) sum_k (C_k^new - (P_j . C_k^new) P_j): it penalises exactly the tangential component of the transported prototype motion that moves an old prototype toward the current task's class centroids. Targets carry no gradient (only adapter parameters receive gradient through A_g(mu_j)); degenerate batches (no class with >= 2 samples or n_old = 0) return a zero scalar; flag off is a bit-identical no-op; the average over n_old*K pairs makes the term a mild perturbation at 10ep.

## 4. Mechanism path and code mapping
Transport-refit-side one-sided self-calibrated penalty. New module src/approach/h6_c144_btcd.py (flag_enabled, old_prototype_directions, penalty, new_state, accumulate, telemetry_record). In bicyc_lebt.Appr._adapt_routed and _adapt_unrouted_quadrature: precompute unit old prototype directions before the epoch loop, add h6_c144_btcd.penalty(A_g/adapter, M_old, z_old, z_new, targets, old_means) to the adapter loss before loss.backward() in each batch, accumulate statistics and emit the h6_c144_btcd telemetry record through _apg_emit after each refit loop. Config: H6-AR entry gains use_c144_transport_competition_damping=True; H6InvariantConfig declares the field; env kill-switch GLIA_H6_C144_BTCD=0. No change to the training loss, distiller gate, masks, state write, readout or evaluator. Development base: C131 stack (C120 + C122 AVP + C131 MGO) ported verbatim from ar/C131-10ep 32e8ad6e7 onto worktree base f891b292 (tree-identical to C120 + harness 24678f06be47 at src/approach).

## 5. Invariants
1. Only the adapter refit loss receives the added scalar; the training loss, distiller gate, masks, state write, readout and evaluator are unchanged.
2. Targets and class centroids are detached; only adapter parameters receive gradient through `A_g(mu_j)`.
3. Degenerate batches (no class with >= 2 samples, or `n_old = 0`) and flag-off return exact zero / no-op.
4. The penalty is invariant to the number of classes K and to protocol task granularity through the `1/(n_old K)` average; no task id / task count / future information enters.
5. Telemetry is emitted as numeric fields in an `h6_c144_btcd` record through `_apg_emit` in both refit loops.

## 6. Verification contract
- Unit tests `tests/test_h6_c144_btcd.py` (8 tests): flag only on H6-AR, env kill-switch, exact gain formula and penalty value, identity same-space exact zero, gradient flows only to adapter parameters, degenerate batch zero, accumulator/telemetry numeric fields, source wiring in both refit loops and AST parse.
- Server CPU reproducible run in a fresh exact-named `/tmp/h6_c144task_c144_r*` directory from `git archive` of worktree base with only this candidate's payload files overlaid and SHA256 verified; run new tests plus the 17-module related regression.
- Formal 10ep/30ep/200ep experiments are Controller-owned; read `btcd_*` telemetry and per-task diagonal/terminal profiles before aggregate deltas.

## 7. Falsification conditions and experimental plan
- Inert: btcd_hinge ~ 0 on every LEBT boundary (transport never increases alignment) so the hypothesis is untested.
- Active hinge (btcd_hinge > 0) with no improvement of the late-hop newborn diagonal (P3 t14-t19, P0 t7-t9) over the C131 parent at 30ep/200ep.
- d_F_last degrades by more than 1.0 pp at 30ep (over-damping removes needed old-class transport motion).
- Any negative 10ep signed delta or 10ep coverage shortfall.

Plan (Controller-scheduled): 10ep seed0 screen -> 30ep seed0 confirmation -> 200ep seeds [0,1]; matched official B0; observe `btcd_active`, `btcd_batches`, `btcd_pairs`, `btcd_align_old`, `btcd_align_new`, `btcd_gain`, `btcd_hinge` (and `btcd_hinge_max`), plus canonical six deltas, per-task terminal coverage and the late-hop diagonal (P0 t7-t9, P3 t14-t19). Stop/fail if any gate condition in the live task config fails.
