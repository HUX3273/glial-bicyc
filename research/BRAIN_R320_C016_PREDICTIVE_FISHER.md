# Brain R320 — C016: readout-predictive Fisher routing

> **Historical handoff — superseded by R322.** R321 proved that the registered runner uses normalized features. The unnormalized-only assumption and executor commands below are no longer valid; use `research/BRAIN_R322_C016_NORMALIZED_FISHER.md`.

**Status: code implemented; repository tests and all training runs are still pending.**
**Branch:** `executor/h6-autoresearch`
**Starting source revision:** `559146fe82903165606c1c3649d12063a41b1afd` (R319 + Brain C016 implementation).
**Candidate:** `C016`; this document does not claim a performance result.

## 1. Why this is the next experiment

R319 ended with no candidate satisfying the registered P0/P3 acceptance rule. C014 failed P0/200ep on both accuracy metrics despite reducing (F_{last}); C015 was inconclusive at 30ep. Continuing to stack or tune those bundles would not isolate the scientific cause.

The code audit found that C002 and C003 are not independent feature-statistic hypotheses in their current wiring:

- C002 passes one stored class mean per unique synthetic label to `class_centered_sb`. With one sample per label, the within-class scatter is zero; the resulting scatter is the between-class scatter of the stored means.
- C003 passes those same means after subtracting their global mean as `grad_z`. The `efm_grad` branch forms `grad_z.T @ grad_z / n_old`, which is the same centered between-class scatter.
- The previous C003 name and comments therefore overstated what was computed. Its path did not consume the classifier's probabilities or `grad_z log p(y|z)`.

This is not a naming-only concern: it means C002/C003 do not provide the intended comparison between variance geometry and predictive sensitivity. The test suite now checks that their weighted projectors match under the current one-centre-per-class construction.

## 2. Research hypothesis

**H6 should protect feature directions in which its own old-class readout is locally sensitive to perturbations, rather than directions that merely have large between-class mean spread.**

The relevant readout in the registered H6 setup is the official BiCyc Bayes/Mahalanobis classifier. It already stores old-class means and the exact inverse covariance matrices used at evaluation. C016 uses those sufficient statistics to estimate a local predictive Fisher matrix, then substitutes only the old-space spectral basis consumed by LEBT.

This is an H6-internal replacement of the statistic used to construct (U_{old}). It adds no external controller, no new trainable module, no replay buffer, no old images, no task-position schedule, and no new loss coefficient.

## 3. Mathematical definition

For each stored old class (k), let its mean be (mu_k), and let (Q_k) be the corresponding precision matrix from the exact `appr.covs_inverted` used by the official readout. The official Bayes decision uses the class Mahalanobis distance

[
d_k^2(z)=(z-mu_k)^TQ_k(z-mu_k)
]

and selects the smallest distance. To obtain a differentiable categorical sensitivity measure, define the smooth score probe

[
s_k(z)=-d_k^2(z), qquad
p_k(z)=\operatorname{softmax}_k(s(z)).
]

Its feature gradient is

[
g_k(z)=\nabla_zs_k(z)=-2Q_k(z-mu_k),
qquad
\bar g(z)=\sum_kp_k(z)g_k(z).
]

The local predictive Fisher of this categorical probe is

[
F(z)=\sum_kp_k(z)
\big(g_k(z)-\bar g(z)\big)
\big(g_k(z)-\bar g(z)\big)^T.
]

C016 uses a deterministic, uniform prototype quadrature over the stored old-class means:

[
F_{old}=\frac{1}{C_{old}}\sum_{i=1}^{C_{old}}F(\mu_i).
]

This matrix is positive semidefinite by construction. Its eigendecomposition gives (F_{old}=U\Lambda U^T). The existing C003 rank selection and soft spectral mask are retained unchanged: effective rank is estimated by participation ratio, clamped to 2–12, and the same soft-mask rule creates normalized spectral weights (w). The resulting basis-weight operator is (U\operatorname{diag}(w)U^T), consumed at the existing LEBT routing point.

### Important interpretation limit

C016 is **not the original EFC empirical Fisher matrix**. EFC estimates output-predictive sensitivity over empirical feature examples. C016 has no old images or exemplars, so it approximates that expectation using the stored class-prototype means as deterministic probe locations. The categorical softmax is a smooth surrogate built from the exact Mahalanobis scores whose argmin defines the official decision. This approximation is a testable hypothesis, not a theorem that it will improve accuracy.

## 4. Exact scope of the code change

C016 differs from C003 in one object only: the statistic used to build the LEBT old-space basis.

