# C036 Research Spec — Decision-aware Mahalanobis self-distance gauge on old-class readout covariance

Candidate: **C036** · Parent: **C015** (`7dfec3241f237c271ae61f773497d01d52c36b6f`) · Worktree base: `4b4a073d436ca4773c85dca688c003deb32b9184`
Prior candidate postmortem target: **C035** (`5dbac51ba52e30faeefcef7210dc7f1f765ca75a`, 30ep `ALGORITHM_GATE_FAILED`).

---

## 1. Research Question

Why did C035's reactivation-Ca readout produce a **byte-identical** terminal
`acc_tag` matrix to its parent C015 at 30ep (P0 and P3 cell-for-cell equal), and
what is a *provably non-inert* readout-side intervention that can lift the
recurring old-class terminal-coverage collapse (C015/C035 30ep: P0 5/10, P3
13/20; P0 `d_F_last = -0.43`) without disturbing the plasticity channel that
C015 already passes at 10ep (P0 8/10, P3 16/20)?

The scientific question is narrowed to the **Bayes/Mahalanobis readout decision
geometry**: after each task boundary the old-class means/covariances are
re-transported through the nonlinear A-map, and the readout scores
`logits_c = -(x-μ_c)ᵀ S_c⁻¹ (x-μ_c) · gate_c`. The binding defect is not scalar
covariance *scale* (C016 falsified that handle) and not the Ca *multiplicative
distance gate* (C035 proved it inert), but the **per-class Mahalanobis
self-distance mis-calibration** that accumulates as old covariances are
re-generated and re-inverted at every boundary.

## 2. Historical Evidence

All citations are indexed with full paths / commits / field anchors in
`C036_research_evidence.md` (entries **E1–E9**). Summary of load-bearing facts,
each independently verified against source or immutable Evidence this round:

- **E1 (observed)**: C035 30ep P0 and P3 `acc_tag_matrix` are **identical
  cell-for-cell** to C015 30ep (Evidence commits `e046e0ba` C015, `f1c52725`
  C035). C035's mechanism changed **zero** predictions.
- **E2 (observed)**: C035's `diag_counts.json` contains only generic
  `apg/lebt/pgq/pgq_eval` counts; **no `c035_reactivation_ca_*` counter**
  survives in the protected bundle, so even activation cannot be audited from
  the immutable record.
- **E3 (source math)**: `ca_protect_gate` (bicyc_lebt.py:70) is
  `clamp(1-β·minmax(ca), 0.5, 1)` with `β=0.08`; gate ∈ [0.92, 1.0]. Because it
  is **min-max normalized**, Ca's absolute value is irrelevant — only the
  *ranking* matters, and an 8% multiplicative distance shrink can flip an argmax
  only when two competing classes' raw Mahalanobis distances lie within ~8.7%
  of each other (derivation in §4). Reactivation is near-uniform across old
  classes → `norm_ca` collapses → gate ≈ 1 for all classes → inert.
- **E4 (observed)**: C016 (scalar covariance birth-trace gauge on the QMC
  sampling cloud) was active from task 5 (`cov_gauge_applied_count=n_old`,
  zero clipping) yet **reduced** 10ep coverage to P0 7/10, P3 12/20 — scalar
  scale on the sampling cloud is not the binding lever and perturbing the cloud
  harms A-map learning.
- **E5 (observed)**: C015 30ep old-class raw covariance trace grows strongly
  across hops (P0 273.6→605.2 tasks 5→9; P3 325.8→1984.6 tasks 5→19) while
  between-class scatter stays flat → old SNR falls (P0 0.525→0.265, P3
  0.481→0.196). C009 shows the same trajectory, so this is APG-independent.
- **E6 (source)**: the LEBT primary readout `_evaluate_raw_gate`
  (bicyc_lebt.py:1710) computes raw Mahalanobis `dist`, applies the Ca gate,
  and takes `argmin`; `covs_inverted = inv(norm_cov(sym(shrink_cov(covs,3))))`
  (bicyc.py:359–365). The **decision** is a per-class Mahalanobis argmin — the
  per-class covariance normalization is the live decision variable.
