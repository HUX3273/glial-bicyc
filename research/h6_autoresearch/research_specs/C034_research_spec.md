# C034 Research Specification — Transport-Conflict Projected APG (TCP-APG)

Candidate: `C034`; task: `evolve_C034_01_02c296e8`; source baseline: `ed63fae6a767fac3e65b35af2155961e6e819f52`; development parent: C015 (`7dfec3241f237c271ae61f773497d01d52c36b6f`). C033 is postmortem evidence only and is not inherited.

## 1. Research Question

Can H6 preserve C015's short-budget plasticity while reducing broad terminal-task loss by directly controlling the instantaneous opposition between its APG-routed plastic gradient and its bidirectional-transport gradient? The exact intervention is the existing feature-gradient sum in the transport-aware arm, not another covariance replacement, exposure gain, persistent-state transport, or readout rule.

C033 retained six positive 10ep aggregate deltas but P3 terminal coverage fell to 14/20, versus C015's 16/20 [E02–E04]. The unresolved scientific question is whether per-sample negative plastic/transport gradient inner products are a correctable update-level mechanism that can coexist with such task-level retention losses. The prevalence of those conflicts on real runs is currently unknown; C034 must measure it rather than assume it.

## 2. Historical Evidence

**Observed facts.** C033 produced P0 signed deltas `+1.490/+0.518976/+1.750` with coverage 8/10 and P3 `+1.500/+0.904910/+0.330` with coverage 14/20 [E02]. Relative to C015, this is a small P0 aggregate improvement but P3 changes of `-0.440` A_last, `-0.004453` A_inc, `-0.410` d_F_last, and two fewer covered terminal tasks [E03,E04]. Its immutable bundle retains generic `apg/lebt/pgq/pgq_eval` counts but no C033 centre-Jacobian/C_slow records, so the intended transport magnitude is not independently auditable [E02,E10].

C015 passed 10ep but failed 30ep with P0 d_F_last `-0.43`, P0 coverage 5/10 and P3 coverage 13/20 [E04]. C008's monotone exposure release improved forgetting while damaging 200ep A_last/A_inc; C018 K transport and C023 K reset were active but did not preserve coverage; C024's static current-class nullspace release also failed coverage [E05]. These results reject the sufficiency of those particular mechanisms, not every possible APG intervention.

**Source facts.** The transport-aware arm computes `g_backbone = P^T g_plastic + g_transport`; only CE/anti-collapse receive APG routing, while the bidirectional A/D path is added unmodified [E06,E07]. The optional Stage-A code measures a global parameter-gradient conflict but is diagnostic-only and is not applied to the update. No archived candidate tested the per-sample feature-space half-space projection proposed here [E05,E06].

**Working interpretation, not established causality.** C033's state-space transport did not directly constrain update-level gradient opposition. C034 tests whether that distinct object is binding. Full provenance and raw terminal vectors are indexed in `C034_research_evidence.md`.

## 3. Scientific Hypothesis

On batches where the APG-routed plastic gradient points against the transport gradient, the minimum-norm projection of the plastic component onto the non-conflicting half-space will reduce first-order transport damage without adding an external direction or monotonically releasing old-class protection. Because non-conflicting samples are unchanged and projected samples have no larger plastic-gradient norm, this can improve terminal retention and coverage with less plasticity loss than global suppression/release mechanisms.

The hypothesis is deliberately narrower than “gradient conflict causes C033's failure.” It predicts a beneficial causal effect of the projection and includes counters that can show whether conflict exists and whether the implemented operator changes the update. Those `c034_*` counters live only in the server `run_dir` APG JSONL; they are not Controller `diag_counts` keys or prepromotion thresholds. If eligible real batches contain no conflicts, the hypothesis remains untested; if conflicts are removed but coverage or acquisition worsens, the hypothesis is falsified for this H6 parent.

## 4. Mathematical Formulation

