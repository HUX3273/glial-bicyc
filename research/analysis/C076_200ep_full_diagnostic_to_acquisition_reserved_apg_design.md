# C076 200ep full-diagnostic analysis and next H6 design

Date: 2026-12-28  
Evidence branch: `autoresearch-evidence` @ `fb0a27ca42acab25b6d3d4086c06288dbc9b879b`  
Research branch base: `research/long-horizon-acquisition-vs-backward-transfer` @ `088fc36a64bbbf9c4f871021f947080024feddbb`

## 0. Evidence scope and identity

The available full-telemetry C076 200ep artifact is the diagnostic rerun, candidate SHA `aea505e871621d41796ae34b7b3a9eea48af8a4f`, manifest `diagnostic=true`, stage `200ep`, 408 source artifacts. It is not the original C076 Gate run and must not be represented as official C076 acceptance evidence.

It contains P0/P3 × seed0/seed1, candidate matrices, B0-H6WEIGHT matrices, Official-B0 matrices, APG spectra, Stage-A feature/gradient telemetry, LEBT and PGQ logs, VMMP boundary state, optimizer snapshots and boundary tensors. The two baseline identities remain distinct.

Primary evidence:
- `research/h6_autoresearch/candidates/C076/200ep_full_diag/conclusion_report.md`
- `research/h6_autoresearch/candidates/C076/200ep_full_diag/comparative_report.md`
- `research/h6_autoresearch/candidates/C076/200ep_full_diag/taskwise_report.md`
- `research/h6_autoresearch/candidates/C076/200ep_full_diag/taskwise_decomposition.json`
- `research/h6_autoresearch/candidates/C076/200ep_full_diag/telemetry_field_inventory.json`

## 1. Main finding: long-budget failure is primarily acquisition, not post-acquisition retention

For P3, against B0-H6WEIGHT, the seed-mean taskwise decomposition is:

| Segment | Immediate gap I | Candidate post-change P_C | Baseline post-change P_B | Relative post advantage R | Terminal gap D |
|---|---:|---:|---:|---:|---:|
| T1-T10 | -1.97 | -29.54 | -34.46 | +4.92 | +2.95 |
| T11-T19 | -13.06 | -2.19 | -10.64 | +8.46 | -4.60 |
| T11-T20 | -13.04 | -1.97 | -9.58 | +7.61 | -5.43 |

Definitions: I = candidate diagonal - baseline diagonal; P_C = candidate terminal - candidate diagonal; P_B = baseline terminal - baseline diagonal; R = P_C - P_B; D = candidate terminal - baseline terminal.

Interpretation:
1. T11-T19 acquisition starts approximately 13pp below B0-H6WEIGHT.
2. Candidate's own later change on T11-T19 is only about -2.19pp on average, while the baseline loses about -10.64pp. Thus the candidate has a relative post-training advantage of +8.46pp.
3. That later advantage is insufficient to offset the initial acquisition deficit. The terminal deficit remains -4.60pp.
4. Therefore, the primary algorithm target is to recover immediate acquisition while retaining the existing favorable relative post-training trajectory. A generic forgetting reducer is aimed at the wrong bottleneck.

The official-B0 comparison is also below the strict acceptance target: P3 mean A_last -0.965pp, A_inc +1.406pp, and F_last worse by 1.195pp; terminal coverage is 7/20 and 11/20 across the two seeds. P0 has positive A_last/A_inc but worse F_last. These are diagnostic-rerun results, not a Gate pass.

## 2. VMMP is a readout asset, not an acquisition-training mechanism

Source audit:
- `h6_c076_vmmp.two_view_mixture_dist` is called from the evaluation path in `bicyc.py`.
- The training loop still calls the ordinary `distill_bidirectional`; VMMP does not add a training loss or modify the backbone gradient.
- `bicyc_lebt.py` snapshots/transports the VMMP view moments alongside Gaussian state, but this is state maintenance for later readout.

The 200ep P3 boundary counters show VMMP materially changes decisions:
- Seed0: 86,346 / 522,500 queried predictions changed (~16.5%); two-view disagreement 150,922 / 522,500 (~28.9%).
- Seed1: 84,197 / 522,500 changed (~16.1%); two-view disagreement 148,018 / 522,500 (~28.3%).

These counters show readout influence, not correctness improvement. C076 30ep's coverage improvement (18/20 vs C074 14/20) did not persist at 200ep. The 200ep diagnostic coverage against B0-H6WEIGHT is 7/20 and 9/20, below the 16/20 requirement. Keep VMMP as a separable readout asset; do not expect it to solve acquisition collapse.

