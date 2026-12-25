# C040: Discriminative-Subspace-Aware Transport Decay

## 1. Research Question

The late-chain plasticity deficit in H6 continual learning: transport operations that preserve old-class retention early in the sequence increasingly suppress new-task acquisition as the stored class count grows. R115 quantified this: on P0/200ep, tasks 6-9 have negative accuracy deltas (-1.03 to -3.87 pp) while tasks 0-5 have positive ones; the ceiling analysis shows removing only negative peak deficits would leave zero tasks worse than baseline. R123 isolated the cause: transport strength, not distillation weight. C31 attempted to decay transport by raw class fraction but failed because raw count is a poor proxy for the discriminative subspace actually occupied by old classes. The question is whether a subspace-aware transport decay can recover late-chain plasticity without sacrificing early retention.

## 2. Historical Evidence

- **R115** (`round115_peak_deficit_is_the_whole_gap.json`): peak deficit analysis on P0/200ep with 3 paired seeds. A_last headroom +1.58 vs official and +4.21 vs aligned control. Tasks 6-9 are the binding constraint.
- **R122** (`round122_per_task_gap.json`): per-task localization showing tasks 6-9 are 1.0-3.9 pp worse than baseline; F margin is 4.7x reference, so trading forgetting margin for late-task accuracy is acceptable.
- **R123** (`round123_transport_is_the_late_chain_cost.json`): additive decomposition proving transport causes the late-chain deficit, not distillation weight. C31 design with `g(f) = 1 - f^3` shape.
- **C031**: raw class fraction decay failed. Raw count is a poor proxy for discriminative subspace occupancy.
- **C038**: target-residual augmentation failed P3 coverage 15/20 with thin F margin (+0.10). Mechanism was active but insufficient.
- **C039**: trace-normalized C_slow transport failed P0 coverage 7/10 with covariance scale growth. Mixed-frame drift not resolved.
- **C015**: strongest recent parent; 10ep pass but 30ep coverage collapse (5/10 P0, 13/20 P3). APG support calibration was active but didn't prevent transport covariance accumulation.
- **C008**: raw-displacement APG gate passed 10ep/30ep but failed 200ep with A_last/A_inc collapse. Monotone release too aggressive.

## 3. Scientific Hypothesis

The late-chain plasticity deficit is caused by transport operations acting on directions that are not yet discriminatively occupied by old classes. Raw class fraction `n_old/(n_old+n_new)` overestimates the occupied subspace early (when classes are few and scattered) and underestimates it late (when classes densely fill the discriminative manifold). A decay function based on the *effective rank* of the old-class between-class scatter — specifically, the participation ratio of the top-k eigenvalues — provides a more accurate measure of when transport starts interfering with new-task learning. By decaying transport strength only on directions where old-class discriminative structure is actually established, we preserve early retention while recovering late plasticity.

## 4. Mathematical Formulation

Let `M = [mu_1, ..., mu_C]` be stored old-class means, centered: `Mc = M - mean(M)`. Between-class scatter: `Sb = Mc^T @ Mc / (C-1)`. Eigenvalues: `lambda_1 >= ... >= lambda_S >= 0`.

Define effective discriminative rank at coverage threshold `theta`:
```
r_eff(theta) = min { r : sum_{i=1..r} lambda_i / sum_{j=1..S} lambda_j >= theta }
```

Normalized occupancy: `f_eff = r_eff(theta) / S` where `S = 64` is feature dimension.

Transport decay function (smooth, bounded, zero at f=0):
```
g(f_eff) = 1 - f_eff^p   with p = 3 (cubic, matching C31's shape but on effective rank)
```

Effective APG blend:
```
b_eff = b_base * g(f_eff)
P_eff = (1 - b_eff) * I + b_eff * P_APG
```

Key difference from C31: `f_eff` measures discriminative subspace occupancy, not raw class count. Early tasks with few classes have low `r_eff` even if `n_old` is moderate; late tasks with many classes have high `r_eff` but the marginal increase slows as new classes add redundant directions.

## 5. Algorithm Specification

1. At each task boundary, compute `Sb` from stored old-class means (detached, no gradient).
2. Compute eigenvalues of `Sb` in float64 for numerical stability.
3. Determine `r_eff(theta=0.90)`: smallest r covering 90% of trace(Sb).
4. Compute `f_eff = r_eff / S`.
5. Compute `g = 1 - f_eff^3`.
6. Scale APG blend: `b_eff = apg_blend * g`.
7. Construct `P_eff = (1 - b_eff) I + b_eff P_APG` and use for feature routing.
8. Emit telemetry record via `_apg_emit` (event=`c040_transport_decay`) with fields `r_eff`, `f_eff`, `g`, `b_eff`, eigenvalue spectrum summary. NOTE: these are per-record fields written into `diag/apg_s{seed}.jsonl` (counted under the existing `apg` line count by the harness `diag_counts`); they are NOT new `diag_counts` keys, and the harness only exposes the fixed keys {apg, lebt, pgq, pgq_eval}.

