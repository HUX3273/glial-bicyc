# C139 — PVQ Boundary-Aware Tangent Release (BATR)
## Research Brain design and evidence audit

**Status:** design-ready; not implemented or run.  
**Branch:** brain/C139-PVQ-BATR  
**Exact parent:** C101 PVQ commit `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`.  
**Question:** preserve PVQ's long-horizon retention while restoring late-task immediate acquisition.  
**Candidate identity:** H6-AR-C139-BATR; one H6-internal, default-off mechanism.

---

## 1. Decision in one paragraph

C101 PVQ solves a query-estimator mismatch, but it does not remove the late-task training constraint that causes the new cohort's diagonal accuracy to collapse. Across the archived 200ep matrix evidence, C129's generic release of the LEBT identity-bypass is the best of the recent attempts at improving late-hop immediate acquisition, but its P3 tail diagonal remains strongly negative. C131 and C136 release other generic stabilizers and do not improve the P3 tail diagonal. C138 is the decisive opposite control: removing most of the within-class anchor produces strongly positive late-task diagonal deltas, but destroys the retention term and the final row. Therefore C139 does **not** remove the within-class anchor globally. It releases only the component of that anchor which lies in the current task's discriminative directions that are least sensitive to the already-stored old-class decision boundaries. The old-class centroid anchor remains intact, the within-class anchor remains intact in old-sensitive directions, and the distiller still receives the full within-class fitting signal.

This is a deliberately narrow synthesis of C129/C131/C136/C138 evidence, implemented on C101 itself. It does not stack C137's separate readout-covariance calibration.

## 2. Evidence integrity and source audit

### 2.1 C101 three-seed artifact is not present in the current repository snapshot

I inspected the branch named `evidence/C101-PVQ-3seed-200ep` and the full recursive tree of `autoresearch-evidence`. The currently retrievable C101 200ep bundle contains only:

- P0 seed0 and seed1 matrices/metrics;
- P3 seed0 and seed1 matrices/metrics;
- a report whose evidence scope is explicitly `two_seed_confirmation`.

There is no C101 P0/P3 seed2 directory, no third-seed task matrix, and no three-seed report in the checked branch trees. The identity note does confirm that the seed2 diagnostic was run from server worktree `/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/c101_diag_seed2`, intended branch `diag/c101-pvq-seed2` at HEAD `284d20c`, with run root `/data/hxz/fsccl74_h6_autoresearch/ar_runs/284d20c1d266/200ep/{P0_s2,P3_s2}/` and combined summary `/data/hxz/fsccl74_h6_autoresearch/ar_runs/08d06ee8c598/validate_200ep_seed2.json`. However, the `diag/c101-pvq-seed2` branch itself returns NOT_FOUND from GitHub, and the named combined archive/report directory is absent from the evidence tree. The identity note also locks the old label P2 as identical to current P3 (20 tasks × 5 classes), not a separate protocol. Thus I cannot truthfully quantify which seed or by how much the final average accuracy fell until the exact seed2 and combined files are synced. This is an evidence-sync gap, not evidence that the run did not happen. Sync the exact seed2 raw matrices, paired B0 matrices, metrics, run manifest, full three-seed report, and identity hashes before using that result in algorithm attribution.

The two-seed C101 report also uses B0-H6WEIGHT as its reference and fails terminal coverage: P0 6/10 in both seeds; P3 9/20 and 10/20. It is useful for mechanism diagnosis, not a substitute for current official protocol-matched B0 acceptance.

### 2.2 C130/C131/C135/C136/C138 are not C101-based candidates

Their candidate cards and 200ep source manifests identify parent C120 (parent SHA prefix 98630fa47059), and their frozen base hash is the older H6-AR hash 2d93f81d.... They are valuable controlled evidence about the H6 anchor/readout mechanisms, but they are **not** direct tests of changes on C101 PVQ. C139 therefore starts from the exact C101 PVQ SHA above and ports none of those candidate stacks.

### 2.3 C137 is promising but incomplete and also not C101-based

