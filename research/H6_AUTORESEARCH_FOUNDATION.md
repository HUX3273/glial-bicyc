# H6 Generalization Autoresearch — Historical Foundation Selection

**Status:** Brain research decision and Executor handoff.  
**Branch base:** current `executor/h6-autoresearch` (FAMe is documentation/independent research only; it is not part of the H6 candidate).  
**Research target:** turn H6 into one protocol-general continual learner that exceeds protocol-matched official BiCyc on `A_last`, `A_inc`, and lower `F_last` across all registered CIFAR-100 protocols.  
**Scope:** H6-internal algorithm research; no replay, no future information, no task-ID/task-position-specific hand tuning, no evaluator or official baseline changes, no Tiny-ImageNet detour.

## 1. Decision: which historical base deserves the next autoresearch cycle?

### Selected foundation: QMC-GC + C003 discriminative LEBT basis + native H6 APG

This is the strongest *research foundation*, not a promoted algorithm and not a proven winner at 200ep.

- **QMC-GC (R344):** deterministic Gaussian cubature closure is a useful state-estimation base. At 30ep × 3, its reported deltas were P0 `(+0.233, +0.158, -0.137)` and P3 `(+1.727, +0.823, -0.373)` for `(A_last, A_inc, F_last)`. P3 was encouraging; P0 task coverage was weak (6/10). It is a better starting state representation than reviving the earlier PGQ/closure variants, but closure error alone is not a validated causal explanation of forgetting.
- **C003:** class-centre discriminative LEBT routing built from transported old-class means. Its 30ep × 3 deltas were P0 `(+0.343, +0.073, +0.113)`, P3 `(+0.820, +0.275, -0.177)`. It provides a meaningful discriminative routing basis, but alone does not solve P0 forgetting.
- **QMC-GC × C003:** the interaction is mathematically coherent: QMC-GC transports the Gaussian sufficient statistics; C003 derives its old-class discriminative subspace from those transported means. The R369/R370/R371 10ep family repeatedly improved both protocols' `A_last/A_inc` and came close to the P3 `F_last` baseline. This combination is the best foundation on which to continue searching.
- **Native APG must remain in the base initially.** C019 disables APG plastic routing. Although R369's 10ep profile was the closest three-metric screen in the fusion family, R371's 200ep evidence shows that APG-off / conflict-gated alternatives can buy forgetting reduction while losing terminal and incremental accuracy. APG-off is therefore an ablation, not the default foundation.

The clean starting configuration for new candidates is consequently:

```
H6 native training path
+ QMC-GC Gaussian state closure
+ C003 class-centre discriminative LEBT basis
+ native APG plastic/KD routing ON
```

Use the exact source/config identity of the R374 native-APG control where possible, but verify its complete ancestry and candidate dispatch before reusing it. Do not assume the current Executor branch head is that source identity.

### Historical candidate ranking

| Rank | Historical asset | What it establishes | How to use it |
|---|---|---|---|
| 1 | R344 QMC-GC + C003 + native APG control (R374 control path) | Best reusable H6 state-estimation + discriminative-routing foundation | Main autoresearch base |
| 2 | R369 QMC-GC + C003 + C019 | 10ep P0 passed all 3 metrics; P3 missed F_last by only +0.14pp with 14/20 positive terminal tasks | Keep as APG-off ablation/control, not default |
| 3 | R370 QMC-GC + C003 + ODGP | 10ep P0 passed; P3 F_last miss +0.23pp; ODGP activated and did not close gap | Negative/neutral plastic-gradient comparator |
| 4 | R371 QMC-GC + C003 + SGCP | 10ep P3 F_last miss narrowed to +0.06pp, but 200ep ×3 lost A_last/A_inc on both protocols | Do not use SGCP as base; preserve as long-horizon negative control |
| 5 | QMC-GC alone / C003 alone | Complementary 30ep evidence; each incomplete | Factorial ablation controls |
| 6 | C016/C017 predictive-Fisher basis, RMT/LBMT/RMAR, C016/C017-based readout-margin paths | Later history does not support them as the next foundation; R376 LBMT worsened 30ep P0/P3 | Do not prioritize; only revisit with a genuinely new discriminator |

**R371 200ep ×3 is decisive negative evidence:** P0 mean deltas were `A_last −1.247`, `A_inc −0.199`, `F_last −1.130`; P3 were `−0.220`, `−0.767`, `−5.367`. Forgetting improved, but terminal accuracy and incremental accuracy did not. Do not mistake lower `F_last` alone for generalization.

