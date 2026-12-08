# FSCCL-63 — M20 v2 Offline Replay Findings

Status: forensic audit complete; M20 v2 **NO-GO**. This record preserves the Brain ruling and the Executor-reported replay findings. Original run artifacts remain immutable in the server run root; this document is a compact research record, not a replacement for raw evidence.

## 1. Scope and provenance

- M20 v2 authorized runtime commit: `4fd15df1497327250916d070883f77e030790ae1`
- FSCCL-63 replay audit code commit: `061d59068b577ba7fc6a5b72173382f5e41e5dff`
- Run root:
  `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl62/stage2_10ep_authoritative_fsccl62_m20_20261208`
- Candidate arms: M20 v2, seeds 0 and 1.
- Counterfactual arms: exact applied-action-multiset SHUF, seeds 0 and 1.
- Four authorized 10ep runs completed. No 30ep/200ep run was authorized.
- Offline replay was CPU-only. No training, GPU allocation, or mutation of original run inputs.

## 2. M20 v2 pilot decision

The 10ep selector result was `Keep=[]`, `pass=false`.

- Seed 0 passed the paired forgetting comparison.
- Seed 1 failed `forget_worse_than_counterfactual`: candidate Forget 8.47 vs SHUF 8.08.
- Both seeds had A_inc above their paired SHUF controls: 27.79 vs 27.01 and 27.72 vs 27.06.
- Worst task mean relative to H6_eff was -2.05pp (task 7), below the required -1.0pp floor.
- No selector promotion is allowed. A_inc relative to SHUF does not establish cross-state transfer benefit.

## 3. Offline replay integrity

Both candidate seeds passed the exact replay checks reported by Executor:

| Check | Seed 0 | Seed 1 |
|---|---:|---:|
| Replayed actions | 2230/2230 | 2230/2230 |
| Maximum absolute action difference | 0.0 | 0.0 |
| Hook counts | exact | exact |
| Predicted-vs-actual acceptance mismatch | 0 | 0 |
| Accepted edges | 0 | 0 |
| Decision replay consistent | true | true |
| Five policy source blobs | 5/5 match | 5/5 match |

The independently generated replay outputs were reported byte-identical to the original outputs. Input hashes matched the run logs.

## 4. Why transfer never occurred

Per-seed replay decision counts:

| Decision reason | Seed 0 | Seed 1 |
|---|---:|---:|
| cold_start | 1 | 1 |
| neutral_minimum_node_samples | 33 | 22 |
| no_eligible_relation_edge | 705 | 690 |
| target_lcb_not_better_than_neutral | 1491 | 1517 |
| relation_confidence_below_gate | 0 | 0 |
| transfer_accepted | 0 | 0 |

Aggregated interpretation:
- 1395/4460 decisions (31.3%) had no eligible source-to-target relation edge.
- 3008 supported candidate evaluations all failed to exceed the target-local neutral LCB by the fixed transfer margin.
- Only 55/4460 decisions (1.2%) lacked minimum target-node sample count.
- The relation-confidence gate never triggered.
- Candidate prediction support differed between seeds (2668 vs 1517 supported candidate evaluations), indicating relation-map sparsity in seed 1.
- Target-node sample counts had minimum 1, median 256, p90 256, maximum 256 (2229 observations per seed); memory capacity was not the primary bottleneck.

The exact exploration-mode × decision-reason cross-tab was not produced. Do not infer it from the aggregate mode counts.

## 5. Code-level causal mismatch

M20 v2 contains two different learning objectives:

1. The relation matrix `T` is updated to reproduce target-node mean actions from source-node mean actions:
   `T @ source_action_delta -> target_action_delta`.
2. At retrieval, a target-local observational proxy model validates whether that proposed action appears better than the neutral H6_eff action.

Thus the proposal learner optimizes action imitation/transport, while the validator requires target functional-consequence improvement. These objectives are not aligned. The local validator is not a causal per-action intervention estimator and does not predict held-out old-task accuracy.

Since no transfer was ever accepted, the observed A_inc difference from SHUF cannot be attributed to accepted cross-state transfer.

## 6. Runtime identity schema defect and Brain ruling

The original `runtime_identity.json` for the pilot contained only the 27 frozen H6_eff keys. It omitted mechanism-specific identity fields including M20, state-conditioning, LR, and EPS, even though the full `effective_config.json` existed and its hash matched the recorded `config_hash`.

The original runtime identity remains the contemporaneous credential. A derived post hoc attestation is **not** accepted as a replacement or original credential. However, the combination of:
- original `config_hash`,
- full `effective_config.json` whose hash matches it,
- `policy_class` and `policy_module`,
- runtime commit,
- source manifest,

is corroborating evidence sufficient to classify these two runs as M20 v2, with the schema defect explicitly disclosed.

FSCCL-64 repairs the identity construction prospectively. Historical identity files must not be rewritten.

## 7. Final ruling and boundaries

- M20 v2: **NO-GO; do not promote**.
- Do not tune `TRANSFER_MARGIN`, `MIN_NODE_SAMPLES`, `LOCAL_BANDWIDTH`, confidence thresholds, or relation-edge thresholds to rescue this result.
- Do not run M20 v2 at 30ep or 200ep.
- Preserve the original runs and replay outputs unchanged.
- Keep FSCCL as the sole research mainline; this is a failed candidate within FSCCL, not grounds to switch mechanism families.
- Any future cross-state transfer proposal must learn/transport functional consequences rather than imitate source actions, and must have an explicit target-state consequence objective.
- No new GPU experiment is authorized by this record.
