# FSCCL-64 — Complete Stage 2 Runtime Identity Attestation

Status: implementation draft; CPU CI required; no GPU authorization.

## 1. Trigger

The FSCCL-63 offline replay audit exposed a systemic Stage 2 provenance defect. The original `runtime_identity.json` recorded the frozen 27-key H6_eff configuration but omitted mechanism-specific values, even though the training process had applied and separately persisted those values.

For M20 v2 this omitted at least:
- `GLIA_FSCCL61_MECHANISM_ID=M20`
- `GLIA_FSCCL61_STATE_CONDITIONED=1`
- `GLIA_FSCCL61_LR`
- `GLIA_FSCCL61_EPS`

The defect is in the shared `Glia61Controller` identity construction, not in M20 itself. It potentially affects every Stage 2 mechanism.

## 2. Root cause

`apply_policy61()` parses `GLIA_FSCCL61_MECHANISM_JSON`, builds the complete configuration using `effective_config(mechanism)`, computes its hash, and writes:
- `GLIA_FSCCL61_CONFIG_HASH`
- `GLIA_FSCCL61_EFFECTIVE_CONFIG`
- `effective_config.json`
- `config_hash.json`

But `Glia61Controller.__init__` previously called `effective_config()` with no mechanism mapping. It then passed that H6-only mapping to `build_identity()`, while accepting the already-computed full hash from the environment. This allowed the identity document to contain a full-config hash alongside an incomplete config body.

## 3. FSCCL-64 implementation

The controller now:
1. Re-parses mechanism parameters through the same validated `parse_mechanism_config()` path used by `apply_policy61()`.
2. Reconstructs the complete H6_eff + mechanism configuration.
3. Recomputes the canonical config hash.
4. Rejects a declared `GLIA_FSCCL61_CONFIG_HASH` if it differs from the recomputed hash.
5. If `GLIA_FSCCL61_EFFECTIVE_CONFIG` is present, parses it and rejects malformed JSON or any mismatch with the validated configuration.
6. Writes the complete configuration and verified hash into `runtime_identity.json`.

This preserves the existing frozen H6_eff keys and does not allow mechanism parameters to override them.

## 4. Tests

The CPU test suite now checks:
- Controller identity contains the correct mechanism ID for all M01–M20.
- M20 identity includes the explicit `STATE_CONDITIONED=1` attestation.
- The identity hash equals the canonical hash of the complete serialized configuration.
- A stale config hash is rejected.
- A serialized effective configuration inconsistent with the validated mechanism config is rejected.

The workflow branch filters include FSCCL-64 pushes and PRs targeting FSCCL-63 so this fix receives the same CPU contract suite.

## 5. Historical evidence policy

This change is prospective. Do not rewrite historical `runtime_identity.json` files or replace original runtime credentials with reconstructed documents.

For completed historical runs, classify configuration only from corroborating contemporaneous evidence (original config hash, full effective_config.json, policy class/module, runtime commit, and source manifest), and label any reconstruction as post hoc. Preserve the identity-schema defect in the run's audit record.

## 6. Experiment boundary

- No mechanism family or policy behavior changes.
- No H6_eff, selector, threshold, or metric changes.
- No historical run is modified.
- No training, GPU run, or 30ep/200ep expansion is authorized.
- Merge only after the complete CPU contract suite passes.
