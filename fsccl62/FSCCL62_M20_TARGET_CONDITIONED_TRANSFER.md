# FSCCL-62 — Target-Conditioned Cross-State Functional Transfer

Status: Brain implementation draft; CPU tests required; no GPU authorization.
Base evidence: replay-fixed Stage 2A result commit 085cdfedb285efc9b97df6b0fa19b3c548bcc024.
H6_eff remains frozen. Stage 2A evidence is immutable.

## 1. Stage 2A decision

The replay-fixed Stage 2A batch is valid at the counterfactual-integrity level:
- 80/80 runs completed; 20/20 arm aggregations completed.
- Candidate/control identity and paired records: 40/40.
- Applied-action multiset equality: 40/40.
- Action sequence changed: 40/40.
- Both dose gaps: maximum reported 0.0000 (floating residuals below 1e-17).
- Selector Keep = [] under unchanged 10ep gates.

M20 is the only arm whose two seeds both beat their own SHUF on A_last without worsening Forget. It still fails the H6 taskwise gate: worst task gap = -1.8 percentage points (required >= -1.0pp). Its A_inc is below SHUF for both seeds. This is a retention/stability signal, not a complete stability-plasticity improvement or promotion result. No 30ep/200ep inference is licensed.

## 2. Independent code finding on M20 v1

The archived M20 implementation is not yet a target-consequence transfer learner.

What it actually learns:
1. A random 32D-to-8D state projection and nearest-centroid context nodes.
2. Per-node mean applied action delta and mean 5D outcome proxy.
3. For source/target node pairs with similar mean acquisition/retention proxies, a matrix T mapping the source node's mean action delta to the action delta observed at the target node.
4. At retrieval, current state selects a target node, then incoming maps are scored by map_count/(map_count+4) times (source_node_acq + source_node_ret).

The mismatch:
- T is fitted to reproduce target actions from source mean actions; it is not fitted to predict target consequences.
- Selection uses source-node outcome, not predicted outcome in the current target state.
- Similar source/target outcome means are only an edge-creation filter, not evidence that transferred action is beneficial at the target.
- There is no target-local support check, uncertainty estimate, neutral-action comparison, or transfer rejection rule.
- The prior unit test proved only that an edge existed and produced a non-neutral action. It did not prove target consequences were evaluated.

Thus M20 v1 demonstrates a state-indexed action-transfer path, but not a complete state-conditioned functional-consequence transfer loop.

### Telemetry correction

The replay-fixed aggregate has state_conditioned=false. The runner copies this from summary.json, where it is set from the explicit GLIA_FSCCL61_STATE_CONDITIONED config key and defaults to false. The Stage 2A M20 config omitted that key. The policy did receive state and used it for target-node lookup, so false does not prove state was ignored; it means the run lacked an explicit state-conditioning attestation. The selector did not gate on this field.

FSCCL-62 makes the attestation explicit for M20 and fails config parsing if missing or false. This is provenance, not a performance claim.

## 3. M20 v2 — target-conditioned transfer validation

Keep the authoritative research family M20 (Cross-state Functional Transfer). Do not add a new mechanism family or change H6_eff.

Separate proposal from validation.

### A. Relation memory proposes

Keep a persistent state-context graph and source-to-target action transform. The relation graph proposes an action only when the current functional state resolves to a target context, a source context has sufficient history, a learned transform exists, and the transformed action is finite and projected into the canonical 7D action schema.

### B. Target-local consequence memory validates

Each target node stores bounded pairs of:
- applied 7D action delta relative to H6_eff neutral;
- observed 2D acquisition-proxy and retention-proxy outcome.

No samples, images, task IDs, epoch indices, or test labels are retained.

For a proposed action a at target node j, estimate its target-local outcome using a compact kernel over that node's own history:

    w_i(a) = exp(-0.5 * ||D^-1(a-a_i)||^2 / h^2)
    yhat_j(a) = sum_i w_i(a) y_i / sum_i w_i(a)

Use effective sample size and local support to reject extrapolation. A conservative score is:

    L_j(a) = yhat_acq(a) + yhat_ret(a) - SE_j(a) - lambda_d * mean_distance

Transfer is admissible only if both proposed and neutral actions have sufficient target-local support and:

    L_j(a_transfer) > L_j(a_neutral) + delta

Otherwise return H6_eff neutral action. No global schedule or task identifier participates.

The first implementation uses fixed bounded constants:
- action scales [0.40, 0.30, 0.50, 0.50, 0.50, 0.50, 0.50];
- kernel bandwidth 0.20;
- minimum node sample count 12;
- minimum effective local sample size 3;
- transfer margin 0.01;
- bounded node history of 256 transitions.

These are conservative support/regularization settings, not a tuning search. Do not change them based on a single 10ep result.

### C. Interpretation boundary

The local predictor is an observational training-proxy model, not a per-action causal estimator. It can reject unsupported transfers and compare target-local predicted proxy utility; it cannot establish held-out old-task accuracy or individual-action causality. The run-level dose-matched SHUF remains necessary to test whether state/action pairing matters.

## 4. What code must prove before any GPU run

1. Cold start returns H6_eff neutral action.
2. A learned source-to-target map alone is insufficient to trigger transfer.
3. Unsupported target-local evidence forces neutral action.
4. Synthetic target-local evidence favoring a supported transfer over neutral accepts it and emits an explicit target-validation hook.
5. Target-local evidence favoring neutral rejects transfer.
6. Candidate projection remains finite, bounded, and mean-one on layer scales.
7. Context and consequence memories persist across task boundaries.
8. No task ID/index/epoch/test labels/old samples enter the policy.
9. M20 config explicitly sets GLIA_FSCCL61_STATE_CONDITIONED=1; other mechanisms cannot set it.
10. Existing M01-M19 behavior and H6_eff remain unchanged.

## 5. Experimental boundary and gates

No 30ep or 200ep run is authorized by this design document.

After CPU CI and code review, Brain may authorize a fresh 10ep M20-only paired pilot:
- Candidate M20 v2 and exact applied-action-multiset SHUF.
- Seeds 0 and 1 initially, matching Stage 2A diagnostic scope.
- H6_eff unchanged.
- New isolated run root; no reuse of Stage 2A roots.
- Same selector and thresholds; no top-K, manual rescue, or tolerance relaxation.

A 10ep pilot can only test whether the target-validation change merits broader seed/stage evaluation. It cannot establish continual-learning success. Any 30ep/200ep expansion requires a separate Brain review.

## 6. Executor boundary

Executor is not needed for design or code edits. Executor becomes necessary only after Brain publishes an exact reviewed commit and explicit launch authorization. Until then, do not start GPU training.
