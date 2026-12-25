# C037 Research Specification — Curvature-Only A-map Optimizer Continuity

## 1. Research Question

Can H6 retain useful A-map optimization geometry across task boundaries without transporting stale update direction? The immediate question is whether a persistent diagonal second moment of adaptation gradients, combined with freshly initialized momentum at every boundary, reduces boundary-composition damage while preserving current-task plasticity on both P0 and P3.

The intervention is restricted to the post-backbone `adapt_distributions` A-map optimizer. It does not alter the joint backbone/A/D optimizer, the LEBT operators, APG, Gaussian moments, the readout, or evaluation. This isolates a genuine optimizer-state defect from C036's prediction-inert readout gauge.

## 2. Historical Evidence

The complete source and evidence index is `C037_research_evidence.md`; references below use its E-numbers.

- **Observed:** C036 passed 10ep but failed 30ep with P0 `(d_A_last, d_A_inc, d_F_last)=(+0.020,+0.268187,-0.430)`, coverage 5/10, and P3 `(+1.350,+0.345842,+0.280)`, coverage 13/20 [E01]. Its P0/P3 matrices are byte-identical to C015 at both 10ep and 30ep [E02]. Thus the deployed gauge changed zero measured predictions; it did not test whether self-distance calibration is causally binding.
- **Observed:** C015's active APG support calibration also failed the same 30ep cells. Covariance-trace growth and falling old-class SNR are associations, not proof of a unique upstream cause [E03].
- **Observed:** C005 unconditional momentum carry, C020 cosine-gated carry, and C025 support-projected carry did not meet strict coverage. C030 changed A-loss normalization and also reduced coverage [E04–E06]. These results reject those specific direction-carry and dose-normalization mechanisms, not every possible optimizer-state mechanism.
- **Observed source fact:** every adaptation call constructs a fresh SGD optimizer and scheduler; no second-moment state exists. The same A architecture is used before and after LEBT onset [E07–E08].
- **Research inference:** carrying curvature but not direction is a materially different object. It addresses relative coordinate conditioning while explicitly excluding the stale-gradient mechanism implicated by prior failures. Whether real A-map gradients are sufficiently anisotropic for this to matter is currently unmeasured and is therefore an instrumented prediction, not an established fact [E10].

## 3. Scientific Hypothesis

Persistent, bias-corrected diagonal gradient energy provides a stable, direction-free coordinate metric for successive A-map fits. Applying a bounded per-tensor-relative gain to fresh heavy-ball momentum should reduce abrupt anisotropic update changes at boundaries and improve old-task retention without transporting sign-conflicting momentum or globally suppressing learning.

The proposed gain is exactly one whenever gradient energy is uniform within a parameter tensor, and is bounded above by two. These properties distinguish it from C030's global objective rescaling and from an unbounded Adam-like update. The hypothesis is falsifiable: if non-unit gains and verified cross-boundary curvature carry are active but age-indexed terminal retention does not improve, the mechanism is not sufficient.

## 4. Mathematical Formulation

Let `b` index an adaptation boundary only for exposition; no rule reads `b`, a task ID, protocol, class age, or epoch number. For parameter tensor `i` and coordinate `j`, define:

- `p`: parameter, with the same value and initialization as the parent path;
- `g̃`: the detached data gradient **after the existing global gradient-norm clip and before weight decay**;
- `λ=5e-4`: existing optimizer weight decay;
- `g = g̃ + λp`: optimizer gradient used by the existing SGD momentum;
- `μ=0.9`: existing heavy-ball momentum;
- `ρ=0.99`: second-moment EMA decay, a protocol-independent 100-step time scale;
- `ε=1e-8`: numerical floor;
- `η`: the current learning rate produced by the unchanged per-boundary `MultiStepLR` scheduler.

Fresh momentum within each boundary follows the parent SGD recurrence:

`m_0 = 0`,   `m_k = μ m_(k-1) + g_k`,

so the first update is `m_1=g_1`, exactly as in PyTorch SGD. Momentum is never exported.

The new persistent state is the coordinate-wise second moment of the clipped data gradient:

`v_k = ρ v_(k-1) + (1-ρ) g̃_k^2`,

`n_k = n_(k-1) + 1`,   `v̂_k = v_k / (1 - ρ^(n_k))`.