## 6. H6 Integration

**Modified files:**
- `src/approach/bicyc_lebt_apg.py`: `_current_operator()` method to compute effective rank and scale blend.

**New functions:**
- `_compute_effective_rank(means, theta=0.90)` -> int: eigenvalue analysis of between-class scatter.
- `_transport_decay_from_rank(r_eff, S)` -> float: cubic decay on normalized rank.

**Integration points:**
- Called in `_current_operator()` before constructing `P_eff`.
- Uses `self.means` (stored old-class means) which is already maintained by LEBT.
- No changes to adapter training, loss computation, or evaluation path.

## 7. Tensor Contract

- `means`: `[C, S]` float32, detached, on device. Stored old-class means.
- `Sb`: `[S, S]` float64, computed on CPU for numerical stability.
- `eigenvalues`: `[S]` float64, sorted descending.
- `r_eff`: scalar int, `1 <= r_eff <= min(C-1, S)`.
- `f_eff`: scalar float in `[0, 1]`.
- `g`: scalar float in `[0, 1]`.
- `P_eff`: `[S, S]` float32, on device, used for gradient routing.

## 8. Pseudocode

See `C040_research_pseudocode.md` for complete statement-level pseudocode.

Module: `src/approach/bicyc_lebt_apg.py`
- `_current_operator()` -> np.ndarray
- `_compute_effective_rank(self, means, theta=0.90)` -> int
- `_transport_decay_from_rank(self, r_eff, S)` -> float

## 9. State Lifecycle

No new persistent state. All quantities computed on-the-fly at each task boundary from `self.means` which is maintained by the existing LEBT controller. Eigenvalue decomposition is stateless and deterministic given the means.

## 10. Invariants

- Legacy mode (`GLIA_H6_VARIANT=legacy`): bit-identical behavior; new code path only active for H6-AR.
- APG base modes (`plastic`, `all`, `off`): unchanged; decay applies only to blend factor.
- Adapter training loop: unchanged; `_current_operator()` is called after training.
- Evaluation path: unchanged; transport decay affects only training-time gradient routing.
- C015's support prior installation: unchanged; decay applies to the APG operator, not support weights.

## 11. Numerical Constraints

- Eigenvalue computation in float64 on CPU to avoid GPU numerical issues.
- `Sb` symmetrized: `0.5 * (Sb + Sb.T)` before eigendecomposition.
- Eigenvalues clamped to non-negative: `lambda_i = max(lambda_i, 0)`.
- `r_eff` bounded: `1 <= r_eff <= min(C-1, S)`; when `C < 2`, return `r_eff = 1`.
- `g` clamped to `[0, 1]`; when `f_eff = 0`, `g = 1` (no decay).
- When `C < 2` or `means` is empty, skip decay (return identity blend).

## 12. Verification Contract

**Unit tests** (local, no GPU):
- `test_effective_rank_computation`: synthetic means with known eigenvalue spectrum; verify r_eff matches expected.
- `test_transport_decay_shape`: verify `g(f)` is monotonically decreasing, `g(0)=1`, `g(1)=0`, cubic shape.
- `test_blend_scaling`: verify `b_eff = b_base * g` and `P_eff` construction.
- `test_edge_cases`: empty means, single class, all classes identical.

**Integration tests** (server, CPU):
- `test_c040_operator_activation`: verify `_current_operator` returns different P_eff at different task boundaries as class count grows.
- `test_c040_bit_identity_legacy`: verify legacy mode produces identical operators to base.

**Smoke test** (server, GPU):
- Run 10ep on P0 with C040 variant; verify training completes without error and the `diag/apg_s{seed}.jsonl` records with `event="c040_transport_decay"` show varying `r_eff` across boundaries.

