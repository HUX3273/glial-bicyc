# C110 (Variant B) — Readout-Geometry Fisher Objective (H6-AR-RGF)

**Task**: `candidate_C109_01_cbe0d948` (dual-variant bundle, variant index 1 / key B).
**Kind**: candidate (manual research round `MR-20261229T005135Z-821278`, binding=true).
**Role**: independent sibling hypothesis; it does **not** replace or delay the strict
manual target SCC (C109, variant A), which is implemented first and byte-exactly.
**Parent base**: `1981cd9b34d5489f92705acefa54ce5f01f13887` = C074 (`3e2b5361`) + harness sync.
**Config**: `H6-AR-RGF` (exact alias of the enabled `H6-AR` production entry);
flag `use_readout_geometry_fisher`, weight `rgf_weight=1.0` (frozen a priori).
**Module**: `src/approach/h6_c110_rgf.py`; **telemetry**: event `h6_c110_rgf`.

## 1. Response to the user's manual requirements (MR-20261229T005135Z-821278)

The requirements contain two parts: (i) the strict manual target C101 H6-AR-SCC, and
(ii) the scientific judgement that if conflict-direction corrections keep failing, the
next question is "检查 H6 的 CE/KD 目标本身是否能代表真实的跨任务保持与新任务学习需求".
Candidate A (C109) implements (i) exactly. This sibling C110 takes (ii) as its own
independent hypothesis, while respecting the strict-order rule (it is a second variant
in the bundle, not a fallback substitution, and no claim is made that C101/SCC failed):

| Requirement element | How C110 responds |
| --- | --- |
| Do not repeat unconditional Pareto composition / coefficient tuning | C110 is not a gradient-merge or coefficient variant: it adds no mixing coefficient and does not touch the CE/KD merge. |
| Study what the CE/KD objectives actually represent | C110 audits the new-task objective: the task-local linear-head CE on the routed view spans at most `local_C` feature-gradient directions (10 on P0, 5 on P3), while the deployed class-conditional Gaussian readout consumes the full 64-D L2-normalised raw view. The objective pair therefore under-represents the new-task class-conditional geometry the readout actually uses, and the gap is protocol-dependent. |
| Retention + new-task learning fidelity | Retention-side anchor fidelity has heavy negative evidence (C100/C102/C103 anchor changes destroyed retention); C110 leaves the load-bearing paired KD anchor and the transport/readout state untouched and fixes the unaddressed new-task half. |
| A/B independence and no pre-merge | C110 uses a different causal explanation, mathematical object, falsifier and path than SCC (see §5); the two are separate worktrees/commits and are not combined. |
| Formal gate / no tuning / no Worker GPU | Only Controller-scheduled 10ep seed0 P0/P3 v3_strict; weight 1.0 fixed a priori (dimensionless loss comparable to alpha=1.0 anti-collapse weight), no post-hoc coefficient search. |

## 2. Scientific problem and hypothesis

**Source-grounded problem.** In `bicyc_apg.Appr.train_backbone`:
- `cls_loss, logits = criterion(features_cls, targets)` where `criterion` is a fresh
  task-local `nn.Linear(S, local_C)` and `features_cls = P z` is the APG-routed view.
  Its feature gradient is `g_ce = P^T W^T (softmax(W P z) - y) / B`, which lies in the
  row span of `W` (dimension ≤ `local_C`): at most 10 directions on P0 and 5 on P3 per
  batch (40 only in task-0 rotation).
- The only backbone-reaching KD term is `L_new2old = MSE(D_g(z_new), z_old)` with
  `z_old = old_model(images)`; it anchors pointwise old-model responses on the current
  batch and never shapes the current task's class-conditional geometry.
- The deployed readout (`bicyc.Appr.eval`, C074 TTFC) scores L2-normalised raw
  features `u = z/||z||` against stored per-class means and precision matrices built
  from pooled two-view raw features; the stored new-class mean/covariance are created
  from the final model's raw features.
- The anti-collapse term `loss_ac(features_cls, beta=1.0)` is a global Cholesky
  diagonal clamp on the routed view; it is label-blind and saturates above beta=1
  (C055), so it cannot shape class-conditional geometry.

