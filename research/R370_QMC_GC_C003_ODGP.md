# R370 — QMC-GC × C003 × ODGP (Overlap-conditioned Discriminative Gradient Protection)

**Candidate:** `QMC-GC-C003-ODGP`  
**Branch:** `brain/r370-qmc-gc-c003-overlap-conditioned-plasticity`  
**Parent candidate:** R369 `QMC-GC-C003-C019`  
**Base code:** R369 implementation HEAD `aa3aec3279a61031cbc8e90cf5070d87e73d92f6`  
**Status:** Brain implementation complete; Executor validation/training not yet run. Draft PR only.

## 1. Decision

R369 is the current best empirical direction but missed one hard gate: P3 (F_{last}=12.92) vs B0 (12.78), a (+0.14) pp miss, while P0 passed all gates and P3 passed A_last, A_inc and 14/20 coverage. R370 preserves the QMC-GC + C003 state/LEBT core, but replaces C019's *globally identity* APG plastic channel with a selective, state-conditioned contraction of only the old-class discriminative feature directions.

This is not a global APG reactivation and does not restore APG's original activity-geometry operator. It is a minimal H6-internal stability correction, derived from C003's already-active old-class basis and the current batch's feature geometry. The KD/LEBT transport channel remains identity with respect to this new operator.

## 2. Mechanism and derivation

At an eligible LEBT boundary, C003 provides an orthonormal old-class discriminative basis (U_kinmathbb R^{S	imes k}) and soft spectral weights (w_j), with adaptive (2le kle12). The basis is formed from the transported old-class centres written by QMC-GC; it is the existing C003 `efm_grad` class-centre proxy, **not** classifier-output EFM and **not** the predictive-Fisher basis from C016/C017.

For current minibatch features (Zinmathbb R^{B	imes S}), centre across the batch:
[
Z_c=Z-mathbf 1ar z^	op.
]
Define the current-task reuse share of the old discriminative subspace:
[
r_t=rac{|Z_cU_k|_F^2}{|Z_c|_F^2+epsilon}.
]
For isotropic feature energy, the expected share in a (k)-dimensional subspace is (k/S). Remove this chance-overlap floor and obtain a parameter-free gate:
[
ho_t=operatorname{clip}_{[0,1]}
left(rac{r_t-k/S}{1-k/S}ight).
]
Normalize the C003 soft weights by their maximum, (	ilde w_j=w_j/max_i w_i), and define:
[
Q_t=I-ho_tU_koperatorname{diag}(	ilde w)U_k^	op.
]
The CE/anti-collapse plastic-channel backward gradient becomes
[
g'_{CE/AC}=Q_tg_{CE/AC},
]
while the LEBT KD/transport gradient is unchanged.

### Guarantees of the operator

Because (U_k^	op U_k=I), (0le	ilde w_jle1), and (0leho_tle1), the eigenvalues of (Q_t) are:
- (1-ho_t	ilde w_jin[0,1]) on the C003 old discriminative modes;
- (1) on their orthogonal complement.

Thus (Q_t) is symmetric PSD and non-expansive:
[
|Q_tg|_2le|g|_2.
]
It cannot amplify the CE/AC feature gradient. When the batch's feature energy is at or below the isotropic baseline (k/S), (ho_t=0) and R370 is exactly the R369 identity plastic channel. As the current batch increasingly occupies the old discriminative subspace, protection increases continuously, reaching the soft C003-weighted projection at full overlap.

The gate is computed from detached current-batch features and stored C003 state; it does not differentiate through the gate. No task index, task-position schedule, epoch schedule, test information, replay, new loss, trainable module, or tunable scalar is introduced.

## 3. Why this is the next bet

R369's small P3 F_last miss suggests that broad algorithmic redesign is not justified. The next intervention should preserve the large acquisition gains while adding only a selective retention constraint.

- R369 P0: (Delta A_{last}=+1.38), (Delta A_{inc}=+0.430), (Delta F_{last}=-1.30), coverage 7/10.
- R369 P3: (Delta A_{last}=+1.57), (Delta A_{inc}=+0.879), (Delta F_{last}=+0.14) (fails), coverage 14/20.
- R367/R368 show that globally enabling/disabling the APG plastic route changes the acquisition/retention balance; R370 avoids either global extreme by applying protection only in the transported old discriminative subspace and only when current-task activity exceeds isotropic chance overlap.
- The historical C016/C017 predictive-Fisher basis is deliberately **not** reused: C017's 30ep P0/P3 result was strongly negative. R370 retains C003's simpler between-class basis and changes only the plastic-gradient path.

