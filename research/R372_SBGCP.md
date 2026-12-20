# R372 — Spectral-Block Gradient Conflict Protection (SBGCP)

**Candidate:** QMC-GC-C003-SBGCP  
**Branch:** brain/r372-qmc-gc-c003-sbgcp  
**Parent:** R371 source branch executor/r371-qmc-gc-c003-sgcp, HEAD 91e770d405b23bce40eca71f30a82d5a5b7e99e3  
**Status:** Brain implementation and taskbook committed; no tests or training have been run by Brain. Draft PR is based on R370's branch so the R371/R372 delta stays isolated.

## 1. Research decision

R372 changes only the H6 feature-gradient conflict operator. It retains QMC-GC state transport, C003's transported old-class discriminative basis, LEBT, the two-view atomic plastic/KD backward, and all official losses, optimizer settings, and evaluator code.

R371's exact operator is:

\[
p_i=U^\top g^p_i,\quad q_i=U^\top g^k_i,\quad
D_i=\|\sqrt Wp_i\|_2\|\sqrt Wq_i\|_2+\epsilon,
\]
\[
\rho_i=\left[-\frac{\sum_jw_jp_{ij}q_{ij}}{D_i}\right]_+,
\qquad
p'_{ij}=(1-\rho_iw_j)p_{ij}.
\]

This is one signed cosine for the whole old discriminative subspace. If one mode conflicts, every mode is contracted in proportion to its spectral weight. If positive and negative mode contributions cancel, the scalar gate can also hide a genuinely conflicting mode. R371 therefore resolves conflict per sample but not per identifiable spectral direction.

The committed R371 aggregate telemetry does **not** contain per-mode gradient coordinates. It records 100 P0 and 300 P3 batch records summarized into scalar means: conflict fraction 0.536/0.530, gate mean 0.199/0.239, and plastic gradient norm 0.03201→0.03177 / 0.036163→0.035928. The committed artifact has no p_ij, q_ij, per-mode gate, or gradient tensor, so the proposed mode-level forensic questions cannot be answered retrospectively from sgcp_diagnostics.json. Raw server artifacts may be preserved, but unless they contain unlogged gradient tensors, those coordinates cannot be reconstructed. R372 therefore records the missing mode-level evidence prospectively rather than claiming R371 proved collateral suppression.

## 2. Mathematical construction

Let U ∈ R^(S×K) be C003's orthonormal old-class discriminative basis, and let w_j ≥ 0 be its soft spectral weights. Normalize w by its maximum. For sample i:

\[
p_i=U^\top g^p_i,\qquad q_i=U^\top g^k_i,
\]
\[
D_i=
\sqrt{\sum_jw_jp_{ij}^2}\,
\sqrt{\sum_jw_jq_{ij}^2}+\epsilon.
\]

### 2.1 Degeneracy-aware spectral blocks

A basis vector is individually identifiable only when its spectral value is separated from neighboring values. Inside an exactly degenerate eigenspace, any orthogonal rotation is an equally valid eigenbasis; a coordinate-wise gate there would depend on the eigensolver's arbitrary basis.

Sort normalized weights in descending order and group adjacent normalized weights when their absolute gap is no larger than sqrt(float32 machine epsilon). This is a numerical-resolution rule, not a tuned hyperparameter. For block B_b, define the conservative common weight

\[
w_b=\min_{j\in B_b}w_j.
\]

Using the minimum makes the block gate invariant to rotations within the block while ensuring its weighted cross contribution is bounded by the full-subspace norm product.

### 2.2 Non-cancelling negative-cross decomposition

For each sample and block, define

\[
\eta_{ib}=
\operatorname{clip}_{[0,1]}
\left(
\frac{
\left[-w_b\sum_{j\in B_b}p_{ij}q_{ij}\right]_+
}{D_i}
\right).
\]

Repeat eta_ib over all coordinates in block B_b, and define

\[
g'_{p,i}
=
g^p_i-
U\,\operatorname{diag}\!\left(\eta_{i,b(j)}\right)U^\top g^p_i,
\qquad
g'_{k,i}=g^k_i.
\]

For a singleton block this becomes a continuous, mode-resolved negative cross contribution:

\[
\eta_{ij}=\frac{[-w_jp_{ij}q_{ij}]_+}{D_i}.
\]

