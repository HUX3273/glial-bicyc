# C074 telemetry interpretation: old-support overlap as the next H6 design question

Date: 2026-12-27
Evidence branch: `autoresearch-evidence` @ `5ad619ecc3d090bd404731eb442e0368f159db5b`
Source snapshot: C074 code SHA `3e2b536147e670a70c746673df5307fc30363518`
Related corrected report: `research/analysis/C074_200ep_taskwise_acquisition_posttraining_analysis.md`

## 1. Updated decision

The recovered C074 evidence does **not** justify a generic APG-strengthening or APG-weakening experiment. The scalar APG operator remains spectrally stable across the late P3 stream, and the CE gradient norm attenuation is fairly consistent. The more specific source-level risk is **overlapping old-support protection**: the current APG construction has two old-class-aware effects that can both act on directions spanned by old-class between-class structure, while neither is explicitly conditioned on whether those same directions carry essential discrimination for the current task.

This is a sharper hypothesis than “APG suppresses plasticity.” It is still unproven because the historical run did not record current-task gradient directions or their projection onto the old support basis.

## 2. Exact temporal pattern from the recovered matrices

For P3, C074 is paired to B0-H6WEIGHT at both seeds with `lambda_bi=2.95`; all four P0/P3 × seed0/seed1 matrix pairs passed integrity and canonical metric recomputation.

The corrected P3 T11–T19 means (pp) are:

| Task | Immediate gap I | Candidate post-change P_C | Baseline post-change P_B | Relative advantage R | Terminal gap D |
|---|---:|---:|---:|---:|---:|
| T11 | -4.9 | -17.5 | -19.0 | +1.5 | -3.4 |
| T12 | -17.7 | -4.1 | -15.7 | +11.6 | -6.1 |
| T13 | -11.9 | -3.3 | -16.9 | +13.6 | +1.7 |
| T14 | -13.3 | -2.8 | -11.0 | +8.2 | -5.1 |
| T15 | -11.7 | -0.9 | -8.9 | +8.0 | -3.7 |
| T16 | -16.6 | +4.6 | -13.1 | +17.7 | +1.1 |
| T17 | -14.9 | +7.2 | -0.7 | +7.9 | -7.0 |
| T18 | -19.3 | +2.1 | -4.7 | +6.8 | -12.5 |
| T19 | -22.7 | +10.2 | -5.8 | +16.0 | -6.7 |

All nine tasks have negative immediate gaps in both seeds. T16–T19 have positive candidate-own post-task change in both seeds; T15 is seed-mixed. Every T11–T19 task has positive relative post-training advantage in both seeds, but this often means “declines less than baseline,” not own recovery.

The abrupt deterioration is visible at T12: immediate gap moves from -4.9 pp at T11 to -17.7 pp at T12. The deficit then remains severe. This boundary transition deserves more attention than an average over all late tasks.

## 3. What the source code actually does

C074 is layered on the C015 APG support-aware implementation; TTFC is the C074-specific readout addition, not the only active mechanism in the full candidate.

### 3.1 Base APG with a support-conditioned free-gain term

In `apg_geometry.py`, the base operator has the form

[
P_{base}=(I+eta K)^{-1/2}+gF,
qquad F=I-UU^	op.
]

When the historical support prior is installed, the free-gain component is modified:

[
M=Q,mathrm{diag}(c),Q^	op,quad
S=I-M,quad
Fleftarrow SFS.
]

Here (Q) is an orthonormal basis for supported old-class discriminative directions and (c) contains per-direction confidence. Thus the support prior removes part of the free-gain plasticity on directions that the stored old-class state says are well determined.

### 3.2 An additional explicit old-class projector

In `bicyc_lebt_apg.py`, the old basis is built from the SVD of centered stored old class means. The current operator then also forms

[
P_{old}=I-eta Q,mathrm{diag}(w),Q^	op
]

and blends it with the APG operator:

[
Pleftarrow (1-m)P+mP_{old}.
]

The weights (w) are confidence-calibrated relative to the best-supported direction. The support prior and the explicit old projector are therefore two distinct old-aware modifications in the same operator path. They are not mathematically identical, but their action can overlap in the same old-class subspace.

### 3.3 The separability gate monitors old retention, not new-task usefulness

The C009 separability hook measures the relative loss of stored old-class Fisher separability caused by A-map transport. Its `exposure_gain` scales (eta) in (P_{old}).

C074 late-task telemetry shows this gain remains close to one on most boundaries, with `sep_loss` usually zero or small. This means the old-protection projector is generally not being relaxed by the separability gate. The gate does not ask whether the protected old direction is also important for separating the current task's new classes.

### 3.4 What the observed APG telemetry says

Across P3 T11–T20, each seed has 400 batch records per task:

- CE feature-gradient norm after routing is about 0.815–0.898 of its pre-routing norm.
- KD feature-gradient norm is unchanged by the `plastic` route.
- The logged full operator (P) has a stable late-task spectral envelope: minimum eigenvalue around 0.60 (with occasional values around 0.66), maximum around 0.988, trace around 59/64, and Frobenius norm around 7.4–7.5.
- `K_trace` increases markedly, but (P)'s spectrum does not progressively collapse. A growing unnormalised covariance trace is not evidence of increasingly severe scalar attenuation.
- Historical-support refresh is active. Late boundary support rank reaches 16; `support_trace_fraction_last` is around 0.18–0.19 and mean `pold_weight` around 0.51–0.56.
- LEBT diagnostics use `old_basis_src=whitened_centers_fisher`; `glial_mode=off` and glial writes are zero. Old between/within SNR declines from roughly 0.31–0.34 around T11 to roughly 0.19–0.20 by T19.

