# R369 — QMC-GC × C003 × C019 Coordinated H6 Fusion

**Candidate:** `QMC-GC-C003-C019`  
**Branch:** `brain/r369-qmc-gc-c003-c019-triple-fusion`  
**Base:** Executor head `557af114b10f9636f6f6b758d2a480c0b8b3f5b6`  
**Implementation head at taskbook creation:** `5b93c02b34f8d74f91067c41e2e4146aaeed685b`  
**Status:** Brain implementation and taskbook complete; no tests or training have been run by Brain.

## 1. Research decision

R369 composes three H6-internal changes that act on distinct but coupled parts of the continual-learning recurrence:

1. **QMC-GC — old-class state estimation.** Replace the random Monte-Carlo support used to transport each stored old-class Gaussian through the task-local adapter with the existing deterministic, run-seed-specific whitened Sobol-normal design. The mapped samples write the transported Gaussian moments.
2. **C003 — LEBT discriminative routing.** Build the LEBT old-space discriminative basis from centred transported class means, with the established adaptive rank (2–12) and soft spectral mask. This changes where LEBT's A/D transport operators act.
3. **C019 — APG plastic-channel release.** Set the APG feature-gradient preconditioner to the identity/off path for the CE/anti-collapse plastic channel, while leaving LEBT active. This removes the APG plastic-channel suppression without removing the separate LEBT transport path.

This is a deliberately coordinated composition, not a claim that parent gains add linearly. The three mechanisms are connected through the evolving feature map and Gaussian state, so the combined system must earn its own performance evidence.

## 2. Mathematical construction

Let the old-class state at boundary (t) be
[
X_{c,t}simmathcal N(mu_{c,t},Sigma_{c,t}),qquad cinmathcal C_t^{old},
]
and let (A_t:mathbb R^S	omathbb R^S) be the task-local H6 adapter.

### 2.1 QMC-GC state transport

The exact pushforward moments are
[
mu^*_{c,t+1}=mathbb E[A_t(X_{c,t})],qquad
Sigma^*_{c,t+1}=operatorname{Cov}[A_t(X_{c,t})].
]
With the existing deterministic whitened Sobol-normal design (z_i), (i=1,ldots,N), and (L_{c,t}L_{c,t}^{	op}=Sigma_{c,t}),
[
x_{c,i}=mu_{c,t}+L_{c,t}z_i,quad y_{c,i}=A_t(x_{c,i}),
]
[
widehatmu_{c,t+1}=rac1Nsum_i y_{c,i},qquad
widehatSigma_{c,t+1}=rac1{N-1}sum_i(y_{c,i}-widehatmu_c)(y_{c,i}-widehatmu_c)^	op.
]
R369 retains the established QMC-GC design and state-update implementation (N=10000, S=64, full covariance, run-seed/S-only seed derivation). It does not introduce persistent particle replay or change the training loss.

### 2.2 C003 routing from the transported state

Let (M_tinmathbb R^{C_o	imes S}) contain the currently stored old-class means as rows and (H=I-rac1{C_o}mathbf1mathbf1^	op). C003's source construction uses
[
G_t=rac1{C_o}M_t^	op H M_t.
]
The implementation's `efm_grad` input is the centred class-mean offset (M_t-ar M_t), not classifier-output EFM. The resulting eigenspace and soft spectral weights define
[
P_{old,t}=U_toperatorname{diag}(w_t)U_t^	op,
]
which is passed into the existing LEBT directional operators (including the established (M_A/M_D) construction).

The coupling to QMC-GC is causal in the algorithm: QMC-GC writes (widehatmu_{c,t+1}); at the next boundary C003 uses those transported centres to form (G_{t+1}) and the next LEBT routing basis. It therefore tests the whole estimator-to-router chain, not two unrelated switches.

### 2.3 C019 plastic-channel release

Write the APG plastic-channel feature-gradient operation abstractly as
[
g_{CE}^{APG}=P_{APG,t}g_{CE}.
]
C019 replaces this channel with
[
g_{CE}^{R369}=I,g_{CE}=g_{CE},
]
while retaining the LEBT transport/distillation contribution and C003's LEBT routing. Thus the combined training update still contains H6's existing CE, anti-collapse, LEBT, adapter, and distillation paths; R369 adds no new loss or trainable module.

The intended interaction is: release acquisition-side feature updates from APG's plastic-channel preconditioner, while the distinct LEBT transport path continues to shape old-class mappings using a discriminative basis whose geometry is computed from the transported Gaussian state. The QMC state estimator keeps that basis input tied to the deterministic Gaussian transport recursion.

