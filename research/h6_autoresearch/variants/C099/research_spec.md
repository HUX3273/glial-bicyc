# C099 — Norm-Preserving Pareto Feature Merge (port of H6-AR-PARETO)

- **candidate_id**: `C099` (variant A, `variant_worktrees[0]`)
- **worktree_base_sha**: `d7f2b93ca2feb7b62e087da5393352b91561f9f3` (C074 TTFC + harness sync)
- **upstream source**: user branch `candidate/H6-AR-ParetoFeature` @
  `7bad8da9ab5cac79670f4a56499e4bc390668376` (manual research
  `MR-20261228T151336Z-aabfdb`; design doc
  `research/analysis/H6_AR_PARETO_FEATURE_BRAIN_DESIGN.md`, taskbook
  `H6_AR_PARETO_FEATURE_EXECUTOR_TASKBOOK.md`)
- **status**: research design + implementation-ready; formal experiments are
  Controller-owned.

## 1. Research problem

The failed reference C098 (`GSG`, gauge-consistent APG separability gate) and
sibling C097 (`SGNA`, scale-gauge-normalised new->old anchor) both passed all
six signed 10ep seed0 canonical deltas yet missed terminal coverage (C098:
P0 8/10 pass, P3 15/20 < 16/20; C097: P0 7/10, P3 15/20). Across the C074 →
C098 lineage the same P3 cells recur: `t5, t8, t13, t14, t19`. Decomposing
the canonical `acc_tag` matrix into

- `I` = immediate own-task-end accuracy difference (candidate diagonal − B0),
- `R` = later relative change during subsequent tasks,
- `D = I + R` = terminal difference,

separates two failure shapes (C096 P3, user manual research):

| task | I | R | D | reading |
|---:|---:|---:|---:|---|
| t8 | +3.0 | −4.4 | −1.4 | acquired, then relative erosion |
| t10 | −2.0 | +1.8 | −0.2 | acquisition deficit, partial recovery |
| t13 | +2.6 | −4.8 | −2.2 | acquired, then relative erosion |
| t14 | −4.2 | +1.8 | −2.4 | acquisition deficit, partial recovery |
| t19 | −3.6 | 0.0 | −3.6 | acquisition deficit, no later relative change |

C089 P3 APG feature probes additionally show the KD feature gradient
(`grad_distill_norm_before ~0.08–0.12`) dominates the routed CE feature
gradient (`~0.01`) by an order of magnitude on LEBT-active tasks, while the
two objectives still meet additively at the same shared 64-D feature tensor
(`features_cls = route_gradient(features, P)` for CE; `features_kd =
features.view_as(features)` identity path for KD; inside `_distill_routed`
only `L_new2old = MSE(D_g(z_new), z_old)` carries KD gradient into the
backbone). No directional arbitration exists: `total_loss.backward()` adds
`g_CE + g_KD` vectorially.

Binding manual research requirement (`MR-20261228T151336Z-aabfdb`,
`task.manual_research.binding = true`): the next thing worth verifying is
whether the CE/KD direction conflict in the shared representation suppresses
current-task acquisition, and whether the resulting initial deficit fails to
be recovered later; the user supplied the C098 H6-AR-PARETO branch with the
exact norm-preserving Pareto feature-merge rule and Stage 0/Stage 1
requirements. C099 is the faithful port of that design onto the Controller
worktree base.

## 2. Core scientific hypothesis

**H_A (directional CE/KD conflict at the shared feature tensor):** When the
routed CE feature gradient `g_c` and the KD feature gradient `g_k` have
negative inner product, their plain sum partially cancels one or both
descent directions. On under-acquisition tasks (P3 t14/t19, P0 t9) KD can
cancel useful CE descent; on relative-retention cells (P3 t8/t13) CE can
cancel KD's retention descent. A **norm-preserving minimum-norm convex
combination** (two-objective MGDA direction) restores a common first-order
descent direction with non-negative dot product against both objectives
without changing the combined feature-gradient norm budget, without touching
private (distiller/adapter) or classifier parameter gradients, without
changing the global clip, losses or `lambda_bi`. If CE and KD do not conflict
the intervention is an exact identity.

Distinctness from the closest prior attempts:

- **C065 FGC** removed the conflict *per sample* by projecting the
  stabilization feature gradient orthogonal to the acquisition gradient and
  discarded the conflicting component. C099 works on the *batch tensor*
  gradient, solves the constrained convex-hull minimum-norm problem (keeps a
  positive component along both objectives) and rescales back to the original
  combined norm. Different geometry and different locality.
- **C093 DABC** reallocated the global gradient-clip budget between shared and
  private blocks (changed update magnitudes of both blocks, damaged
  acquisition: P0 1/10, P3 6/20). C099 never touches the clip, private
  parameter gradients or update norms.
- **C094/C095/C096 MRAA family** changed the KD objective geometry / dose;
  C097 changed the anchor scale gauge; C098 changed the APG exposure gate
  gauge. C099 leaves every loss term, weight, mask, state and readout intact
  and only arbitrates the vector sum of the two already-computed feature
  gradients.

## 3. Mathematical formulation

Let `z = features` be the shared `[B, S]` tensor (`S = 64`), with the actual
gradients *including* existing branches:

```
g_c = d L_CE / d z          (criterion on features_cls = route_gradient(z, P))
g_k = d L_KD / d z          (distill_bidirectional on features_kd = view_as(z))
```

Note `g_k` receives only the `L_new2old` backbone path in H6-AR because every
other routed KD term detaches its feature target (`L_old2new` target
`z_new.detach()`, cycles use `.detach()`), so the intervention is exactly at
the interface of the two objectives that touch the backbone.

Non-conflicting case `<g_c, g_k> >= 0`: return `g_c + g_k` bit-for-bit.

Conflicting case `<g_c, g_k> < 0`: solve

```
min_{a in [0,1]}  || a g_c + (1 - a) g_k ||^2
g_p = a* g_c + (1 - a*) g_k
a* = ( ||g_k||^2 - <g_c, g_k> ) / || g_c - g_k ||^2
```

(the denominator is `||g_c||^2 + ||g_k||^2 - 2<g_c,g_k>`; in exact arithmetic
for `dot < 0` the unconstrained optimum lies in `(0,1)`). Optimality gives
`<g_p, g_c - g_k> = 0`; since `g_p` is a convex combination it follows
`<g_p, g_c> = <g_p, g_k> = ||g_p||^2 > 0`: `g_p` is a common first-order
descent direction for both objectives. Rescale to preserve the original
combined gradient norm:

```
g_new = g_p * ||g_c + g_k|| / ||g_p||
```

so `||g_new|| = ||g_c + g_k||`. Signs of both post-merge dots are checked;
near-antiparallel cases (`||g_p|| <= 1e-6 ||g_c + g_k||` or either post-merge
dot < `-1e-6 * ||g_c+g_k|| * ||g_*||`) fail closed to `g_c + g_k`
(`pareto_degenerate = 1`).

Feature-tensor hook: the backward of `total_loss = L_CE + L_KD + L_AC (+...)`
delivers `g_in = g_c + g_k + g_rest` (e.g. AC) to `z`. The hook returns

```
g_in' = g_in - g_c - g_k + g_new
```

so every auxiliary feature gradient is preserved exactly, and only the sum
of the two named objectives is replaced. The classifier head gradient uses
`features_cls` values (not this feature gradient); distiller/adapter
parameter gradients are produced inside their own modules and never pass
through `z`'s backward hook, so they are unchanged; `clip_grad_norm_` over
`flat_params` stays 1.0 unchanged. Only the backbone parameter gradient
changes, and only through this shared feature gradient.

Invariants:

1. Non-conflict identity (`torch.equal` to `g_ce + g_kd` in the unit test).
2. Objective-swap symmetry.
3. Norm preservation `| ||g_new|| / ||g_c+g_k|| - 1 | <= 1e-6` when active.
4. Post-merge dot products with both objectives non-negative.
5. No task index, task-position literal, class count, protocol literal, replay,
   future information or fitted coefficient enters the rule. The merge is
   homogeneous degree 0 under a common rescale `(g_c,g_k) -> s(g_c,g_k)` and
   depends only on the angle and relative norms, hence protocol-generic.
6. Fail-closed: non-finite input raises `FloatingPointError`; shape/device
   mismatch raises `ValueError`; missing differentiable CE/KD raises
   `RuntimeError` (never silently skips the mechanism).