`n` is a per-tensor count of active optimizer updates, used only for EMA bias correction. A `None` gradient changes neither `v` nor `n`. Both `v` and `n` cross adaptation boundaries; `m` does not.

For each tensor independently, let `r = sqrt(mean_j(v̂_j))`. Define the dimensionless gain

`q_j = 2 (r + ε) / (sqrt(v̂_j) + r + 2ε)`,

and update

`p ← p - η q ⊙ m`.

Key properties:

1. **Uniform-energy identity:** if `v̂_j=r²` for every coordinate, then every numerator and denominator is `2(r+ε)`, hence `q_j=1` exactly. The update is then exactly the parent SGD update, including weight decay and scheduler behavior.
2. **Zero-state identity:** if all `v̂_j=0`, then `r=0` and `q_j=2ε/(2ε)=1`. Zero data gradients therefore do not disable ordinary weight decay.
3. **Bounded effect:** all terms are nonnegative and the denominator is positive, so `0 < q_j ≤ 2`. High-second-moment coordinates receive `q_j<1`; low-second-moment coordinates receive `q_j>1`, but amplification cannot exceed two.
4. **Units and scale:** `sqrt(v̂)` and `r` have gradient units, so `q` is dimensionless. Per-tensor `r` preserves each tensor's own RMS update scale rather than imposing a global Adam step size.
5. **Long-horizon behavior:** the EMA is stationary under stationary second moments; `n` only removes the initial zero-state bias. The gain cannot accumulate across tasks beyond its fixed `(0,2]` range. This bounds optimizer-side amplification but does not prove improved canonical retention.

For `v̂=[1,4]`, `r=sqrt(2.5)` and `q=[1.2251482248,0.8830368809]`, illustrating relative rather than uniform scaling. Independent scalar checks confirmed the uniform identity, zero identity, bounds, anisotropic example, and first-step bias-correction identity [E11].

## 5. Algorithm Specification

1. **Run initialization:** create an empty versioned curvature-state dictionary and zero diagnostic totals. Task 0 performs no adaptation and leaves the state empty.
2. **Optimizer creation in either adaptation route:** materialize adapter parameters in their existing deterministic order. If the H6-AR-only switch is enabled, construct `CurvatureContinuitySGD` with existing `lr_adapter`, momentum, weight decay, and the saved `(v,n)` entries. Construct the usual fresh `MultiStepLR` with unchanged milestones `(30,60,90)` and gamma `0.1`. Otherwise call the parent factory unchanged.
3. **Existing training:** preserve data loading, warm start, `A_g`, all losses, autograd, and `clip_grad_norm_(adapter.parameters(),1.0)` exactly. Only `optimizer.step()` differs on the enabled path.
4. **Atomic step preflight:** collect all parameters with non-`None` gradients and verify dense, finite gradients before mutating any parameter or state. On NaN/Inf or sparse input, raise before a partial update.
5. **State/update step:** for each active tensor, update fresh momentum from `g̃+λp`; update persistent `v` from `g̃`; increment its `n`; compute `v̂`, `r`, and `q`; apply `p←p-ηq⊙m`. Accumulate detached diagnostics.
6. **Boundary finalization:** immediately after the adaptation epoch loop and before Gaussian transport, export only CPU float32 `(v,n)` entries and step counts to the long-lived approach object. Do not export momentum or scheduler state. Emit one `c037_curvature_boundary` record into the existing APG JSONL stream.
7. **Unchanged consumers:** execute the existing routed or unrouted `A_g` transport and moment writes using the updated adapter. Evaluation uses the unchanged canonical path.

## 6. H6 Integration

Planned source changes, all assigned to the outer Research Engineer:

- **New `src/approach/h6_amap_curvature.py`**
  - `relative_curvature_gain(v_hat, eps=1e-8)` implements Section 4.
  - `CurvatureContinuitySGD(torch.optim.Optimizer)` implements atomic steps, `(v,n)` import/export, fresh momentum, and detached diagnostics.
- **`src/approach/bicyc_lebt.py`**
  - Add H6-AR-gated state initialization and `_c037_amap_curvature_enabled()`.
  - Override `get_adapter_optimizer(parameters, milestones=(30,60,90))`; legacy delegates to `super()`.
  - Add `_c037_finish_amap_optimizer(optimizer, t, route)` to export state and emit diagnostics through the fused class's real `_apg_emit` method.
  - Call the finalizer after the existing training loops in `_adapt_unrouted_quadrature` (current loop near lines 768–802) and `_adapt_routed` (near lines 1323–1448), before transport.
