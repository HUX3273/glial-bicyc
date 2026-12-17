# R331 — Offline State Mining and H6-Native D-Router Derivation

**Research Brain research note / no-training phase**  
Date: 2026-12-17  
Parent: `brain/r330-latent-state-instrumentation` @ `009f5c36ee4a2a35145a9b104ffdcdf7cc9894a0`  
Evidence source: `executor/r330-tals-instrumentation` @ `e2e5ef5008a6bd4b7a3d4e08d1c0b2557b1b148e`; R330 summary recorded in `executor/h6-autoresearch` @ `5e0def1b0e1db2ab74fb47a85d265abbe6028d3a`.

## 1. Mainline and ruling

The research target is unchanged:

> Modify H6 itself into a protocol-/task-identity-independent continual learner that beats the protocol-matched official BiCyc B0 on **both P0 (T10) and P3 (T20)**, with all three canonical 200ep metrics passing independently: higher (A_{last}), higher (A_{inc}), and lower (F_{last}).

The research is not to produce a standalone latent-state theory, explain C017 as an end in itself, or add another external controller/protector. Any state representation is useful only if it yields one H6-internal mathematical change that improves the final benchmark objective.

**R330 is accepted as an identity-exact diagnostic replay:** 18 matched 30ep cells, 270 complete task-boundary bundles, and zero metric drift from registered originals. Its reported findings are associations, not causal proof:
- Euclidean CE/D gradient conflict: not supported.
- Post-transport Fisher–gradient overlap: partial, P3-specific support.
- Gaussian transport: mixed.

No new training is authorized in R331.

## 2. Source audit — an important correction to the next analysis

Audited on `executor/r330-tals-instrumentation`:

1. In `src/approach/lebt_controller.py`, `LEBTSpectralTransport.forward` is (y=x+(net(x)-x)P). The D wrapper uses (P_D) in the old-output coordinate system; A uses (P_A) in the new-output coordinate system. The P_D build path stores a symmetric operator in the (U_{old}) basis; C017's dose matching preserves the actual D-router trace.
2. In `src/approach/lebt_controller.py::build`, C017 changes the old-space consolidation profile from covariance-derived energy to predictive-Fisher energy, then dose-matches the resulting D-router trace. The cycle weights remain covariance-derived. Thus C017 is not merely “more Fisher”; it changes the directional distribution of a fixed D-router budget.
3. In `src/approach/bicyc_lebt.py::_distill_routed`, the backbone feature-gradient path must be read from the detach structure, not inferred from the list of scalar loss terms:
   - (L_{new\to old}=MSE(D_g(z_{new}),z_{old})) directly differentiates through (z_{new}).
   - (L_{old\to new}) uses (z_{new}.detach()), so it does not directly contribute to (
abla_{z_{new}}).
   - Both cycle terms detach their inner mapped features and their targets; they train the local D/A modules but do not directly contribute to the backbone feature gradient.
   - The ordinary pair-preserve term's old-space component (MSE(z_{old},D_g(z_{new}))) can contribute to (
abla_{z_{new}}); its new-space component uses detached (z_{new}).
   - (L_{AC}) is a separate direct backbone feature-gradient term.
   - TCTC/engram terms in this path are functions of stored prototypes and A_g, not direct current-backbone feature gradients.
4. Therefore the previous statement that “cycle/engram terms cannot be reconstructed from saved scalars” does **not** by itself prevent reconstructing the exact backbone feature-gradient decomposition. Most of those terms have zero direct derivative with respect to (z_{new}) by construction. The actual active flags must still be checked per run; pair-preserve, GLIA40 weighting, or any other active feature-dependent term must be included.
5. The recorder stores the model, old model, criterion, backbone distiller/adapter, task-local transport adapter, fixed current probe, router operators, Gaussian states and loss flags. However, the router snapshot does not visibly include every controller tensor (notably (W_{cyc}) and (W_{cyc,new})). Do not claim that the entire controller state or every scalar loss can be exactly replayed unless the bundle manifest proves it.

This source-level distinction matters: R330's Euclidean cosine result does not settle whether the D-route is protective or harmful **in the old-readout Fisher geometry**.

## 3. R331 primary offline analysis: Fisher-metric gradient interaction