R376 also falsifies the assumption that adding more explicit old-class margin preservation to QMC-GC automatically repairs long-horizon performance: at 30ep P0 and P3 all-seed `A_last` and `F_last` moved in the wrong direction, while P3 `A_inc` fell by about 1.55pp.

## 2. The bottleneck to attack: boundary-local A-map dynamics

R358 is the strongest historical mechanism diagnosis, but it is a **measured protocol difference, not yet a causal proof**.

At 30ep:

- P0: 9 routed A-adaptation boundaries × 255 optimizer steps = 2,295 A steps.
- P3: 19 boundaries × 120 steps = 2,280 A steps.
- Old Gaussian transport operations: 450 (P0) vs 950 (P3).
- A new optimizer/scheduler is created at each boundary while adapter weights are warm-started. Thus total step count is almost matched, but optimization is partitioned into very different numbers and sizes of local fits.
- In the older R330 C016/C017 boundary bundles, at matched old-class counts P3's per-boundary feature shifts and A-map/Gaussian displacements were often only 0.5–0.7× P0. The 10ep R346 capsules showed a weaker ~0.9× difference, so this is budget/source dependent.
- The adapter is fitted on current-task feature pairs, then applied to old-class Gaussian support. Current-task fit residuals can be small while old-Gaussian displacement is much larger. This support-extrapolation gap is a plausible failure path.
- R340/R358 did **not** establish that Gaussian closure divergence or class-age displacement predicts terminal accuracy. Do not simply optimize a closure-error scalar and call it causal.
- APG exposure is a verified confound (30ep routed batches 2,040 P0 vs 3,360 P3), but its causal role is unresolved. APG-off worsened long-horizon accuracy, so the answer is not simply to disable APG.

### Leading hypothesis H1

The H6 adapter sequence is a composition of boundary-local maps, each fitted on a limited current-task support and applied to all old Gaussian states. Different task granularities change the local fitting problem even when total optimizer steps are nearly equal. The long-run issue may be the accumulated mismatch between (i) what each A-map is fitted to do on current-task pairs and (ii) what it is subsequently asked to do on old-class support, compounded by optimizer resets and repeated state transport.

Research the *dynamics of the map sequence*, not just one-step map-fit loss or Gaussian closure error.

## 3. Autoresearch directions — broad search space, ranked by evidence

Executor is encouraged to explore multiple compatible changes and to invent better mechanisms from source/history. These are priorities, not a closed menu.

### Direction A — boundary-local A-map learning dynamics (highest priority)

Investigate alternatives to resetting the A optimizer/scheduler at every boundary while warm-starting the adapter weights. Candidate ideas include persistent optimizer moments, state-continuous local fitting, boundary-independent online adaptation, or an update rule whose effective step is determined by observed feature/map displacement rather than task index or epoch count.

Key question: can we make the sequence of A maps behave consistently under T10/T20 partition changes without task-position-specific settings?

### Direction B — support-extrapolation-aware A fitting (high priority)

The A map is trained on current-task pairs but transports old Gaussian support. Search for an H6-internal objective/geometry that reduces this mismatch using only already-available Gaussian sufficient statistics and current-task information. Prefer soft, dose-controlled, differentiable terms over hard constraints. Measure whether it improves held-out/transport-support behavior without reducing current-task plasticity.

Do not revive R353's pixel support probes or R355/R356 RMAR. A new method must differ materially and explain why those failed.

### Direction C — composition-aware Gaussian transport (medium priority)

Explore whether information discarded by repeated Gaussian moment closure can be represented or error-corrected with bounded state, but only when paired with a discriminating test linking that state to old-task decision quality. R340 already showed closure divergence grows with hop count but did not establish robust terminal-accuracy relevance. A new closure metric by itself is not a contribution.

### Direction D — QMC-GC/C003 routing geometry (medium priority)

Explore stable discriminative basis updates, basis continuity, or geometry-aware routing derived from transported class-centre statistics. Keep the C003 class-centre basis as the first control. C016/C017 predictive-Fisher bases were not a successful replacement. Any new basis must show it changes the actual active routing path and improves long-horizon task-level retention without suppressing acquisition.

### Direction E — APG protocol exposure (diagnostic/secondary)

Instrument actual APG routed batches, refreshes, and state resets by task. Consider state-conditioned exposure normalization only if a source-grounded mechanism emerges. No task-index schedules or hand-set P0/P3-specific exposure multipliers. Do not disable APG as the default.

### Direction F — gradient-conflict protection (low priority)

ODGP/SGCP/SBGCP are useful negative controls. SGCP's 10ep F_last near-pass did not survive 200ep; its 200ep gate became stronger while A_last/A_inc degraded. Do not spend the main search budget on another cosine/spectral gate unless a materially different causal signal is identified.