- **`src/approach/h6_invariant_ops.py`**
  - Append default-off dataclass fields `use_amap_curvature_continuity=False`, `amap_curvature_rho=0.99`, and `amap_curvature_eps=1e-8`.
- **`src/approach/glia61/config.py`**
  - Set only `use_amap_curvature_continuity=True` in the existing `H6-AR` entry. Add no variant key, CLI option, protocol parameter, or runner branch.

Actual dispatch is `fsccl74/run_h6_reset.py -> approach=bicyc_lebt_apg -> LEBTAppr.adapt_distributions -> _adapt_unrouted_quadrature` before LEBT onset or `_adapt_routed` afterward. Both call the overridden factory. The existing `_apg_emit` is available on the fused `bicyc_lebt_apg.Appr`; absence of an emitter while the switch is enabled is a fail-closed error, not silent loss of evidence.

Required raw fields in each boundary record are: `c037_curvature_enabled`, `c037_curvature_steps`, `c037_curvature_steps_total`, `c037_curvature_loaded_tensors`, `c037_curvature_carry_events`, `c037_curvature_nonunit_elements`, `c037_curvature_nonunit_total`, `c037_curvature_q_min`, `c037_curvature_q_max`, `c037_curvature_q_mean`, `c037_curvature_log_gain_absmean`, `c037_curvature_reference_update_norm`, `c037_curvature_actual_update_norm`, `c037_curvature_update_norm_ratio`, and `c037_curvature_momentum_carried=0`. The protected harness archives only generic `apg/lebt/pgq/pgq_eval` counts, so scientific attribution additionally requires these raw fields in run logs and outer verification evidence; generic counts alone are insufficient.

No change is proposed for `src/approach/bicyc.py`, `bicyc_lebt_apg.py`, `pgq_state.py`, `fsccl74/run_h6_reset.py`, canonical metrics, or protected tools.

## 7. Tensor Contract

- The existing adapter is `Linear(64,2048) -> GELU -> Linear(2048,64)`. Parameter order is fixed as `[0.weight,0.bias,2.weight,2.bias]`, internally keyed `p0..p3` by iteration order; shapes are `[2048,64]`, `[2048]`, `[64,2048]`, `[64]`.
- `p`, `g̃`, and `m` share shape and device. The formal path uses float32 parameters and gradients. Momentum uses the parameter dtype. `v`, `v̂`, `r`, and `q` are computed in float32 on the active device; `q` is cast to momentum dtype for the update.
- `v̂` and `q` have the exact shape of their parameter tensor. `r` is a scalar per tensor. Exported `v` entries are detached CPU float32 clones with recorded shape and integer `n`.
- Sparse gradients are unsupported and fail closed. A `None` gradient leaves the corresponding parameter, momentum, `v`, and `n` unchanged.
- Optimizer stepping and all diagnostic accumulation are detached and under `torch.no_grad()`. No optimizer-state tensor ever enters a loss or an autograd graph.
- All parameters in one adapter optimizer reside on one device in the formal path. Exported state is rehydrated onto that device at the next boundary. Shape, format-version, unknown-key, non-finite, or negative-`v` mismatches raise rather than silently resetting.

## 8. Pseudocode

The authoritative statement-level implementation is **`C037_research_pseudocode.md`** in this directory. Its module map is:

1. `relative_curvature_gain(v_hat, eps=1e-8)` — pure tensor formula.
2. `CurvatureContinuitySGD.__init__(..., rho=0.99, eps=1e-8, curvature_state=None)` — validation and state rehydration.
3. `CurvatureContinuitySGD.step(closure=None)` — atomic preflight, SGD-compatible momentum, persistent second moment, bounded update, diagnostics.
4. `export_curvature_state()` and `diagnostics()` — CPU state export and boundary summaries.
5. `bicyc_lebt.Appr.get_adapter_optimizer(...)`, `_c037_finish_amap_optimizer(...)`, and the two explicit finalizer call sites — H6 integration.

The pseudocode specifies variable initialization, exact loop placement, side effects, return values, detached regions, edge cases, and diagnostic fields; the specification does not duplicate it here.

