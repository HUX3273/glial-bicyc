# C139 — PVQ Boundary-Aware Tangent Release (BATR)
## Executor implementation and experiment taskbook

**Taskbook status:** READY_FOR_CPU_IMPLEMENTATION; GPU launch is blocked until the live Controller is confirmed free.  
**Repository:** HUX3273/glial-bicyc  
**Implementation branch:** `ar/C139-BATR-10ep`  
**Exact parent commit:** `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b` (C101 PVQ)  
**Research design:** `research/analysis/C139_PVQ_BATR_BRAIN_DESIGN.md`  
**Candidate identity:** `H6-AR-C139-BATR`  
**New module:** `src/approach/h6_c139_batr.py`

---

## 0. Hard execution constraints

## 0.0 Candidate/branch identity collision warning (added 2027-01-02)

The production Controller has already allocated the numeric candidate ID `C139` to a different algorithm: **EBPC**, parented on C120 (`98630fa47059`), implementation commit `b430145c172c9826c0780b704d70de2278690436`, module `src/approach/h6_c139_ebpc.py`. The Controller's `autoresearch-live` card records that candidate as `GUARD_FAILED` at 10ep. It is not this C101-based BATR algorithm. The old implementation branch name `ar/C139-10ep` is occupied by that EBPC work and must never be reused for BATR.

Treat `C139-BATR` as the Brain research alias only. The isolated implementation branch is `ar/C139-BATR-10ep`, parented exactly on C101 SHA below. **Do not submit it to the production Controller using numeric candidate ID C139.** When/if a new run is authorized, obtain a fresh unused Controller candidate ID from the live allocator after the current candidate is terminal, and record the BATR source SHA and identity manifest explicitly.

The user has reported BATR 10ep and 30ep outcomes, but the claimed remote branch `evidence/C139-BATR` / HEAD prefix `067dfa18` was not present in the GitHub branch listing during this audit. Those reported metrics are therefore retained as user-reported evidence pending remote raw-bundle verification; do not substitute the unrelated EBPC C139 bundle.


1. Create `ar/C139-BATR-10ep` directly from exact parent SHA `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`. Do not branch from C120, C137, C138, or a moving default branch.
2. C101 PVQ remains the fixed algorithm base. Preserve its PVQ scoring, two-view query pooling, stored means/covariances, PGQ/QMC-GC state, Gaussian transport, APG operator, LEBT maps, optimizer, loss weights, and schedule.
3. Add only the C139 BATR mechanism. Do not enable C129 MGBR, C131 MGO, C135 LCT, C136 ARPR, C137 covariance calibration, or C138 BCA.
4. No task-ID-dependent parameter, raw fixed-epoch schedule, future information, replay, new architecture, new trainable parameters, new loss coefficient, or protocol-specific branch.
5. The only dose is the task's own CE-mastery-integrated value \(D\), with the already specified \(g(D)=\min(1,(D/20)^2)\). This is not a raw epoch counter.
6. Flag-off behavior must be bit-identical to C101. Invalid/missing statistics fail closed to the exact parent anchor.
7. Apply the current pre-registered rule in `research/EXPERIMENT_PROTOCOL.md` §9.6 (R356: 70% terminal coverage) together with the active Controller `v4_dual_channel` policy. Channel B is an exploratory promotion path at 10ep/30ep only; it never authorizes 200ep final acceptance. Before any future scheduling, read back the active Controller gate snapshot and record its policy version. Do not use stale 80% wording in this taskbook.
8. **GPU scheduling block:** the latest live state has C137 P0_s0/P0_s1/P3_s0/P3_s1 all RUNNING at attempt 2 under controller_status RUNNING_200EP; live_sync_status is SYNC_PENDING after a git update-index error. CPU implementation/tests may proceed. Do not queue or launch C139 GPU work until C137 is terminal, then re-read the live state and use the normal Controller submission path. Do not claim that C139 has been dispatched before that happens.


## 0.1 Read-only recovery of the missing C101 third-seed evidence

