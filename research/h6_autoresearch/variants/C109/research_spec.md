# C109 (Variant A) — Symmetric Conflict-Component Removal (H6-AR-SCC)

**Task**: `candidate_C109_01_cbe0d948` (dual-variant bundle, variant index 0 / key A).
**Kind**: candidate (manual research round `MR-20261229T005135Z-821278`, binding=true).
**Strict manual target**: C101 **H6-AR-SCC (Symmetric Conflict-Component Removal)** from
GitHub branch `candidate/H6-AR-SymmetricConflict`, commit
`57dd9d829f077b90cc83b89af66510c5b863b66c` (helper blob `8ffcdeea…`, APG blob `f94bf745…`).
**Required anchors**: config `H6-AR-SCC`; files `src/approach/h6_symmetric_conflict.py`,
`tests/test_h6_symmetric_conflict.py`; telemetry `h6_symmetric_conflict`.
**Parent base**: `1981cd9b34d5489f92705acefa54ce5f01f13887` = C074 (`3e2b5361`) + harness sync.

> Priority note: this manual target is implemented first and exactly (source files are
> byte-identical to the manual branch blobs). Numeric ID C109 is only a Controller label;
> the auto-research candidate also numbered C101 (PVQ readout, sha `08d06ee8`) is a
> **different algorithm** and its 200ep failure is NOT evidence about SCC.

## 1. Response to the user's manual requirements (MR-20261229T005135Z-821278)

| Requirement in `user_requirements` | How this candidate responds |
| --- | --- |
| "CE/KD 的方向冲突是真实的，但把冲突方向变成共同下降方向不等于找到了适合持续学习的更新方向" | The manual target SCC is implemented exactly as specified: it does **not** search for a new convex combination (C099 Pareto) and does not reweight CE/KD by gradient-norm ratio. |
| "下一轮不应该再做一次无条件的 Pareto 合成，而应该研究如何识别并限制一次梯度方向修正对其他学习阶段造成的副作用" | SCC is the manual round's specified answer: it only removes the mutually opposing component of each objective, restores the original combined norm, and leaves non-conflicting, zero, or near-antiparallel gradients untouched (fail-closed). Parameter-gradient paths of classifier/distiller/adapter stay on the original autograd graph. |
| "特别要求 Executor 验证 `scc_ce_removed_ratio ≈ scc_kd_removed_ratio ≈ |scc_cos|`" | Verification Contract §7 item 4 and unit test `test_telemetry_fields_are_finite_and_removed_ratios_match_cos` / `test_conflict_removal_is_symmetric_and_common_descent`; on active batches the removed norm fraction of each objective equals `abs(cos)` to 1e-6. |
| Stage 0 CPU tests: `test_h6_symmetric_conflict.py`, `test_h6_ar_foundation.py`, broad `test_*.py`; plus real training-path hook isolation, auxiliary gradient preservation, parameter-gradient invariance, hook removal | Implemented in the ported + extended test file (11 tests) and executed on the server in an isolated fresh directory; hook isolation verified by the integration test (`route_gradient` CE + identity-view KD + AC auxiliary) and by the exact `incoming - g_c - g_k + g_new` correction identity. |
| Stage 1 only 10ep seed0 P0/P3; strict gate; any failure closes C101, no tuning, no 30ep/200ep | Formal plan §8 is Controller-scheduled 10ep seed0 P0/P3 v3_strict only; no Worker GPU runs, no coefficient tuning. |
| "如果 C101 也失败…转向检查 H6 的 CE/KD 目标本身…" | This fallback is a conditional research direction for a later round; this bundle's sibling C110 explores the objective-fidelity question independently, while C109 remains the exact manual target and is not replaced by it. |
| Baseline identity note (manual text says B0-H6WEIGHT not Official-B0) | Worker does not edit baselines or gates; the real-time `task.gates` / `stage_config.json` / `tools/autoresearch/reference/b0_*.json` are the sole formal authority. The discrepancy is recorded here as a Controller-side identity question, not resolved by the Worker. |

## 2. Scientific problem and hypothesis