Unlike R371, a positive contribution from another mode cannot cancel this negative contribution, and an aligned mode receives exactly zero attenuation. For a numerically degenerate multi-mode block, the block dot product is used instead of arbitrary coordinate signs.

**Two-mode counterexample.** Take w=(1, 0.5), p=(1,1), q=(-1,1). Then D=1.5. R371 obtains rho=1/3 and attenuates both modes by (1/3, 1/6), so p'=(2/3,5/6): the aligned second mode is unnecessarily shrunk. R372 obtains eta=(2/3,0), so p'=(1/3,1): only the conflicting mode is changed. If instead q=(-1,2), the weighted cross sum is exactly zero, so R371 applies no protection; R372 still assigns eta_1=1/sqrt(4.5)≈0.471 and eta_2=0. These are algebraic counterexamples to scalar cross-mode cancellation, not claims about measured R371 minibatches.

### 2.3 Bounds and invariances

By Cauchy–Schwarz and w_b ≤ w_j for j ∈ B_b,

\[
\left|w_b\sum_{j\in B_b}p_{ij}q_{ij}\right|
\le
\left(\sum_{j\in B_b}w_jp_{ij}^2\right)^{1/2}
\left(\sum_{j\in B_b}w_jq_{ij}^2\right)^{1/2}
\le D_i.
\]

Therefore 0 ≤ eta_ib ≤ 1. Moreover, summing absolute block contributions and applying Cauchy–Schwarz across blocks gives sum_b eta_ib ≤ 1.

The per-sample operator is symmetric in the C003 basis, with eigenvalues 1−eta_ib ∈ [0,1]. Thus it is PSD and non-expansive:

\[
\|g'_{p,i}\|_2\le\|g^p_i\|_2.
\]

The KD gradient is unchanged. A sign flip of any basis vector leaves the result unchanged. Within a numerically degenerate block, a common scalar gate makes the result invariant to any orthogonal rotation of that block.

### 2.4 Literature grounding

- **PCGrad / Gradient Surgery (NeurIPS 2020):** negative gradient cosine is a useful conflict signal, but the paper's “tragic triad” emphasizes that conflict alone is not sufficient; gradient dominance and curvature matter too. R372 is a bounded local correction, not a claim that every negative feature-space cosine causes forgetting. https://papers.nips.cc/paper/2020/hash/3fe78a8acf5fda99de95303940a2420c-Abstract.html
- **Orthogonal Gradient Descent (AISTATS 2020):** supports restricting updates relative to an old-function subspace without replay, but operates in parameter-gradient space. R372 instead uses the already-available C003 representation subspace and must be interpreted as a feature-gradient proxy. https://proceedings.mlr.press/v108/farajtabar20a.html
- **Class Gradient Projection (ACM MM 2022):** motivates class-level rather than coarse task-level protection; C003 supplies the old-class discriminative geometry used here. https://github.com/zackschen/CGP
- **Continual Learning with Global Alignment (NeurIPS 2024):** finds that representation correlations and classifier class-vector correlations both contribute to interference. This cautions against treating feature-gradient cosine as a complete explanation of forgetting; R372 tests one narrowly scoped H6-internal correction, not a full interference model. https://proceedings.neurips.cc/paper_files/paper/2024/file/81b00efcbc755bd0b8dc6c0d15e9d0b1-Abstract-Conference.html

**Falsifier:** if P3 F_last or terminal coverage fails the registered Stage-1 gate, stop this exact candidate. Do not tune thresholds, alter the spectral-block tolerance, or reinterpret a near miss as a pass.

## 3. Exact implementation

Candidate QMC-GC-C003-SBGCP is registered as:
- spectral_basis_mode=efm_grad; adaptive rank 2–12; soft spectral mask ON;
- quadrature_state_mode=qmc_gaussian_closure; run seed remains derived only from run seed and feature dimension;
- use_sbgcp=True, use_sgcp=False, disable_apg_routing=False;
- APG plastic/KD split remains active; LEBT-KD is passed through unchanged;
- lambda_bi=2.95; margin/probes and unrelated arms OFF.