- **E7 (observed)**: C015 per-task terminal deltas at 30ep are broad, not a
  single task: P0 `[1.7,-0.8,1.4,-1.7,0.6,-1.2,-2.2,2.7,0.2,-0.5]` (5 negative
  tasks). Failure is distributed old-class retention, not one bad class.
- **E8 (closed families)**: C001–C004 affine anchors, C007/C012 basis geometry,
  C008 APG release, C009 separability gate, C010/C011 transport residuals,
  C016 covariance gauge, C017 basis inertia, C026/C032 QMC closure, C033 C_slow
  transport, C034 TCP-APG all failed their respective gates. C036 must not
  re-enter these without a new mathematical object.
- **E9 (source)**: `class_ca_states` is initialized to `zeros(100)`
  (bicyc_lebt.py:453) and in the *current* worktree has **no production
  writer** (C035's writer was reverted), so `ca_protect_gate` is currently
  exactly 1 on the live path.

## 3. Scientific Hypothesis

**Hypothesis (H-C036).** The recurring old-class terminal-coverage loss is
partly driven by **per-class Mahalanobis self-distance mis-calibration**: as
old-class covariances are re-transported through A_g at every boundary, each
old class's readout covariance `S_c` drifts so that the expected self-distance
`E_{x∼c}[ (x-μ_c)ᵀ S_c⁻¹ (x-μ_c) ]` departs from the feature dimension `D` (the
value a well-calibrated Gaussian attains). Classes whose `S_c` inflates become
"loose" (self-logit magnitude shrinks), which asymmetrically shifts the argmin
boundary toward neighbouring new classes; classes whose `S_c` deflates become
over-tight. Re-pinning each old class's readout covariance so its self-distance
expectation returns to `D` — a **decision-aware scalar gauge applied to the
readout covariance only, never to the sampling cloud or stored training
statistics** — should reduce old-class logit drift, lift terminal coverage, and
preserve the new-class plasticity that C015 already achieves at 10ep.

Why this is **not** a re-skin of failed designs:

- **vs C016**: C016 scaled the covariance *fed into the next QMC sampling
  cloud*, perturbing A-map learning (and failed at 10ep). C036 scales **only the
  inverted covariance consumed by the eval-time Mahalanobis readout**, leaving
  `means`, `covs`, `covs_raw`, LEBT/APG state, and the entire training/transport
  path byte-identical to C015. The intervention is **eval-only**, so it cannot
  degrade acquisition the way C016's cloud perturbation did.
- **vs C035**: C035's gate is min-max-normalized and clamped to [0.92,1] —
  provably near-inert. C036's gauge multiplies `S_c` by a factor that directly
  rescales the class's **entire logit** by `1/g_c` (not an 8% bounded tweak), so
  it is mathematically non-inert by construction.
- **vs C008/C009 APG gates**: C036 touches no gradient, no routing, no APG
  weight; it is a pure readout-geometry calibration.

## 4. Mathematical Formulation

**Readout decision.** For a feature `x ∈ R^D`, the LEBT raw readout scores

```
dist_c(x) = (x - μ_c)ᵀ S_c⁻¹ (x - μ_c),      S_c = norm_cov(sym(shrink_cov(Σ_c, 3)))
logit_c   = -dist_c(x) · gate_c,             ŷ = argmax_c logit_c = argmin_c dist_c·gate_c
```

`gate_c` is currently 1 (Ca dead). C036 leaves `gate_c` untouched.

**Self-distance of a calibrated Gaussian.** If `x ∼ N(μ_c, Σ_c)` and `S_c = Σ_c`,
then `(x-μ_c)ᵀ Σ_c⁻¹ (x-μ_c) ∼ χ²_D`, hence

```
E[ dist_c(x) ] = D,      Var[ dist_c(x) ] = 2D.
```

After transport, `S_c` is re-generated from A_g and is generally **not** equal
to the true class-conditional covariance, so `E[dist_c(x)] = tr(S_c⁻¹ Σ_c) ≠ D`.

**Gauge definition (C036).** For each old class `c` at a task boundary, define
the scalar calibration factor from the **transported covariance's own
self-consistency**:

```
g_c = tr( S_c⁻¹ Σ_c^{raw} ) / D
```

where `Σ_c^{raw}` is the class's stored (pre-shrink, pre-normalize) covariance
actually used to build `S_c`. Two equivalent, numerically safer restatements:

- Because `S_c = norm_cov(sym(shrink_cov(Σ_c^{raw},3)))` is a deterministic
  function of `Σ_c^{raw}`, `tr(S_c⁻¹ Σ_c^{raw})` measures how far the shrunk +
  correlation-normalized readout covariance is from the raw second moment. For
  an identity mapping (`S_c = Σ_c^{raw}`) the ratio is exactly `D`.
- The gauge is **scale-invariant**: replacing `Σ_c^{raw} → k Σ_c^{raw}` scales
  both `S_c` and the trace identically, so `g_c` is unchanged — C036 therefore
  does **not** re-introduce C016's scalar-scale handle; it corrects the
  *shrink/normalize-induced* distortion of the self-distance, which is a shape
  (conditioning) property, not a scale property.

**Calibrated readout.** Replace the old-class readout covariance by

```
S_c ← g_c · S_c   ⇒   S_c⁻¹ ← (1/g_c) · S_c⁻¹   ⇒   dist_c(x) ← dist_c(x)/g_c
```

so the **expected self-distance is re-pinned**:

```
E[ dist_c^{new}(x) ] = tr( (g_c S_c)⁻¹ Σ_c^{raw} ) = (1/g_c) tr(S_c⁻¹ Σ_c^{raw}) = (1/g_c)·g_c·D = D.
```

Every old class re-attains the calibrated self-distance `D`; new classes are
left at their freshly-computed `S_c` (their `g_c` is near 1 because they were
just fitted on native features, and C036 optionally applies the same rule to
them for uniformity — see §5).

**Bounding for stability.**

```
g_c ← clamp( g_c, g_min, g_max ),   g_min = 0.25, g_max = 4.0
```

so the per-class logit is rescaled by a factor in `[1/4, 4]`, preventing any
single degenerate covariance from dominating the decision.

**Why non-inert (contrast with C035).** C035's gate adjusts `dist_c` by at most
`β=8%` and only via *relative* ranking, so it can flip an argmax only when two
competing distances are within `1/(1-β) ≈ 1.087` of each other. C036 multiplies
each old class's `dist_c` by `1/g_c ∈ [0.25, 4]`, a **per-class absolute
rescaling** that changes the cross-class distance *ordering* whenever `g_c`
deviates from 1 across classes — a strictly stronger, always-active lever.

**Effect on F_last / coverage (causal).** Old classes whose transported `S_c`
inflated (`g_c > 1`, self-distance collapsed) get their logits **increased in
magnitude** (`dist_c/g_c` smaller → class more likely to win its own samples),
countering the leak of old samples to new classes. This directly targets the
broad negative per-task terminal deltas (E7) and the P0 `d_F_last = -0.43` sign
flip, without touching acquisition.

## 5. Algorithm Specification

The mechanism is a single, isolated **eval-time covariance calibration** inserted
at the one place `covs_inverted` is produced (bicyc.py:359–365), gated by a new
H6 config flag so the clean foundation and all legacy variants are untouched.

1. **Birth (every task boundary, after `create_distributions`).** The official
   code already computes `covs = self.covs.clone()`, then per class
   `shrink_cov(covs[i],3)`, `_symmetrize`, optional `norm_cov`, and finally
   `covs_inverted = inv(covs)`. C036 hooks **this exact block**.
2. **Compute gauge (per class `c` over all currently-seen classes).** Using the
   stored raw covariance `Σ_c^{raw} = self.covs[c]` and the readout covariance
   `S_c` (the post-shrink/normalize matrix actually inverted), compute
   `g_c = tr(S_c⁻¹ Σ_c^{raw}) / D`. `S_c⁻¹` is already available as
   `covs_inverted[c]`; the trace is `tr(covs_inverted[c] @ self.covs[c])`.
3. **Clamp and apply.** `g_c ← clamp(g_c, 0.25, 4.0)`. Form the calibrated
   inverse covariance `covs_inverted_cal[c] = covs_inverted[c] / g_c`. This is
   equivalent to `S_c ← g_c S_c` before inversion, but avoids a second inverse.
4. **Store separately; do not overwrite training state.** Write the calibrated
   matrix to a **new** buffer `self.covs_inverted_readout` used **only** by the
   LEBT raw readout `_evaluate_raw_gate`. Leave `self.covs`,
   `self.covs_inverted`, `covs_raw`, and every LEBT/APG/PGQ tensor unchanged.
5. **Eval.** In `_evaluate_raw_gate`, when the C036 flag is on, use
   `self.covs_inverted_readout` in place of `self.covs_inverted` for the raw
   Mahalanobis `dist`. The official readout (`super().eval`) and the hybrid
   early-task branch keep using `self.covs_inverted` (unchanged), so the
   secondary `_official_history` readout stays a clean control.
6. **New-class handling.** Apply the same gauge to all seen classes uniformly
   (old and new). New classes were just fitted on native features, so their
   `g_c ≈ 1` and the gauge is a near-noop on them; applying uniformly avoids any
   age/task-position conditioning (a hard constraint). No class-age, task-index,
   or protocol term enters the rule.

Execution order at a boundary: `train_backbone` → `adapt_distributions`
(unchanged) → `create_distributions` (unchanged) → **C036 gauge** → eval.

## 6. H6 Integration

- **`src/approach/glia61/config.py`** (`candidate_h6_config`, H6-AR entry): add
  `use_readout_selfdist_gauge=True` to the H6-AR table entry (the same dict that
  C035 appended `use_reactivation_ca_readout` to). Off by default elsewhere.
- **`src/approach/h6_invariant_ops.py`** (`H6InvariantConfig`): add field
  `use_readout_selfdist_gauge: bool = False` (mirrors how
  `use_reactivation_ca_readout` was added). Default `False` keeps every legacy
  path and the clean foundation bit-identical.
- **`src/approach/bicyc_lebt.py`**:
  - `__init__`: allocate `self.covs_inverted_readout = None` next to
    `self.class_ca_states` (line ~453). No persistent cross-task tensor needed
    beyond recomputing at each boundary.
  - Add method `_c036_selfdist_gauge_enabled() -> bool` reading
    `self._h6_hooks.cfg.use_readout_selfdist_gauge`.
  - Add method `_c036_build_readout_cov()` that (a) reads `self.covs`,
    `self.covs_inverted`, (b) computes `g_c = tr(covs_inverted[c] @ self.covs[c]) / D`,
    (c) clamps, (d) writes `self.covs_inverted_readout = covs_inverted / g_c`
    (broadcast over classes), (e) records diagnostics. Called at the end of
    `create_distributions` (after `super().create_distributions` and after the
    official `covs_inverted` block in bicyc.py — see note below).
  - `_evaluate_raw_gate`: when enabled and `self.covs_inverted_readout is not
    None`, use it for the raw `dist` computation (replace `self.covs_inverted`
    at bicyc_lebt.py:1727); the hybrid early-task branch and `super().eval`
    continue to use `self.covs_inverted`.
- **Note on the inversion site.** The official `covs_inverted` is computed in
  `bicyc.py` (`Appr.create_distributions` caller at lines 359–365), which is
  **protected**. C036 therefore does **not** edit bicyc.py; it recomputes the
  gauge inside `bicyc_lebt.py` by *re-deriving* `S_c⁻¹` from the already-public
  `self.covs_inverted` (produced by the protected block) and `self.covs`. This
  keeps all protected files byte-identical.
- **Diagnostics** (mechanism-specific JSONL fields, written through the existing
  H6 telemetry channel guarded by `GLIA_DIAG_PATH`, mirroring C035's emit
  pattern): `c036_selfdist_gauge_enabled`, `c036_selfdist_gauge_classes` (n
  classes gauged), `c036_selfdist_gauge_g_mean`, `c036_selfdist_gauge_g_min`,
  `c036_selfdist_gauge_g_max`, `c036_selfdist_gauge_g_std`,
  `c036_selfdist_gauge_clipped` (count hitting the clamp),
  `c036_selfdist_gauge_logit_shift_absmean` (mean |log2 g_c|, a direct measure
  of how much the readout moved). Emit one record per task boundary. Because
  `run_h6_reset.py` sets `GLIA_DIAG_PATH` to `diag/lebt_s{seed}.jsonl`, each
  record increments the generic `diag_counts["lebt"]` line count. The
  `c036_selfdist_gauge_*` names are **JSONL record fields for evidence audit,
  not `diag_counts` keys**. Accordingly, the candidate-card mechanism contract
  uses only `activation_counts=["lebt","apg","pgq","pgq_eval"]` and
  `effect_counters={}`; mechanism-specific activation and effect are assessed by
  parsing these JSONL fields, never by `counts.get("c036_selfdist_gauge_*")`.

Call chain: `run_h6_reset.py` (H6-AR) → `Appr.create_distributions`
(bicyc_lebt override) → official `covs_inverted` (bicyc.py, protected) →
**`_c036_build_readout_cov`** → `eval` → `_evaluate_raw_gate` (uses calibrated
inverse covariance).

## 7. Tensor Contract

- `self.covs`: `[C, D, D]`, float32/float64, on `self.device`, **no grad**
  (prototype statistics). `C` = classes seen so far, `D` = feature dim.
- `self.covs_inverted`: `[C, D, D]`, same dtype/device, produced by protected
  bicyc.py block, **no grad**.
- `g` (per-class gauge): `[C]`, float32, computed as
  `g[c] = torch.einsum('ij,ji->', covs_inverted[c], covs[c]) / D` (equivalently
  `torch.diagonal(covs_inverted[c] @ covs[c]).sum() / D`). Pure `no_grad`.
- `self.covs_inverted_readout`: `[C, D, D]` = `covs_inverted / g.view(C,1,1)`,
  same dtype/device, **no grad**. Consumed only by `_evaluate_raw_gate`.
- `dist` in readout: `[B, C]` from `diff @ covs_inverted_readout @ diff`,
  `diff = features.unsqueeze(1) - means.unsqueeze(0)` with `features [B, D]`,
  `means [C, D]`. Eval runs under the model's normal eval mode; the gauge adds
  no gradient path.
- All gauge math is `torch.no_grad()`; nothing in the training loss, A-map, or
  PGQ cloud reads `covs_inverted_readout`.

## 8. Pseudocode

Authoritative statement-level pseudocode lives in
**`C036_research_pseudocode.md`** (same directory). Module map:

- `_c036_selfdist_gauge_enabled(self) -> bool` — config gate.
- `_c036_build_readout_cov(self) -> None` — computes and stores
  `covs_inverted_readout`, clamps `g`, emits diagnostics. Called once per task
  boundary after the official `covs_inverted` exists.
- `_evaluate_raw_gate` (modified) — selects `covs_inverted_readout` when
  enabled.
- `create_distributions` (override, insertion) — invokes
  `_c036_build_readout_cov` at the end.
- `__init__` (insertion) — initializes `covs_inverted_readout = None`.

## 9. State Lifecycle

- `covs_inverted_readout` is **created fresh at every task boundary** from the
  current `self.covs` and `self.covs_inverted`; it is not accumulated across
  tasks and needs no checkpoint migration (it is derivable from already-saved
  `covs`/`covs_inverted`). If a checkpoint stores `covs`/`covs_inverted`, the
  readout covariance is recomputed identically on restore.
- No new persistent optimizer/transport state. No state enters the training
  graph. `g` diagnostics are per-boundary scalars.
- On the very first task (`t=0`) the gauge is computed the same way; with a
  single freshly-fitted class population `g_c ≈ 1`, so the C015 path is
  essentially preserved at the start.

## 10. Invariants

- **Protected files unchanged**: `bicyc.py`, `official_metrics.py`,
  `run_b0_official.py`, `dataset_config.py`, all `tools/autoresearch/*`.
- **Training/transport byte-identical to C015**: `means`, `covs`, `covs_raw`,
  `covs_inverted`, A-map, LEBT basis, APG weights, PGQ cloud, all losses are
  untouched. The gauge writes only the new `covs_inverted_readout` buffer.
- **Default-off isolation**: with `use_readout_selfdist_gauge=False` (all
  variants except the new H6-AR entry), `covs_inverted_readout` stays `None`
  and `_evaluate_raw_gate` uses `self.covs_inverted` — bit-identical to parent.
- **Official secondary readout unchanged**: `super().eval` and
  `_official_history` continue to use `self.covs_inverted`.
- **No forbidden conditioning**: the rule uses only `self.covs` and
  `self.covs_inverted` (current-feature second moments) — no task_id, task
  position, protocol label, future info, replay, or fixed-epoch schedule.
- `GLIA_H6_VARIANT` identity and canonical evaluator untouched.

## 11. Numerical Constraints

- Compute the trace in the covariance's own dtype; accumulate in float64 if
  `D` is large to avoid cancellation: `g_c = (covs_inverted[c] @ covs[c]).diagonal().sum() / D`.
- Guard against non-positive or non-finite `g_c`: if `g_c <= 0` or non-finite,
  fall back to `g_c = 1.0` for that class (identity, no change) and increment
  `c036_selfdist_gauge_fallback`. This can only happen if the protected
  covariance is numerically singular; it is an edge case, not a design branch.
- Clamp `g_c` to `[0.25, 4.0]` **after** the fallback; record clamp hits.
- `covs_inverted` is produced by the protected block with `+1e-8·I` regularization
  and `norm_cov` (which adds `1e-12`), so `S_c⁻¹` is well-defined; the gauge does
  not introduce a new inverse, only a scalar division.
- All operations under `no_grad`; assert finiteness of the emitted diagnostics.

## 12. Verification Contract

The Research Engineer must implement and run the following (CPU, jittor_env,
`PYTHONPATH=<tmp>/src`), against `worktree_base_sha + candidate changes`. Pure
logic tests are local; dispatch/integration needs the jittor env.

1. **`test_c036_gauge_identity_when_calibrated`** — construct `C` classes with
   `covs[c] = Σ_c` SPD and set `covs_inverted[c] = inv(Σ_c)` (i.e. `S_c = Σ_c`,
   no shrink/normalize distortion). Assert `g_c ≈ 1` (`atol=1e-4`) and
   `covs_inverted_readout ≈ covs_inverted`.
2. **`test_c036_gauge_repairs_scale_distortion`** — set `S_c = k·Σ_c` (so
   `covs_inverted[c] = inv(kΣ_c)`). Assert `g_c = tr(inv(kΣ_c)Σ_c)/D = 1/k`,
   and after calibration `covs_inverted_readout[c] = inv(kΣ_c)/(1/k) = inv(Σ_c)`.
   Assert the re-pinned self-distance `tr(covs_inverted_readout[c] @ Σ_c) = D`
   (`rtol=1e-4`) for `k ∈ {0.5, 2.0}`.
3. **`test_c036_gauge_clamp_and_fallback`** — force an extreme `g_c` beyond the
   clamp and a non-finite/`≤0` case; assert clamp to `[0.25,4.0]` and fallback to
   `1.0` respectively, with counters incremented.
4. **`test_c036_readout_uses_calibrated_inverse`** — build a tiny fixture where
   two classes' raw distances are ordered one way under `covs_inverted` and the
   opposite way under `covs_inverted_readout`; assert `_evaluate_raw_gate`'s
   `argmin` follows the calibrated matrix when the flag is on, and the
   un-calibrated matrix when off.
5. **`test_c036_default_off_bit_identical`** — with the flag off, assert
   `covs_inverted_readout is None` and `_evaluate_raw_gate` output matches the
   parent path exactly.
6. **`test_c036_training_state_untouched`** — after `_c036_build_readout_cov`,
   assert `self.covs`, `self.covs_inverted`, `self.means` are unchanged
   (compare clones), proving eval-only isolation.
7. **`test_c036_no_forbidden_conditioning`** — static check that the gauge
   function references only `self.covs`, `self.covs_inverted`, and config — no
   task index/protocol/epoch symbol.
8. **Dispatch smoke (jittor_env)**: instantiate H6-AR, run one boundary on a
   synthetic loader, assert that a record in `diag/lebt_s{seed}.jsonl` contains
   `c036_selfdist_gauge_enabled=true`, finite `c036_selfdist_gauge_g_*` fields,
   and `c036_selfdist_gauge_classes == n_seen`, and that the file's line count
   increments (the generic `lebt` count). Do not require any
   `c036_selfdist_gauge_*` key in `diag_counts`.

Expected invariants: with the flag off, every existing C015 test
(`test_h6_c015_support_pold_calibration`, `test_r341_pgq`) still passes
unchanged.

## 13. Failure Conditions

- **Engineering (Worker fixes)**: shape/dtype/device mismatches in the einsum;
  `covs_inverted_readout` not refreshed at a boundary; accidentally reading it
  in a training loss; flag not wired to H6-AR; JSONL field name typos; test
  fixture oracle errors. All are A-class.
- **Scientific (escalate to me)**: (i) `g_c` is numerically always ≈1 on real
  P0/P3 data — would mean the shrink+normalize pipeline is already
  self-calibrated and the hypothesis's mechanism is absent (the hypothesis would
  be weakened, not the implementation); (ii) the gauge *reduces* coverage while
  `g_c` demonstrably deviates from 1 — would indicate self-distance
  mis-calibration is not the binding retention lever; (iii) a mathematical
  contradiction in the `E[dist]=D` derivation under the actual `norm_cov`
  (correlation) normalization, which mixes per-dimension scales — if the trace
  identity does not hold under `norm_cov`, the gauge target `D` must be
  re-derived (B-class, resume me).