C137 is a state-side newborn-covariance correlation shrinkage calibrated to the old cohort's median deployed condition number. Its P0/P3 10ep and 30ep results are promising exploratory results; 30ep P3 has F_last delta -0.04pp and coverage 12/20, so it did not pass the formal three-metric/80%-coverage gate. Its candidate card records the first 200ep attempt as incomplete; the latest live state now shows attempt 2 with all four P0/P3 seed0/1 cells RUNNING under controller_status RUNNING_200EP. The live sync is pending after a git update-index error. It is parented on C120, not C101. Do not stack it with C139 before its own 200ep outcome is available.

## 3. Matrix-derived diagnosis

For each protocol and seed, I recomputed from the archived full acc_tag matrices:

- \(I_j = A^{cand}_{j,j} - A^{B0}_{j,j}\): immediate acquisition delta for task \(j\), measured on its diagonal immediately after that task is learned.
- \(D_j = A^{cand}_{T,j} - A^{B0}_{T,j}\): final-row delta for task \(j\).
- \(R_j = D_j-I_j\): relative retention contribution after task \(j\) was learned.

All values below are percentage points. The P3 tail is the last eight tasks (t12–t19), averaged over seed0/seed1. These are mechanism diagnostics from the H6-AR/B0-H6WEIGHT evidence bundle, not official acceptance metrics.

| Candidate | Parent / direction | P3 tail mean I | P3 tail mean D | P3 tail mean R | Interpretation |
|---|---|---:|---:|---:|---|
| C101 | PVQ reference | -13.98 | -5.60 | +8.38 | Strong retention contribution, severe tail acquisition deficit |
| C121 | C120 / AAGF | -15.17 | -4.60 | +10.58 | More retention, worse acquisition |
| C122 | C120 / AVP | -14.78 | -5.56 | +9.21 | No acquisition repair |
| C128 | C120 lineage | -13.46 | -3.55 | +9.91 | Final row slightly less bad; tail acquisition still poor |
| C129 | C120 / MGBR bypass release | **-11.09** | -2.59 | +8.50 | Best acquisition-side movement among this group, still far from zero |
| C130 | C120 / SCTW scale-consistent write | -15.35 | -5.98 | +9.38 | Boundary scale correction does not repair acquisition |
| C131 | C120 / MGO distiller-gate opening | -16.10 | -6.70 | +9.40 | Gate opening is not sufficient; immediate acquisition worsens |
| C135 | C120 / LCT affine covariance transport | -13.82 | -5.89 | +7.94 | State transport change does not fix tail acquisition |
| C136 | C120 / ARPR acquisition-projection release | -14.81 | -5.43 | +9.39 | Generic APG release is not sufficient |
| C138 | C120 / BCA within-anchor release | **+10.06** | +0.82 | **-9.25** | Acquisition is restored, but retention is catastrophically sacrificed |

The table is more informative than the aggregate metrics alone. C101's P3 tail D is negative because I is very negative; the positive R offsets much of that deficit. C138 flips the phenotype: I becomes positive, but R becomes strongly negative. The target is not to maximize I without regard to R; it is to find a subspace where I can improve while the old readout remains stable.

### 3.1 Specific observations from the newer 200ep candidates

- **C129 MGBR:** releases only the identity-bypass Jacobian in the non-discriminative complement of the routed D map. P3 tail I improves to about -11.1pp, but remains negative. This indicates that the generic complement of the old D-router is not the same as the task's useful, old-decision-safe acquisition subspace.
- **C131 MGO:** the telemetry shows the gate-opening mechanism was genuinely active (P3 mean opening fraction about 0.91; final gate dose 1.0), yet P3 tail I is about -16.1pp. Opening the D gate without knowing which current-task directions are safe does not solve the acquisition deficit.
- **C136 ARPR:** the APG projection release was active on almost all batches (release fraction about 0.99); P3 force-ratio telemetry reached about 1.31. Yet P3 tail I remains about -14.8pp. The acquisition bottleneck is not explained by the APG old-projection coefficient alone.
- **C135 LCT and C130 SCTW:** modifying the old Gaussian covariance write/scale did not materially restore late-hop diagonal acquisition.
- **C138 BCA:** the within-class residual accounted for about 92% of the instance-anchor loss in its reported tasks, and the mechanism removed about 83–84% of that within component at 200ep. P3 immediate tail I becomes positive, but final P3 A_last delta is -13.945pp on average and F_last worsens by about 19.995pp. This is a direct warning against global within-anchor release.

