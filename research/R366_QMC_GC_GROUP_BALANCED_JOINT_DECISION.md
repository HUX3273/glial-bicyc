# R366 — QMC-GC Group-Balanced Joint Decision (GBJD)

**Candidate:** `QMC-GC-GBJD`  
**Parent:** R363 repaired baseline commit `70e1a2e188d08959b7b326bc7f01e5a6dfc24667`  
**Brain branch:** `brain/r366-qmc-gc-group-balanced-jd`  
**Status:** implementation prepared for Executor Stage 0; Brain has not run tests, GPU jobs, or training.

## 1. Research decision

R344 QMC-GC (30ep × 3 seeds) passed all three canonical aggregate metrics on both protocols and terminal coverage on P3 (16/20), but failed P0 coverage (6/10). R363 QMC-GC-JD (10ep seed0) passed P0 (8/10) but failed P3 forgetting and coverage (12/20). R365 added TAL but did not improve P3 over R363 (same 12/20 coverage; P3 F_last worsened slightly from 14.08 to 14.16).

These runs have different budgets/seeds, so their results are complementary clues, not a matched causal comparison. R365 also shows that TAL is not the missing bridge. R364's adapter-refit cycle is excluded because it caused a non-SPD QMC state-write failure at the APG boundary.

The most concrete mathematical mismatch found in the actual R363 source is the implicit old/new group weighting in its joint CE. Each class contributes 8 queries, and the single mean CE therefore weights the old and current groups in proportion to their class counts. That means the joint-decision objective changes its old-vs-current group emphasis as task granularity and the number of accumulated old classes change. It is not a fixed group-level objective across protocols.

R366 changes exactly this weighting rule. It retains QMC-GC and R363's full joint Mahalanobis decision objective, but balances the two query populations as groups.

## 2. Exact mathematical change

Let:
- (\mathcal Q_o) be all old-class synthetic QMC queries, with (N_o=8C_o);
- (\mathcal Q_n) be current-task real feature queries, with (N_n=8C_n);
- (\ell(q,y;\theta_A)) be cross-entropy from the complete old+new Mahalanobis classifier bank, with gradients only through adapter (A_g).

R363 uses a single mean over concatenated queries:
[
L_{JD}^{R363}
=\frac{N_o}{N_o+N_n}L_o
+\frac{N_n}{N_o+N_n}L_n,
\]
where (L_o=\frac1{N_o}\sum_{q\in\mathcal Q_o}\ell_q) and
(L_n=\frac1{N_n}\sum_{q\in\mathcal Q_n}\ell_q).

Since each class has the same query count, (N_o:N_n=C_o:C_n). Thus the old/current group mixture is implicitly controlled by class-count ratio, which differs with protocol/task granularity and evolves during training.

R366 instead uses:
[
\boxed{L_{GBJD}=\frac12L_o+\frac12L_n.}
]

This has three useful invariants:
1. **Group-mass invariance:** old and current query populations each contribute exactly half, regardless of (C_o/C_n).
2. **Within-group class balance:** because every class still contributes the same number of queries, each class remains equally weighted inside its group.
3. **No new scale parameter:** the 1/2 coefficients are the unique symmetric equal-group weighting, not tuned values.

This is not a blanket increase in old protection or new plasticity. It removes a hidden class-count-dependent mixing coefficient so that the two semantic populations have a stable objective-level contract. The direction of its performance effect is a falsifiable hypothesis, not assumed in advance.

## 3. What is retained unchanged

- R344 QMC-GC Gaussian-closure state recursion: same deterministic Sobol design, Gaussian regeneration, state-write path, covariance handling and official evaluator.
- R363 complete old+new Mahalanobis score bank, old QMC support, current real support, temperature calculation and class targets.
- R363 base-priority conflict projection and 25% projected decision-gradient norm cap.
- Frozen H6 parameters, including `lambda_bi=2.95`.
- Old support uses stored Gaussian sufficient statistics only; current support uses current task data and current labels only.
- Both routed and unrouted adapter-refit paths use the same GBJD objective.

## 4. Explicit exclusions

