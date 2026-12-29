> **SUPERSEDED — DO NOT EXECUTE.** This C121/AAGF proposal did not honor the user's fixed C101-PVQ-base research requirement. The corrected research direction and Executor taskbook are C122 JB-PVT on branch `brain/C122-JVPT`, based exactly on C101 PVQ commit `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`. C121 is retained only as an audit trail; it is not the current candidate.

# C121 AAGF — Executor Taskbook

**Candidate:** C121 — Acquisition-Aligned Anchor Gradient Filter (AAGF)  
**Research branch:** `brain/C121-AAGF`  
**Frozen implementation base:** `419a499dfd09fdccf301caedefb2c968421d1193`  
**Target variant:** `H6-AR` only  
**Status:** design approved for implementation; do not launch GPU cells until the currently published C120 run is terminal and the Controller lane is available.

## 1. Research decision

Implement one H6-internal, feature-gradient modification: **project only the LEBT new-to-old anchor gradient away from the part that opposes the current-task plastic gradient**. Keep the CE/AC gradient and APG transform unchanged. Preserve every anchor component that is already compatible with current-task learning.

This is not a new architecture, replay method, external controller, task-ID schedule, loss-weight sweep, or readout change. It adds no trainable parameter and no new loss term.

## 2. Why this is the next experiment — verified repository evidence

### 2.1 The long-horizon failure is an acquisition deficit, not simply forgetting

Read:
- `research/h6_autoresearch/C113_FNIR_200EP_BRAIN_REPORT.md`
- `research/h6_autoresearch/candidates/C113/200ep_full/matrices/taskwise_report.md`
- `research/h6_autoresearch/candidates/C113/200ep_full/matrices/taskwise_decomposition.json`

C113's 200ep v4 final gate failed on per-seed coverage despite all six protocol-level mean metric deltas being positive:
- P0 coverage: 6/10 and 6/10.
- P3 coverage: 10/20 and 10/20.
- P3 mean immediate-acquisition deltas were -6.83pp and -8.06pp; mean relative-retention deltas were +7.04pp and +8.43pp.
- P3 TailI was -15.27pp and -16.20pp, while TailR was +7.60pp and +8.53pp. TailD remained -7.67pp on both seeds; TailCoverage was 0/6 and 1/6.
- P3 seed0 immediate deltas at t11–t19 were -11.8, -10.4, -11.6, -15.2, -9.8, -13.2, -19.8, -17.4, -16.2pp. Seed1 shows the same late-chain pattern.
- P0 TailI was also negative (-4.70/-5.23pp), but substantially less severe than P3.

C101's 200ep canonical matrices show the same pattern, so this is not a single FNIR artifact. The C113 report explicitly says FNIR did not repair the late-task acquisition deficit. The PVQ/FNIR readout-side changes preserve relative retention, but do not restore the new-task representation acquisition needed to turn that retention into positive terminal task margins.

### 2.2 The two feature-gradient channels have materially different treatment

Verified source:
- `src/approach/bicyc_apg.py::_route_features`
- `src/approach/bicyc_apg.py` training loop: `features_cls` feeds classification/AC; `features_kd` feeds `distill_bidirectional`.
- `src/approach/bicyc_lebt.py::_distill_routed`: `z_new = features`; `z_old_hat = D_g(z_new)`; `L_new2old` is the backbone-reaching new-to-old anchor. The reverse target uses `z_new.detach()`; other LEBT terms do not provide the same direct new-feature anchor gradient.
- `src/approach/apg_geometry.py::GradientPrecondition`: APG transforms only the plastic branch gradient by `grad_output @ P.T`.

In the current H6-AR path:
- `features_cls` receives the current-task classification gradient (and AC gradient) through APG.
- `features_kd` is an identity view; its LEBT anchor gradient reaches the backbone without APG attenuation.
- The two gradients are summed at the shared feature tensor before the backbone update.

C113's actual 200ep P3 seed0 APG logs (`telemetry/P3/seed0/diag/apg_s0.jsonl`) quantify the late-task magnitude imbalance. Averaged over 396 profiled batches per task, the post-APG plastic-gradient norm vs identity-routed distillation-gradient norm was:
- t10: 0.0162 vs 0.0274 (ratio 1.69)
- t11: 0.0230 vs 0.0226 (0.98)
- t15: 0.0141 vs 0.0160 (1.13)
- t16: 0.0148 vs 0.0228 (1.54)
- t19: 0.0135 vs 0.0197 (1.46)

For P0 seed0 late tasks t6–t9, the corresponding ratios were 0.50, 0.60, 0.65, and 0.95. Thus in P3's late chain the unfiltered anchor is frequently comparable to or larger than the APG-routed plastic gradient. These norms do **not** prove directional conflict; the candidate must measure the per-sample dot product and only intervene when it is negative.

### 2.3 Why not repeat prior candidates