## 9. State Lifecycle

- At process start, `_h6_amap_curvature_state={"format_version":1,"entries":{}}`; diagnostic totals are zero.
- Task 0 does not invoke adaptation and creates no curvature tensors.
- Each adaptation optimizer loads the prior `(v,n)` entries. Its momentum buffers and scheduler always start fresh.
- Every active gradient updates only the optimizer's local state. After a successful loop, the finalizer replaces the approach-level snapshot with detached CPU `(v,n)` entries. If training raises, no successful-boundary export is claimed and the run remains failed rather than silently reverting to legacy.
- State lives for one continual-learning run and is shared across unrouted and routed adaptation because the A architecture and old-to-new adaptation role are unchanged. It is never shared across protocols, seeds, processes, or independent runs.
- Momentum, scheduler `last_epoch`, parameter values beyond the normal adapter warm start, and diagnostic accumulators are not carried.
- Existing QMC configuration rejects IUSM resume. Therefore this candidate adds no checkpoint/resume behavior; attempting unsupported resume must continue to fail closed. Adding serialization later would be a scientific lifecycle revision, not an incidental engineering fallback.

## 10. Invariants

- The mechanism is enabled only when `H6-AR` sets `use_amap_curvature_continuity=True`; every default and other variant is false and delegates to the exact parent optimizer factory.
- Joint `train_backbone` optimization, model/criterion/D/A parameter groups, and `get_optimizer` are untouched.
- Adapter construction, within-task warm start, data order, losses, LEBT `A_g`, APG routing, gradient clipping, learning-rate milestones/gamma, and evaluation are unchanged.
- QMC-GC cloud generation, Gaussian means/covs/covs_raw, covariance shrinkage, and canonical `acc_tag` computation are unchanged.
- No task ID, task position, protocol label, class age, future data, replay, or fixed-epoch candidate rule enters `v`, `n`, `q`, momentum, or the update. The logged task and route fields are diagnostics only.
- Uniform second moment within any tensor implies exact parent SGD arithmetic for that tensor (up to floating-point evaluation order). This is a local mathematical invariant, not a claim that the whole non-uniform candidate is bit-identical to C015.

## 11. Numerical Constraints

- Use float32 for second moments and gains; `ρ=0.99`, `ε=1e-8`. Validate `0≤ρ<1` and `ε>0` at construction.
- Compute `1-ρ**n` in Python float64 scalar arithmetic; cast the resulting scalar to the `v` dtype. Clamp no gradient or gain values beyond the formula itself.
- `q` must satisfy `0<q≤2` within float32 tolerance. The zero tensor produces exactly one, avoiding `0/0` and preserving weight decay.
- Pre-scan every active gradient for dense layout and finiteness before any mutation. Also validate imported `v` as finite and nonnegative. Any violation raises `FloatingPointError`/`RuntimeError` before a partial step.
- A non-finite computed `v̂`, `r`, `q`, or update is an error; there is no silent legacy fallback on the enabled path.
- `grad=None` is the only skipped-update case. Parameters with no active gradients anywhere produce no boundary step count and neutral diagnostics.

## 12. Verification Contract

The outer Research Engineer should create `tests/test_h6_c037_amap_curvature.py` and run it in the prescribed independent server environment. These are required assertions, not reported results.

