# C035 Research Specification — Neutral-Birth Reactivation-Ca Readout

## 1. Research Question

Can H6 recover per-task terminal coverage by repairing a verified, readout-local state defect rather than adding another transport or gradient intervention? The concrete defect is that `class_ca_states` is allocated as an all-zero buffer but has no production writer, while LEBT's primary readout multiplies each raw Mahalanobis distance by a Ca-dependent factor. Consequently, the existing Ca factor is identically one and the advertised consolidation-sensitive readout is inactive.

The research question is whether the native per-class pattern-completion signal, already implemented as `_reactivation`, can drive this buffer without creating a systematic old-versus-new prior. The proposed answer combines measured old-class reactivation with a neutral median prior at class birth. The desired outcome is broader terminal retention on both P0 and P3 while preserving the successful C015 training, transport, and acquisition paths, including at 30ep and 200ep.

## 2. Historical Evidence

Evidence identifiers below resolve to `C035_research_evidence.md`.

- **[E02–E03] Observed C034 outcome.** C034 retained six positive 10ep aggregate deltas but reached only P0 7/10 and P3 13/20 coverage. Relative to C015, it lost 0.13/0.37 A_last delta on P0/P3, 0.048258/0.053627 A_inc delta, and 0.02/0.47 d_F_last delta. Its newest P3 terminal delta was -3.0 against B0. These facts reject sufficiency of the deployed C034 TCP-APG candidate for preserving C015 coverage; they do not reject every possible conflict projection.
- **[E02] Activation limitation.** C034's immutable diagnostics contain only generic `apg/lebt/pgq/pgq_eval` counts. Its intended per-sample projection magnitude is therefore unverified, so the failure must not be attributed confidently to the mathematical projection itself.
- **[E04] Parent and horizon facts.** C015 passed 10ep at 8/10 and 16/20 but failed 30ep with P0 d_F_last=-0.43, P0 5/10, and P3 13/20. Thus a new readout mechanism must have a trajectory-level prediction, not merely a 10ep target.
- **[E05–E08] Current-source facts.** The C015-identical worktree allocates `class_ca_states` to zeros, contains no production assignment to it, and computes `gate=1` whenever all entries are equal. `_reactivation` already defines per-class pattern completion as positive cosine similarity between current features and stored old means. `_evaluate_raw_gate` is the real consumer of the Ca buffer.
- **[E09–E10] Evaluation and governance facts.** `main_incremental` calls `Appr.eval` for every stage/task cell and the Controller computes canonical metrics from the resulting matrix. All strict thresholds and seed restrictions remain unchanged.

**Mechanism inference, not observed fact:** class-independent recency/prototype errors may be partially correctable by a small, bounded per-class readout calibration. The C034 matrix motivates avoiding an unconditional old-class bonus; this directly motivates the neutral-birth prior rather than a hop/age-based protection rule.

## 3. Scientific Hypothesis

**Core hypothesis:** If each old class's Ca value is recomputed from its measured pattern-completion strength under the current representation, and every newborn class receives the lower median of existing Ca values as an uninformative prior, then the pre-existing bounded Ca readout will preferentially protect classes with strong current support without systematically penalizing the newest task. This should improve terminal task coverage and forgetting while leaving acquisition, Gaussian transport, LEBT routing, and APG gradients unchanged.

This is a new source-grounded mechanism, not a retuning of C034 or C008–C024:

1. C034 changed per-sample backbone gradients; C035 changes no gradient and no loss.
2. C015/C014 changed APG support weights; C035 leaves that operator untouched.
3. Prior covariance, basis, A-map, and QMC candidates changed transport estimation or objectives; C035 changes only the state consumed by the already deployed Ca readout.
4. The design does not use class age, task index, protocol identity, future accuracy, replay, or a new tunable strength. It reuses the native `_reactivation` statistic and frozen `GLIA_ASG_PROT=0.08` default.

The key uncertainty is scientific rather than implementational: high reactivation is a plausible support signal, but it is not guaranteed to identify classes whose readout deserves a competitive advantage. Formal results must test that causal link.

## 4. Mathematical Formulation