- **C109 SCC** is a real executed candidate, not an unrun idea. Its 10ep metrics were positive, but P3 coverage was only 14/20, so it failed the then-current 80% gate. Its symmetric merge removed about 14.65% of both CE and KD norms on P0 and 14.83% of both on P3, then restored the merged norm. AAGF is deliberately asymmetric: it never alters the plastic gradient and never rescales/restores the merged norm; it only removes the anti-plastic component of the anchor. It is per-sample and tied specifically to the LEBT (L_{new\to old}) feature path.
- **C115 state gating** failed: P0 was identical to C074, while P3 had d_A_inc=-0.1494, d_F_last=-0.1100 and coverage 11/20. AAGF does not delay or disable LEBT/APG.
- **C118 CSWR** damaged P3 retention (d_F_last=-2.870, coverage 12/20). AAGF does not alter support-density weights.
- **C116 HIBR** passed 10ep (+1 refit epoch), but it changes the boundary refit optimizer budget, not the backbone gradient conflict. C120 VPL is the current separate boundary-refit candidate and must be allowed to finish; AAGF is orthogonal and must not be stacked on C120.
- C119 RHA and C120 VPL are sibling experiments from the same frozen base. C121 must also start from the frozen base below, not from an unverified sibling.

## 3. Mathematical definition

Let, for each sample (i):

- (z_i) be the shared 64-D backbone feature.
- (g_{p,i}=\partial(L_{CE}+\alpha L_{AC})/\partial z_{cls,i}), the **raw** plastic-branch feature gradient before APG.
- (g_{a,i}=\partial L_{new\to old}/\partial z_{kd,i}), the actual weighted anchor gradient arriving through the identity KD view. It already includes the existing `lambda_bi` and any existing LEBT weights.
- (P) be the existing APG operator. It is symmetric PSD in the current APG implementation; keep its existing application exactly once.

Project the anchor gradient onto the half-space that does not oppose the raw plastic gradient:

\[
d_i = \langle g_{a,i},g_{p,i}\rangle,\qquad
q_i = \|g_{p,i}\|_2^2.
\]

\[
g^{safe}_{a,i} =
g_{a,i} -
\frac{\min(d_i,0)}{q_i+\epsilon}\,g_{p,i}.
\]

If (d_i\ge0), this is exactly the original anchor gradient. If (d_i<0), only its anti-aligned component is removed; the component orthogonal to (g_p) is retained. The final feature gradient is:

\[
g_{total,i}=P^T g_{p,i}+g^{safe}_{a,i}.
\]

Because (P\succeq0) and (\langle g_p,g_a^{safe}\rangle\ge0),

\[
\langle g_{p,i},g_{total,i}\rangle
=
g_{p,i}^T P^T g_{p,i}
+
\langle g_{p,i},g^{safe}_{a,i}\rangle
\ge
g_{p,i}^T P^T g_{p,i}
\ge0.
\]

Therefore the anchor cannot make the **first-order feature-space descent of the combined current-task plastic objective** worse than the existing APG-routed plastic branch alone. This is a local first-order guarantee, not a guarantee of lower final error or of no forgetting.

**Important:** project against the raw (g_p), not (P^Tg_p). This makes the above guarantee valid for the actual plastic objective under the existing PSD APG preconditioner. Do not project the CE/AC gradient itself.

Use a per-sample projection over the feature dimension (64-D), not one batch-averaged dot product. This prevents positive and negative sample conflicts from cancelling each other in the batch statistic.

Numerical guard:
- If (q_i\le\epsilon), leave that sample's anchor gradient unchanged (there is no reliable plastic direction to protect).
- If any input/derived tensor is non-finite, fail closed to the parent behavior for that backward call and record the event.
- No tunable conflict threshold, clipping coefficient, or new loss multiplier. `epsilon` is only a numerical denominator guard.

## 4. Exact implementation contract

### 4.1 New module

Add `src/approach/h6_c121_aagf.py` containing:
- a custom `torch.autograd.Function` whose forward returns two numerically identical identity views of the same feature tensor;
- in backward, receives the separate `grad_cls` and `grad_kd`, applies the formula above to `grad_kd` only, applies the existing (P^T) to `grad_cls) exactly once, and returns their sum to the shared feature tensor;
- a write-only per-task statistics accumulator.

The custom function must preserve the separate parameter gradients of the distiller/adapter. Only the gradient returned to the shared backbone feature tensor is modified.

### 4.2 Integration

Modify `src/approach/bicyc_apg.py::_route_features`:
- Keep the existing path bit-identical when the C121 flag is false.
- When the C121 flag is true, the variant is exactly `H6-AR`, `apg_mode == "plastic"`, (t>0), APG gate is open, and the existing epoch window is active, replace the pair `route_gradient(features,P,probe_cls)` + identity KD view with the new two-output AAGF autograd function.
- Do not apply AAGF outside that path. Do not change APG state accumulation, operator construction, onset/window, LEBT activation, or any readout.
- Preserve the current `probe_cls`/`probe_kd` fields consumed by `_apg_batch_record`: plastic before/after norms and anchor before/after norms. Add C121-specific diagnostics separately.
- Keep forward features exactly equal to the parent path; the only algorithmic difference is the shared-feature gradient.

Add a default-off config flag in `src/approach/glia61/config.py`, false for every existing variant and true only for the C121 H6-AR candidate configuration. Do not change any other H6-AR fields.

### 4.3 Required taskwise telemetry

Emit one task-end record per task with:
- `aagf_active`, `aagf_batches`, `aagf_samples`
- `aagf_conflict_sample_frac` (fraction with (d_i<0) and (q_i>\epsilon))
- `aagf_mean_cos_before`, `aagf_mean_cos_after`
- `aagf_anchor_norm_before`, `aagf_anchor_norm_after`
- `aagf_removed_anchor_norm_frac` and `aagf_removed_anchor_energy_frac)
- `aagf_plastic_norm_raw`, `aagf_plastic_norm_routed`
- `aagf_zero_plastic_frac`, `aagf_fail_closed_count`

