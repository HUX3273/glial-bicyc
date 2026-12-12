# H6-TC2 Gate B Adjudication — 2026-12-12

## Verdict

**H-TC2 cannot yet be adjudicated against H6's primary readout.** The support-domain residual comparison is valid as a descriptive feature-mapping observation, but code inspection shows the per-class readout used for the reported correlations is the inherited official readout, not the H6 primary readout used for `acc_tag` when LEBT is active. Therefore the reported correlations do not test the intended H-TC2 → H6-primary-readout relationship.

No method change or experiment is authorized by this adjudication.

## Correct interpretation of association sign

The reported statistic is Spearman correlation between task-t mapped residual and the signed next-boundary readout accuracy change:

- A more negative readout delta means a larger subsequent accuracy decline.
- Therefore, the H-TC2 prediction "larger residual → larger decline" corresponds to a **negative**, not positive, correlation.

The reported coefficients are:
- P1: -0.1623
- P2: -0.1195
- P3: -0.0531

All three have the predicted sign for the *official secondary readout*, but their magnitudes are weak, especially P3. More importantly, the target variable is not H6's primary raw-Mahalanobis-plus-Ca readout. These coefficients therefore cannot be used either to support or reject the intended H-TC2 claim about H6 primary retention. They are descriptive estimates from one seed per protocol; repeated class-boundary observations are dependent. No p-values or independent-replicate claims are justified.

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

Thus, do **not** close H-TC2 yet. Retain only the descriptive raw/normalized support gap as valid evidence. The next required step is to capture per-class accuracy from the exact H6 primary prediction pass, without adding a forward or changing any score. Only after the corrected primary-readout association is available can H-TC2 be accepted, rejected, or left unresolved. No algorithm change or new mechanism is proposed here.

## Reproducibility housekeeping

The offline-analysis rank implementation returned the correct average ranks for [3, 1, 1, 5]: [3.0, 1.5, 1.5, 4.0]. The original unit-test expected vector was wrong. The test expectation was corrected in a test-only commit (3c78d473ae8e9d0db8ce7dbb7d9fcc8616d482cf); the analysis implementation and Gate B inputs were not changed. Executor should rerun only the CPU unit test and py_compile if a clean reproducibility record is desired. No GPU, training, evaluation, smoke, or model forward is authorized.


## Critical instrumentation correction (2026-12-12)

The H6 code path was inspected directly:

- In `src/approach/bicyc_lebt.py`, `Appr.eval()` returns `_evaluate_raw_gate()` whenever LEBT is active. That primary score is raw-feature Mahalanobis distance multiplied by the Ca protection gate, with an optional early-task hybrid branch.
- The same method then calls `super().eval()` only as a secondary official-readout record.
- In `src/approach/h6_diag.py`, `run_readout_audit()` calls `bayes_predictions()` with `is_normalization`; it does not reproduce the primary Ca gate or hybrid branch.

Consequently, the previous `readout_task_comparison` correlations target the official secondary readout, not H6's primary `acc_tag` classifier on LEBT-active tasks. The exact `acc_tag` identity check remains valid. The feature support metrics remain valid. The prior readout association must be relabelled as a secondary-readout association and must not be used as the H-TC2 primary-readout test.

A follow-up instrumentation-only branch adds per-class counts/correct from the predictions already computed inside `_evaluate_raw_gate()`. It adds no model forward, loss, optimizer step, score change, or RNG operation. Three exact protocol/seed/budget replays are required to validate this corrected readout tap; each replay must match the original Gate B `acc_tag` matrix exactly before its per-class output can be interpreted.


## 2026-12-12 v1 primary-readout replay failure and v2 correction

The v1 Stage 0 passed at `326a0c3`, but P1 stopped at outer Task 5 on the first LEBT-active evaluation. Source inspection confirmed the eval argument is the per-task index `u`, while the outer incremental boundary is `t`; each outer boundary evaluates every task-specific loader separately. The v1 recorder therefore used the wrong identity and incorrectly required counts for all seen classes in a single-task loader. Its partial `acc_tag` is incomplete and cannot be compared to Gate B or used scientifically. P2/P3 were not started.

The corrected design is documented in `H6_TC2_PRIMARY_READOUT_V2_DESIGN_20261212.md` and executor instructions in `H6_TC2_PRIMARY_READOUT_V2_EXECUTOR_TASKBOOK_20261212.md`. Brain explicitly authorizes a diagnostics-only context wrapper around the existing test evaluation call in `src/main_incremental.py`, plus the corresponding diagnostic recorder/tap and tests. The context keys artifacts by `(outer_task, eval_task, test)`; it does not change the model, loader, call order, metrics, or training path. The scientific analysis will use active-to-active transitions only, avoiding a mixture of pre-LEBT and active readout definitions.

Current status: `READOUT_TARGET_MISMATCH — REOPENED`; v2 implementation and Stage 0 pending; no v2 Stage 1 run is authorized until Stage 0 passes. The v1 failed P1 root and all Gate B archives must remain immutable.