## 3. APG: stable spectrum, but a persistent one-sided CE penalty

P3 APG full spectra across both seeds show the routed P operator is stable over the long run:
- Mean trace is around 59/64.
- Effective rank is around 63.1-63.3.
- Eigenvalue minimum is generally around 0.60 and maximum around 0.988.
- The operator does not progressively collapse toward zero or become increasingly restrictive in its global spectrum.

However, the implementation's `plastic` route applies P to the CE branch while the KD branch uses an identity view. This is confirmed in `bicyc_apg.py::_route_features`: `features_cls = route_gradient(features, P, ...)`, while `features_kd = features.view_as(features)`.

The feature-gradient hooks give a clean comparison because both norms are measured with respect to the shared feature tensor:

| P3 segment | CE/KD feature-gradient ratio before APG | CE/KD ratio after APG | CE retained after APG | KD retained after APG |
|---|---:|---:|---:|---:|
| T7-T10, seed0 | 1.776 | 1.507 | 0.848 | 1.000 |
| T7-T10, seed1 | 1.725 | 1.463 | 0.848 | 1.000 |
| T11-T20, seed0 | 1.028 | 0.873 | 0.849 | 1.000 |
| T11-T20, seed1 | 1.006 | 0.856 | 0.851 | 1.000 |

The relative CE/KD feature-gradient ratio falls by about 42% from T7-T10 to T11-T20. APG adds a further stable ~15% CE attenuation while leaving KD unchanged. This is direct evidence of a progressively less favorable acquisition/retention gradient balance at the representation interface, but it does not prove that APG alone causes the collapse.

Important audit correction: Stage-A `g_new_norm`, `g_old_norm`, `g_cos`, and `proj_coef` are computed over `flat_params = model + criterion + distiller + adapter`. CE has zero gradients in private distiller/adapter blocks, while KD has nonzero gradients there. The full-vector cosine and norm ratio are therefore diluted by non-shared parameter blocks and must not be interpreted as the true shared-backbone CE/KD conflict. Use the APG feature-gradient hooks for relative magnitude; a valid conflict angle would require gradients restricted to the shared feature/backbone block.

Design implication: do not globally weaken APG. Its spectrum is stable and it still has an old-protection role. Instead, make the CE-side APG action aware of the current task's discriminative subspace.

## 4. Representation and LEBT geometry: within-class energy grows much faster than between-class separation

P3 LEBT telemetry, both seeds:
- At 25 old classes, old between/within SNR is ~0.626-0.662.
- At 50 old classes, it is ~0.325-0.330.
- At 95 old classes, it is ~0.189-0.193.
- Old total covariance trace grows from about 124-126 to 690-702.
- Old between-class trace grows only from about 79-82 to about 133.

Thus total old covariance energy grows roughly 5.5x, while between-class trace grows only about 1.6-1.7x. The implied within-class component expands much faster than discriminative between-class structure. This is consistent with worsening old representation separability and supports class-balanced covariance statistics as a meaningful intervention.

Stage-A feature statistics also grow across the chain:
- Mean feature norm rises from ~12.5 early to ~32.1-32.6 at T20.
- Mean feature batch std rises from ~1.48 to ~3.9.
- Per-step feature displacement rises from ~0.94-0.95 to ~2.56-2.57.
- KD scalar loss grows from roughly 1.34 to roughly 4.1-4.6, while CE loss does not grow proportionally.

This is evidence of feature-scale / feature-geometry drift, not by itself proof that scale inflation causes acquisition collapse. It does warn against using raw cross-class covariance magnitude as a proxy for semantic importance.

## 5. Gaussian / PGQ: numerical transport is not the main failure

PGQ moment closure is numerically accurate:
- Birth mean/covariance errors are around 1e-7.
- Fallback and jitter counts are zero in the archived P3 final records.
- Mapped skew/kurtosis summaries are small.

Therefore, the leading explanation is not quadrature approximation failure or obvious covariance inversion blow-up. Covariance magnitudes and per-class scales evolve substantially, but the stored inverse covariance summaries remain finite and reasonably conditioned. The next algorithm should correct how classwise statistics influence shared LEBT/APG geometry, not replace QMC transport without new evidence.

## 6. C082 GBLS is a relevant statistical foundation, but not yet a long-budget result