## 14. Falsification Criteria

- **Coverage falsifier**: if, with `g_c` confirmed non-unit and active, 10ep
  terminal coverage does not improve over C015's P0 8/10 and P3 16/20, the claim
  that self-distance mis-calibration drives terminal retention is falsified at
  screening.
- **Mechanism-absence falsifier**: if `c036_selfdist_gauge_g_std ≈ 0` and
  `g_mean ≈ 1` across all boundaries, the hypothesized distortion does not exist
  and the mechanism is vacuous — report and stop.
- **Long-horizon falsifier**: if 10ep improves but 30ep/200ep P0 `d_F_last`
  again goes negative or coverage collapses (as in C015/C035), then self-distance
  calibration is a short-horizon cosmetic, not a long-horizon fix — falsifies the
  robustness claim.
- **Plasticity falsifier**: if new-class (taw) accuracy or `A_inc` drops
  materially relative to C015 despite eval-only isolation, the uniform
  old+new gauge is interfering with acquisition and must be restricted.

## 15. Expected Mechanism

Causal path: transported old-class covariances drift → readout `S_c` becomes
mis-calibrated (`E[dist_c] ≠ D`) → old-class self-logits shrink/grow
asymmetrically → argmin leaks old samples to new classes → broad negative
per-task terminal deltas and P0 `d_F_last < 0`. C036 re-pins `E[dist_c] = D`
per class at the readout only, restoring a calibrated decision boundary
without touching learning. Predicted effects: P0/P3 terminal coverage rise
toward ≥80%, P0 `d_F_last` returns positive at 30ep, `A_inc`/plasticity
preserved (eval-only). Long-horizon: because the gauge is re-computed fresh at
every boundary from current statistics, it does not accumulate drift; the risk
is that it is a *symptom* correction if the true driver is representation
collapse upstream — the long-horizon falsifier (§14) is designed to catch
exactly that.