The hypothesis is that the remaining P3 forgetting can be reduced by suppressing only CE/AC updates that traverse old discriminative modes currently reused by the new task, while leaving the orthogonal plastic complement and the KD/LEBT channel available. This is a falsifiable bet, not a guaranteed improvement.

## 4. Exact implementation

Candidate config relative to C003 changes only:
- `quadrature_state_mode="qmc_gaussian_closure"`.

It retains C003 `efm_grad`, adaptive rank 2–12 and soft spectral mask; `disable_apg_routing=False`. The R370 runtime uses the existing APG plastic/KD-split training loop, but overrides the plastic-channel gradient with the ODGP operator above. The existing APG fixed task/epoch gate is bypassed for this variant; ODGP activates only when the LEBT controller reports itself active and the live C003 basis exists. The KD view remains identity.

Code changes:
- `src/approach/glia61/config.py`: register candidate ID and exact config.
- `src/approach/pgq_state.py`: require QMC-GC closure for this candidate.
- `fsccl74/run_h6_reset.py`: QMC run-seed and diagnostic paths.
- `src/approach/apg_geometry.py`: pure overlap-conditioned gradient operator.
- `src/approach/bicyc_apg.py`: ODGP plastic-channel hook; no task/epoch schedule.
- `src/approach/bicyc_lebt_apg.py`: select plastic/KD split and fail-closed C003/APG wiring checks.
- `tests/test_h6_invariant_ops.py`: exact config and mathematical invariants.

The official evaluator, B0, `FROZEN_H6_EFF`, `lambda_bi=2.95`, QMC transport estimator, C003 LEBT routing, Cholesky policy and official readout are unchanged.

## 5. Executor taskbook

### Stage 0 — code/runtime validation

Run focused and full CPU suites. Expected focused suite: 33 tests (29 existing + 4 R370 tests); report exact count. Then verify dynamically:
1. `candidate_h6_config("QMC-GC-C003-ODGP")` differs from C003 only by `quadrature_state_mode`; APG routing is not disabled.
2. QMC-GC mode, N=10000, S=64 and full covariance are active. **For the exact candidate string `QMC-GC-C003-ODGP`, assert both runner branches explicitly match it:** the `GLIA_H6_RUN_SEED` injection allowlist must set `GLIA_H6_RUN_SEED=str(args.seed)`, and the PGQ diagnostic-path allowlist must set both diagnostic paths. A generic check that the injection code exists is insufficient; verify the candidate-specific membership and inspect the generated `env.json` for the actual run.
3. C003 router is live with `efm_grad`, adaptive rank 2–12 and soft spectral mask.
4. APG mode is `plastic`; R370 fusion arm is `lebt_apg_overlap_conditioned_old_discriminative_gradient`; LEBT remains active.
5. At every eligible LEBT batch, ODGP obtains the live `U_old/_e_old` C003 basis; missing basis while LEBT is active must raise, never silently fall back.
6. Logged `odgp_overlap_share`, `odgp_isotropic_floor`, `odgp_protection_gate`, `odgp_basis_rank`, and before/after gradient norms are finite. Confirm (0lehole1), after-norm ≤ before-norm, and KD before/after norms match.
7. The isotropic-floor identity test, full-overlap protection test, soft-weight test and exact candidate config test pass.
8. No unrelated arm is enabled; official evaluator/B0/FROZEN_H6_EFF and source identities remain unchanged.

If any identity, path or invariant check fails, stop before training.

### Stage 1 — 10ep seed-0 screen

After Stage 0 passes, run exactly P0 and P3 at 10ep, seed 0. Reuse exact protocol/budget/seed-matched official B0-H6WEIGHT baselines; do not rerun baselines. Use canonical task×task `acc_tag` metrics.

Each protocol must independently pass all four gates:
- (A_{last}(candidate)>A_{last}(B0));
- (A_{inc}(candidate)>A_{inc}(B0));
- (F_{last}(candidate)<F_{last}(B0));
- terminal positive-task coverage ≥70% (P0 ≥7/10; P3 ≥14/20).

If either protocol fails any gate, stop; no tuning and no 30ep.

### Stage 2 — 30ep confirmation

Only if both Stage-1 protocols pass all four gates, run P0/P3 at 30ep for seeds 0, 1, 2. Reuse matched official baselines. Report per-seed and mean paired deltas, SD, full task×task matrices, terminal coverage, source/config hashes and ODGP activation telemetry.

**No 200ep is authorized by this taskbook.** Return to Research Brain after Stage 2.