Telemetry must be observational only and must not add extra forward/backward passes or change RNG, BatchNorm, optimizer state, data order, or evaluation.

## 5. Tests — required before any GPU run

Add `tests/test_h6_c121_aagf.py` and cover:
1. Forward identity: both returned views equal the input exactly.
2. No-conflict case: (d_i\ge0) leaves the anchor gradient exactly unchanged and reproduces the parent's APG routing.
3. Conflict case: the anchor's negative parallel component is removed, its orthogonal component is preserved, and post-projection dot is zero within numerical tolerance.
4. Mixed per-sample batch: positive-dot and negative-dot samples are treated independently.
5. Plastic gradient invariant: AAGF never changes (g_p); APG is applied once and only once.
6. First-order inequality: for random PSD (P), verify (langle g_p,g_{total}\rangle\ge\langle g_p,P^Tg_p\rangle-\tau).
7. Distiller/adapter parameter gradients remain identical; only the feature-input gradient changes.
8. Zero-plastic and non-finite fail-closed behavior.
9. Flag-off exact parent parity; non-H6-AR variants remain inactive.
10. Telemetry finite, correctly aggregated, and does not retain autograd graphs.

Run the focused test plus the existing APG/LEBT regression tests. Also run the repository's standard syntax/import checks. Do not alter the evaluator or gate tests.

## 6. Candidate branch and experiment protocol

- Create implementation branch `ar/C121-10ep` from exactly `419a499dfd09fdccf301caedefb2c968421d1193`.
- Do not base on C119, C120, C116, C113, or any other unverified candidate branch. Do not cherry-pick their algorithm changes.
- Keep the Brain taskbook branch separate from the implementation branch.
- C120 is the active Controller candidate in the latest published live snapshot. Do not start C121 GPU cells concurrently or mutate C120's worktree/Controller state. Implementation and CPU tests may be prepared while C120 finishes; then request/claim C121 through the normal Executor/Controller workflow.
- First run exactly the current 10ep P0/P3 seed0 screen. Use the existing registered B0-H6WEIGHT matched references, frozen dataset/evaluator identity, current current gate policy and Controller rules. Do not change any gate, threshold, promotion policy, seed policy, baseline, or Controller code.
- If 10ep passes the existing gate, advance only through the existing 30ep seed0 gate; if that passes, use the existing 200ep seeds 0/1 gate. If any stage fails, stop promotion and preserve all artifacts. No manual Tail exception.
- Preserve complete canonical matrices, exact source/config hashes, taskwise (I,D,R), per-task coverage, and C121 telemetry for every cell.
- Do not rerun valid matched B0 references. Do not run additional seeds or protocols without authorization.

## 7. What constitutes useful evidence, even if C121 fails

At 10ep and 30ep report:
- the six canonical signed deltas and coverage under the unchanged gate;
- per-task immediate (I_t), terminal (D_t), relative-retention (R_t=D_t-I_t);
- whether the filter actually activates, and whether conflict is concentrated in P3 late tasks;
- the relationship between `aagf_conflict_sample_frac`, removed anchor energy, and taskwise acquisition (I_t).

Falsification:
- If the anchor conflict fraction and removed anchor energy are negligible in late P3 tasks, the proposed mechanism is not the bottleneck; do not tune the projection.
- If conflict is frequent but P3 acquisition/coverage does not improve, the gradient conflict is not sufficient to explain the collapse; do not widen the filter or alter thresholds.
- If acquisition improves but F_last/coverage fails, the candidate is a no-go under the existing gate; retain diagnostics only.
- AAGF is successful only if it passes the existing gates. The first-order inequality alone is not a performance result.

## 8. Explicit non-goals

Do not:
- change `lambda_bi`, `alpha`, learning rates, epoch counts, APG (P), LEBT maps, Gaussian transport, QMC-GC, PVQ/TTFC readout, or task schedules;
- disable or delay APG/LEBT;
- add replay, task IDs, protocol labels, future information, external controllers, or new model components;
- combine AAGF with C119 RHA or C120 VPL in this candidate;
- relax the current gate or treat research telemetry as a promotion waiver.

**Executor deliverable:** one implementation commit on `ar/C121-10ep`, focused test results, and the normal Controller-managed 10ep experiment request after C120 is terminal.