Let `S=64`, and let a routed adaptation boundary have `C` old classes, current-task batches `b=1,...,M`, and batch size `B_b`. The stored pre-transport mean for class `c` is `mu_c in R^S`; current-model features are `z_{b,i} in R^S`. Both are detached.

### 4.1 Native reactivation statistic

For each batch and old class, use the existing pattern-completion definition:

```
r_{b,c} = max_{1 <= i <= B_b} max(0, <z_{b,i},mu_c> /
             (max(||z_{b,i}||_2,eps) * max(||mu_c||_2,eps))).
```

PyTorch `normalize(..., p=2, dim=1)` supplies the zero-safe denominator semantics. The old-class Ca estimate is the equally weighted mean over all adaptation batches and epochs:

```
R_c = (1/M) * sum_b r_{b,c},       0 <= R_c <= 1.
```

A batch maximum measures whether at least one current pattern reactivates the old engram; averaging over batches prevents a single batch from determining the state. No EMA or hop accumulator is introduced, so the estimate cannot drift merely through repeated multiplication.

### 4.2 Neutral class-birth rule

After new prototypes are appended, let `n_old=n_seen-n_new`. If `n_old>0`, define

```
R_birth = torch.median(R_0,...,R_{n_old-1})
```

where `torch.median` deliberately means the **lower median** for an even population. Assign `R_c=R_birth` to every new class. At task 0 (`n_old=0`), assign zero to every class. This is an empirical-Bayes neutral prior: absent reactivation evidence for a new class, it receives the population's typical support rather than the minimum (an anti-new bias) or maximum (a pro-new bias).

Because the lower median lies inside the old range, appending new classes cannot change the existing Ca minimum or maximum. All newborn classes receive the same value, so their within-current-task TAw ranking is unchanged at birth.

### 4.3 Existing bounded readout

For the current set of `n_seen` classes, the unmodified `ca_protect_gate` computes

```
u_c = (R_c-R_min)/(R_max-R_min)  if R_max-R_min > 1e-8, else 0
 g_c = clamp(1-beta*u_c, 0.5, 1.0),   beta=0.08.
```

Thus `g_c in [0.92,1.0]` under the frozen strength. For raw Mahalanobis distance

```
d_c(z) = (z-mu_c)^T P_c (z-mu_c),  P_c = covs_inverted[c],
```

the existing primary score is `s_c(z)=-g_c*d_c(z)`. Relative to the inert parent (`g_c=1`), class `c` receives score advantage

```
Delta_c(z) = s_c^C035(z)-s_c^parent(z) = (1-g_c)d_c(z) >= 0.
```

Strongly reactivated classes therefore receive a bounded advantage of at most `0.08*d_c(z)`; the least reactivated class receives none. This is not an unconditional old-class advantage because newborn and old classes share the same distribution and birth prior.

### 4.4 Stability and boundary properties

- **Identity at degeneracy:** if all Ca values are equal, all `u_c=0`, all `g_c=1`, and C035 is exactly the parent readout.
- **Birth-range invariance:** median birth assignment preserves old `R_min/R_max`; it cannot rescale existing classes merely because more classes arrived.
- **Current-task TAw invariance at birth:** multiplying all current-task class distances by one common positive gate cannot change their argmin.
- **No cumulative contraction:** every routed boundary recomputes old Ca from current measurements; there is no product of gates across tasks.
- **Complexity:** reactivation costs `O(sum_b B_b*C*S)` multiply-adds and `O(B_b*C+C*S)` temporary memory. It uses only current batches and stored means.

## 5. Algorithm Specification