### 2.4 Closed-loop coupling and the non-additive term

The three changes are distinct at their direct call sites, but the learner is not a sum of independent modules. Write the task-local adapter as (A_t(\cdot;\theta_t,P_t)), where \(\theta_t\) is the shared representation state and \(P_t=\Psi(M_t)\) is the C003 LEBT routing operator. The boundary recurrence is
\[
M_{t+1}=\mathcal Q_{N}(A_t(\cdot;\theta_t,P_t),M_t,\Sigma_t),\qquad
P_{t+1}=\Psi(M_{t+1}),
\]
where \(\mathcal Q_N\) denotes the QMC-GC finite-design moment map. Thus C003 closes a state-dependent routing loop through the means written by QMC-GC.

For the shared feature update, let \(g_{CE}\) be the CE/anti-collapse plastic-channel gradient and \(g_L\) collect the unchanged LEBT/backbone contributions. Abstracting APG's plastic-channel operator as \(P_{APG,t}\), the reference update is
\[
\Delta\theta_{base}=-\eta(P_{APG,t}g_{CE}+g_L),
\]
whereas C019 gives
\[
\Delta\theta_{C019}=-\eta(g_{CE}+g_L),\qquad
\delta\theta=-\eta(I-P_{APG,t})g_{CE}.
\]
This is not an extra loss: it changes which component of the existing CE gradient reaches the shared representation. Since the adapter is trained in that representation, its map changes by first order
\[
\delta A_t(x)\simeq D_{\theta}A_t(x)\,\delta\theta,
\qquad
\delta\mu_{c,t+1}^{plastic}\simeq
\mathbb E_{X_{c,t}}[D_{\theta}A_t(X_{c,t})]\,\delta\theta.
\]

Now separate the exact pushed-forward centre matrix \(M^*\) from two perturbations: finite-QMC integration error \(E_Q\) and the centre displacement induced by the changed plastic update \(E_P\). With \(H=I-\mathbf1\mathbf1^\top/C_o\), define \(D=HM^*\) and \(R=H(E_Q+E_P)\). The C003 scatter error is
\[
\widehat G-G^*=
\frac{D^\top R+R^\top D+R^\top R}{C_o}.
\]
Expanding the quadratic term exposes the cross-interaction
\[
R^\top R=
E_Q^\top H E_Q+E_P^\top H E_P
+E_Q^\top H E_P+E_P^\top H E_Q.
\]
The last two terms are absent from either parent considered alone. They express why the combined candidate cannot be predicted by adding R367 and R368 metric deltas: APG release changes the representation and therefore the adapter's pushforward, QMC-GC estimates that changed pushforward, and C003 turns the resulting class-centre geometry into the next LEBT route. The eigengap then controls how this total scatter perturbation affects the selected discriminative subspace (via Davis–Kahan when the relevant gap is positive).

This derivation identifies the intended interaction and its failure modes; it does **not** prove that either perturbation is smaller or that the cross-term is beneficial. The experiment measures the end-to-end sign.

## 3. Why this is the next empirical bet

The parent evidence motivates the composition but does not prove it:

- **R367 QMC-GC-C019, 10ep seed0:** P0 (Delta(A_{last},A_{inc},F_{last})=(+1.71,+0.525,-1.36)), coverage 9/10; P3 ((+0.97,+0.714,+0.80)), coverage 14/20. P3 retention metric remained just outside the gate.
- **R368 QMC-GC-C003, 10ep seed0:** P0 ((+1.33,+0.373,-1.29)), coverage 8/10; P3 ((+1.42,+0.856,+0.23)), coverage 12/20. P3 F_last gap narrowed but coverage fell below threshold.
- **C003 30ep×3 parent evidence:** P0 ((+0.343,+0.073,+0.113)); P3 ((+0.820,+0.275,-0.177)).
- **QMC-GC 30ep×3 parent evidence:** P0 ((+0.233,+0.158,-0.137)), coverage 6/10; P3 ((+1.727,+0.823,-0.373)), coverage 16/20.
- **C019 30ep×3 parent evidence:** P0 ((+0.650,+0.159,-0.177)); P3 ((+1.823,+0.864,-0.330)). C019's 200ep evidence did not preserve its accuracy gains, so no long-horizon claim is made.