---

<!-- WORKER_CARD_BODY_BEGIN -->
# C036: Decision-aware Mahalanobis self-distance gauge on the old-class readout covariance

**Scientific hypothesis.** The recurring old-class terminal-coverage collapse
(C015/C035 30ep: P0 5/10, P3 13/20, P0 d_F_last=-0.43) is partly caused by
per-class Mahalanobis **self-distance mis-calibration**: as old covariances are
re-transported through A_g, each readout covariance `S_c` drifts so the expected
self-distance `E_{x∼c}[(x-μ_c)ᵀS_c⁻¹(x-μ_c)]` departs from the feature dimension
`D`. Re-pinning it to `D` via a per-class scalar gauge on the **readout inverse
covariance only** (eval-time, training untouched) should restore a calibrated
decision boundary and lift terminal coverage without harming plasticity.

**Failure model & historical evidence.** C035's 30ep `acc_tag` matrices are
**identical cell-for-cell to C015** (P0 and P3) — its reactivation-Ca gate was
mathematically **inert**, because `ca_protect_gate` is min-max normalized and
clamped to `[0.92,1]` (β=0.08), able to flip an argmax only when competing raw
distances lie within ~8.7%. C016's scalar covariance gauge on the QMC sampling
cloud was active yet *reduced* 10ep coverage — scalar scale on the cloud is the
wrong lever and cloud perturbation harms A-map learning. C015 30ep shows broad
per-task terminal losses and strong old-class covariance-trace growth with flat
between-class scatter (old SNR 0.525→0.265 on P0). The live, untouched decision
variable is the per-class Mahalanobis normalization in the LEBT raw readout.