For each eligible task boundary, reconstruct from the saved modules and fixed probe:
- (g_C=\nabla_{z_{new}}L_{CE});
- (g_D=\nabla_{z_{new}}L_{D,backbone}), including every active term with a nonzero derivative to (z_{new}), and excluding terms whose detach structure makes that derivative exactly zero;
- (g_{AC}=\nabla_{z_{new}}(\alpha L_{AC})), separately;
- the actual effective (lambda_{bi}) and other active coefficients.

Do not treat the two routed MSE scalar losses as two nonzero backbone-gradient sources. Confirm the actual autograd target and per-term gradient norms.

Construct, separately:
- (F_{post}): the old-class predictive Fisher of the transported current-space Gaussian readout, in current feature coordinates;
- (F_{pull}(z)=J_{D_g}(z)^T F_{old}J_{D_g}(z)): the old readout Fisher pulled into current feature coordinates through the exact D_g Jacobian.

Both can be compared to (g_C,g_D,g_{AC}) in current coordinates. Never compare old-space Fisher eigenvectors directly with current-space gradients.

For either PSD Fisher (F\in\{F_{post},F_{pull}\}), compute:
[
G_C=E[g_Cg_C^T],\quad G_D=E[g_Dg_D^T],\quad
C_{CD}=E[g_Cg_D^T].
]
The Fisher-metric signed interaction is:
[
\rho_F=
\frac{E[g_C^TFg_D]}
{\sqrt{E[g_C^TFg_C]E[g_D^TFg_D]}+\epsilon}
=
\frac{\operatorname{tr}(F\,\operatorname{sym}(C_{CD}))}
{\sqrt{\operatorname{tr}(FG_C)\operatorname{tr}(FG_D)}+\epsilon}.
]
Also report:
[
R_F=E[(g_C+\lambda_{bi}g_D+g_{AC})^T
F(g_C+\lambda_{bi}g_D+g_{AC})].
]
This is a **local feature-space Fisher-risk proxy**: under a small feature-space gradient step, the second-order readout change is proportional to this quadratic form. It is not a measured parameter update, not actual optimizer accessibility, and not a final-accuracy predictor.

Report (F_{post}) and (F_{pull}) results separately; report Euclidean cosine alongside Fisher-metric interaction. In the eigenbasis (F=U\Lambda U^T), report the per-mode contributions
[
d_j=\lambda_j u_j^T\operatorname{sym}(C_{CD})u_j
]
and corresponding CE/D energy contributions. This tests whether a near-zero Euclidean cosine hides systematic opposition or reinforcement in readout-sensitive directions.

**Decision value:** If the Fisher-metric interaction is also near zero/mixed, the gradient-interference route remains unsupported. If it is reproducibly negative (D opposes CE in readout-sensitive directions) or positive (D reinforces CE there), with a C017-specific change preceding retention divergence, this identifies a much more precise mechanism than the current global cosine. Do not choose a protection direction from (chi_k) alone.

## 4. R331 secondary analysis: trace-constrained D-router counterfactuals

For the C016/C017 LEBT runs, verify:
[
\epsilon_{diag}=\|P_D-U_{old}\operatorname{diag}(m)U_{old}^T\|_F
]
is numerically negligible before using a per-mode mask (m). If not, analyze the full symmetric (P_D) operator rather than forcing a diagonal profile.

At each frozen task-boundary snapshot, consider only offline counterfactual perturbations:
[
P_D(v)=U_{old}\operatorname{diag}(m+v)U_{old}^T,
\quad \mathbf 1^Tv=0,
]
with the original eigenvalue/floor bounds enforced. This preserves (operatorname{tr}(P_D)) exactly. It is a diagnostic perturbation, not yet an online algorithm.

Recompute (D_g), the exact reconstructible backbone feature-gradient components, (F_{pull}), and (R_{F_{post}},R_{F_{pull}}) under small, symmetric, trace-zero perturbations. Determine:
- whether any trace-neutral redistribution consistently lowers Fisher-risk without collapsing the CE gradient or materially worsening the D alignment objective;
- whether the beneficial direction is consistent across seeds and across P0/P3;
- whether C016 or C017 is already near a local optimum under the measured proxy;
- whether the same direction is present in B0's un-routed control when evaluated with the corresponding unwrapped map.