## 4. Causal model

The official routed anchor on LEBT-active tasks is the new-to-old instance objective:

\[
L_{\mathrm{inst}}=\frac{1}{BS}\sum_i\|D_g(z_i^{new})-z_i^{old}\|^2.
\]

The current-task CE feature gradient decays after task mastery, while this anchor continues to pull new features toward the old coordinate frame. C129 changes the Jacobian of one generic bypass; C131 opens the distiller gate; C136 relaxes an APG projection. None of these conditions the release on the **actual current task's class-separating directions relative to the old deployed readout**.

C138 shows that the within-class part of the instance anchor is where substantial plasticity is being suppressed. But removing it everywhere also releases directions that alter old-class decision boundaries. C139 therefore uses two geometries available without old examples:

1. current-task between-class scatter, which identifies directions that help distinguish the newborn classes;
2. the sensitivity of stored old-class pairwise Bayes boundaries, computed from the old Gaussian means and precisions already stored by H6.

The release is the overlap of new discriminative energy with low old-boundary sensitivity. It is not a literal nullspace claim: the old Fisher/boundary matrix may be full rank. The method uses a soft, bounded matrix rather than assuming an exact nullspace exists.

## 5. C139 mathematics

### 5.1 Old-class decision-boundary sensitivity

Let \(\hat\mu_j\) be the normalized stored mean for old class \(j\), and \(P_j\) the exact deployed old-class precision matrix already used by the official normalized Mahalanobis readout.

For each old-class pair \(j<k\), define a normalized midpoint

\[
u_{jk}=\operatorname{normalize}(\hat\mu_j+\hat\mu_k).
\]

The gradient of the pairwise quadratic-score difference at this midpoint, up to a common factor, is

\[
g_{jk}=(P_j+P_k)(\hat\mu_k-\hat\mu_j).
\]

Map it to the tangent plane of the normalized query at \(u_{jk}\):

\[
n_{jk}=(I-u_{jk}u_{jk}^{T})g_{jk}.
\]

Discard non-finite or near-zero vectors and normalize each valid \(n_{jk}\) to unit length. The old decision-boundary sensitivity is

\[
F_o=\frac{1}{N_{\mathrm{pairs}}}\sum_{j<k}
\bar n_{jk}\bar n_{jk}^{T},\qquad
\bar n_{jk}=\frac{n_{jk}}{\|n_{jk}\|}.
\]

Symmetrize and trace-normalize \(F_o\). If no valid pair exists, the mechanism fails closed to the parent anchor.

This matrix is constructed once per task from the **existing old means and deployed precision matrices**. It does not require old images, replay, or future tasks.

### 5.2 Current-task discriminative scatter

For the current minibatch, let \(u_i=\operatorname{normalize}(z_i^{new})\). Compute class-balanced means \(\bar u_c\) for labels with at least two examples in the batch, and their class-balanced global mean \(\bar u\). Define

\[
B_n=\frac{1}{|\mathcal C_b|}\sum_{c\in\mathcal C_b}
(\bar u_c-\bar u)(\bar u_c-\bar u)^T.
\]

Symmetrize and trace-normalize \(B_n\). If fewer than two usable classes or negligible trace is present, set \(P_{\mathrm{safe}}=0\) for this batch, giving exact parent behavior.

### 5.3 Bounded boundary-safe acquisition operator

Let \(S\) be the feature dimension. Define the old-boundary attenuation

\[
A_o=(I+S F_o)^{-1/2},\qquad P_{\mathrm{safe}}=A_oB_nA_o.
\]

Both \(F_o\) and \(B_n\) are trace-normalized PSD matrices. Therefore \(0\prec A_o\preceq I\), \(0\preceq B_n\preceq I\), and by congruence