For one batch, let `z ∈ R^{B×D}` be the backbone feature (`D=64` in H6), `P ∈ R^{D×D}` the already-computed APG operator, `G ∈ R^{B×D}` the incoming CE+anti-collapse feature gradient, and `T ∈ R^{B×D}` the incoming gradient of the configured bidirectional A/D, cycle and pair transport terms. First apply the inherited APG operation:

\[
H = G P^T.
\]

For each sample row `i`, define `h_i=H_{i,:}`, `t_i=T_{i,:}`, `d_i=h_i^Tt_i`, and `s_i=t_i^Tt_i`. With numerical eligibility floor `ε=10^{-12}`, define

\[
q_i=\begin{cases}
h_i-\dfrac{d_i}{s_i}t_i,&s_i>\varepsilon\ \text{and}\ d_i<0,\\
h_i,&\text{otherwise}.
\end{cases}
\]

The backbone receives `Q+T`; classifier, adapter and distiller parameter gradients are not projected. This is the orthogonal projection of `h_i` onto `H_i={g:g^Tt_i≥0}` whenever `t_i` is non-negligible. For an active row,

\[
q_i^Tt_i=0,\qquad
\|q_i\|_2^2=\|h_i\|_2^2-\frac{d_i^2}{s_i}\leq\|h_i\|_2^2.
\]

For an inactive non-conflicting row, `q_i^Tt_i=d_i≥0`; zero/near-zero transport rows are exactly unchanged. Thus every eligible row satisfies `q_i^Tt_i≥0`. The correction is the minimum-Euclidean-norm change that achieves this constraint and is idempotent for fixed `t_i`. Positive scaling of both input gradients scales `Q` equally; positive scaling of `t_i` alone leaves the active projection unchanged.

For a virtual feature descent step `Δz_i=-η(q_i+t_i)`, the first-order transport-loss change with the A/D modules locally fixed is

\[
\Delta L_{t,i}\approx-\eta(\|t_i\|^2+q_i^Tt_i)
\leq-\eta\|t_i\|^2.
\]

This guarantee is at the feature tensor. It is **not** claimed as a global parameter-space guarantee after backpropagation through `J_i`, because `J_i^T` changes the metric; nor is it a multi-step or nonconvex optimality claim. The mechanism adds `O(BD)` arithmetic beyond the existing `O(BD^2)` APG multiplication, no second backward, no new trainable parameter and no persistent algorithmic state.

## 5. Algorithm Specification

1. At construction, add `use_apg_transport_conflict_projection=False` to the H6 invariant configuration; enable it only for `H6-AR`. Initialize a diagnostic-only per-task ledger.
2. At every task boundary, run the inherited LEBT build, APG fast-state reset, support-prior installation and operator lifecycle unchanged. Reset only the C034 diagnostic ledger.
3. Before each forward, obtain `P_np` from the previous APG state exactly as in the parent. The current batch must not influence its own preconditioner.
4. Compute `features=self.model(images)` and preserve the existing early-detach behavior. Evaluate the same task, epoch, `requires_grad` and APG-onset gates as the parent.
5. If C034 is disabled or any inherited gate is closed, execute the parent `_route_features` branch unchanged. If enabled on the transport-aware `plastic` branch, use one dual-output identity autograd node for `(features_cls, features_kd)`.
6. Compute CE, anti-collapse and `distill_bidirectional` losses with unchanged parameters and detach rules. On backward, form `H=G P^T`, apply the row-wise rule in Section 4, and return `Q+T` for the backbone input. Do not project either channel into classifier, distiller or adapter parameters.
7. Record calls, rows, active rows, removed norm, plastic norms before/after, transport norm and maximum post-projection dot violation. Perform existing global gradient clipping and the optimizer step unchanged.
8. Keep post-step APG `EventCapture.update`, `APG.form`, refresh cadence and support events unchanged. Emit a task-end `h6_c034_transport_conflict` record through the existing APG JSONL path.
9. Run the inherited A-map adaptation, QMC-GC moment writes, new-prototype creation, official readout patch and canonical evaluation without any C034 intervention.