This evidence weakens the hypothesis of a simple monotonically tightening APG scalar gate. It does not exclude directional suppression by the old-support subspace.

## 4. Research hypothesis: overlap-aware protection, not global plasticity scaling

Let (Q_o) be the stored old-class basis and (W_o=mathrm{diag}(w)) its calibrated support weights. Let (G_n) be the current task's discriminative gradient covariance/Fisher, estimated online from current-task CE gradients.

The key quantity is not merely (mathrm{rank}(Q_o)) or (|P|), but how much current-task discriminative energy lies in the protected old subspace:

[
Omega_n =
rac{mathrm{tr}(Q_o W_o Q_o^	op G_n)}
     {mathrm{tr}(G_n)+epsilon}.
]

A complementary operator-aware quantity is

[
Delta_n =
rac{mathrm{tr}!left[(I-P^	op P)G_night]}
     {mathrm{tr}(G_n)+epsilon}.
]

(Omega_n) estimates overlap with the explicit old support; (Delta_n) measures the actual fraction of current-task discriminative gradient energy removed by the full operator. They answer different questions and should both be measured.

The central possibility is that an old-class direction can be:
- genuinely important for retaining old class separation;
- simultaneously essential for separating the new classes;
- over-protected if the learner treats “old-discriminative” as synonymous with “not available for current-task adaptation.”

That is especially relevant in class-incremental learning where new and old classes share visual factors. A useful direction can serve both old and new class boundaries.

The next H6-native algorithmic question is therefore: **can the existing APG old-support protection be conditioned on the current task's discriminative demand, while retaining strong protection where old support is high and new-task demand is low?**

Do not implement a formula solely from (Omega_n). A viable design must preserve old function as well as current acquisition; high overlap alone does not imply the old direction should be released. The required balance should use both old support confidence and current-task Fisher/gradient energy, with no task-ID, protocol-specific, future, or replay signal.

## 5. Minimal missing measurements

The existing C074 archive cannot recover these retrospectively:

1. Per-task current CE feature-gradient vectors (or a compact covariance/sketch) before and after applying the full (P).
2. Projection of those vectors onto the exact (Q_o) and the complement of (Q_o).
3. Direction-wise old support confidence (c_i), explicit projector weights (w_i), and the resulting eigenvalues of the composed operator on (Q_o).
4. A small current-task class-separation/Fisher statistic before and after the optimizer update, aligned to the same sampled batch.

These can be captured as low-dimensional summaries; no full replay buffer or validation-set feature cache is required. The probe must be diagnostic-only and must not change loss, gradients, optimizer state, RNG, or data order.

## 6. Recommended next research sequence

1. **Use C074 as the fixed phenomenon reference; do not rerun it.** The complete matrices and telemetry are already archived.
2. **Audit the exact C076 30ep artifact before scheduling any new run.** C076 has reportedly completed 30ep; first determine whether it already contains the same APG/LEBT diagnostics and whether its taskwise immediate gaps and old-support geometry reproduce the C074 pattern. Do not assume it is comparable until code/config/baseline identity is checked.
3. **If existing C076 telemetry is insufficient, add one minimal diagnostic-only Stage-A probe to the next already-authorized short run.** Record (G_n), (Q_o^	op G_n Q_o), (Delta_n), and the per-direction support weights. Do not launch a 200ep run for this purpose.
4. **Only if overlap is substantial and repeatable, design one APG-internal overlap-aware protection candidate.** Keep the rest of H6 fixed. Do not globally reduce (eta), (g), (eta), or the LEBT protection strength.
5. **Judge the candidate by both immediate acquisition (I) and relative post-training advantage (R)** on the full task matrix, as well as canonical metrics and terminal coverage.

## 7. Decision

Old-support overlap remains a **testable mechanism hypothesis**, not yet the selected mainline. The newly verified C074 30ep vs 200ep comparison shows that severe P3 immediate-acquisition collapse emerges mainly after extending the budget: C074 T11–T19 immediate-gap mean shifts from +1.53 pp at 30ep to -14.78 pp at 200ep. The next mainline is therefore **long-budget acquisition stability**, with old-support overlap and CE/KD directional conflict as competing mechanisms to test. See `research/analysis/C074_C076_30ep_vs_200ep_taskwise_budget_effect.md`. Before designing a code change, recover the existing C074/C076 30ep raw telemetry and compare it to C074 200ep; no new training is needed for that step.

## Provenance

- C074 recovered 200ep bundle: `research/h6_autoresearch/candidates/C074/200ep/`, `autoresearch-evidence` @ `5ad619ecc3d090bd404731eb442e0368f159db5b`.
- APG source: `source_snapshot/src/approach/apg_geometry.py`, `source_snapshot/src/approach/bicyc_lebt_apg.py`, same evidence branch.
- C074 taskwise report: `research/analysis/C074_200ep_taskwise_acquisition_posttraining_analysis.md`, research branch.