**Mechanism & mathematical design.** For a calibrated Gaussian,
`E[(x-μ_c)ᵀΣ_c⁻¹(x-μ_c)] = D`. After transport the readout uses
`S_c = norm_cov(sym(shrink_cov(Σ_c,3))) ≠ Σ_c`, so `E[dist_c] = tr(S_c⁻¹Σ_c) ≠ D`.
Define `g_c = tr(S_c⁻¹Σ_c)/D`, clamp to `[0.25,4]`, and set the readout inverse
covariance to `S_c⁻¹/g_c`, which re-pins `E[dist_c]=D` exactly
(`tr((g_cS_c)⁻¹Σ_c) = (1/g_c)·g_c·D = D`). The gauge is **scale-invariant**
(invariant to `Σ_c→kΣ_c`), so it corrects the shrink/normalize-induced *shape*
distortion, not C016's scalar scale. Applied uniformly to all seen classes (no
age/task/protocol conditioning); new classes have `g_c≈1`.

**Causal path & non-redundancy.** Eval-only: `means`, `covs`, `covs_inverted`,
A-map, LEBT/APG/PGQ state and all losses are byte-identical to C015. Unlike C016
it never touches the sampling cloud; unlike C035 it is a per-class **absolute**
logit rescale (factor in `[1/4,4]`), not a bounded 8% ranking tweak, so it is
non-inert by construction. It touches no gradient, routing, or APG weight.