1. **Construction.** Add `use_reactivation_ca_readout=False` to the H6 invariant configuration and enable it only for `H6-AR`. Legacy, QMC-GC, and other candidates retain zero Ca and parent behavior.
2. **Routed adaptation start.** Clone the pre-transport old means exactly as the parent does. Initialize a temporary float64 sum of shape `[n_old]` and an integer batch count. Do not modify the persistent Ca buffer yet.
3. **Each adaptation batch.** After `z_new` and `z_old` are produced under `no_grad`, compute `_reactivation(z_new,old_means)`. Accumulate the detached per-class vector and increment the count. This read is downstream of the forward pass and cannot affect gradients, RNG, BatchNorm, or optimizer state.
4. **Routed adaptation finish.** Require a positive count when `n_old>0`; divide the sum by the count, validate finiteness and `[0,1]` bounds, then write all old Ca entries in one operation. Mark the buffer ready for exactly `n_old` classes. On error, leave the previous persistent buffer untouched and fail closed.
5. **Prototype creation.** Immediately after the inherited `create_distributions` appends new means/covariances, assign the lower-median birth prior to all new entries. At an active routed boundary, require readiness for the old population to prevent a silent inert dispatch.
6. **Evaluation.** Keep `_evaluate_raw_gate`, covariance inversion, beta, and score arithmetic unchanged. The existing readout now consumes non-degenerate Ca where supported by data. `pgq_state.telemetry_scores` automatically mirrors the same state.
7. **Diagnostics.** At every prototype-creation boundary compute Ca/gate summaries. Append a separate `c035_reactivation_ca` JSONL record to `lebt_s<seed>.jsonl` only when at least one class has a non-unit gate. Therefore the immutable generic `lebt` line count is `T+B_nonunit` rather than the parent's `T`, providing at least aggregate evidence of non-unit activation without editing protected tooling.

No step runs during official B0. No step adds a training objective or changes an optimizer update.

## 6. H6 Integration

### Source modules to modify

1. **`src/approach/h6_invariant_ops.py`**
   - Append `use_reactivation_ca_readout: bool = False` to `H6InvariantConfig`; preserve all existing defaults and positional layout.
2. **`src/approach/glia61/config.py`**
   - Set `use_reactivation_ca_readout=True` only in the existing `H6-AR` entry. Do not register a new variant and do not change the clean-foundation identity.
3. **`src/approach/bicyc_lebt.py`**
   - Add small helpers on `Appr` for enablement, accumulation, finalization, birth assignment, and diagnostics.
   - Hook accumulation/finalization into `_adapt_routed` around its existing `z_new/old_means` data path.
   - Hook neutral birth assignment into `create_distributions` immediately after the inherited prototype append.
   - Keep `_reactivation`, `ca_protect_gate`, and `_evaluate_raw_gate` formulas unchanged.

### Real call chain and consumers

`fsccl74/run_h6_reset.py` selects `bicyc_lebt_apg.Appr`; its MRO reaches `bicyc_lebt.Appr._adapt_routed` and `create_distributions`. `train_loop` performs backbone training, old-Gaussian adaptation, new prototype creation, then covariance inversion. `main_incremental` subsequently calls `eval`, which reaches `_evaluate_raw_gate` when LEBT is active. `pgq_state.telemetry_scores` reads the same buffer for evaluation telemetry.

### Diagnostics and retention contract

Emit these finite fields in the candidate JSONL record: `c035_reactivation_ca_old_updates`, `_batches`, `_birth_assignments`, `_birth_prior`, `_mean`, `_std`, `_min`, `_max`, `_span`, `_nonunit_classes`, `_gate_min`, `_gate_max`, `_gate_mean`, and `_ready`. The record also carries `event="c035_reactivation_ca"` and the existing task number for logging only.

Protected `remote_runner.py` retains only the four generic counters, so do **not** declare a fictitious `c035` key in `diag_counts`. `activation_counts` uses the real generic counters. The extra LEBT JSONL line per non-unit boundary makes `lebt>T` an auditable activation expectation. Raw candidate fields depend on run-directory JSONL retention, a known evidence limitation documented in Section 14.

No runner change is required: `GLIA_DIAG_PATH` already targets `lebt_s<seed>.jsonl`.

## 7. Tensor Contract