- No TAL temporal state or negative-supervision reweighting.
- No R364 cycle loss, distiller Jacobian, or cycle dose.
- No changes to `safe_cholesky_pgq`, QMC state recursion, Gaussian covariance regularization, APG/LEBT routing, backbone objective, classifier, or evaluator.
- No task ID/position, protocol ID, fixed epoch schedule, future information, old replay, or protocol-specific parameter.
- No tuning of the 50:50 group weights or the 25% gradient cap.

## 5. Implementation map

- `src/approach/h6_qmc_joint_decision.py`: optional `group_balance` objective branch; historical R363 default remains unchanged; emits old/new group losses.
- `src/approach/h6_invariant_ops.py`: new opt-in config flag.
- `src/approach/glia61/config.py`: `QMC-GC-GBJD` candidate registration.
- `src/approach/pgq_state.py`: candidate-to-QMC-GC mode registration.
- `src/approach/bicyc_lebt.py`: both adapter paths pass the config flag.
- `fsccl74/run_h6_reset.py`: runner seed/diagnostic identity and variant help registration.
- `tests/test_h6_qmc_joint_decision.py`: candidate registration, historical JD metadata, and exact (L_{GBJD}=0.5(L_o+L_n)) assertion.
- `research/ITERATION_LOG.md`: decision and status record.

## 6. Executor taskbook

### Stage 0 — correctness and identity only; no GPU

1. Checkout exact branch `brain/r366-qmc-gc-group-balanced-jd`, verify clean tree and record HEAD/source manifest.
2. Run focused test:
   `PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_qmc_joint_decision.py' -v`
3. Run full suite:
   `PYTHONPATH=src python -m unittest discover -s tests -v`
4. Verify `QMC-GC-GBJD` resolves to `qmc_gaussian_closure`, enables joint decision + group balance, and leaves DS/TAL/cycle/R362 arms off.
5. Verify historical `QMC-GC-JD` remains on the original concatenated mean CE and is behaviorally unchanged.
6. Verify the GBJD scalar equals exactly the arithmetic mean of old-group and current-group mean CE; verify each class remains equally weighted within each group.
7. Verify both routed and unrouted adapter paths pass the GBJD flag and that no backbone, Gaussian-state, distiller, or classifier gradients are introduced.
8. Verify RNG neutrality, query counts, score-bank geometry, QMC node identity, `lambda_bi=2.95`, and source/config manifests.
9. If any correctness, identity, or parity check fails, stop before GPU and return the exact failure. Do not modify shared QMC state or numerical guards to force a pass.

### Stage 1 — registered 10ep screen; only after Stage 0 passes

- Candidate: `QMC-GC-GBJD`.
- Protocols: P0 and P3.
- Budget: 10ep, seed 0 only.
- Matched baseline: exact existing protocol-matched `B0-H6WEIGHT`, `lambda_bi=2.95`; reuse verified baseline identity, do not rerun it.
- Compute only from canonical `src/official_metrics.py` and the complete task×task `acc_tag) matrix.
- Independently require on BOTH protocols:
  - (A_{last}(candidate)>A_{last}(B0))
  - (A_{inc}(candidate)>A_{inc}(B0))
  - (F_{last}(candidate)<F_{last}(B0))
  - terminal task coverage: P0 at least 7/10; P3 at least 14/20; each counted task has strictly positive candidate−B0 terminal accuracy.
- Preserve raw matrices, manifests, logs, run IDs, and task-level deltas. Do not average across protocols.
- If either protocol fails any gate, stop. No tuning or 30ep.

### Stage 2 — conditional

Only if both P0 and P3 pass every Stage-1 gate, request Brain authorization for 30ep × seeds 0,1,2. The 200ep stage remains separately unauthorized and requires a later explicit Brain decision.

## 7. Falsification and interpretation

The hypothesis is that protocol-dependent old/new class-count weighting is one reason the R363 decision objective does not transfer evenly across P0/P3. R366 is supported only if the complete registered Stage-1 gates pass on both protocols. A P0-only or P3-only improvement is not sufficient. If GBJD fails, do not search 50:50 alternatives; the result would falsify this particular correction and redirect research toward the interaction between the adapter transport map and the deployed Mahalanobis geometry.