**Problem.** H6-AR composes its only two backbone-reaching objectives at the shared 64-D
feature tensor `z`: the APG-routed CE gradient `g_c = P^T ∂L_CE/∂(P z)` and the
identity-path KD gradient `g_k = ∂L_new2old/∂z` (plus the routed anti-collapse term).
C099's minimum-norm convex combination (Pareto) changed the relative CE/KD weight
according to the gradient-norm ratio and produced a protocol-dependent mixture
coefficient (reported P0 α_CE 0.365 vs P3 0.701 in the manual analysis), which
reshuffled which tasks acquired well and which were eroded.

**Core hypothesis (H1).** The actionable defect is not the existence of mild directional
conflict nor the relative objective weight, but the *mutually opposing components* of
`g_c` and `g_k`. Removing only those opposing components symmetrically — with no
norm-ratio-dependent convex coefficient — and rescaling the sum back to `||g_c + g_k||`
keeps each objective's non-conflicting contribution and the original shared-feature
gradient budget, so it should remove destructive cancellation without the objective
reweighting that damaged P0 acquisition under C099.

**Mathematical operator.** Let `g_c, g_k ∈ R^D`, `d = <g_c, g_k>`.
If `d >= 0`: `g_SCC = g_c + g_k` (exact identity).
If `d < 0`:
```
g_c^⊥ = g_c - (d / ||g_k||^2) g_k
g_k^⊥ = g_k - (d / ||g_c||^2) g_c
g_s   = g_c^⊥ + g_k^⊥
g_SCC = g_s * ||g_c + g_k|| / ||g_s||
```
Properties:
- `<g_c^⊥, g_k> = 0`, `<g_k^⊥, g_c> = 0` (exact orthogonal projections).
- `<g_s, g_c> = ||g_c||^2 - d^2/||g_k||^2 > 0`, `<g_s, g_k> = ||g_k||^2 - d^2/||g_c||^2 > 0`
  for non-collinear conflicting gradients → common first-order descent direction.
- Removed fraction of each objective: `||g_c - g_c^⊥|| / ||g_c|| = |cos(g_c, g_k)|`, and
  identically for KD. No term depends on the norm ratio except through `cos`.
- Norm preservation: `||g_SCC|| = ||g_c + g_k||` (up to float round-off); when
  `cos → -1` the projected direction collapses, so near-antiparallel
  (`cos <= -1 + 1e-6`), zero-norm, or numerically degenerate inputs fail closed to the
  original sum rather than amplifying noise.
- Swap invariance: `g_SCC(g_c, g_k) = g_SCC(g_k, g_c)`.

**Why this is distinct from C099 (Pareto) and C065 (FGC).** C099 chooses a convex mixture
`a g_c + (1-a) g_k` with `a` depending on gradient magnitudes (reweights objectives);
C065 projects only the per-sample stability gradient away from the acquisition gradient
(one-sided PCGrad, per-sample); SCC removes *both* objectives' opposing components
symmetrically on the batch-level shared feature gradient with norm restoration and no
mixing coefficient. C034 was a plastic-vs-transport half-space projection on the APG
operator. None of these is the SCC operator.

## 3. Mechanism path and code mapping

| File | Change |
| --- | --- |
| `src/approach/h6_symmetric_conflict.py` (new, blob `8ffcdeea…`) | `symmetric_conflict_merge(grad_ce, grad_kd, eps=1e-12)` returns `(merged, stats)` with the 13 scalar telemetry fields. Validates shape/device/finiteness. |
| `src/approach/bicyc_apg.py` | Imports `symmetric_conflict_merge`. In `Appr.train_backbone`, after CE/KD/AC losses are built and before `total_loss.backward()`: when `t > 0`, `features.requires_grad` and `use_symmetric_conflict_merge` is on, measures `g_ce = autograd.grad(cls_loss, features, retain_graph=True)` and `g_kd = autograd.grad(kd_loss, features, retain_graph=True)`, calls the operator, updates `probe_cls`, and if active registers `features.register_hook(_scc_feature_hook)` returning `grad - g_ce - g_kd + g_merged`; handle is appended to `handles` and removed in the existing `finally`. Emits a per-batch `h6_symmetric_conflict` event via `_apg_emit`. `_apg_batch_record` also carries the `scc_*` probe fields. |
| `src/approach/h6_invariant_ops.py` | Appends `use_symmetric_conflict_merge: bool = False` to `H6InvariantConfig`. |
| `src/approach/glia61/config.py` | Enables `use_symmetric_conflict_merge=True` on the registered `H6-AR` entry (the Controller runs `--h6-variant H6-AR`, `stage_config.candidate_variant`) and adds `H6-AR-SCC` as an exact identical alias; `candidate_h6_config_ids()` lists `H6-AR-SCC`. |
| `src/approach/pgq_state.py` | `VARIANT_TO_MODE["H6-AR-SCC"] = "qmc_gaussian_closure"`. |
| `fsccl74/run_h6_reset.py` | Adds `"H6-AR-SCC"` to the two `H6-AR` variant tuples that set `GLIA_H6_RUN_SEED` and the PGQ diag paths, so the manual alias `--h6-variant H6-AR-SCC` is runnable end-to-end (without it `validate_quadrature_config` fails closed because the run seed env is unset). |
| `tests/test_h6_symmetric_conflict.py` | Ported 8 manual-branch tests + 3 added Stage-0 tests (config convention, finite telemetry / ratio identities, routed CE/KD/AC autograd integration). |