- `z_new`: `[B,S]`, current-model feature tensor on the approach device; detached by the existing adaptation `no_grad` block. `B>0`, `S=64`.
- `old_means`: `[C,S]`, detached clone of pre-transport means, same device and floating dtype as the model state; `C=n_old>0` on a routed boundary.
- `_reactivation` output: `[C]`, detached floating tensor on the same device, values in `[0,1]` for finite inputs.
- Temporary Ca sum: `[C]`, float64 on the old-mean device; batch count is a Python integer. Final values are cast to `class_ca_states.dtype` before writing.
- `class_ca_states`: existing `[100]` floating buffer on `self.device`; only slices `[:C]` and `[n_old:n_seen]` are written. It never requires gradients.
- `covs_inverted`: existing `[n_seen,S,S]` precision tensors; not modified.
- `dists`: `[B,n_seen]`, non-negative raw Mahalanobis distances; `gate`: broadcastable `[1,n_seen]`; scores remain `[B,n_seen]` on the same device/dtype.

All calculations are deterministic given model state and data order. No NumPy conversion, CPU transfer, new random draw, gradient graph, or cross-device operation is needed. Candidate-enabled non-finite reactivation or Ca values raise an error instead of silently reverting to an inert readout.

## 8. Pseudocode

The authoritative statement-level implementation pseudocode is **`C035_research_pseudocode.md`** in this directory. It defines exact local variables, call placement, writes, error behavior, diagnostics, and return/side-effect contracts.

Method signature summary:

```text
_c035_ca_enabled(self) -> bool
_c035_begin_reactivation(self, n_old: int) -> None
_c035_accumulate_reactivation(self, z_new: Tensor, old_means: Tensor) -> None
_c035_finish_reactivation(self) -> None
_c035_assign_birth_ca(self, n_seen: int, n_new: int) -> None
_c035_ca_diagnostics(self, n_seen: int, n_new: int) -> dict
_c035_emit_ca_diagnostics(self, t: int, n_seen: int, n_new: int) -> None
```

Integration order is `_adapt_routed(begin -> accumulate per batch -> finish)`, followed by `create_distributions(assign -> diagnostics)`, followed by the unchanged `_evaluate_raw_gate` consumer.

## 9. State Lifecycle

- **Existing persistent state:** `class_ca_states` is created once as zeros at approach construction. C035 introduces no second persistent memory object.
- **Temporary boundary state:** `_c035_ca_sum`, `_c035_ca_batches`, and `_c035_ca_ready_n_old` are initialized at each routed adaptation. The sum/count are working temporaries and are never read by evaluation.
- **Old-class update:** occurs once, atomically after all routed adaptation batches. Reactivation is measured against that boundary's pre-transport old means. The next routed boundary recomputes rather than multiplies or accumulates the old estimate.
- **Birth update:** occurs once after new prototypes are appended. Existing entries are not rewritten at birth; only the new slice receives the lower median.
- **Pre-onset behavior:** before LEBT's existing routed path is active, official evaluation does not consume Ca. Entries remain zero until measured; newborn slices receive the median of the existing population (zero in the registered run).
- **Reset/cleanup:** temporary accumulators are replaced at the next routed boundary. The persistent buffer is not reset at task boundaries because it is the intended readout state.
- **Checkpointing:** the registered runner has IUSM disabled and keeps approach state in memory. No new resume format is introduced. Existing snapshots (`r359_state` and LEBT freeze hashes) already include `class_ca_states`; any future checkpoint support must serialize that same buffer and readiness consistently rather than silently resetting it.

## 10. Invariants

1. With `use_reactivation_ca_readout=False`, no helper is called from production hooks and behavior is numerically identical to the C015 parent, including an all-zero Ca buffer.
2. Only `H6-AR` enables the mechanism. B0, legacy, QMC-GC, and other variant configurations remain unchanged.
3. Backbone/classifier/adapter/distiller gradients, optimizer state, loss values, clipping, and parameter updates are unchanged. Reactivation uses detached tensors and no RNG.
4. QMC-GC design and state, `means`, `covs`, `covs_raw`, covariance inversion, A-map fitting, LEBT bases/masks, APG K/support/P_old, and bidirectional losses are unchanged.
5. `ca_protect_gate`, frozen beta, raw Mahalanobis distances, official canonical metric code, data, protocols, budgets, seeds, and Gate rules are unchanged.
6. Degenerate Ca implies exact parent scores. Equal Ca for a current task implies identical within-task TAw argmin at its birth stage.
7. Median birth assignment cannot change the pre-existing Ca range or any existing entry.
8. The mechanism must not use task position as a control signal. Task numbers appear only in diagnostic records.