**Core hypothesis (H2).** The CE objective does not represent the deployed readout's
new-task learning need: it optimizes linear separability among the `local_C` current
classes on the routed view (rank ≤ `local_C` feature-gradient subspace), whereas the
class-conditional Gaussian readout relies on the angular separation and compactness of
all current-class features and class means in the full 64-D normalised raw view. A
label-aware, scale-free, full-rank class-conditional angular Fisher objective on the
raw readout view — within-class angular compactness plus between-class mean angular
separation — supplies the missing objective signal protocol-invariantly (independent
of `local_C`, task index, class count or protocol) and should improve the quality of
new-class Gaussian prototypes (acquisition) and reduce overlap with stored old classes
(cross-task decision competition) without altering the load-bearing KD anchor,
boundary transport, APG operator or readout.

**Why cross-protocol.** The term depends only on the current batch's features and
labels; it is invariant to positive feature rescaling (the readout is scale-invariant),
bounded in [0,4], has O(1) gradients at any feature scale, and its full-rank class
conditioning is identical on P0 (10 classes/task) and P3 (5 classes/task) — unlike the
CE head whose feature-gradient rank halves on P3 while P3 also triples the number of
task births (19 vs 9 boundaries).

## 3. Mathematical definition

For a batch `{(z_i, y_i)}_{i=1..B}` of raw features `z_i ∈ R^S` and current-task labels
`y_i ∈ {0..local_C-1}`:

```
u_i   = z_i / max(||z_i||_2, eps)                       (unit sphere, readout view)
C_val = { c : n_c = |{i: y_i=c}| >= 2 }                 (classes with estimable mean)
mu_c  = mean_{i: y_i=c} u_i ;  m_c = mu_c / max(||mu_c||_2, eps)
L_W   = mean_{i: y_i in C_val} (1 - <u_i, m_{y_i}>)      within-class angular scatter
L_B   = mean_{c < c', c,c' in C_val} (1 - <m_c, m_{c'}>) between-class mean scatter
L_RGF = L_W + L_B
```

Properties: both terms lie in [0,2] because both factors are unit vectors; `L_RGF` is
invariant to `z -> alpha z` for any `alpha > 0`; gradients flow to `z` (and hence to
the backbone) but not to labels; classes with a single sample are excluded; if fewer
than two valid classes are present the function returns a zero loss connected to the
autograd graph. No hyper-parameter depends on task/protocol; `rgf_weight = 1.0` is
frozen a priori (the loss is dimensionless in the same O(1) range as `alpha*loss_ac`).

## 4. Code mapping and invariants

| File | Change |
| --- | --- |
| `src/approach/h6_c110_rgf.py` (new) | `readout_geometry_fisher(features, targets, eps=1e-8) -> (loss, stats)`; validates shape/labels/finiteness; returns `rgf_active`, `rgf_loss`, `rgf_within`, `rgf_between`, `rgf_classes`, `rgf_samples`, `rgf_feat_norm`. |
| `src/approach/bicyc_apg.py` | Imports `readout_geometry_fisher`. In `train_backbone`, after CE/KD/AC and before backward: when `_h6_cfg.use_readout_geometry_fisher` and `features_kd.requires_grad`, computes the loss on the raw identity-view tensor `features_kd` (the readout view), adds `rgf_weight * loss` to `total_loss`, tracks cumulative counters and emits a sampled per-batch `h6_c110_rgf` event via `_apg_emit` (same cadence as batch records). |
| `src/approach/h6_invariant_ops.py` | Appends `use_readout_geometry_fisher: bool = False`, `rgf_weight: float = 1.0` to `H6InvariantConfig`. |
| `src/approach/glia61/config.py` | Enables the flag (weight 1.0) on the registered `H6-AR` entry and adds `H6-AR-RGF` as an exact identical alias; `candidate_h6_config_ids()` includes `H6-AR-RGF`. |
| `src/approach/pgq_state.py` | `VARIANT_TO_MODE["H6-AR-RGF"] = "qmc_gaussian_closure"`. |
| `fsccl74/run_h6_reset.py` | Adds `"H6-AR-RGF"` to the `H6-AR` variant allowlist tuples (run seed + PGQ diag paths) so the alias is runnable. |
| `tests/test_h6_c110_rgf.py` (new, 9 tests) | scale invariance/bounds, singleton exclusion + gradient flow, degenerate zero, compact-feature limit, gradient-descent decrease, validation errors, config/alias identity, default-off, production wiring. |

Invariants: flag off (default) → bit-identical parent path (no loss computed/added, no
telemetry); loss finite, bounded, scale-invariant; no gradient to targets; no change to
CE/KD losses, anchor, readout, transport, APG operator, optimizer or schedule; no
task-index/protocol literal/replay; `rgf_weight` fixed 1.0.

## 5. Independence from C109 (SCC)