**Difference from failed candidates.** Not a covariance-cloud gauge (C016), not
a Ca distance gate (C035), not an APG/basis/transport modification
(C007–C012, C017, C026–C034). It is the first candidate to calibrate the
**eval-time readout decision geometry** directly while leaving the entire
training path frozen.

**Falsifiable predictions.** (1) With `g_c` non-unit and active, 10ep terminal
coverage ≥ C015's P0 8/10, P3 16/20, else the mechanism is falsified at
screening. (2) If `g_std≈0 ∧ g_mean≈1` the distortion is absent and the
mechanism is vacuous. (3) **Long-horizon**: the gauge must keep P0 `d_F_last>0`
and coverage ≥8/10, ≥16/20 at 30ep and 200ep; a 10ep gain followed by a 30ep
sign flip (as in C015/C035) falsifies the robustness claim. (4) Plasticity
(A_inc, taw) must not drop despite eval-only isolation.

**Verification plan.** Unit tests assert: identity gauge when `S_c=Σ_c`; exact
repair of a known scale distortion (`tr(covs_inverted_readout·Σ)=D`); clamp and
fallback behaviour; readout argmin follows the calibrated matrix only when the
flag is on; flag-off bit-identity; training state untouched; no forbidden
conditioning. jittor_env dispatch smoke asserts that each per-boundary record in
`diag/lebt_s{seed}.jsonl` contains finite `c036_selfdist_gauge_*` fields and
increments the generic `lebt` line count. The card mechanism contract is
`activation_counts=["lebt","apg","pgq","pgq_eval"]`, `effect_counters={}`; the
custom JSONL fields are for evidence audit, not `diag_counts` lookups.
<!-- WORKER_CARD_BODY_END -->