## 4. Mechanism path and code mapping

Base file line references in worktree A (`d7f2b93c`):

- `src/approach/h6_pareto_feature.py` (new; upstream byte-identical port):
  `pareto_feature_merge(grad_ce, grad_kd, eps=1e-12)` returns
  `(merged, stats)` with stats `pareto_active`, `pareto_degenerate`,
  `pareto_cos`, `pareto_alpha_ce`, `pareto_ce_norm`, `pareto_kd_norm`,
  `pareto_original_norm`, `pareto_merged_norm`, `pareto_norm_ratio`,
  `pareto_dot_ce_after`, `pareto_dot_kd_after`.
- `src/approach/bicyc_apg.py` `train_backbone` (base lines ~950-977): after
  `cls_loss` and `distill_bidirectional` and after the optional AC term, when
  `t > 0` and `features.requires_grad` and
  `H6InvariantConfig.use_pareto_feature_merge` is true, obtain
  `_g_ce = autograd.grad(cls_loss, features, retain_graph=True)` and
  `_g_kd = autograd.grad(kd_loss, features, retain_graph=True)`; if either is
  `None` or not differentiable raise `RuntimeError`; call
  `pareto_feature_merge`; `probe_cls.update(_pareto_stats)`; when active
  register `features.register_hook(_pareto_feature_hook)`; hook handles are
  removed in the existing per-batch `finally` block (no accumulation across
  batches). Emit one `h6_pareto_feature` JSONL record per training batch
  through `_apg_emit`, and carry the latest fields into the APG batch record.
- `src/approach/h6_invariant_ops.py`: appended-last dataclass field
  `use_pareto_feature_merge: bool = False`.