**Mechanism evidence contract** (harness constraint, `tools/autoresearch` protected):
- The prepromotion guard reads the candidate card's `H6_MECHANISM_EVIDENCE` block and checks each `activation_counts` key against the fixed `diag_counts` keys {apg, lebt, pgq, pgq_eval} (line counts of `diag/<name>_s<seed>.jsonl`). Candidate-specific names (e.g. `c040_*`) are NOT valid `activation_counts` entries — they never appear in `diag_counts` and would fail the check unconditionally.
- C040 therefore declares `activation_counts = ["apg", "pgq"]` (both nonzero in C039's baseline bundle: P0 apg=348/pgq=19; P3 apg=698/pgq=39) and `effect_counters = {}`.
- Mechanism activation is additionally evidenced by the `c040_transport_decay` event records inside `diag/apg_s{seed}.jsonl`: if `_current_operator` decay never executes, those records are absent (apg line-count parity with C015/C039 baseline plus record inspection distinguishes "wired but never fired" from "active"). The scientific activation evidence is the per-record `r_eff`/`f_eff`/`g`/`b_eff` fields, post-processed offline from the retained JSONL.

## 13. Failure Conditions

**Engineering errors** (outer worker fixes):
- Shape mismatches in eigenvalue computation.
- Device/dtype mismatches between CPU eigen decomposition and GPU tensors.
- Incorrect eigenvalue sorting or cumulative sum.

**Scientific design errors** (escalate to research scientist):
- `r_eff` does not increase with class count (eigenvalue spectrum degenerate).
- Transport decay too aggressive: early retention lost.
- Transport decay too weak: late plasticity not recovered.
- Eigenvalue spectrum dominated by noise directions rather than discriminative ones.

## 14. Falsification Criteria

- **Primary**: On P0/200ep, tasks 6-9 accuracy delta does not improve (still negative) while F_last margin shrinks.
- **Secondary**: `r_eff` saturates early (before task 5) and does not distinguish early vs late chain.
- **Long-horizon**: At 30ep, P0 coverage drops below 8/10 or P3 below 16/20 with transport decay active.
- **Mechanism**: Eigenvalue spectrum of `Sb` shows no meaningful structure (all eigenvalues nearly equal), indicating discriminative subspace is not well-defined.

## 15. Expected Mechanism

The intervention targets the transport strength decay point. By measuring discriminative subspace occupancy via effective rank rather than raw class count, the decay activates more precisely when old classes actually fill the feature space's discriminative dimensions. Early in the chain, `r_eff` is small (classes are few and scattered), so `g` stays near 1 and transport preserves retention. Late in the chain, `r_eff` grows but at a rate determined by actual discriminative structure, not just class count. This should recover late-chain plasticity (tasks 6-9 on P0) while maintaining the early retention advantage (tasks 0-5), improving both A_last and A_inc without catastrophic F_last degradation.

<!-- WORKER_CARD_BODY_BEGIN -->
# C040: Discriminative-Subspace-Aware Transport Decay

## Scientific Hypothesis
Transport decay based on effective discriminative rank, not raw class count, recovers late-chain plasticity without sacrificing early retention. The effective rank of between-class scatter measures actual subspace occupancy; cubic decay on this normalized rank provides a protocol-generic, scale-free transport modulation.

## Failure Model & Historical Evidence
R115/R122/R123 established that late-chain (tasks 6-9) accuracy deficit is caused by transport strength, not distillation weight. C31's raw class fraction decay failed because raw count poorly proxies discriminative subspace. C038/C039 failed on coverage with active but insufficient mechanisms. C015's APG calibration was active but didn't prevent transport covariance accumulation. The binding constraint is the mismatch between transport strength and actual discriminative subspace occupancy.

## Mechanism & Mathematical Design
Compute effective rank `r_eff(theta=0.90)` from eigenvalues of between-class scatter `Sb`. Decay transport blend by `g = 1 - (r_eff/S)^3`. Scale APG operator: `P_eff = (1 - b*g) I + b*g P_APG`. Eigenvalue analysis in float64 on CPU for stability. No new persistent state; computed on-the-fly from stored means.

## Causal Path & Non-redundancy
Single-factor change: only the transport decay function changes. APG support priors, adapter training, loss terms, and evaluation are untouched. The mechanism is complementary to C015's support calibration (which addresses direction weighting, not overall strength) and distinct from C031's raw count decay.

## Difference from Historical Failures
C031 used raw `n_old/(n_old+n_new)` which conflates class count with subspace occupancy. C040 uses effective rank of `Sb` eigenvalues, which measures actual discriminative structure. C008's raw displacement gate was monotone and aggressive; C040's rank-based decay is bounded and structure-aware.

## Falsifiable Predictions
- P0/200ep tasks 6-9 accuracy delta improves by >= 1.0 pp vs C015 parent.
- F_last margin shrinks but stays positive (not catastrophic).
- `r_eff` increases monotonically with task index but with decreasing marginal rate.
- At 30ep, P0 coverage >= 8/10 and P3 >= 16/20 maintained.

## Verification Plan
Unit tests for eigenvalue computation, decay shape, and blend scaling. Integration test for operator activation across boundaries. 10ep smoke test on P0. Canonical 10ep/30ep/200ep gates via Controller.
<!-- WORKER_CARD_BODY_END -->