## 4. What Executor should do autonomously

1. **Reconstruct the source graph.** Inspect exact commits, candidate registries, config diffs, dispatch paths and parent relationships for R344, R367–R376, R358, and all associated executor result branches. Distinguish source identity from PR title. Reuse existing runs only after exact manifest/config/seed/protocol/budget verification.
2. **Build a mechanism evidence ledger.** For each candidate: exact source SHA, parent, changed functions, active code path, tested protocol/budget/seeds, canonical metric deltas, task-level terminal deltas, activation telemetry, and verdict (positive/negative/inconclusive). Never pool different source identities or provenance classes.
3. **Establish the clean foundation.** Reconstruct QMC-GC + C003 + native APG ON as a clean config. Compare it against QMC-GC-only, C003-only, native H6 baseline, and APG-off control using existing verified runs where possible. Do not rerun a baseline whose exact canonical cells already exist.
4. **Explore several candidates.** Autoresearch is not restricted to one mechanism per candidate. It may combine compatible A/B/C/D ideas, but must retain parent ablations so that a gain can be attributed. One candidate may include multiple changes if their mathematical roles are complementary and each has a meaningful ablation.
5. **Prefer source-level reasoning and cheap diagnostics before GPU.** Use deterministic tests, saved boundary capsules, and existing logs. Add prospective telemetry only when it measures a named hypothesis.
6. **Run CIFAR-100 registered protocols only.** No Tiny-ImageNet or unrelated benchmark detour.

## 5. Experiment contract

### Protocols and metrics

- Registered protocol set: P0 original T10, P1 permuted T10, P2 the other registered T10 condition, P3 T20. Read exact definitions from the repository; do not infer P1/P2 from names.
- Canonical evaluator: task-level `acc_tag` matrix, rows=train phase and columns=eval task. Use the repository's official `official_metrics.py`; do not substitute F9/F10 or custom metric implementations.
- Primary metrics: `A_last` higher, `A_inc` higher, `F_last` lower. Final acceptance is against protocol/budget/seed-matched official BiCyc B0, not against H6 or a prior candidate.
- Always report per-task terminal deltas and stagewise matrices so that average gains cannot hide early-task collapse.
- Use 3 seeds `0,1,2`; do not expand to 5 seeds.
- Order: 10ep → 30ep → 200ep. No skipping a budget stage.

### Search-stage execution

- **Stage 0 — identity/correctness:** candidate registration, source manifest, full config diff, runtime variant/seed attestation, focused/full tests, gradient-path checks, evaluator/B0 immutability. Stop only for real code, identity, metric, or numerical faults.
- **Stage 1 — 10ep screening:** seed 0 on P0–P3 for promising candidates. Treat this as ranking evidence, not a brittle all-or-nothing gate. A narrow miss in one metric (e.g. 0.06–0.23pp) is not by itself a reason to discard a scientifically promising candidate. Stop for catastrophic collapse, inactive mechanism, invalid identity, or clear multi-metric degradation.
- **Stage 2 — 30ep confirmation:** selected candidates, P0–P3 × seeds 0/1/2. Compare paired official B0 and preserve all task matrices. Use mean and per-seed deltas; do not select only the best seed.
- **Stage 3 — 200ep long-horizon test:** only the strongest 30ep candidates, P0–P3 × seeds 0/1/2. The target is simultaneous improvement over official B0 on all three canonical metrics in each registered protocol. A lower `F_last` bought by lower `A_last/A_inc` is not success.

A candidate may proceed on a coherent multi-metric trend even if one early screen metric narrowly misses; Brain/User review is not required for every individual autoresearch iteration. Executor should return for Brain adjudication when a candidate is ready for 200ep if the existing 30ep evidence is ambiguous, or immediately when it finds a materially new mechanism with strong source-grounded support.

## 6. Non-negotiable boundaries

- H6 remains the algorithmic base; no replacement learner or independent external controller.
- No old-image replay, exemplar memory, future information, task ID/position schedule, or protocol-specific manual hyperparameters.
- Do not modify official B0, `official_metrics.py`, task splits, data order, or evaluation semantics.
- Preserve exact source/config/seed/protocol/budget manifests and raw task×task matrices.
- Do not merge experimental branches or overwrite prior result artifacts.
- FAMe is not part of this research line. Keep its independent synthetic falsification assets intact and do not transplant its facet constraints into H6.
- No hyperparameter sweep as a substitute for a mechanism. Fixed settings should be justified from the method or inherited controls; any search must be bounded and reported transparently.
