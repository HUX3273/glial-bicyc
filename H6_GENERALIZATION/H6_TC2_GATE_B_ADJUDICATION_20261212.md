# H6-TC2 Gate B Adjudication — 2026-12-12

## Verdict

**H-TC2 is not established as the primary explanation for H6's readout degradation. It is not strictly falsified.** The evidence supports a small descriptive historical/current feature-residual gap, but does not establish that this gap has a consequential or causal effect on subsequent old-class readout performance.

No method change or experiment is authorized by this adjudication.

## Correct interpretation of association sign

The reported statistic is Spearman correlation between task-t mapped residual and the signed next-boundary readout accuracy change:

- A more negative readout delta means a larger subsequent accuracy decline.
- Therefore, the H-TC2 prediction "larger residual → larger decline" corresponds to a **negative**, not positive, correlation.

The reported coefficients are:
- P1: -0.1623
- P2: -0.1195
- P3: -0.0531

All three have the predicted sign, but their magnitudes are weak, especially P3. They are descriptive estimates from one seed per protocol; repeated class-boundary observations are dependent. No p-values or independent-replicate claims are justified. Consequently, it would be incorrect to describe the sign as opposite to H-TC2, but equally incorrect to treat it as convincing confirmation.

Raw-backbone-drift associations (+0.0275, +0.0293, +0.0201) are near zero and do not show a meaningful monotonic relationship in these summaries.

## Support-domain gap

Historical-minus-current mapped MSE is positive at all 37 task boundaries on the raw scale. On the normalized scale, medians are positive but small (approximately 4.7e-4 to 6.0e-4), and 31/37 boundaries are positive. This is evidence of a consistent raw-scale difference and a small, mostly positive normalized difference—not evidence of a large functional support mismatch.

A raw MSE gap can be influenced by feature/class scale. The normalized gap is therefore important, but its small magnitude and non-universal sign prevent interpreting it as a substantial historical-class penalty.

## What the other measurements do and do not say

- Gaussian mean/covariance changes are state changes, not transport errors and not proof of harmfulness.
- LEBT start/end equality is only equality of saved boundary snapshots; it does not establish that operators never changed during training.
- APG K changes appreciably while APG P changes little; this identifies an observable operator difference, not a causal route to forgetting.
- A_joint and A_transport have high cosine similarity but nonzero relative parameter differences; neither quantity alone measures old-class decision preservation.
- The official accuracy matrix identity establishes that instrumentation preserved the measured H6 trajectory for these runs. It does not establish why that trajectory has its observed performance.

## Final scientific status

| Claim | Status |
|---|---|
| Instrumentation preserved the H6 acc_tag trajectory in P1/P2/P3 | PASS, exact hash identity as reported |
| Historical classes have higher raw mapped MSE at every measured boundary | DESCRIPTIVE SUPPORT |
| Normalized historical residual is materially larger | NOT ESTABLISHED; positive medians but very small gaps |
| Larger residual is followed by larger old-class readout decline | WEAK DIRECTIONAL SIGNAL ONLY; negative Spearman signs match prediction, magnitudes small |
| H-TC2 explains H6 forgetting | NOT ESTABLISHED |
| H-TC2 is disproven | NO |

Thus, close H-TC2 as a **primary explanatory mechanism for now**, while retaining the measured residual gap as a secondary diagnostic observation. Do not launch another experiment, alter H6, add a controller, or switch mechanism families on this evidence. The next research step should be chosen only after the project-level paper strategy and protocol-matched performance objectives are reconciled; this Gate B result alone does not authorize it.

## Reproducibility housekeeping

The offline-analysis rank implementation returned the correct average ranks for [3, 1, 1, 5]: [3.0, 1.5, 1.5, 4.0]. The original unit-test expected vector was wrong. The test expectation was corrected in a test-only commit (3c78d473ae8e9d0db8ce7dbb7d9fcc8616d482cf); the analysis implementation and Gate B inputs were not changed. Executor should rerun only the CPU unit test and py_compile if a clean reproducibility record is desired. No GPU, training, evaluation, smoke, or model forward is authorized.