The design bet is that C019 can restore some of the acquisition/coverage behaviour missing from R368, while C003's LEBT geometry can counterbalance the P3 retention cost seen in R367. QMC-GC remains the shared state-transport foundation. These are complementary tendencies observed in separate runs, not an additive prediction.

**Falsifier:** if the combined candidate fails any registered Stage-1 gate on either P0 or P3, stop this exact candidate; do not tune it in place or reinterpret one protocol's gain as a pass.

## 4. Exact implementation

The registered config is the C003 configuration plus exactly two fields:
- `disable_apg_routing=True` (C019);
- `quadrature_state_mode="qmc_gaussian_closure"` (QMC-GC).

Retained C003 fields include `spectral_basis_mode="efm_grad"`, adaptive rank 2–12, soft spectral mask, and mature-onset/no-continuous-gate settings. The existing `lambda_bi=2.95`, full-covariance Bayes readout, normal data/task pipeline, and official evaluator are unchanged.

Code changes:
- `src/approach/glia61/config.py`: register `QMC-GC-C003-C019` and CLI ID.
- `src/approach/pgq_state.py`: require QMC-GC mode for the new variant.
- `src/approach/bicyc_lebt_apg.py`: dispatch APG identity/off and fail-closed runtime checks while requiring LEBT active.
- `src/approach/lebt_controller.py`: fail closed if C003's discriminative basis fails or silently falls back to covariance routing.
- `fsccl74/run_h6_reset.py`: inject run seed and QMC diagnostics for the new variant.
- `tests/test_h6_invariant_ops.py`: assert exact config composition, router construction, QMC validation, and fail-closed mode/seed behaviour.

No change to QMC mathematics, Cholesky policy, official evaluator/metric implementation, B0, or `FROZEN_H6_EFF`.

## 5. Executor taskbook

### Stage 0 — validate code identity and runtime wiring

Run:
1. `PYTHONPATH=src python -m unittest tests.test_h6_invariant_ops`.
2. The repository's established full CPU test suite.

Verify dynamically:
- `candidate_h6_config("QMC-GC-C003-C019")` differs from `candidate_h6_config("C003")` only in `disable_apg_routing` and `quadrature_state_mode`.
- APG runtime mode is `off`, `disable_apg_routing=True`, and `lebt_mode=True`; the identity plastic channel is active.
- C003 router is active with `efm_grad`, adaptive rank 2–12, and soft spectral mask; the basis is finite and correctly shaped. A basis failure must raise, never fall back silently.
- `_pgq.mode == "qmc_gaussian_closure"`, N=10000, S=64; run seed is set from the run seed; PGQ state and eval diagnostic paths are present.
- `validate_quadrature_config` accepts the exact candidate/mode/seed and rejects mode off or missing seed.
- `lambda_bi=2.95`, margin/probes/RMAR/IUSM and unrelated arms are off.
- `FROZEN_H6_EFF`, B0, `src/official_metrics.py`, and the canonical evaluator are unchanged; source tree clean and source/config manifests complete.

If a Stage-0 identity or runtime check fails, stop and return the exact failure; do not start training.

### Stage 1 — 10ep seed-0 screen

After Stage 0 passes, run exactly:
- P0, 10ep, seed 0;
- P3, 10ep, seed 0.

Use `--h6-variant QMC-GC-C003-C019`, matched H6-weighted official B0 baselines already registered for the same protocol/budget/seed, and the canonical task×task `acc_tag` matrix evaluator. Do not rerun existing baselines.

Each protocol independently must satisfy:
- (A_{last}(candidate)>A_{last}(B0));
- (A_{inc}(candidate)>A_{inc}(B0));
- (F_{last}(candidate)<F_{last}(B0));
- strict terminal positive-task coverage ≥70% (P0 ≥7/10; P3 ≥14/20).

If either protocol fails any gate, stop and return the complete results. No in-place tuning, no substitution of runner `avg_acc`/F9/F10, and no cross-protocol averaging.

### Stage 2 — 30ep confirmation

Only if both Stage-1 protocols pass all four gates, run P0 and P3 at 30ep for seeds 0, 1, 2. Reuse exact protocol/budget/seed-matched official B0-H6WEIGHT baselines. Judge P0 and P3 independently using mean paired deltas for all three canonical metrics and strict 70% terminal coverage.

Return per-seed and mean deltas, SD, task×task matrices, terminal task deltas/coverage, source/config hashes, and QMC/APG/LEBT activation evidence.

**No 200ep is authorized by this taskbook.** Return to Research Brain after Stage 2 for the long-horizon decision.