## 11. Numerical Constraints

- Use float64 only for the running sum to limit long-budget accumulation error; use native model dtype elsewhere. Expected unit-test tolerance is `atol=rtol=1e-6` for float32 and `1e-10` for pure float64 formulas.
- Normalize exactly through the existing `_reactivation`; zero vectors produce zero cosine rather than NaN. Clamp similarities to `[0,1]` only through the existing `clamp_min(0)` semantics and validate the upper bound with a `1e-6` tolerance.
- Require finite `z_new`, `old_means`, reactivation, finalized Ca, and diagnostic scalars. Candidate-enabled violations raise `FloatingPointError` before persistent state is committed.
- Require `M>0` for a routed old-class update. Empty old populations skip finalization legally; task 0 assigns zero at birth.
- Preserve the existing `1e-8` Ca-span threshold and `[0.5,1.0]` clamp. With frozen beta, assert gates lie in `[0.92,1.0]` within floating tolerance.
- Do not silently catch an enabled-path failure and continue with zeros. Such a fallback would make the scientific mechanism untestable.

## 12. Verification Contract

The Research Engineer should create focused tests (suggested file `tests/test_h6_c035_reactivation_ca.py`) and run them in the prescribed server environment against the exact candidate overlay. No formal training is implied by these tests.

1. **`test_c035_reactivation_matches_native_pattern_completion`** — Use small orthogonal mean/feature fixtures, including a negative cosine and a zero vector. Assert per-batch maxima and the multi-batch mean by hand, `atol=1e-6`; assert detached output and `[0,1]` bounds.
2. **`test_c035_finish_is_atomic_and_ready`** — Accumulate known vectors, finalize, and assert old slices equal the arithmetic mean, previous state is unchanged on non-finite input or zero batches, and readiness equals `n_old` only after a valid write.
3. **`test_c035_neutral_birth_lower_median`** — For odd and even old populations, assert exact `torch.median` semantics, correct new-slice assignment, unchanged old entries, and preservation of `min/max`. At `n_old=0`, assert all-zero birth state.
4. **`test_c035_gate_exact_values_and_degeneracy`** — For Ca `[0,0.5,1]`, assert gates `[1,0.96,0.92]` and scores `-d*g`, `atol=1e-6`. For all-zero and all-equal Ca, assert exact unit gates and parent score equality.
5. **`test_c035_birth_preserves_current_taw_argmin`** — Construct current-task-only distances whose newborn classes share the median gate. Assert identical TAw predictions to the parent while cross-class TAG scores may differ.
6. **`test_c035_config_only_h6_ar`** — Assert the default, QMC-GC, and legacy configurations are disabled and H6-AR is enabled; assert pre-existing C015 fields are unchanged.
7. **`test_c035_routed_lifecycle_rejects_empty_activation`** — An enabled routed boundary with old classes and zero batches must raise; a valid boundary must produce one old update per old class and a ready marker. This distinguishes implementation failure from legitimate degeneracy.
8. **`test_c035_disabled_path_has_parent_parity`** — With the flag false, run small parent-versus-candidate fixtures and assert identical outputs, gradients, state, and no candidate JSONL record.
9. **`test_c035_diagnostics_and_line_contract`** — Assert all diagnostic fields are finite, gate summaries match direct calculation, no extra record is emitted for unit gates, and exactly one extra LEBT record is emitted for a non-unit boundary.
10. **`test_c035_telemetry_readout_mirror`** — For a fixed feature/mean/precision/Ca fixture, assert `pgq_state.telemetry_scores` uses the same `-d*g` scores as the primary LEBT path.
11. **Server integration smoke (Engineer-owned)** — On a tiny synthetic approach fixture, verify the real MRO calls begin/accumulate/finish/birth in order and no gradient is produced through Ca. CPU is sufficient; no training experiment.

For Controller experiments, require candidate-specific JSONL inspection where run directories persist: positive old-update counts at every eligible routed boundary, finite non-degenerate Ca on at least one boundary, and `lebt = T+B_nonunit` in immutable `diag_counts`. If Ca is degenerate everywhere, label the mechanism **untested**, not effective or falsified.