**Manual-branch deviation (declared).** The manual branch left `H6-AR` unchanged and added
`H6-AR-SCC`. Because the Controller evaluates every candidate through the registered
`--h6-variant H6-AR` (`stage_config.candidate_variant="H6-AR"`), keeping the flag off on
`H6-AR` would make the formal run evaluate the unmodified parent (an inert manual
target). Following the established manual-round convention (C093/DABC), the single
switch is enabled on `H6-AR` and `H6-AR-SCC` is an exact identical alias. The helper
module, operator, hook, and telemetry are byte-identical to the manual branch; no math
or coefficient changed.

## 4. Invariants

1. When the flag is off (default `H6InvariantConfig()`), the path is bit-identical to
   the parent (no `autograd.grad`, no hook).
2. On non-conflict (`d >= 0`) the merged gradient equals `g_c + g_k` exactly
   (`torch.equal` in the unit test) and no hook is registered.
3. On active conflict: norm preserved (`scc_norm_ratio == 1` up to fp), post-merge dot
   products with both objectives strictly positive, removed ratios equal `|cos|`.
4. Near-antiparallel (`cos <= -1 + 1e-6`), zero-norm or degenerate projection fails
   closed to the original sum and sets `scc_degenerate = 1`.
5. Auxiliary feature gradients (AC) pass through unchanged because the hook returns
   `incoming - g_ce - g_kd + g_merged`; classifier, distiller and adapter parameter
   gradients are computed on the original autograd paths (no `create_graph`, detached
   replacement only at the feature tensor).
6. Hook handles are removed in the existing `finally` after every batch; no state
   carries across batches/tasks.
7. No task-index dependence beyond the existing `t > 0` KD existence condition (task 0
   has no old teacher); no protocol literal, no replay, no new coefficient.

## 5. Telemetry contract

Per-batch event `h6_symmetric_conflict` (via `_apg_emit`, aggregated by `diag_counts`
as max over numeric fields): `scc_active`, `scc_degenerate`, `scc_cos`, `scc_ce_norm`,
`scc_kd_norm`, `scc_original_norm`, `scc_projected_norm`, `scc_merged_norm`,
`scc_norm_ratio`, `scc_ce_removed_ratio`, `scc_kd_removed_ratio`, `scc_dot_ce_after`,
`scc_dot_kd_after`, plus task/epoch/batch labels. Candidate-card counters:
activation `apg` + `scc_active`; effect counters `scc_cos` (min 0? use `scc_active` and
`scc_merged_norm` > 1e-6, `scc_norm_ratio` > 0). We declare
`effect_counters: {"scc_active": 1, "scc_merged_norm": 1e-6}` (diag_counts max over
records; active conflict batches are expected on both protocols).

## 6. Startup Read Manifest (this variant)

