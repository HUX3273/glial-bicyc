# C068 — IWO: Identity-structured Warm-start Operator (implementation card)

- **cid**: C068
- **name**: IWO — Identity-structured Warm-start Operator
- **variant_key**: B
- **worktree**: `autoresearch-lifecycle/worktrees/evolve_C067_01_ed5156cf_v2_g3`
- **base**: `c4f644e589caf1c29547f8d073640d67246279bf`
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

Every LEBT-active task onset builds two fresh companion MLPs (distiller and
adapter, `S -> 32S -> S` with GELU) with PyTorch's default Kaiming-uniform
random weights, so the routed anchor `L_new2old = ||D_g(z_new) - z_old||^2`
starts each task from a random projection: the initial anchor gradient through
the shared feature tensor is a random quadratic form injected during the first
epochs of every task, competing with the acquisition gradient. IWO replaces the
default random initialization with a deterministic identity-structured warm
start (block-replication first layer + block-mean second layer + zero biases),
so the fresh operator's forward equals the fixed map `GELU(z)` — a
structure-preserving deterministic operator instead of a random projection. The
operators then train from this deterministic start exactly as before.

## Mathematical mechanism

With block-replication `W1[j, i] = 1` (hidden index `j` in block `i`) and
block-mean `W2[i, j] = 1/m` (m = 32), `D(z) = W2 GELU(W1 z) = GELU(z)` for
every `z`. The anchor error decomposes into the genuine representation
difference `z_new - z_old` plus the bounded, structure-preserving GELU residual
`GELU(z_new) - z_new` (`E|GELU(x) - x| ≈ 0.17` for `x ~ N(0,1)`); the initial
anchor gradient becomes `2 J_GELU^T (GELU(z_new) - z_old)`, aligned with the
identity geometry, with no random quadratic form remaining.

## Distinction from the nearest researched mechanisms

C001-C004 re-parameterized the A-map **target** via ridge regressions on
current-task pairs (operator init stayed random). C020/C025 carried SGD
momentum into the boundary adapter refit (training-side fresh operators still
random). C037 changed the optimizer. C045/C047/C051 edited anchor geometry on
random-initialized operators. C063-C067 changed the anchor dose, gradient
direction, student frame, or teacher frame. A targeted search of
`mechanism_fingerprints.json` (C001-C066) finds no candidate that initializes
the fresh routed companion operators deterministically — the
"companion-operator initialization transient" mechanism space is unexplored.

## Why expected to generalize across protocols

Protocol-generic: no task index, class count, or protocol literal; the warm
start is defined for every task onset of both P0 and P3 and is invariant to
the number of epochs per task.

## Changed files (relative to base)

- `src/approach/h6_c068_iwo.py` (new)
- `src/approach/bicyc_apg.py` (warm-start wiring in `train_backbone`)
- `src/approach/bicyc_lebt_apg.py` (tracker construction + task-end telemetry)
- `src/approach/glia61/config.py` (H6-AR flag on)
- `src/approach/h6_invariant_ops.py` (config field appended)
- `tests/test_h6_c068_iwo.py` (new)
- `research/h6_autoresearch/candidate_cards/C068-impl.md` (this card)
- `research/h6_autoresearch/variants/C068/research_spec.md`
- `research/h6_autoresearch/variants/C068/research_pseudocode.md`
- `research/h6_autoresearch/variants/C068/research_evidence.md`
- `research/h6_autoresearch/variants/C068/scientific_fields.json`

## Verification contract

Unit tests (`tests/test_h6_c068_iwo.py`): warm-started forward equals
`GELU(z)` numerically; warm start deterministic; identity-deviation bounded and
smaller than a default-init operator; structure/multiplier mismatch is a no-op
returning False with weights unchanged; flag-off parent path verified
structurally; H6-AR flag on, other variants off. Server CPU: AST check, new
tests, related regression modules, SHA256 payload manifest, remote cleanup.

## Formal experiment plan (Controller-owned)

10ep seed0 P0 + P3 (v3_strict screening), then 30ep seed0 confirmation, then
200ep seeds [0,1]. Read per-task terminal delta vectors before any aggregate
claim. Mechanism telemetry (`h6_c068_iwo` records: iwo_calls = 2 per task,
iwo_skipped = 0, bounded identity deviation) checked before reading accuracy.
Falsify if telemetry is active/deterministic yet any six signed delta <= 0 or
coverage < 8/10 (P0) / 16/20 (P3), or the warm start is skipped / the initial
anchor error is already small in the parent.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Every LEBT-active task onset deploys freshly built companion MLPs (distiller and adapter) with default Kaiming-uniform random weights, so the routed anchor's initial gradient is a random quadratic form injected into the shared feature tensor during the first epochs of each task; a deterministic identity-structured warm start (block-replication + block-mean so the operator's forward equals GELU(z)) removes the random projection from the initial anchor gradient.", "falsifier": "Verified active and deterministic warm-start telemetry (iwo_calls=2, iwo_skipped=0, bounded identity deviation) on every routed task yet the six P0/P3 signed deltas fail to stay strictly positive or terminal coverage stays below 8/10 and 16/20; or the warm start is skipped / the operators converge within the first epoch regardless.", "activation_counts": ["iwo_calls", "iwo_skipped", "iwo_identity_deviation_mean"]} -->