## 13. Failure Conditions

### Engineering errors (A — Engineer fixes without scientific escalation)

- Shape/device/dtype mismatch, incorrect lower-median slice, wrong sum/count placement, accidental gradients or RNG use, readiness not set, enabled-path errors swallowed, or false-flag parent-parity failure.
- Gate values differing from the frozen formula, new classes receiving different birth values, old entries changing during birth assignment, or diagnostics disagreeing with actual state.
- `lebt==T` despite a unit test proving non-unit gates and a required extra record, or non-finite/missing diagnostic fields.
- Tests failing any explicit formula or invariant in Section 12.

### Scientific design issues (B — resume the Research Scientist)

- Real eligible boundaries produce constant Ca everywhere despite valid implementation; the intended mechanism is then untested and needs a different signal, not a lowered threshold.
- Non-unit gates are active but the advantage consistently harms the most strongly reactivated classes or produces a systematic newest-task penalty, contradicting the support/neutrality rationale.
- The neutral prior is empirically indistinguishable from an old/new bias in diagnostics, or a key claimed property (birth-range preservation, current-task TAw invariance, bounded score advantage) is mathematically contradicted.
- Active short-horizon gains are followed by a qualitatively new long-horizon failure requiring a change to state recomputation or the readout rule.

## 14. Falsification Criteria

1. **Sufficiency falsifier:** with verified non-unit activation, C035 fails any C015-matched 10ep aggregate condition or fails P0 8/10 or P3 16/20 coverage. This falsifies sufficiency of this exact readout-state repair, not every conceivable calibration.
2. **Coverage-mechanism falsifier:** active gates do not broaden terminal retention relative to C015, especially in the older half of the task chain, while the newest P3 task repeats C034's negative terminal delta. That rejects the claim of neutral broadened protection.
3. **Long-horizon falsifier:** despite persistent non-degenerate activation, 30ep repeats C015's P0 d_F_last<=0 and coverage collapse, or 200ep shows negative two-seed mean deltas / either seed below coverage thresholds. A memoryless bounded gate that only shifts degradation to later budgets is not a successful mechanism.
4. **Plasticity falsifier:** verified activation improves F_last but drives A_inc or newest-task terminal accuracy below the matched parent/B0 pattern, reproducing the protection-only tradeoff.
5. **Activation caveat:** if all Ca values are equal on every eligible boundary, the mechanism was not exercised; this is evidence of an inert signal and not a scientific falsification of Ca calibration generally.

**Evidence limitation:** current protected evidence synchronization retains generic counts but not raw candidate JSONL. The extra-line contract supplies a coarse non-unit activation check; per-class trajectories require retained run-directory diagnostics or Controller-supplied raw artifacts. This is non-blocking for implementation but limits fine-grained postmortem attribution.

## 15. Expected Mechanism

The intended causal path is:

`current pattern completion -> per-class support estimate -> bounded class-specific distance scaling -> less recency/prototype-competition error on supported classes -> broader terminal task accuracy -> improved F_last and A_last without changing acquisition gradients`.

C015's 10ep success provides a strong parent whose learning and transport mechanisms should be preserved. C035 deliberately avoids another update-level perturbation after C034 reduced all six parent deltas and coverage. It targets only a verified inactive readout degree of freedom. P0 should retain at least C015's 8/10 coverage with positive aggregates; P3 has more recovery headroom and should move toward or beyond 16/20 without repeating C034's newest-task loss.

For long horizons, recomputation rather than multiplicative state updates should prevent cumulative Ca drift. The concrete prediction is a non-degenerate Ca/gate trajectory whose oldest-half terminal deltas improve without a newest-only tradeoff at 30ep and 200ep. The main risk is that reactivation measures feature similarity rather than true class reliability; bounded 8% scaling limits harm but cannot guarantee benefit. Formal Controller results, per-task matrices, and activation diagnostics must decide the hypothesis.

<!-- WORKER_CARD_BODY_BEGIN -->
# C035: Neutral-birth reactivation activates H6's dormant Ca readout