Do not optimize against test accuracy, test labels, or future tasks. Do not fit a high-capacity predictor to 18 trajectories. Report the finite-difference/autograd agreement and perturbation-size sensitivity. A local proxy improvement is only a candidate-design filter, not evidence of improved continual-learning performance.

## 5. Causal/timing constraint for any eventual online rule

R330's (F_{post}) is measured after the A_g transport and task training. It is valid for retrospective diagnosis, but it is **not automatically available at the time the next task's D-router must be built**. An online candidate may use only:
- old stored readout sufficient statistics available at task entry;
- current-task training batches and labels as they arrive;
- current H6 model/router state;
- no retrospective old test subset, future information, task index, fixed epoch schedule, or protocol-specific parameters.

The online rule must therefore be derived from a task-entry/current-batch quantity (most naturally the old readout Fisher and current-task feature gradient in a common coordinate frame). (F_{post}) may be used to validate the offline geometric hypothesis, not silently fed into a controller before it exists.

Any final operator must remain an H6-internal change to the D-router profile. It must preserve the D-router's total trace/dose, maintain PSD and eigenvalue bounds, be invariant to task identity and task count, and introduce no new replay or external controller. A scalar multiplier of the whole profile followed by trace normalization is a no-op; only a direction-specific redistribution can change the operator under a fixed trace budget.

## 6. Required R330 evidence package (data synchronization only; no experiment)

The R330 raw per-task probe outputs and analysis scripts are reported in the server-side `work_gate0/` and `runs/_r330_probes/` directories, but are not present as files in the inspected GitHub branch. The GitHub iteration log contains aggregate summaries, not the raw matrices/arrays needed to independently recompute the new analyses.

Before R331 can claim a numerical result, make an immutable, checksummed evidence package accessible in GitHub or as a conversation file. It should include:
1. `r330_probe_one.py` and `r330_aggregate.py` exactly as executed, with SHA256.
2. `r330_aggregate.json/txt`, Stage-1 and Stage-2 verification JSON/TXT, and a run/task index mapping every result to protocol, arm, seed, commit, manifest hash and task boundary.
3. Per-run/per-task arrays sufficient to recompute the metrics above: per-example (g_C,g_D,g_{AC}) (or the frozen bundles needed to reconstruct them), (F_{post}), (F_{pull}), (J_{D_g}) or exact inputs to recompute it, (P_D,U_{old}), task offsets, and effective loss flags/coefficients.
4. Bundle manifest and SHA256 verification report. Do not regenerate any training run. If the compact arrays cannot be reproduced from the saved bundles, report the exact missing tensors rather than imputing them.

This is a **data-packaging/read-only analysis handoff only**. It does not authorize training, code-path changes, new candidates, or parameter updates.

## 7. R331 decision gates and eventual experiment handoff

R331 remains offline until the following are complete:
- all required data identities and hashes verify;
- the exact feature-gradient path is reconstructed and detach semantics are tested;
- Fisher-metric interaction and mode-wise decomposition are reported for B0/C016/C017 separately, P0/P3 separately, and seeds 0/1/2 paired;
- trace-neutral D-router counterfactuals are computed with numerical bounds checked;
- one direction-specific, task-identity-independent H6-internal formula is selected **only if** the same direction is supported by both protocol families or a clear protocol-generalization mechanism is derived;
- the formula is evaluated against the official B0 acceptance objective, not merely against H6/C016/C017.

If these conditions are not met, do not force a candidate. Return to source-grounded analysis of existing state and accuracy matrices.

Only after the Brain has completed the mathematical derivation will Executor receive a separate experiment taskbook. That taskbook must:
- use official B0-H6WEIGHT as the acceptance baseline;
- evaluate P0 and P3 independently;
- use seeds 0/1/2;
- follow the registered 10ep → 30ep → 200ep ladder;
- report canonical (A_{last},A_{inc},F_{last},P_w) from the raw task-level matrix;
- isolate exactly one H6-internal mathematical change;
- state automatic short-screen continuation rules and stop conditions;
- forbid task-ID/task-position dependence, protocol-specific manual tuning, test-data adaptation, replay, and external controller additions.

**Current authorization: no training and no algorithm implementation.** The research objective remains beating official BiCyc B0 on both registered protocols and all three final metrics.