## 6. H6 Integration

Actual dispatch is `fsccl74/run_h6_reset.py` → `--approach bicyc_lebt_apg` → fused `Appr.train_backbone` inherited from `bicyc_apg.Appr` → `self.model` → `_current_operator()` → `_route_features()` → CE/AC and `distill_bidirectional()` → `total_loss.backward()` → clipping/SGD [E06,E07]. LEBT-active distillation enters `_distill_routed`; pre-onset distillation uses the official path. C034 changes only the backward combination at the feature tensor.

Required source design changes (implementation belongs to the Research Engineer):

- `src/approach/apg_geometry.py`: add a pure row-wise projection helper, a dual-output identity `torch.autograd.Function`, and its public routing wrapper. Keep existing `GradientPrecondition` and `route_gradient` unchanged for all parent/control paths.
- `src/approach/bicyc_apg.py`: import the new wrapper; select it only when the H6-AR flag and all inherited routing gates are active; accumulate and serialize diagnostics in `_apg_batch_record` and task-end records. Do not change optimizer, clipping, APG state update or Stage-A probes.
- `src/approach/h6_invariant_ops.py`: append `use_apg_transport_conflict_projection: bool = False` to `H6InvariantConfig`.
- `src/approach/glia61/config.py`: set that field to `True` only in the `H6-AR` table entry. Do not create a new variant or change `FROZEN_H6_EFF`.
- No change is required in `bicyc.py`, `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `pgq_state.py`, `lebt_controller.py`, `fsccl74/run_h6_reset.py`, canonical metrics or Controller files.

New telemetry must include `c034_transport_conflict_calls`, `c034_transport_conflict_rows`, `c034_transport_conflict_active_rows`, `c034_transport_conflict_removed_norm`, `c034_transport_conflict_plastic_norm_before`, `c034_transport_conflict_plastic_norm_after`, `c034_transport_conflict_transport_norm`, and `c034_transport_conflict_post_dot_violation`. Task-end derived fields are `c034_transport_conflict_fraction=active_rows/max(rows,1)` and `c034_transport_conflict_norm_ratio=after/max(before,1e-12)`. These are observations only and never feed a loss, gate or state update.

All C034 telemetry is emitted only through `_apg_emit` into `diag/apg_s<seed>.jsonl`. Emit exactly one `event="h6_c034_transport_conflict"`, `phase="task_end"` record per task; its ledger aggregates every eligible backward in that task. C034 fields in the existing batch records are secondary sampled observations (`batch_idx%100==0` or the last batch), never complete-run totals.

The Controller-facing card contract is exactly `activation_counts=["apg","lebt"]` and `effect_counters={}`. Real `diag_counts` contains only `pgq`, `pgq_eval`, `lebt`, and `apg` nonempty-line counts. A C034 task-end line can increment `diag_counts["apg"]`, but `apg>0` proves only APG file/module activity, never projection activation; line-count differences must not be used to infer calls, rows, active rows, or norms. No `active_rows>0` condition belongs to prepromotion.

For an official postmortem, read each `result.json` `protocols.<P>.per_seed[]` entry's `run_dir`, then read `<run_dir>/diag/apg_s<seed>.jsonl` and select `h6_c034_transport_conflict` task-end records. GitHub immutable evidence intentionally retains only the four generic counts and not this JSONL. Expected GitHub omission alone is not an activation-evidence failure; evidence is missing only if external server cleanup has removed the required run_dir JSONL. Engineer's `_evidence_<task_id>/` samples outside the worktree verify serialization logic but do not substitute for official-run JSONL.

## 7. Tensor Contract

- `features`, `grad_cls`, `grad_kd`, `H`, `T`, `Q`: dense `[B,D]` row-major tensors on the model device; runtime `D=64`, while pure helpers must support any positive `D`.
- `P`: dense `[D,D]`, finite, detached and co-located with `features`; converted to the gradient compute dtype. Its existing NumPy→Torch conversion remains outside backward.
- `grad_cls` is the complete upstream gradient through `features_cls` (CE plus anti-collapse); `grad_kd` is the complete upstream gradient through `features_kd` (the configured transport objective). If PyTorch supplies `None` for an unused output, materialize `zeros_like(features)`; normal H6 uses both.
- Forward returns two identity views with values exactly equal to `features`. Backward returns one `[B,D]` gradient for `features` and `None` for every non-input/operator/probe argument.
- Half/bfloat16 gradients must be upcast to float32 for multiplication, dot products and norms, then returned in the input gradient dtype. Float32 stays float32; float64 test fixtures stay float64. No CPU transfer is used for the projected gradient.
- Probe dictionaries contain Python scalar diagnostics only. Their float conversion is a synchronization/observation side effect, never an algorithm input. Existing P, K, means, covariances and support bases retain their current devices and dtypes.
- The operator is first-order. No second-backward support, gradient checkpoint semantic change, or autograd graph through P is introduced.

## 8. Pseudocode

The authoritative statement-level implementation is `C034_research_pseudocode.md` in this directory. Its module map is:

1. `project_transport_conflict_rows(grad_plastic, grad_transport, eps=1e-12)` — pure mathematics and per-batch diagnostics.
2. `TransportConflictPrecondition.forward/backward` — dual-output identity forward and combined backbone gradient.
3. `route_transport_conflict_gradient(x, P, probe_cls=None, probe_kd=None, eps=1e-12)` — validated public wrapper.
4. `Appr._c034_enabled()`, `_c034_reset_task()`, `_c034_accumulate(probe_cls)`, `_c034_task_end_record(t)` — dispatch isolation and telemetry.
5. Insertions in `_route_features`, `train_backbone`, `pre_train_process`, and `_apg_batch_record` preserve the exact parent call order.

The pseudocode specifies local names, `None` handling, formulas, masks, returns, counters, fail-closed behavior and every side effect; the main specification does not duplicate it.

## 9. State Lifecycle

TCP-APG has no persistent scientific state. `P`, `K`, APG fast/slow event capture, support priors, A/D modules, optimizer momentum, Gaussian means/covariances and `C_slow` follow C015 exactly. The dual autograd node lives only for one batch's forward/backward graph.

The C034 ledger contains Python numeric totals for the current task. It is zeroed at every task boundary, updated once after each eligible backward, emitted at task end, and never checkpointed or restored. A cumulative run total is unnecessary. Removing or corrupting telemetry must not alter gradients. Resume support is identical to the parent because no model/optimizer state is added.

## 10. Invariants

- Default configuration is off; legacy, QMC-GC, QMC-GC-C003 and every non-H6-AR variant must follow their original instructions and numerics exactly.
- H6-AR before the inherited APG onset, outside the inherited epoch window, at task 0, and for detached features must remain on the parent path. C034 introduces no new onset or schedule.
- Forward feature values, all loss values, P/K updates, support confidence and P_old weights, A/D/cycle/pair objectives, QMC-GC state, optimizer/scheduler/clipping and evaluation are unchanged.
- Only the backbone feature gradient changes on eligible conflicting rows. Non-conflicting rows and rows with negligible transport gradient are bit-exact within the new branch.
- Do not inherit C033, alter C015 support calibration, reset/transport APG K, remove the current-class subspace, add replay, use old validation images, or read task/protocol/future information for a new decision.
- Do not edit or “repair” the historical full-foundation equality assertion to accommodate C034. Preserve `GLIA_H6_VARIANT=H6-AR` identity and all protected files.

## 11. Numerical Constraints

Use `eps=1e-12` only to decide whether `s_i=||t_i||²` is usable. If `s_i<=eps`, return `h_i` regardless of the dot product; do not normalize `t_i`, add jitter to gradients, clamp the correction or introduce a conflict threshold. Every strictly negative dot with `s_i>eps` is projected.

Validate matching shapes and finite P/gradients; non-finite values raise rather than being silently converted into a plausible update. Symmetrize or eigen-project nothing: P is consumed exactly as supplied by the parent. For active rows, allow only roundoff-level post-dot error. On simple float32 fixtures use `atol=1e-6, rtol=1e-5`; for float64 use `atol=1e-12, rtol=1e-10`. Scale random-fixture post-dot tolerance by `1e-5*(1+||q_i||·||t_i||)` in float32.

Empty batches return empty gradients and zero counters. Zero plastic and zero transport are defined above. No in-place mutation of incoming gradient tensors is allowed because autograd may reuse them.

## 12. Verification Contract

The Research Engineer should add `tests/test_h6_c034_transport_conflict.py` and run it in the mandated clean server copy, plus the relevant inherited tests. Required assertions:

1. **Closed-form rows.** For `H=[[-2,1],[1,1],[0,0]]`, `T=[[1,0],[1,0],[0,0]]`, expect `Q=[[0,1],[1,1],[0,0]]`, two non-zero calls' rows but exactly one active row, and zero post-dot violation (`atol=1e-6`). The near-zero-transport row remains unchanged.
2. **Per-sample rather than batch cancellation.** Use conflicting row `h_0=(-1,0)` and strongly aligned row `h_1=(10,0)`, both with `t=(1,0)`. Even though total dot is positive, row 0 must project to `(0,0)` and row 1 remain `(10,0)`.
3. **Projection properties.** On deterministic finite random fixtures, active rows satisfy the exact closed form, post dot `≥-tol`, `||q_i||≤||h_i||+tol`, correction parallel to `t_i`, and a second application with the same `t_i` leaves `q_i` unchanged. Inactive rows are exactly equal.
4. **Non-identity P/autograd.** With `P=diag(4,1)`, `grad_cls=(-0.5,1)`, `grad_kd=(1,0)`, the APG-routed plastic gradient is `(-2,1)` and `x.grad=(1,1)` after dual-output backward. Forward outputs equal x. P receives no gradient.
5. **Zero/None and malformed inputs.** Zero transport returns inherited APG output; zero plastic returns transport; unused-output `None` is handled. Shape mismatch and NaN/Inf raise. Empty input is well defined. Test float32/float64 CPU and float32 CUDA if available in the short server environment.
6. **Dispatch parity.** With the flag false, instrument or compare against the original two-route path and require identical gradients. Verify the flag is false for generic config/QMC-GC and true only for H6-AR. Verify gate-closed/task-0/detached-feature branches never increment C034 calls.
7. **Counter oracle.** The fixture in item 1 yields calls=1, rows=3, active_rows=1, finite removed norm and norms, fraction `1/3` at task end, and post violation near zero. Ensure task reset zeros the ledger and `_apg_emit` receives `event=h6_c034_transport_conflict` through the real APG diagnostics route.
8. **Regression suites.** Run C015 support/P_old tests, C009 exposure tests, APG onset/refresh/subspace tests and R341 PGQ/readout tests. Do not change their scientific expectations. A pre-existing stale foundation-equality failure must be reported, not hidden.
9. **Controller evidence fixture.** Serialize the candidate card with exactly `activation_counts=["apg","lebt"]` and `effect_counters={}`. Using a real four-key `diag_counts` fixture with positive `apg` and `lebt`, `evaluate_mechanism_evidence` must return true without `ValueError`; no `c034_*` key or active-row threshold may appear in this guard contract.

Pure helper/autograd/dispatch tests are local logic tests but must still be executed by the Engineer in the specified dependency environment. Formal accuracy, coverage and long-horizon claims belong only to Controller experiments. Keep engineering JSONL samples outside the worktree under `_evidence_<task_id>/`. Official activation analysis must use `<per_seed.run_dir>/diag/apg_s<seed>.jsonl` task-end records identified through `result.json`; GitHub's omission of this JSONL is expected. Only external cleanup of that server file makes activation evidence unavailable. Generic `diag_counts["apg"]` and its line-count changes are never substitutes for the exact C034 ledger.

## 13. Failure Conditions

**Engineering errors (A, Engineer fixes):** wrong gradient sign; using `P` instead of `P.T`; projecting transport instead of plastic; summing transport twice; global-batch instead of row-wise projection; mutating inputs; device/dtype/shape errors; C034 executing while its flag or an inherited gate is closed; changed forward/loss/APG-state values; missing counters; or an implementation failing any closed-form assertion in Section 12.

**Scientific design issues (B, resume the Scientist):** a valid mathematical counterexample to the stated half-space formula under its preconditions; an ambiguity requiring a different objective or projection space; evidence that the dual-output node cannot represent the specified gradient channels without changing H6 losses; or a newly discovered boundary case whose alternative treatments implement different algorithms. Ordinary failure to reproduce the expected formula is A, not B.

**Formal experimental outcomes:** zero real active rows in exact task-end JSONL means the mechanism is present but its scientific hypothesis is untested; do not invent a lower threshold. Active projection followed by coverage failure, A_inc/newest-task collapse, or long-horizon degradation is evidence against the mechanism, not something the Engineer should repair by retuning. If external cleanup removed the official server JSONL, activation is unverified rather than falsified. Controller alone adjudicates Gate; none of these scientific attribution labels adds a prepromotion threshold.

## 14. Falsification Criteria

- On eligible 10ep runs with nonzero active rows and correct post-dot behavior, failure to retain all six strictly positive deltas and coverage `P0≥8/10`, `P3≥16/20` rejects the claim that this projection is a sufficient strict-screening improvement on C015.
- If projection is active but P3 remains at or below C033's 14/20, or loses two or more tasks relative to C015, the specific expectation that update-level conflict control repairs broad P3 retention is strongly weakened.
- If `c034_transport_conflict_norm_ratio` becomes very small while diagonal acquisition, newest-task terminal delta or A_inc deteriorates, the predicted plasticity-preserving property fails operationally despite its norm bound.
- If post-dot violations exceed roundoff or inactive rows change, the implementation is invalid before scientific interpretation.
- At 30ep/200ep, progressive plastic-norm suppression followed by falling oldest-half terminal accuracy/coverage, negative mean A_last/A_inc/F_last deltas, or either seed below coverage threshold falsifies the long-horizon mechanism prediction. A 10ep pass alone is not support for long-horizon robustness.

These criteria use exact `h6_c034_transport_conflict` task-end records from the official server run_dir. Zero active rows means scientifically untested; externally cleaned JSONL means activation evidence missing; neither is inferred from `diag_counts`. Prepromotion checks only real generic module activity through `activation_counts=["apg","lebt"]`, with `effect_counters={}`. Consequently a metrics-passing run with zero active rows may advance under Controller rules, but its postmortem must not attribute any effect to TCP-APG.

## 15. Expected Mechanism

The intended causal path is: remove only the negative plastic component parallel to the current transport gradient → make each eligible feature-space transport direction non-conflicting → reduce repeated local transport damage while preserving aligned/tangential plastic components → improve old-task terminal margins and task coverage without changing readout statistics or adding a persistent gain → jointly preserve A_last, A_inc and d_F_last.

P0 should retain C015's 8/10 or better and P3 should recover toward at least 16/20, with nonzero but non-saturating conflict counters. The mechanism may be especially useful on P3's longer chain, but no protocol-specific behavior or parameter is introduced.

At long horizon, the projection is memoryless and norm-nonincreasing, so its effect cannot depend on an accumulating exposure multiplier. The concrete prediction is reduced oldest-half terminal loss at 30ep/200ep while A_inc and newest-task acquisition remain positive relative to matched B0. Exact task-end conflict-rate and norm-ratio traces must be available in run_dir APG JSONL at every task; sampled batch records are secondary. The main risk is excessive suppression when most plastic gradient energy opposes transport; that risk is directly observable and is a falsifier, not a license for a hidden gain sweep.

<!-- WORKER_CARD_BODY_BEGIN -->
# C034: Per-sample transport-conflict projection for APG

## Scientific hypothesis

C034 tests whether the transport-aware H6 update `P^T g_plastic + g_transport` can be improved by projecting only the APG-routed plastic component onto the non-conflicting half-space of the current transport gradient. For each sample with `d=<P^Tg_plastic,g_transport><0`, set `g_safe=P^Tg_plastic-(d/||g_transport||²)g_transport`; otherwise leave it unchanged. This is the minimum-norm correction, gives `<g_safe,g_transport>≥0`, and never increases plastic-gradient norm.

## Failure model and historical evidence

C033 retained six positive 10ep aggregates but failed P3 terminal coverage at 14/20. Relative to C015 it gained only slightly on P0 while losing 0.44 P3 A_last, 0.41 d_F_last and two covered tasks. Its bundle contains generic module counts rather than the intended C033 transport records, so a stronger centre-Jacobian causal attribution is not possible. C015 itself failed 30ep coverage, while C008, C018, C023 and C024 showed that monotone exposure, APG K transport/reset and static current-class release are not sufficient. The new Failure Model is update-level plastic/transport opposition; it is a testable hypothesis, not a proven cause of C033.

## Mechanism and mathematical design

Keep P, K, support calibration, losses, A-map/QMC-GC state, clipping and readout unchanged. Replace only the two separate feature-backward routes with a dual-output identity autograd node on eligible H6-AR batches. After inherited APG multiplication, project each negative row independently and return `g_safe+g_transport` to the backbone. Zero transport and non-conflicting rows are unchanged. The feature-space first-order transport change is no worse than transport alone; no parameter-space or nonconvex global guarantee is claimed. Added work is O(BD), with no second backward and no persistent algorithm state.

## Causal path and non-redundancy

Removing local opposition should reduce accumulated old-task damage while retaining non-conflicting acquisition components, improving terminal coverage without a growing exposure gain. Unlike C008/C009/C014/C015, there is no scalar exposure or confidence reweighting; unlike C018/C023, K is untouched; unlike C024, no static class subspace is removed; unlike C027, no cycle target/gradient path is added; unlike C033, no covariance or C_slow transport occurs. The decision uses only current-batch gradients already present in H6.

## Falsifiable predictions

Eligible runs are scientifically tested only when exact task-end JSONL shows calls and active rows, near-zero post-dot violation and `plastic_norm_after<=before`. P0 is expected to retain at least 8/10 and P3 to recover toward at least 16/20 while all six matched-B0 deltas remain positive. If active projection leaves P3 at or below 14/20, or if strong norm suppression coincides with A_inc/newest-task deterioration, the mechanism is falsified for this parent. At 30ep/200ep, oldest-half terminal loss should decline without progressive plastic-norm collapse; negative long-budget aggregate deltas or either seed below coverage rejects the long-horizon prediction. Zero active rows means untested, not a prepromotion guard failure; externally cleaned official JSONL means activation is unverified.

## Verification plan

Use closed-form conflicting/aligned/zero rows, a batch-cancellation counterexample, non-identity-P autograd, norm/idempotence/scale checks, default-off and inherited-gate parity, dtype/device and fail-closed tests, and exact telemetry oracles. The card's Controller guard is exactly `activation_counts=["apg","lebt"]`, `effect_counters={}`; verify it against a real four-key diag_counts fixture. Run inherited APG/C015/PGQ regressions without rewriting expectations. Keep engineering JSONL samples outside the worktree under `_evidence_<task_id>/`. For official postmortems, follow each result.json per-seed `run_dir` to `diag/apg_s<seed>.jsonl` and read `h6_c034_transport_conflict` task-end records. GitHub retains only pgq/pgq_eval/lebt/apg line counts: `apg>0` and line-count deltas are not C034 activation evidence. Formal evaluation and Gate remain Controller-owned.
<!-- WORKER_CARD_BODY_END -->