1. **`test_gain_uniform_and_zero_identity`**: for `v̂` all equal to each of `0,1e-12,1,4,1e12`, assert `q≈1`, `atol=1e-7,rtol=1e-7`.
2. **`test_gain_anisotropic_closed_form_and_bounds`**: for `v̂=[1,4]`, assert `[1.2251482248,0.8830368809]`, `atol=1e-6`; over log-spaced and zero cases assert finite and `0<q≤2+1e-7`.
3. **`test_first_step_bias_correction`**: after one gradient step, assert `v̂=g̃²` elementwise; after a second step assert `v=ρg̃₁²+(1-ρ)g̃₂²` and `n=2`.
4. **`test_uniform_gradient_matches_torch_sgd`**: against `torch.optim.SGD(lr=0.01,momentum=0.9,weight_decay=5e-4)`, run at least five steps with per-tensor uniform but time-varying gradients. Assert parameters match `atol=1e-7,rtol=1e-6`; include nonzero weight decay.
5. **`test_anisotropic_update_exact_formula`**: independently compute `m`, `v̂`, `r`, `q`, and `p_new=p_old-ηq⊙m` for a small fixture; assert `atol=1e-7`. Verify second moments use pre-weight-decay `g̃`, while momentum uses `g̃+λp`.
6. **`test_boundary_carries_v_but_never_momentum`**: export after boundary 1, construct boundary 2, assert loaded `v/n` and absent momentum buffer before its first step. After one new gradient, assert boundary-2 momentum equals only `g̃₂+λp₂`, with no `μm_old` term.
7. **`test_zero_and_none_gradients`**: zero data gradient yields `q=1`; with zero weight decay the update is zero, and with nonzero weight decay it matches parent SGD. `grad=None` leaves `p,m,v,n` unchanged.
8. **`test_nonfinite_step_is_atomic`**: put NaN/Inf in one of several gradients and assert a raise plus byte-equal parameters and state for all tensors. Repeat with malformed imported state and sparse gradient; expect fail-closed errors.
9. **`test_scheduler_and_parameter_order`**: assert fresh scheduler milestones/gamma and learning rates match parent `MultiStepLR`; exported keys are deterministic `p0..p3` with expected shapes. Unexpected keys, wrong shapes, negative `v`, and wrong format version raise.
10. **`test_config_and_legacy_parity`**: default config and `QMC-GC` are disabled, `H6-AR` is enabled, and the disabled factory returns the parent SGD path. Run existing `test_r341_pgq` and `test_h6_c015_support_pold_calibration` to check inherited behavior.
11. **`test_boundary_finalizer_and_raw_diagnostics`**: on both route labels, assert one `c037_curvature_boundary` record, positive steps after a fixture loop, `0<q_min≤q_max≤2+tol`, positive non-unit count for anisotropic gradients, correct totals, and `c037_curvature_momentum_carried=0`. First boundary has zero loaded tensors; a subsequent boundary has nonzero carry.
12. **`test_update_norm_accounting`**: independently accumulate `Σ||ηm||²` and `Σ||ηq⊙m||²`; assert reported norms and ratio at `atol=1e-6`, and ratio `≤2+1e-6`.

Pure formula/state tests can run locally, but the authoritative execution is on the server with the pinned interpreter and an independent source copy. No unit test or smoke test is evidence of formal Gate passage.

## 13. Failure Conditions

**Engineering errors for the outer Worker to fix directly:** wrong tensor shape/order; stale momentum exported; using post-weight-decay gradients for `v`; wrong bias correction; failure to call either adaptation route; scheduler drift; accidental changes to backbone/APG/LEBT/QMC/eval; partial update after non-finite input; missing raw diagnostics; uniform-energy mismatch against Section 4; or a test oracle inconsistent with the explicit formulas.

**Scientific issues requiring resume:** evidence that the same `(v,n)` cannot meaningfully serve unrouted and routed objectives; a contradiction in the claimed uniform identity or gain bound; an uncovered boundary that changes the algorithm rather than merely its implementation; persistent over-attenuation causing a plasticity-specific failure; or active non-unit curvature corrections that systematically worsen old-class retention. In those cases, do not silently retune `ρ`, `ε`, or the gain.

An exactly unit gain everywhere means the mechanism is untested/inert on real data, not that the scientific hypothesis is false. Conversely, generic APG counts without raw C037 fields cannot establish activation.

## 14. Falsification Criteria

- At 10ep or 30ep, verified non-unit `q` and cross-boundary `(v,n)` carry coexist with failure of any strict P0/P3 signed-delta or coverage condition: this falsifies sufficiency of this implementation for the strict objective.
- At 30ep, the oldest-half mean terminal delta and age-tail profile do not improve relative to C015 while coverage remains below 8/10 on P0 or 16/20 on P3: reject the predicted retention mechanism rather than adding another gate.
- A_last/A_inc or newest-task acquisition degrades while F_last improves: interpret as a stability–plasticity transfer, not success; if linked to sustained small `q`, the relative preconditioner is implicated.
- At 200ep, failure of either two-seed mean signed-delta requirement or any per-seed coverage threshold falsifies long-horizon robustness. A long-horizon pattern in which early tasks continue collapsing despite bounded, active gains specifically rejects the claim that boundary curvature continuity repairs age-structured composition error.
- If raw logs show only unit gains or no loaded state, the experiment is mechanism-inconclusive; do not relabel it as theoretical falsification.