| Dimension | C109 SCC | C110 RGF |
| --- | --- | --- |
| Causal explanation | opposing components of CE vs KD feature gradients cancel; C099 failed by norm-ratio reweighting | CE's task-local linear head under-represents the class-conditional normalised readout geometry; rank ≤ local_C vs 64-D readout; KD/anchor never shapes current-class geometry |
| Mathematical mechanism | symmetric orthogonal projection of two gradients + original-sum norm restoration | label-aware bounded class-conditional angular scatter (within compactness + between-mean separation) on unit-sphere raw features |
| Action path | feature-gradient hook replacing CE+KD at the shared tensor (post-loss gradient surgery) | additional loss term on the raw readout view (objective-level shaping, no hook) |
| Falsifier | active SCC with valid algebra but any 10ep delta ≤ 0 or coverage miss | active RGF (rgf_active/rgf_loss > 0) yet any 10ep delta ≤ 0 or coverage miss; or RGF active with no reduction in within-class angular scatter / no terminal-delta movement on thin cells |

## 6. Startup Read Manifest (this variant)

| Path / ref | Kind | Purpose | Read |
| --- | --- | --- | --- |
| `task` JSON (candidate_C109_01_cbe0d948), `task.gates`, `task.output_schema`, `task.manual_research` | constraint | contract, gates, manual requirements | full |
| `RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md` (snapshot `ms_ffe9c2808b7bf9c0`) | constraint/nav | immutable rules, entry points | full |
| `src/approach/bicyc_apg.py` (train loop, routing, telemetry), `bicyc.py` (criterion CE, eval, create_distributions, loss_ac), `bicyc_lebt.py` (`_distill_routed`), `bicyc_lebt_apg.py`, `criterions/ce.py` | source | objective composition, readout geometry, insertion point | relevant sections |
| `src/approach/glia61/config.py`, `h6_invariant_ops.py`, `pgq_state.py`, `fsccl74/run_h6_reset.py` | source | variant wiring | relevant sections |
| `tools/autoresearch/manual_anchors.py`, `h6_rules.py`, `remote_runner.py` (diag_counts), `session_agent.py`, `identity_pins.json` | constraint | anchor/guard/telemetry contract | relevant sections |
| `RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`, `candidate_history.json`, `mechanism_fingerprints.json`, `knowledge_archive/C041.md`, `C053.md`, `C054.md`, `C055.md`, `C056.md`, `C092.md`, `C104.md` | historical hypothesis | dedup and failure boundaries | relevant entries |
| GitHub `candidate/H6-AR-SymmetricConflict` @ `57dd9d82` | raw evidence | confirm manual target is distinct from this sibling | full diff inspected |

Missing/not read: `task.postmortem` (candidate task has none); `task.memory_freshness.stale=false`
(frontier sha `8f60edd2…`).

## 7. Verification Contract

Stage 0 (CPU):
1. AST parse all changed files.
2. `tests/test_h6_c110_rgf.py` 9/9 OK: scale invariance + bounds + telemetry finite;
   singleton exclusion + gradient flow (singleton grad exactly zero); degenerate single
   class returns zero with zero grad; orthogonal prototypes give within 0 / between 1;
   20-step SGD reduces the loss; validation errors; config/alias identity and default
   off; source wiring and telemetry keys present.
3. Related regression modules run on server CPU in an isolated fresh directory; report
   pass/fail counts honestly (pre-existing `test_h6_ar_foundation` config equality
   failure on the evolved H6-AR stack is expected and reproduced on base).

## 8. Formal experiment plan (Controller-scheduled only)

- 10ep seed0 P0/P3 via `--h6-variant H6-AR` (alias `H6-AR-RGF` identical), v3_strict:
  six signed deltas > 0, P0 coverage ≥ 8/10, P3 coverage ≥ 16/20. Any failure closes
  C110; no tuning of `rgf_weight`.
- Diagnostics: `rgf_active`, `rgf_loss`/`rgf_within`/`rgf_between` (cumulative means),
  `rgf_classes`, `rgf_feat_norm`; per-task terminal deltas on P0 t5/t9 and P3
  t8/t13/t14/t19; canonical A_last/A_inc/F_last; compare C074 parent vector.

## 9. Falsification conditions

- Mechanism inert: `rgf_active` never 1 / `rgf_loss` never > 0 on a protocol.
- Active but any 10ep signed delta ≤ 0 or coverage < 8/10 (P0) / < 16/20 (P3).
- The objective fails to reduce within-class angular scatter on real batches
  (`rgf_within` flat vs an unregularised baseline), i.e. the predicted mechanism
  observable does not move.
- No 30ep/200ep claims without Controller evidence.