\[
0\preceq P_{\mathrm{safe}}\preceq I.
\]

This is a bounded old-boundary attenuation applied to the current-task scatter: when \(F_o\) is isotropic with eigenvalue \(1/S\), the corresponding attenuation is \(1/\sqrt{2}\); directions with larger old-boundary sensitivity are suppressed more, while low-sensitivity directions retain more of the newborn scatter. The operator is symmetric PSD and cannot amplify the anchor residual. It is a soft sensitivity filter, not a binary nullspace projection.

### 5.4 Apply only to the within-class component of the LEBT anchor

Let \(r_i=D_g(z_i^{new})-z_i^{old}\). Decompose exactly by current labels:

\[
\bar r_c=\frac{1}{N_c}\sum_{i:y_i=c}r_i,\quad
r_i^{cc}=\bar r_{y_i},\quad
r_i^{w}=r_i-r_i^{cc}.
\]

The dose uses the task-local CE mastery integral (the same observable family used by the C131/C136 mechanisms), not the raw epoch number. Let \(B\) be the number of minibatches in the current training loader. Track the EMA \(e_b=0.95e_{b-1}+0.05\ell_b^{CE}\). During the first \(B\) batches, accumulate the reference CE mean \(\ell_{\mathrm{ref}}\). After that reference is established, update

\[
D\leftarrow D+\frac{1}{B}\operatorname{clip}\left(1-\frac{e_b}{\ell_{\mathrm{ref}}},0,1\right).
\]

Then use \(g(D)=\min(1,(D/20)^2)\). Reset only this task-local estimator at the task boundary. The value 20 is the existing mastery-dose scale, not an epoch switch; there is no branch on the task index or current epoch number.

The class-centroid anchor remains fully active. For the within residual, map raw feature perturbations into the normalized-query tangent:

\[
J_i=\frac{I-u_iu_i^T}{\max(\|z_i^{new}\|,\epsilon)},\qquad
\delta_i=J_i r_i^w.
\]

Detach \(J_i\) and \(P_{\mathrm{safe}}\) for gradient computation. Define

\[
L_{\mathrm{safe}}=\frac{1}{BS}\sum_i\delta_i^T
P_{\mathrm{safe}}\delta_i.
\]

Compute \(L_{\mathrm{safe}}^{det}\) identically but with \(z_i^{new}\) detached inside \(D_g\), so it still trains the distiller parameters but does not send the released gradient into the backbone.

Use the existing mastery-integrated dose from the C138/C131 family:

\[
g(D)=\min\left(1,(D/20)^2\right),
\]

where \(D\) is derived only from the current task's observed CE trajectory (EMA mastery integrated in epoch units), not the raw epoch number or task identity.

The routed instance anchor becomes

\[
L_{\mathrm{BATR}}=
\frac{L_{cc}}{S}+\frac{L_w}{S}
-g(D)L_{\mathrm{safe}}
+g(D)L_{\mathrm{safe}}^{det}.
\]

Forward loss value remains equal to the parent instance anchor (the safe term and its detached counterpart have the same forward value). The distiller still learns the full instance mapping. The backbone gradient on the within component is reduced only by the bounded operator \(g(D)P_{\mathrm{safe}}\); the class-centroid component and old-sensitive within directions remain protected.

When \(g=0\), \(P_{\mathrm{safe}}=0\), or the batch/operator is invalid, the result is the exact parent anchor. No new loss weight, trainable parameter, replay store, task-ID schedule, protocol literal, or readout change is introduced.

## 6. Why this is different from the failed neighbours

- Unlike C129, the released directions are not the generic complement of \(P_D\); they are estimated from current-task class separation and the actual old Bayes decision-boundary sensitivity.
- Unlike C131, C139 does not globally open the D-router gate.
- Unlike C136, it does not globally relax APG's old-class projection.
- Unlike C138, it does not remove the entire within-class anchor. It preserves the centroid anchor and keeps the within anchor in old-boundary-sensitive directions.
- Unlike C137, it does not calibrate newborn covariance at readout time. It changes only the backbone gradient path of the routed LEBT instance anchor.
- Unlike a generic Fisher penalty, \(F_o\) is computed from the exact stored Gaussian decision function that PVQ actually deploys, not a surrogate parameter Fisher.