C082's 10ep seed0 screening passed both protocols. Its mechanism normalizes each class covariance by its own mean diagonal before cross-class covariance averages used by LEBT slow-Ca and APG support confidence:
`Sigma_tilde_c = Sigma_c / (tr(Sigma_c)/d)`.

This is a parameter-free classwise gauge fix. It leaves raw stored covariances and readout untouched. The C082 source note documents prior C069 evidence of roughly 1.09-1.10x covariance scale growth per LEBT hop, with several-fold class-age gauge differences at longer P3 chains.

C076 supports the importance of this family of statistics, but does not independently prove GBLS fixes the entire within-class scatter growth. C082 has only 10ep evidence in the current evidence tree; its 30ep/200ep status must be verified before promotion.

## 7. Proposed next algorithm: Acquisition-Reserved APG on a GBLS base (conditional)

Working name: **AR-APG / acquisition-reserved APG**.

Use C082 GBLS as the statistical base only if its 30ep gate passes. Add one new, mathematically targeted change to the CE-side APG operator. Do not change `lambda_bi`, add a new architecture, use replay, use task-ID-specific schedules, or introduce fixed-epoch switches.

### 7.1 Current-task discriminative subspace

From current-task features and labels only, estimate:
- class means `mu_c`;
- between-class scatter `S_B`;
- within-class scatter `S_W`.

Use the leading generalized Fisher directions satisfying:
[
S_B u = lambda (S_W + epsilon I)u.
]
Let U_t be an orthonormal basis of the numerically supported positive discriminative eigenspace. Its rank is naturally bounded by the number of current classes minus one (at most 4 in P3 and 9 in P0); it is not a fixed task-index or epoch schedule.

### 7.2 Reserve the current discriminative subspace from APG attenuation

Let P be the existing symmetric APG operator, and Q = I - U_t U_t^T. Construct:
[
P_{acq} = U_t U_t^T + Q P Q.
]

This makes P_acq act as identity on the current task's Fisher-discriminative subspace, while retaining the existing APG operator on its orthogonal complement. It does not globally weaken APG. The block-diagonal construction preserves positive semidefiniteness when P is PSD and removes cross-coupling between the reserved current subspace and the old-protection complement.

The intended invariant is:
[
P_{acq}u = u quad orall u in mathrm{span}(U_t).
]
Thus current-task between-class directions do not pay the CE attenuation that the C076 plastic route currently applies indiscriminately. Old-protection geometry remains active outside the current discriminative subspace.

### 7.3 Why this is preferable to global lambda/APG weakening

- C076's late-task relative post-training advantage is already positive; lowering KD globally risks sacrificing that advantage.
- APG's spectrum is stable, so reducing all APG attenuation is not justified.
- The measured CE feature gradient is consistently attenuated ~15% while KD is unchanged.
- The current task's discriminative subspace is low-rank and data-defined, so a small set of directions can be reserved without opening the entire feature space.

### 7.4 What not to add in the first candidate

- Do not add global `lambda_bi` decay or task-indexed KD scales.
- Do not apply generic full-parameter PCGrad/SGCP again. The Stage-A full-vector conflict metric is contaminated by private adapter/distiller parameters, and previous SGCP did not improve A metrics.
- Do not add VMMP to the training objective; it is an evaluation/readout operation.
- Do not replace PGQ or globally loosen covariance regularization.
- Do not turn the current design into a new controller or architecture family.

A later feature-space KD-conflict projection is a possible separate follow-up only if a clean shared-feature conflict measurement supports it. It should not be bundled into the first AR-APG candidate.

## 8. Validation and falsification

The first candidate should be screened with the existing strict gates, using matched official B0 and B0-H6WEIGHT controls without conflating them:
1. 10ep seed0 P0/P3.
2. Only if both pass the strict six signed-delta and 80% coverage requirements, run 30ep seed0.
3. Only if 30ep passes, run 200ep seed0/seed1 under the current policy.

Interpretation:
- If P3 immediate acquisition improves while relative post-training advantage remains positive, the design is addressing the intended bottleneck.
- If only terminal readout/coverage changes but diagonal acquisition does not, it is not solving the target problem.
- If P0 improves but P3 does not, the subspace estimator is not protocol-generalized.
- If old-task forgetting worsens, the current Fisher reserve is too aggressive or the GBLS support correction is insufficient; do not patch with an arbitrary lambda schedule.

No training should begin from this note alone. First verify C082 30ep status and audit the exact current production source/branch before writing an Executor taskbook.