The identity note \`research/h6_autoresearch/C101_PVQ_3SEED_200EP_IDENTITY.md\` identifies an already-completed seed2 diagnostic:
- server worktree: \`/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/c101_diag_seed2\`;
- intended branch: \`diag/c101-pvq-seed2\`, HEAD \`284d20c\` (not currently published as a GitHub branch);
- candidate run root: \`/data/hxz/fsccl74_h6_autoresearch/ar_runs/284d20c1d266/200ep/{P0_s2,P3_s2}/\`;
- combined validation summary: \`/data/hxz/fsccl74_h6_autoresearch/ar_runs/08d06ee8c598/validate_200ep_seed2.json\`.

During Stage 0, perform a **read-only archival recovery** of these already-completed cells; do not retrain or use GPU. Recover candidate and paired B0-H6WEIGHT matrices, metrics, full run manifests, identity hashes, and relevant telemetry. Populate \`research/h6_autoresearch/candidates/C101/200ep_full_3seed/\` plus a three-seed report that exposes every seed separately. Confirm that the diagnostic-only runner change is the sole difference from the exact C101 scientific source SHA and that the scientific source manifest, argv, dataset/split, evaluator, and paired baseline identities match the existing seed0/1 archive.

The identity note locks historical label P2 as identical to current P3 (20 tasks × 5 classes); do not create a separate P2 run. If the server path or raw files are unavailable, record the precise missing artifact and stop the recovery attempt. Do not infer the seed that regressed or fabricate any third-seed metric. This archival recovery does not alter C139's current stage gate or seed policy.

## 1. Exact C139 mechanism

### 1.1 Old decision-boundary sensitivity

Inputs are only the old class means and the exact deployed precision matrices already stored by C101:
- old means: `self.means[:n_old]`;
- old precisions: `self.covs_inverted[:n_old]`;
- normalization convention: the same `self.is_normalization` and L2-normalized prototypes as the official readout.

For each pair \(j<k\):
\[
m_{jk}=\tfrac12(\hat\mu_j+\hat\mu_k),\qquad
v_{jk}=(P_j+P_k)(\hat\mu_k-\hat\mu_j).
\]
Let \(\bar m_{jk}=\operatorname{normalize}(m_{jk})\) and
\[
n_{jk}=(I-\bar m_{jk}\bar m_{jk}^{T})v_{jk}.
\]
Skip non-finite or near-zero vectors; normalize each remaining vector to unit length. Form
\[
F_o=\frac{1}{N_{\mathrm{valid}}}\sum_{j<k}\bar n_{jk}\bar n_{jk}^{T}.
\]
Symmetrize and trace-normalize. This is a soft boundary-sensitivity matrix; do not assume it has a nontrivial exact nullspace.

Compute \(F_o\) once per task and cache it. Invalidate the cache when the old class count changes. Do not recompute all old class pairs on every training batch.

### 1.2 Current-task between-class scatter

The training loop has local labels after subtracting `self.task_offset[t]`. Pass those local labels into the routed distillation call.

For each batch:
- \(u_i=\operatorname{normalize}(z_i^{new})\), computed from detached features;
- compute one centroid per local class represented by at least two examples;
- compute a class-balanced global centroid;
- \(B_n\) is the class-balanced between-class scatter:
\[
B_n=\frac{1}{|\mathcal C_b|}\sum_{c\in\mathcal C_b}
(\bar u_c-\bar u)(\bar u_c-\bar u)^T.
\]
Symmetrize and trace-normalize. If fewer than two usable classes or negligible trace, return zero operator for this batch.

### 1.3 Safe release operator

With feature dimension \(S\):
\[
A_o=(I+S F_o)^{-1/2},\qquad P_{\mathrm{safe}}=A_oB_nA_o.
\]
Use a stable symmetric eigendecomposition for the inverse square root. Symmetrize the output and clamp eigenvalues to [0,1] only for numerical roundoff. Do not introduce a tunable rank or cutoff.

Because both matrices are trace-normalized PSD, \(0\prec A_o\preceq I\), \(0\preceq B_n\preceq I\), and the required invariant is:
\[
0\preceq P_{\mathrm{safe}}\preceq I.
\]

### 1.5 Exact mastery-dose estimator

Do not substitute the raw epoch index. Use the CE-mastery integral already used by the C136/C138 mechanism family, with no new schedule:
- Let \(B=\max(1,\operatorname{len}(\text{current training loader}))\).
- Reset task-local state only when a new task's training begins: CE EMA unset, reference sum/count zero, reference unset, \(D=0\).
- For each batch, let \(\ell_b\) be the detached current-task CE loss (\`base_loss\`). Update \(e_b=\ell_b\) on the first batch, otherwise \(e_b=0.95e_{b-1}+0.05\ell_b\).
- During the first \(B\) batches, accumulate the raw CE reference mean. Once \(B\) samples have been seen, set \(\ell_{\mathrm{ref}}=\max(\operatorname{mean}(\ell_1,\ldots,\ell_B),10^{-12})\).
- On each later batch, update
\[
D\leftarrow D+\frac{1}{B}\operatorname{clip}\left(1-\frac{e_b}{\ell_{\mathrm{ref}}},0,1\right).
\]
- Call the estimator after computing the current batch CE and before assembling the routed anchor; update (D) first, then use the updated (g(D)) on that same batch. The first (B) batches are reference calibration and have (D=0); dose accumulation starts on batch (B+1).

The scale 20 is the inherited mastery-dose scale, not a raw fixed-epoch switch. No condition may inspect the task index or epoch number to decide when to release. Record \(D\), \(g\), CE EMA, reference CE, and batches since reset.

### 1.4 Apply only to within-class anchor gradients

The existing routed anchor is `L_new2old = F.mse_loss(z_old_hat, z_old)`, where `z_old_hat = D_g(z_new)`.

Use exact class decomposition of \(r=z_{\mathrm{old\_hat}}-z_{\mathrm{old}}\):
\[
\bar r_c=\operatorname{mean}_{i:y_i=c}r_i,\quad
r_i^{cc}=\bar r_{y_i},\quad r_i^w=r_i-r_i^{cc}.
\]
Let \(u_i=\operatorname{normalize}(z_i^{new.detach()})\) and
\[
J_i=(I-u_iu_i^T)/\max(\|z_i^{new.detach()}\|,\epsilon).
\]
Detach \(J_i\) and \(P_{\mathrm{safe}}\). Define \(\delta_i=J_ir_i^w\) and
\[
L_{\mathrm{safe}}=\operatorname{mean}_i(\delta_i^TP_{\mathrm{safe}}\delta_i)/S.
\]
Build the detached counterpart from `D_g(z_new.detach()) - z_old.detach()`, with the same labels, class centering, \(J_i\), and \(P_{\mathrm{safe}}\). It must have the same forward value as \(L_{\mathrm{safe}}\), but no gradient into the backbone.

With \(g(D)=\min(1,(D/20)^2)\), return:
\[
L_{\mathrm{BATR}}=
L_{cc}/S+L_w/S-g(D)L_{\mathrm{safe}}+g(D)L_{\mathrm{safe}}^{det}.
\]

This preserves the full class-centroid anchor. It preserves the within-class anchor in old-sensitive directions and reduces it only in the bounded current-task-discriminative/old-boundary-safe component. The detached counterpart ensures the distiller still receives the full within-anchor parameter gradient.

Do not change `L_old2new`, `L_cycle_new`, `L_cycle_old`, `L_pair`, `L_engram`, `lambda_bi`, or any other term.

## 2. Code integration points

### 2.1 Pass labels into the routed distillation path

The current base training loop in `src/approach/bicyc.py` has `targets` in scope after conversion to local labels and device. It currently calls `self.distill_bidirectional(..., images=images)`.

Make the smallest backward-compatible API extension:
- add optional `targets=None` to `bicyc.Appr.distill_bidirectional`; the base implementation ignores it;
- pass `targets=targets` from the training-loop call;
- add optional `targets=None` to the LEBT override in `bicyc_lebt.py`;
- pass it through `_distill_bidirectional_raw` and into `_distill_routed`;
- pre-LEBT/task-0 parent fallback must continue to call the base path without running C139 math.

No other caller should break. If a subclass overrides this method, preserve backward compatibility with an optional keyword/default.

### 2.2 New module and flag

Create `src/approach/h6_c139_batr.py` with pure/testable helpers for:
- old pairwise boundary sensitivity \(F_o\);
- current batch between-class scatter \(B_n\);
- bounded \(P_{\mathrm{safe}}\);
- class residual decomposition;
- normalized-query tangent Jacobian;
- safe and detached-safe within-anchor terms;
- mastery-dose state and telemetry.

Use a single default-off H6 invariant flag:
- config: `use_boundary_aware_tangent_release`;
- environment kill switch: `GLIA_H6_C139_BATR=0`.

Enable it only for `H6-AR-C139-BATR`. Do not enable for generic H6-AR or any other candidate. No other candidate flag may be active.

### 2.3 Fail-closed rules

Return the exact parent `L_new2old` when any of the following holds:
- flag disabled;
- task is pre-LEBT or `ctl.P_A is None`;
- labels missing/misaligned;
- fewer than two usable current classes;
- no valid old pairwise normals;
- old precision/means unavailable or non-finite;
- any eigendecomposition or output is non-finite;
- output dimensions do not match \(S\).

Do not swallow a failure after partially applying the C139 loss. Record a fallback counter and return the exact parent loss.

## 3. Required telemetry

Emit one task-level JSON record, separate from algorithm decisions, containing at least:

**Old boundary geometry**
- old class count, valid pair count;
- trace/effective rank/condition proxy of \(F_o\);
- top and bottom finite eigenvalues.

**Current task and release geometry**
- usable current classes and batch fallback count;
- trace/effective rank of \(B_n\);
- trace/effective rank and max eigenvalue of \(P_{\mathrm{safe}}\);
- \(\mathrm{tr}(P_{\mathrm{safe}}F_o)\);
- mean \(\|P_{\mathrm{safe}}\delta\|^2/\|\delta\|^2\) and safe residual energy fraction;
- mastery \(D\), dose \(g(D)\);
- \(L_{cc}\), \(L_w\), \(L_{\mathrm{safe}}\), \(L_{\mathrm{safe}}^{det}\);
- number of batches with valid operator and fallback reason counts.

All telemetry must be detached, finite, and must not affect gradients or the run if logging fails.

**Performance evidence**
- full candidate and paired official-B0 acc_tag matrices;
- canonical A_last/A_inc/F_last;
- per-task I, D, R vectors;
- terminal coverage and exact task indices below baseline;
- P0/P3, seed0/1 as authorized by stage.

## 4. CPU tests — mandatory before any GPU run

1. **Exact parent fallback:** flag off, task0/pre-LEBT, missing labels, invalid old memory, and invalid batch scatter all return parent anchor exactly.
2. **Old Fisher correctness:** synthetic two-class isotropic Gaussian pair gives the expected pairwise boundary normal; matrix is symmetric PSD and trace-normalized.
3. **New scatter correctness:** class-balanced synthetic centroids produce expected between-class scatter; absent/one-class batches produce zero operator.
4. **Operator bounds:** \(P_{\mathrm{safe}}\) is symmetric PSD and all eigenvalues lie in [0,1] within numerical tolerance.
5. **Safe-direction ordering:** with synthetic B/F sharing a direction, release weight is lower than for an equal-energy new direction orthogonal to old-boundary sensitivity.
6. **No exact-nullspace assumption:** full-rank \(F_o\) remains supported; C139 returns a finite soft operator.
7. **Tangent Jacobian:** \(J_i u_i=0\), and radial residual components contribute zero to \(L_{\mathrm{safe}}\).
8. **Class decomposition:** \(r=r^{cc}+r^w\), class means of \(r^w\) are zero, and \(L_{cc}+L_w\) equals the full residual MSE up to the defined feature-dimension scaling.
9. **Backbone gradient routing:** for fixed detached \(P_{\mathrm{safe}}\), the backbone gradient of the within component is reduced by exactly \(gP_{\mathrm{safe}}\) in tangent coordinates; the centroid component is unchanged.
10. **Distiller gradient preservation:** compare gradients on distiller parameters with the full parent instance anchor; C139's detached safe counterpart must restore the full parent distiller gradient.
11. **Dose endpoints:** \(g=0\) equals parent; \(g=1\) remains bounded by \(I-P_{\mathrm{safe}}\) for the backbone and leaves distiller gradient intact.
12. **Numerical robustness:** mixed precision input, repeated eigenvalues, near-zero trace, NaNs, and singular/ill-conditioned old covariance all fail closed without non-finite gradients.
13. **Integration order:** targets passed to LEBT are local labels after task-offset subtraction; no global-label mismatch.
14. **Flag isolation:** only H6-AR-C139-BATR activates the module; generic H6-AR/C101 flag-off path is bit-identical.
15. **PVQ regression:** C101 PVQ pooled-query readout, prototype means/covs, QMC-GC, APG, LEBT router, and official evaluator tests remain unchanged.
16. **No forbidden mechanism:** assert C129/C131/C135/C136/C137/C138 flags are all disabled.

## 5. Stage execution protocol

### Stage 0 — implementation and CPU validation
- Create implementation branch from the exact C101 SHA.
- Implement only C139 and tests above.
- Verify candidate config, parent SHA, source manifest, and flag isolation.
- No GPU until CPU tests and identity audit pass.
- Archive test logs, code diff, source manifest, and exact candidate SHA.

### Stage 1 — 10ep screen
Run only through the normal Controller path:
- P0 seed0, 10ep;
- P3 seed0, 10ep;
- current official protocol-matched B0 references only.

Apply R356 §9.6 (70% terminal coverage: P0 ≥7/10, P3 ≥14/20) and the active `v4_dual_channel` policy. The Controller's recorded Stage 1 decision is PASS on the user-reported C139 BATR results (P0 8/10, P3 15/20; all six aggregate signed deltas positive). Preserve the exact channel classification from the immutable Controller decision artifact; do not reconstruct it from a stale taskbook.

### Stage 2 — 30ep
Only if Stage 1 passes:
- P0 seed0, 30ep;
- P3 seed0, 30ep.
Apply R356 §9.6 and `v4_dual_channel`. The user-reported 30ep result does not pass Channel A (P0 coverage 6/10; P3 F_last worsens by 0.22pp), but passes Channel B tail exploration (P0 TailI +2.133 / TailD +2.833 / 3-of-3 tail coverage; P3 TailI +4.433 / TailD +5.600 / 6-of-6 tail coverage, with F_last deterioration within the 1.5pp guard). This is an exploratory stop, not formal performance acceptance; do not launch 200ep.

### Stage 3 — 200ep
Only if Stage 2 passes:
- P0 seeds0/1, 200ep;
- P3 seeds0/1, 200ep.
200ep final acceptance is Channel A only. Apply the current R356 terminal coverage rule (70%) and the active Controller's complete six-metric/per-seed requirements exactly as read from the live policy. Channel B cannot promote to 200ep. No additional seeds or protocols.

## 6. Single-writer and Controller handoff

Before GPU submission, re-read:
- `research/h6_autoresearch/LIVE/CURRENT_STATE.json`;
- the current candidate card and stage summary for C137;
- Controller queue/running-cell state.

C137's latest observed 200ep cells are RUNNING at attempt 2 (P0_s0/P0_s1/P3_s0/P3_s1), controller_status RUNNING_200EP, with live_sync_status SYNC_PENDING after a git update-index error. Do not infer that it is finished from an old timestamp. If any Controller worker is still active or the live state is ambiguous, do not submit C139. CPU implementation is independent and may proceed.

Do not edit the C137 task, override its lock, bypass the Controller, or start a second writer. Once C137 is terminal and the queue is free, submit C139 through the existing Controller process.

## 7. Failure archive checklist

A failed candidate is still a research asset only if its evidence can explain why. Preserve:
- exact candidate/parent/config/evaluator/B0 identity hashes;
- all raw candidate and paired-B0 acc_tag matrices;
- canonical metrics and exact terminal coverage;
- per-task I/D/R vectors and last-eight-task P3 tail summaries;
- per-task \(F_o,B_n,P_{\mathrm{safe}}\) spectrum/trace/effective rank;
- safe residual energy and release-dose trajectories;
- class-centroid/within-anchor losses and gradient norms;
- fallback reasons and counts;
- source snapshot, test logs, run manifests, and Controller cell states.

Do not modify the promotion rule or create an in-place follow-up from a failed run. A later candidate must be a new immutable identity with a new hypothesis.

## 8. Expected Executor handoff response

Report:
1. exact implementation branch and parent SHA;
2. code SHA and changed files;
3. CPU test results, including gradient-equivalence tests;
4. flag-isolation audit;
5. latest live Controller state and whether GPU launch is permitted;
6. if permitted, the exact Controller submission/cell IDs; otherwise state explicitly that C139 is implemented but not queued.