Code changes:
- src/approach/apg_geometry.py: SBGCP operator, numerical-degeneracy block partition, and two-view custom autograd Function.
- src/approach/bicyc_apg.py: dispatch SBGCP only for the exact candidate ID; record scalar and per-mode diagnostics.
- src/approach/bicyc_lebt_apg.py: fail-closed candidate/config/runtime checks; preserve LEBT and plastic/KD split.
- src/approach/glia61/config.py, src/approach/h6_invariant_ops.py: candidate registration.
- src/approach/pgq_state.py, fsccl74/run_h6_reset.py: QMC-GC run-seed and diagnostic allowlists.
- tests/test_h6_sbgcp.py: mathematical and autograd invariants.

No changes to QMC-GC estimator mathematics, C003 basis construction, H6 losses, optimizer, clipping order, official B0, FROZEN_H6_EFF, src/official_metrics.py, or canonical evaluator.

**Interpretation limit:** the repository's C003 setting named efm_grad is explicitly documented in its source as a centred stored-class-mean offset proxy, not a classifier-output EFM/Jacobian. SBGCP therefore measures plastic/KD conflict inside that proxy basis at the feature output; it is not a parameter-gradient conflict measurement and does not prove the feature-space cosine predicts old-task loss increase.

## 4. Executor taskbook

### Stage 0 — code identity, tests, and wiring

Run:

PYTHONPATH=src python -m unittest tests.test_h6_sbgcp tests.test_h6_sgcp tests.test_h6_invariant_ops

Then run the repository's established full CPU suite.

Verify:
1. Candidate ID is exactly QMC-GC-C003-SBGCP; use_sbgcp=True, use_sgcp=False; C003 router active; QMC-GC closure active; APG plastic/KD split active; LEBT active.
2. lambda_bi=2.95; margin, support probes, RMAR, IUSM, and unrelated arms OFF.
3. Runner allowlists include this exact candidate for both GLIA_H6_RUN_SEED and PGQ diagnostics.
4. The custom autograd Function receives both gradients in one backward; no hook-order dependence; KD is unchanged.
5. SBGCP focused tests pass: conflict-only suppression, aligned-mode preservation, per-sample isolation, degenerate-block rotation invariance, basis-sign invariance, non-expansion, zero-norm identity, invalid-basis fail-closed, and branch-order invariance.
6. Telemetry records sbgcp_block_count, sbgcp_block_sizes, sbgcp_conflict_fraction, sbgcp_gate_mean, sbgcp_mode_valid_fraction, sbgcp_mode_conflict_fraction, and sbgcp_mode_attenuation_mean; list-valued fields survive JSON serialization.
7. FROZEN_H6_EFF, official evaluator/metrics, B0 files, and all unrelated source paths are unchanged; source/config manifests are complete.

If any Stage-0 identity, test, or wiring check fails, stop before training and return the exact failure.

### Stage 1 — 10ep seed-0 screen

Only after Stage 0 passes, run exactly:
- P0, 10ep, seed 0;
- P3, 10ep, seed 0.

Use --h6-variant QMC-GC-C003-SBGCP, matched protocol/budget/seed B0-H6WEIGHT baselines already registered, and the canonical task×task acc_tag matrix evaluator. Do not rerun existing baselines.

Each protocol independently must pass all four gates:
- A_last(candidate) > A_last(B0);
- A_inc(candidate) > A_inc(B0);
- F_last(candidate) < F_last(B0);
- terminal positive-task coverage ≥70% (P0 ≥7/10; P3 ≥14/20).

Report all metric deltas in pp, terminal per-task deltas, exact source commit/hash, run manifests, raw matrices, logs, and diagnostics.

**Required SBGCP analysis:** aggregate per-mode valid fraction, conflict fraction (conditioned on valid samples), and attenuation by protocol and task; compare P0 vs P3; report block counts/sizes, conflict cosine, gate dose, plastic/KD norms, and confirm KD identity/non-expansion. Distinguish observed correlations from causal claims. Do not infer unlogged mode-level R371 values.

### Stage 2 — 30ep confirmation

Only if both P0 and P3 pass all four Stage-1 gates, run 30ep × seeds [0,1,2] for both protocols, reusing exact matched B0 baselines. Apply the same strict four-gate acceptance independently to each protocol.

**No 200ep is authorized.** No threshold tuning, no protocol-specific parameters, no baseline reruns, and no in-place candidate tuning. Preserve all failures and return to Brain for adjudication.