- `src/approach/glia61/config.py`: sets `use_pareto_feature_merge=True` on the
  stable `H6-AR` entry (the Controller's `candidate_variant`) and registers
  the upstream alias `H6-AR-PARETO` with the identical arm; `FROZEN_H6_EFF`
  and `config_hash` untouched (`2d93f81d...b287` asserted in tests).
- `src/approach/pgq_state.py`: registers `H6-AR-PARETO ->
  qmc_gaussian_closure` (no QMC state change; alias-only mapping).
- `tests/test_h6_pareto_feature.py`: 10 CPU tests (algebra, symmetry,
  non-conflict identity, antiparallel fallback, zero-gradient identity,
  shape/finite validation, hook preservation of auxiliary and private
  parameter gradients + hook removal, source wiring, variant identity/PGQ
  resolution, frozen hash).

Conflict with the upstream taskbook: the taskbook states "the original H6-AR
config remains unchanged; Controller-facing variant `H6-AR-PARETO`". The
Controller's executed contract (`stage_config.json` `candidate_variant:
"H6-AR"`, `tools/autoresearch/WORKER_GUIDE.md`, `h6_verify` always runs
`--variant H6-AR`) makes a separate alias unreachable by formal experiments.
Per §0.3/§5C we satisfy the closest legal interpretation: the flag is enabled
on `H6-AR` itself (so Controller schedules the mechanism) *and* the
`H6-AR-PARETO` alias is kept so the user taskbook CLI remains resolvable;
this deviation is recorded in both research files and `research_notes`.

## 5. Why the mechanism should transfer across protocols

- The rule is defined only from two gradients on the same feature tensor; it
  has no task index, protocol literal, boundary count or class-count
  parameter, and is homogeneous in gradient scale. P0 (10 tasks×10 classes,
  5 LEBT tasks, 4 APG tasks) and P3 (20 tasks×5 classes, 15 LEBT tasks, 14 APG
  tasks) invoke the same operator whenever CE and KD conflict.
- On P3 the KD/CE feature-gradient norm ratio is larger and the chain longer,
  so conflict incidence and the gap between `alpha*` and the raw weights are
  expected to be larger there; this is a prediction of the telemetry
  (`pareto_active`, `pareto_cos`, `pareto_alpha_ce`, `pareto_norm_ratio`).
- Because the merge only changes direction at fixed combined norm, it does not
  inflate the update budget on longer chains and cannot compound through
  state transport, prototypes or readouts (all unchanged).

## 6. Expected effects and side effects

- **P0 (10ep seed0 screen)**: P0 parent profile C098: +1.950/+0.760/+1.760
  cov 8/10 (uncovered t5, t9). C099 should keep the six positive signed
  deltas, keep coverage >= 8/10 (target t9 diagonal improvement), and show
  nonzero `pareto_active` on LEBT-active tasks. Conflicts are only possible
  when the APG gate routes CE (from task 6 on P0, LEBT from t5; t5 has
  features_cls=features identity but CE/KD still meet at `features`).
- **P3 (10ep seed0 screen)**: parent C098: +1.630/+0.911/+0.520 cov 15/20
  (uncovered t5, t8, t13, t14, t19). Expected: improved diagonals on
  acquisition-shaped t14/t19 and preserved or improved relative retention on
  t8/t13, aiming for coverage >= 16/20 with six strictly positive signed
  deltas. Risk: with the observed ~8-12× KD>CE feature-gradient norm gap,
  `alpha* ≈ 0.85-0.95` pushes the merged direction close to CE whenever a
  moderate cosine conflict exists; this could weaken old-class protection
  (`F_last`) or worsen t8/t13 if KD was genuinely protecting them.
- **Long horizon**: protocol-generic vector arbitration has no dose that grows
  with hop count; at 30ep/200ep it should not create a new scale drift. It
  could help the documented 200ep late-task immediate-accuracy collapse if
  that collapse is fed by CE/KD cancellation, or be inert if conflicts are
  rare; either outcome is measured by the same telemetry.

## 7. Verification contract

| ID | Check | Test |
|---|---|---|
| V1 | non-conflict path is exact identity (`torch.equal`) and `pareto_active == 0` | `test_nonconflicting_gradients_are_exact_identity` |
| V2 | conflicting pair yields active merge, negative cosine, preserved combined norm, non-negative dots with both objectives, alpha in (0,1) | `test_conflicting_gradients_get_common_descent_direction` |
| V3 | symmetry under CE/KD swap | `test_merge_is_symmetric_under_objective_swap` |
| V4 | near-antiparallel/zero gradient fails closed to raw sum | `test_antiparallel_degenerate_case_fails_closed`, `test_zero_gradient_is_identity` |
| V5 | shape/finite validation raises instead of skipping | `test_shape_and_finite_validation` |
| V6 | feature hook preserves auxiliary (AC) feature gradient, classifier and private parameter gradients, and is removed after backward | `test_feature_hook_preserves_auxiliary_and_private_parameter_gradients` |
| V7 | production wiring is opt-in, feature-local, `H6-AR` enables flag, `H6-AR-PARETO` alias resolves, QMC map intact, frozen config hash unchanged | `test_production_wiring_is_opt_in_and_feature_local`, `test_variant_identity_and_pgq_resolution`, `test_frozen_h6_eff_config_hash_unchanged` |
| V8 | related regression subset keeps parent invariants (RT, LEBT, APG, TTFC, PGQ, official metrics, scope) green | server CPU 16-module regression |

Additional instrumentation expectations for Controller runs: per-batch
`h6_pareto_feature` JSONL records and the aggregate `probe_cls` fields in APG
batch records; per-task diag_counts keys `pareto_active`, `pareto_degenerate`,
`pareto_cos`, `pareto_alpha_ce`, `pareto_norm_ratio`, `pareto_dot_ce_after`,
`pareto_dot_kd_after`.

## 8. Falsification conditions and decisive observables

1. **Inert**: `pareto_active` mean ≈ 0 on both protocols (CE/KD feature
   gradients never conflict), so the hypothesis is untested. Do not add a
   coefficient/force activations.
2. **Active but non-binding**: nonzero active merge on both protocols yet any
   of the six 10ep seed0 signed deltas ≤ 0 or terminal coverage below 8/10
   (P0) / 16/20 (P3).
3. **Wrong-direction / harmful**: active merges satisfy the algebra
   (norm ratio ≈ 1, post-merge dots ≥ 0) yet diagonals of P3 t14/t19 or P0 t9
   do not improve, or P3 t8/t13 relative retention `R` worsens, or `d_F_last`
   drops materially vs the C074/C098 parent profile.
4. **Protocol-specific**: gain on one protocol with the other regressing, or
   10ep gain reversing at 30ep/200ep.
5. **Non-finite / degenerate-dominated**: `pareto_degenerate` fraction high
   (near-antiparallel batches) and no active interior solutions.

Decisive taskwise observables (Controller-owned Stage 1 run): per-task
terminal deltas (P0 t5/t9; P3 t5/t8/t13/t14/t19), I/R/D decomposition,
`epoch_end.train_acc` trajectory vs B0 for t10/t14/t19 (must show reduced
own-task acquisition gap, not only later accuracy growth), and t8/t13 post-
boundary relative loss not worsened. Conflict fractions, cosine distribution,
alpha, norm ratio and post-merge dots are reported per task and compared
between active/inactive sampled batches without claiming causality from
correlation.

## 9. Experimental plan (Controller schedules; Worker does not run it)

- Stage 0 CPU: this worktree's `tests/test_h6_pareto_feature.py` plus related
  regression modules on CPU; no GPU training in Worker.
- Stage 1 10ep seed0 P0/P3 under the live `task.gates` (`v3_strict`: integrity
  OK, six signed deltas strictly > 0, terminal coverage ≥ 80%: P0 ≥ 8/10,
  P3 ≥ 16/20). Stop on any failure; no coefficient tuning, no 30ep/200ep.
- If both pass: 30ep seed0 confirmation and 200ep seeds [0,1] under the live
  gates, per Controller policy.
- Baseline identity caveat from manual research is preserved: inspected
  `h6_verify.py`/`b0_10ep.json` use B0-H6WEIGHT, not Official-B0; 10ep results
  are diagnostic screening unless Controller confirms matched Official-B0
  identity. No formal promotion claim is made here.

## 10. Manual research requirements — item-by-item response

| Requirement (MR-20261228T151336Z-aabfdb) | How C099 implements it |
|---|---|
| Distinguish I/R/D and solve both under-acquisition and relative-erosion classes | C099 is the user's proposed direct candidate; the same directional arbitration applies to both classes; the experiment plan requires per-task I/R/D and `epoch_end.train_acc` analysis |
| C098 H6-AR-PARETO math: g_P = alpha g_CE + (1-alpha) g_KD, alpha formula, rescale to ||g_CE+g_KD||, non-conflict identity, degenerate fallback, fail on missing gradients | Implemented byte-identically in `h6_pareto_feature.py` and the `train_backbone` hook; tested V1–V5 |
| Hardening: no changes to private/classifier gradients or global clip; H6-AR config unchanged vs separate variant; autograd tests; hook removed per batch | Private/classifier grads and clip untouched (V6); **conflict stated**: Controller runs stable `H6-AR`, so the flag is enabled there and the `H6-AR-PARETO` alias is retained (closest legal interpretation, §5C) |
| Stage 0 CPU checks (feature hook only CE+KD, AC preserved, private grads equal, non-conflict identity, hook removal, norm preserved, post-merge docs non-negative) | V1–V7 plus server CPU regression; results recorded in `research_evidence.md` and bundle `verification_plan` |
| Stage 1 only after CPU pass: 10ep seed0 P0/P3, strict Gate, stop on failure, no tuning, preserve epoch_end.train_acc, taskwise t10/t14/t19 and t8/t13 analysis | Controller-owned; written into predicted effects, falsifiers and verification plan; no tuning by Worker |
| Conflict must be measured directly; if conflict rate low or weak-task acquisition does not improve, close the candidate | Falsifier #1/#2; telemetry `pareto_active`, `pareto_cos`, `pareto_alpha_ce` emitted per batch and aggregated per task |
| B0-H6WEIGHT vs Official-B0 identity caveat | Explicitly preserved in §9 and bundle `research_notes`; no Official-B0 promotion claimed |

## 11. Novelty summary

C001–C098 were screened by mechanism fingerprint (`failure_source`,
`core_hypothesis`, `intervened_mechanism`, `key_math_change`,
`expected_path`, `falsifying_prediction`, `verification_result`). No prior
candidate performed norm-preserving minimum-norm convex combination of the
CE and KD feature gradients at the shared feature tensor. Closest neighbours:
C065 (per-sample orthogonal projection of KD onto CE), C093 (block clip
reallocation), C054/C081 (anchor metric changes), C094–C098 (anchor dose,
gauge, gate and APG operator changes). None modifies the additive feature
gradient composition itself; C099 does not alter any loss, weight, state,
mask, transport or readout.