The conceptual relation to feature-space stability/plasticity decoupling is intentional: prior work argues that old-task-sensitive and residual feature subspaces should not receive the same constraint. C139 makes that split task-conditional and readout-specific using H6's stored Gaussian state, rather than constructing a generic old-task feature span.

## 7. Required falsifiers and diagnostic value

C139 is worth testing even if it fails, because every possible outcome distinguishes a concrete mechanism:

1. **\(P_{\mathrm{safe}}\) near zero on late P3 tasks:** current-task discriminative directions are already highly sensitive to old decision boundaries. The remaining issue is a genuine boundary conflict, not a missing safe subspace. Preserve this as a negative feasibility result.
2. **\(P_{\mathrm{safe}}\) has nontrivial trace but safe residual energy is near zero:** the anchor residual does not occupy the new-discriminative safe subspace; the bottleneck lies elsewhere.
3. **Safe energy and release dose are high, but diagonal I does not improve:** the within-anchor is not the causal acquisition bottleneck, or the local feature tangent is a poor proxy.
4. **I improves and R deteriorates:** the old-boundary sensitivity approximation is insufficient; inspect which old pairs and eigen-directions were underweighted.
5. **I improves while R remains positive and task coverage rises:** the central hypothesis is supported; only then consider a follow-up, not an automatic mechanism stack.

Log enough telemetry to distinguish these cases: old Fisher spectrum/effective rank, new scatter spectrum/rank, \(P_{\mathrm{safe}}\) spectrum/trace/effective rank, \(\mathrm{tr}(P_{\mathrm{safe}}F_o)\), safe residual energy fraction, \(L_{cc}\), \(L_w\), \(L_{\mathrm{safe}}\), detached safe loss, mastery dose, fallbacks, and per-task I/D/R.

## 8. Literature positioning (not a repeated literature sweep)

The design follows the stability/plasticity decoupling insight in Zhao et al., CVPR 2023, which distinguishes a stability-correlated intersection subspace from a residual plasticity-correlated subspace. It also aligns with adaptive-plasticity work that evaluates when a new task is being underfit rather than treating stability as an unconditional maximum. C139's distinction is that the subspace is derived from the **current task's class-centroid scatter and the old deployed Gaussian decision-boundary normals**, and is used only to route the within-class LEBT anchor gradient.

Useful references:
- Zhao et al., *Rethinking Gradient Projection Continual Learning: Stability / Plasticity Feature Space Decoupling*, CVPR 2023.
- Liang & Li, *Adaptive Plasticity Improvement for Continual Learning*, CVPR 2023.
- Anthes et al., *Keep Moving: identifying task-relevant subspaces to maximise plasticity for newly learned tasks*, 2023.

## 9. Promotion discipline

No gate changes. Preserve the currently configured strict policy exactly:
- 10ep seed0, P0 and P3;
- only if the normal 10ep gate passes, 30ep seed0;
- only if the normal 30ep gate passes, 200ep seeds0/1;
- no relaxed tail exception, no in-place tuning after a failed gate, no extra seeds or protocols;
- current official protocol-matched B0 only for acceptance; B0-H6WEIGHT only for historical mechanism diagnosis.

The latest Controller has C137 200ep cells in RETRYING state and the live branch reports a single-writer conflict. C139 may be implemented and CPU-tested now, but **must not start GPU work until C137 is terminal and the latest live state is re-read**. C139 is not yet dispatched or running.


## 10. Additional full-budget historical comparison

The full evidence tree contains 12 archived 200ep candidate reports: C008, C074, C101, C121, C122, C128, C129, C130, C131, C135, C136, and C138. The taskwise comparison above focuses on the newer C120-lineage interventions; the earlier C008/C074 runs establish the progression into PVQ.

### 10.1 Baseline progression from C008 to C074 to C101