## 15. Expected Mechanism

The intended causal path is: persistent diagonal second moment → less abrupt relative coordinate conditioning across successive A-map fits → bounded, less anisotropic old-to-new map updates → reduced harmful transport composition on old Gaussian supports → broader old-task terminal retention, while fresh momentum and unchanged current-task losses preserve acquisition.

P0 should show the clearest age-tail benefit because C015/C036 lose five terminal tasks and flip P0 `d_F_last` negative at 30ep. P3 should retain its positive aggregate deltas while recovering broad terminal coverage. At 200ep, bounded gains should avoid an ever-growing optimizer-side dose; the concrete prediction is improvement in oldest-half terminal accuracy relative to the matched parent, not merely newest-task gains.

The main risk is that high-second-moment coordinates are precisely those needed for new-task adaptation, so attenuation can cost plasticity. A second risk is that stale curvature, though direction-free, is mismatched to a new feature geometry. The raw gain trajectory, update-norm ratio, age-indexed matrices, and all six canonical deltas are required to distinguish these outcomes.

<!-- WORKER_CARD_BODY_BEGIN -->
# C037: Curvature-only A-map continuity with fresh momentum

## Scientific hypothesis

A persistent diagonal second moment of clipped adaptation gradients can stabilize successive A-map fits without carrying stale update direction. A per-tensor-relative gain bounded in `(0,2]` should reduce anisotropic boundary-composition damage while preserving plasticity.

## Failure model and historical evidence

C036's 10ep and 30ep P0/P3 matrices are byte-identical to C015, so its eval-only self-distance gauge changed zero predictions. At 30ep it retained P0 5/10 and P3 13/20 coverage, with P0 `d_F_last=-0.430`. This leaves the upstream retention defect unresolved; it does not prove that self-distance miscalibration is causally irrelevant. C005/C020/C025 direction-carry variants and C030's A-loss normalization also failed coverage, motivating curvature-only—not momentum or global-dose—continuity.

## Mechanism and mathematical design

For clipped pre-weight-decay gradient `g̃`, persist `v←ρv+(1-ρ)g̃²` and its bias-correction count across adaptation boundaries, with `ρ=0.99`. Fresh momentum remains `m←0.9m+(g̃+5e-4p)`. For `v̂=v/(1-ρ^n)` and per-tensor `r=sqrt(mean(v̂))`, apply

`q=2(r+1e-8)/(sqrt(v̂)+r+2e-8)`,   `p←p-ηq⊙m`.

Uniform or zero second moments give `q=1` exactly; all inputs give `0<q≤2`. Only adaptation-time A-map SGD changes. Backbone training, scheduler, LEBT/APG, QMC-GC, Gaussian state, and evaluation remain unchanged.

## Causal path, non-redundancy, and distinction from failures

The mechanism targets relative coordinate conditioning, not gradient direction, covariance closure, readout scaling, or global loss dose. Unlike C005/C020/C025, no momentum crosses a boundary. Unlike C030, uniform-energy updates reduce exactly to parent SGD and per-coordinate amplification is bounded. The expected chain is smoother A-map composition → less old-support damage → improved age-tail coverage without sacrificing A_inc.

## Falsifiable predictions

Raw `c037_curvature_*` records must show non-unit gains, positive steps, loaded `(v,n)` after the first boundary, bounded `q`, and zero carried momentum. At 30ep, P0/P3 coverage should move toward at least 8/10 and 16/20 with all six signed deltas positive; oldest-half terminal deltas should improve relative to C015. At 200ep, bounded active gains should not coexist with continued early-task collapse. Failure under verified non-unit carry falsifies sufficiency; unit-only gains make the experiment mechanism-inconclusive.

## Verification plan

Closed-form tests must verify the uniform/zero identities, anisotropic values, first-step bias correction, exact SGD parity under uniform gradients, fresh momentum across boundaries, atomic non-finite rejection, scheduler invariance, legacy isolation, and raw diagnostics. Controller-owned 10ep/30ep/200ep canonical matrices and strict coverage remain the only formal scientific adjudication.
<!-- WORKER_CARD_BODY_END -->