| Path / ref | Kind | Purpose | Read |
| --- | --- | --- | --- |
| `task` JSON (candidate_C109_01_cbe0d948), `task.gates`, `task.output_schema`, `task.manual_research` | constraint | contract, gates, manual anchors | full |
| `RESEARCH_CONSTITUTION.md` (snapshot `ms_ffe9c2808b7bf9c0`) | constraint | immutable rules | full |
| `H6_CURRENT_ARCHITECTURE.md` (snapshot) | source nav | entry/identity/pitfalls | full |
| `src/approach/bicyc.py` (`distill_bidirectional`, `train_backbone`, `eval`, `create_distributions`, `loss_ac`) at base `1981cd9b` | source | objective/readout/eval paths | relevant sections |
| `src/approach/bicyc_lebt.py` (`_distill_routed`, `_distill_bidirectional_raw`, `__init__`) | source | KD composition, only backbone-reaching term `L_new2old` | relevant sections |
| `src/approach/bicyc_apg.py` (full training loop) | source | hook insertion point, loss order, telemetry | relevant sections |
| `src/approach/bicyc_lebt_apg.py` | source | `_h6_cfg` creation, variant validation | full |
| `src/approach/glia61/config.py`, `h6_invariant_ops.py`, `pgq_state.py`, `fsccl74/run_h6_reset.py` | source | variant wiring, QMC validation | relevant sections |
| `tools/autoresearch/manual_anchors.py`, `h6_verify.py`, `remote_runner.py`, `session_agent.py`, `identity_pins.json` | constraint | anchor validation, variant dispatch, pins | relevant sections |
| GitHub `candidate/H6-AR-SymmetricConflict` @ `57dd9d82` (fetched read-only; docs + code + tests) | raw evidence | exact manual target | full diff vs `fc93a035` |
| `RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`, `candidate_history.json`, `mechanism_fingerprints.json` (snapshot), `knowledge_archive/C099.md`, `C100.md`, `C065.md`, `C034.md` | historical hypothesis | dedup / failure boundary | relevant entries |
| `task.failure_context` (auto C101 PVQ 200ep failure) | raw observation | noted as DIFFERENT algorithm, not SCC evidence | full |

Missing/not read: `task.postmortem` (candidate task has none); no sibling failure summary
beyond history; `task.memory_freshness.stale=false` (frontier sha `8f60edd2…` matches
live memory at claim time).

## 7. Verification Contract

Stage 0 (CPU, no GPU):
1. AST parse of all changed Python files (no `.pyc`).
2. `test_h6_symmetric_conflict.py` ≥ 11/11 OK: exact identity on non-conflict; symmetric
   projection + common descent + removed-ratio = |cos|; swap invariance; near-antiparallel
   fail-closed; zero/validation errors; hook preserves auxiliary + parameter gradients;
   config/alias identity; telemetry finite; routed CE/KD/AC autograd integration.
3. `test_h6_ar_foundation.py` and related regression modules run and reported honestly
   (the pre-existing foundation config-equality test is known to fail on the evolved
   H6-AR stack; it is not caused by this change).
4. Real training-path properties verified by the integration test: hook isolation,
   auxiliary gradient preserved, parameter gradients unchanged, hook removed.

## 8. Formal experiment plan (Controller-scheduled only)

- Stage 10ep seed0, P0 and P3, `--h6-variant H6-AR` (and alias `H6-AR-SCC` equivalent),
  v3_strict gate from `task.gates`: all six signed deltas strictly > 0 and terminal
  coverage ≥ 8/10 (P0) and ≥ 16/20 (P3); any tie/negative/coverage miss closes C109.
- No 30ep/200ep unless 10ep passes; no coefficient tuning; no Worker GPU runs.
- Diagnostics to inspect: `scc_active` fraction and mean `scc_cos` per protocol,
  `scc_ce_removed_ratio` vs `|scc_cos|`, `scc_norm_ratio`, post-merge dot products;
  per-task terminal deltas (P0 t5/t9, P3 t8/t13/t14/t19); `A_last`, `A_inc`, `F_last`
  and `d_A_last`, `d_A_inc`, `d_F_last`; compare against the C074 parent vector
  (P0 +1.99/+0.767/+1.74 cov 8/10; P3 +1.78/+0.924/+0.68 cov 16/20) and the manual
  C099/C096 reference numbers in the requirements.

## 9. Falsification conditions

- Mechanism inert (`scc_active == 0` on both protocols) or algebra violated
  (`scc_ce_removed_ratio != |scc_cos|`, `scc_norm_ratio` far from 1, post-merge dot
  products non-positive on active batches) → implementation invalid.
- Active but any of the six signed deltas ≤ 0 or P0 coverage < 8/10 or P3 coverage
  < 16/20 at 10ep → the SCC hypothesis is falsified at this screen; close, do not tune.
- Even if 10ep passes, 30ep/200ep failure is Controller-owned evidence; no claim of
  validation is made here.