From the same paired B0-H6WEIGHT matrix family, the P3 last-eight-task means are:

| Candidate | P3 tail I | P3 tail D | P3 tail R |
|---|---:|---:|---:|
| C008 | -18.70 | -8.54 | +10.16 |
| C074 | -16.01 | -6.24 | +9.78 |
| C101 PVQ | -13.98 | -5.60 | +8.38 |

C101 PVQ improves P3 tail immediate acquisition by about +2.03pp over C074, and improves final-row tail accuracy by about +0.64pp. Its relative-retention contribution is about 1.40pp smaller than C074's, but remains strongly positive. This is the key starting phenotype: PVQ already moves the diagonal in the right direction while preserving substantial long-range retention; it does not close the late-task acquisition gap.

The C101 two-seed aggregate deltas remain modest and coverage-limited: P0 mean \(\Delta A_{last}=+0.215\), \(\Delta A_{inc}=+1.054\), forgetting improvement \(+0.970\), coverage 6/10 in both seeds; P3 \(+0.205,+0.342,+4.765\), coverage 9/20 and 10/20. These are still B0-H6WEIGHT diagnostics, not official B0 acceptance.

### 10.2 Aggregate 200ep gate context for the newer candidates

| Candidate | P0 mean \(\Delta A_{last}/\Delta A_{inc}/\Delta F\) | P3 mean \(\Delta A_{last}/\Delta A_{inc}/\Delta F\) | P0 coverage (s0,s1) | P3 coverage (s0,s1) |
|---|---|---|---|---|
| C121 | -0.740 / +0.916 / +0.335 | -1.065 / -0.101 / +2.985 | 3/10, 6/10 | 7/20, 10/20 |
| C122 | +0.235 / +1.020 / +1.175 | -0.430 / +0.030 / +3.920 | 6/10, 6/10 | 8/20, 11/20 |
| C128 | +0.285 / +1.081 / +0.830 | +0.790 / +0.487 / +4.175 | 6/10, 5/10 | 10/20, 11/20 |
| C129 | +1.160 / +1.240 / +0.420 | +0.250 / +0.636 / +2.400 | 8/10, 7/10 | 10/20, 10/20 |
| C130 | -0.225 / +0.902 / +0.640 | -0.265 / -0.485 / +3.700 | 5/10, 5/10 | 11/20, 13/20 |
| C131 | +1.890 / +1.377 / +1.810 | +0.980 / +0.796 / +6.045 | 8/10, 7/10 | 13/20, 11/20 |
| C135 | +0.045 / +0.951 / +0.985 | -0.755 / -0.272 / +3.350 | 6/10, 6/10 | 8/20, 11/20 |
| C136 | +0.090 / +1.001 / +1.010 | -0.380 / -0.007 / +3.685 | 6/10, 6/10 | 9/20, 10/20 |
| C138 | -8.395 / -1.638 / -14.180 | -13.945 / -5.864 / -19.995 | 2/10, 2/10 | 5/20, 4/20 |

\(\Delta F\) is the improvement in forgetting (B0 minus candidate), so positive is better. This table makes two points clear:
- C129 is the best acquisition-side candidate among the recent 200ep variants by its P3 tail diagonal, but still fails 80% coverage and does not pass the P0 seed1 coverage gate.
- C131 has strong scalar P0/P3 averages and strong forgetting improvement, but its P3 terminal coverage is only 13/20 and 11/20; the taskwise diagonal analysis shows it did not repair the late-task acquisition mechanism.

### 10.3 What this changes in the C139 decision

The historical progression supports a targeted rather than global release:
- C008 → C074 → C101 improves the late P3 diagonal incrementally, with C101 retaining a substantial positive R.
- C129 improves late I more than C101, but generic bypass release leaves the taskwise gap too large.
- C138 demonstrates that broad removal of within-class anchoring overshoots and destroys R.
- C139's design objective is therefore to retain the C101 PVQ base and only release within-anchor residual energy that is both newborn-class-discriminative and weakly coupled to the old readout's pairwise decision boundaries.