| Component | C003 | C016 |
|---|---|---|
| old-space statistic | centred old class-mean offsets | predictive Fisher of Mahalanobis readout |
| adaptive rank | PR, 2–12 | unchanged |
| soft mask | existing rule | unchanged |
| LEBT A/D routing and losses | unchanged | unchanged |
| covariance shrink / angular SCC | off | off |
| BiCyc loss normalization | off | off |
| Bayes temperature / entropy fusion | off | off |
| APG changes | none | none |

Implementation files:

- `src/approach/h6_invariant_ops.py`: `mahalanobis_predictive_fisher_matrix`, router basis construction and the H6 hook.
- `src/approach/glia61/config.py`: single-factor `C016` registration and candidate ID.
- `src/approach/lebt_controller.py`: reads the exact `appr.covs_inverted[:n_old]`, applies the Fisher-derived basis at the existing LEBT basis construction point, and logs `old_basis_src`, `old_basis_rank`, and `old_basis_entropy`.
- `tests/test_h6_invariant_ops.py`: class-permutation, feature-scale, PSD, distinction-from-between-scatter, basis-shape/orthogonality, invalid-statistic, candidate-isolation and C002/C003-equivalence tests.

C016 intentionally fails closed if the run is not using the unnormalized Bayes/Mahalanobis readout or if the precision matrices are missing, malformed, non-finite, or not positive definite. It must not silently fall back to the covariance basis.

## 5. Mathematical checks already done by Brain

An independent local numerical prototype (not the repository's full test suite) verified on fixed synthetic Gaussian statistics:

- symmetric positive-semidefinite matrix with positive trace;
- class permutation changes the result only at floating-point roundoff;
- if means are multiplied by (a) and precision matrices divided by (a^2), Fisher scales by (1/a^2), as implied by the score gradient;
- normalized Fisher differs materially from normalized between-class scatter.

These checks validate algebraic properties of the proposed statistic, not integration, runtime cost, or predictive performance. The repository test suite has **not yet been executed**.

## 6. Risks to measure, not hide

1. **Prototype confidence / saturation:** if old class means are extremely far apart in the Mahalanobis geometry, `softmax(-d²)` can become highly concentrated and the Fisher mass may be tiny. The implementation uses float64 for the task-boundary calculation and rejects a zero-trace matrix. Executor must report non-finite/zero-trace failures rather than bypassing them.
2. **Approximation error:** prototype locations are not the empirical old feature distribution. A future alternative could use a deterministic Gaussian cubature from stored sufficient statistics, but that is a different mechanism and must not be mixed into C016.
3. **Readout coupling:** the precision matrices are taken after BiCyc's existing covariance regularization, so C016 is coupled to the exact readout geometry by design. It does not estimate an abstract classifier-independent Fisher.
4. **Protocol generalization:** no performance inference can be made from P0 alone. Both registered protocols must independently pass the frozen rule.

## 7. Executor handoff

The next work requiring Executor is execution in the repository's Jittor/PyTorch training environment and the remote GPUs:

1. Verify clean checkout and run syntax/import/config checks plus `PYTHONPATH=src python -m unittest tests.test_h6_invariant_ops`.
2. Register all C016 candidate rows with the exact `candidate_knobs=h6_variant=C016` signature (do not add onset, APG, loss-scale or other knobs). Run C016 on P0 and P3 through the registered 10ep and 30ep stages, paired by seed against existing matched B0-H6WEIGHT records. Do not rerun an exact existing baseline. Use the existing runner/queue path used for C014/C015; do not invent a new launcher.
3. Preserve per-task controller records and prove that every eligible LEBT build reports `old_basis_src=mahalanobis_predictive_fisher`, rank in 2–12, finite entropy, and no fallback. Verify that C016's Fisher call is actually reached after the first task where LEBT is active.
4. Report the full canonical metric triplet and (P_w), paired seed deltas, per-task final accuracies, raw stage×task matrices, source identity and numerical diagnostics.
5. Recompute screening comparisons with the canonical tools, e.g.
   `python3 research/tools/final_verdict.py --registry research/EXPERIMENT_REGISTRY.csv --knobs "h6_variant=C016" --budget 10`
   and again with `--budget 30`; run `python3 research/tools/check_ladder.py research/EXPERIMENT_REGISTRY.csv --strict`. Keep the full raw matrices and per-task reports with those verdicts.
6. Stop after the 30ep screen and return evidence to Brain for review. Do not autonomously start 200ep. Any 200ep continuation requires a separate Brain ruling after both P0/P3 results and diagnostics are inspected.

No acceptance rule is changed here. The unchanged authoritative contract remains `research/EXPERIMENT_PROTOCOL.md`: P0 and P3 each must independently beat matched official B0 on mean `A_last`, `A_inc`, and `F_last` with seeds 0/1/2, using the canonical Eq.27 evaluator.