## Scientific hypothesis

H6 already evaluates LEBT with a Ca-weighted raw Mahalanobis readout, but its per-class Ca buffer is initialized to zero and never written in production. C035 tests whether measuring the native per-class pattern-completion signal and assigning a neutral lower-median prior to newborn classes can activate this readout without biasing against the newest task. The mechanism should improve terminal coverage while preserving C015's training, QMC-GC transport, LEBT routing, and APG gradients.

## Failure model and historical evidence

C034 kept all six 10ep aggregate deltas positive but coverage fell to P0 7/10 and P3 13/20; all six deltas also decreased relative to C015, and P3's newest terminal delta was -3.0 against B0. Its bundle lacks candidate-specific projection counters, so the precise TCP-APG activation is unknown and the failure does not reject every conflict projection. C015 itself passed 10ep at 8/10 and 16/20 but failed 30ep with P0 d_F_last=-0.43, P0 5/10, and P3 13/20. These results require both a non-gradient mechanism and a long-horizon test.

The new source fact is direct: `class_ca_states` has no production writer, `ca_protect_gate` is therefore exactly one, and `_reactivation` already supplies a detached per-class cosine pattern-completion statistic on the adaptation path.

## Mechanism and mathematical design

For old class `c`, batch `b`, current features `z_{b,i}`, and pre-transport mean `mu_c`, compute the existing statistic

`r_{b,c}=max_i max(0,cos(z_{b,i},mu_c))`, then `R_c=mean_b(r_{b,c})` over every routed adaptation batch. Write `R_c` atomically to `class_ca_states[c]` after adaptation. At prototype birth, assign every new class `torch.median(R_old)` (the lower median for even populations), or zero when no old population exists.

The unmodified readout computes `u_c=(R_c-R_min)/(R_max-R_min)` when the span exceeds `1e-8`, `g_c=clamp(1-0.08*u_c,0.5,1)`, and `score_c=-g_c*d_c`. Thus supported classes receive the bounded advantage `(1-g_c)d_c`, with `g_c in [0.92,1]`. Degenerate Ca is exactly the parent. Median birth preserves the old Ca range, and equal newborn Ca leaves current-task TAw rankings unchanged at birth.

## Causal path, non-redundancy, and difference from failed candidates

The path is `measured support -> bounded readout calibration -> reduced cross-class competition error -> broader terminal retention`. C035 changes no loss, gradient, optimizer, A-map, Gaussian moment, LEBT basis, or APG operator. It is therefore non-redundant with C034's per-sample gradient projection, C015's APG weight calibration, and previous transport/basis/covariance candidates. Unlike age- or exposure-based protection, it has no task-position signal and no unconditional old-class bonus.

## Falsifiable predictions

- P0 should retain at least C015's 8/10 coverage and all positive aggregate deltas; P3 should recover toward at least 16/20 without the newest-task penalty seen in C034.
- Candidate JSONL must show positive old updates at eligible routed boundaries and non-unit gates on at least one boundary. The immutable generic `lebt` count should become `T+B_nonunit` because one extra record is written per non-unit boundary.
- At 30ep and 200ep, repeatedly recomputed Ca should remain non-degenerate without cumulative contraction; oldest-half terminal retention should improve without newest-only acquisition loss. Active gates accompanied by C015's 30ep collapse, negative 200ep mean deltas, per-seed coverage failure, or an A_inc/newest-task sacrifice falsify the mechanism. Uniform Ca everywhere means the mechanism is untested rather than validated.

## Verification plan

Unit tests must check native cosine/max/mean values, atomic ready-state updates, odd/even lower-median birth, exact gates `[1,0.96,0.92]` for Ca `[0,0.5,1]`, degenerate parent parity, unchanged newborn TAw argmin, H6-AR-only enablement, disabled-path state/gradient parity, finite diagnostics, and the extra-LEBT-line contract. A synthetic MRO smoke must verify routed begin/accumulate/finish/birth ordering and zero gradient through Ca. Controller experiments must independently evaluate all canonical metrics and per-task coverage; generic counters alone are not proof of benefit.
<!-- WORKER_CARD_BODY_END -->
