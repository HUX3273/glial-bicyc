# R360 — Canonical Readout Reconciliation & P0 H6-Base Coverage Forensics

**Status:** `COMPLETE`. Offline only; no GPU jobs, no new runs, no algorithm edits, no
RAPG continuation, no 200ep. **Primary verdict: Outcome 1 + Outcome 2.** The R359 raw-vs-canonical
mismatch is confirmed and the normalized geometry is materially different; after correction,
readout geometry does not explain the P0/P3 accuracy interaction. The remaining target is
H6-base state-transition dynamics, with LEBT task 6 and APG task 7 analyzed separately.

---

## 1. Stage A — actual evaluator path

Source trace across identities (`src/approach/bicyc.py` hash `55d7744ecf47b6f9` in all four):

| family | runner commit | patch line | main line | lebt_active tasks | actual evaluator | normalization | Ca/hybrid |
|---|---|---:|---:|---|---|---|---|
| R344 | `56bab2f78020` | 427 | 429 | t≥5 | superclass `bicyc.Appr.eval` | **yes** | no |
| R351 | `5b8a1513211a` | 433 | 435 | t≥5 | superclass `bicyc.Appr.eval` | **yes** | no |
| R354 | `8cdc05758d63` | 448 | 450 | t≥5 | superclass `bicyc.Appr.eval` | **yes** | no |
| R359 | `aab771990e33` | 456 | 458 | t≥5 | superclass `bicyc.Appr.eval` | **yes** | no |

`patch_eval_official()` monkey-patches `lebt_mod.Appr.eval`; for `lebt_active` tasks it calls
`super(lebt_mod.Appr,self).eval(t,val_loader)`. The official evaluator computes
`diff = F.normalize(features) − F.normalize(means)` when `is_normalization=True`, uses the
saved `covs_inverted`, and takes `argmin(dist)`; no Ca gate and no hybrid branch. The class-level
`_evaluate_raw_gate()` docstring ("PRIMARY raw readout") therefore does **not** establish the
runtime path. Full per-family/task audit: `outputs/evaluator_path_audit.csv` (120 rows).
Direct-call parity against `approach.bicyc.Appr.eval` on saved validation features: max abs
difference 3.8e-6 (TAw) / 1.8e-6 (tag), i.e. numerical parity. Full canonical matrix
reproduction is **not** possible from R359 artifacts because only current-task validation
features were saved, not the exact test/loader features used for the matrix.

---

## 2. Stage B — corrected R359 competition

### 2.1 Raw counterfactual vs official normalized score

| cell | raw old-pred | official old-pred | pred disagreement | raw/off score Spearman | raw Δ score | official Δ score |
|---|---:|---:|---:|---:|---:|---:|
| P0 ON | 0.4358 | 0.5111 | 0.241 | 0.653 | +12.06 | ≈0.000 |
| P0 OFF | 0.4253 | 0.5138 | 0.250 | 0.652 | +13.55 | −0.001 |
| P3 ON | 0.5716 | 0.6785 | 0.338 | 0.711 | −33.79 | −0.062 |
| P3 OFF | 0.5560 | 0.6709 | 0.343 | 0.704 | −27.38 | −0.058 |

Δ score is in score units (not pp). The two readouts disagree on 24–34% of validation samples.
Paired ON−OFF official old-prediction rate after LEBT onset: P0 **−0.25 pp** mean, P3 **+1.06 pp**
mean — far smaller and with a different protocol pattern than the raw-readout conclusion.

### 2.2 Normalized mean/covariance cross-counterfactual (homologous boundaries 1–5)

| protocol | total ON−OFF | mean | precision | interaction |
|---|---:|---:|---:|---:|
| P0 | +0.004 | +0.003 | +0.004 | −0.002 |
| P3 | +0.004 | +0.004 | +0.004 | −0.004 |

The raw-readout mean-dominated effect (P0 −4.83, P3 −5.36) **does not survive** the canonical
normalized evaluator. R359's Result E remains correct, but its mechanism interpretation must be
relabelled: it was a raw-score counterfactual, not canonical geometry. Append-only erratum:
`R359_ERRATUM.md`.

---

## 3. Stage C — P0 task-coverage deficit rebuilt from R344/R330 matrices

Aggregate (30ep H6-base−B0, 3-seed mean): A_last **+0.233**, A_inc **+0.158**, F_last **−0.137**.
Terminal per-task deltas rebuilt per seed (pp):

| task | mean | SD | sign | seeds |
|---:|---:|---:|---|---|
| 1 | +2.03 | 1.37 | 3/3 + | +1.4,+1.1,+3.6 |
| 2 | −0.43 | 2.04 | 1/3 + | −0.9,−2.2,+1.8 |
| 3 | +1.10 | 1.91 | 2/3 + | +3.1,−0.7,+0.9 |
| 4 | +0.23 | 1.93 | 2/3 + | −2.0,+1.3,+1.4 |
| 5 | +0.30 | 0.70 | 2/3 + | +1.0,+0.3,−0.4 |
| 6 | **−1.63** | 1.69 | **0/3 +** | −0.2,−1.2,−3.5 |
| 7 | +0.43 | 1.23 | 2/3 + | +0.1,−0.6,+1.8 |
| 8 | +1.73 | 2.00 | 2/3 + | +3.8,+1.6,−0.2 |
| 9 | **−0.93** | 0.59 | **0/3 +** | −1.6,−0.7,−0.5 |
| 10 | −0.50 | 1.47 | 1/3 + | −1.3,+1.2,−1.4 |

Only tasks 6 and 9 are sign-consistent losses; tasks 2 and 10 are seed-unstable. Task 6 is not a
stable immediate acquisition failure: its after-introduction H6−B0 deltas are near zero at first
and then drift negative (seed trajectories e.g. +1.0→+3.5→−0.3→+0.9→−0.2). Task 9 loses
immediately at acquisition (−1.7 mean new diagonal). P3 control (`outputs/p3_matched_control.csv`)
does not show the same P0-specific taskwise sign pattern at matched old-class counts.

---

## 4. Stage D — LEBT vs APG onset

Onset semantics verified from source and telemetry: LEBT fixed zero-based task 5 (sixth task),
APG zero-based task 6 (seventh task, `routed_batches` first nonzero there); state writes occur
at each boundary after adaptation. Transition DiD `D_t=(H6−B0)_t−(H6−B0)_{t−1}` (3-seed mean):

| protocol | task (0-based) | event | D_new | D_old | D_row |
|---|---|---|---:|---:|---:|
| P0 | 5 | LEBT first | −0.27 | +0.11 | +0.06 |
| P0 | 6 | APG first | **−2.33** | +0.32 | −0.04 |
| P0 | 7 | post-APG | +1.27 | +0.23 | +0.42 |
| P3 | 5 | LEBT first | +0.53 | +0.76 | +0.82 |
| P3 | 6 | APG first | +0.67 | −0.08 | +0.10 |
| P3 | 7 | post-APG | +0.87 | +0.52 | +0.61 |

P0's task-6 terminal deficit therefore does **not** arise from an immediate LEBT-onset jump in
new-task advantage (D_new −0.27). The large new-task DiD occurs on task 7, when APG first routes,
but task 7's terminal delta recovers to +0.43, so APG onset alone is not a simple explanation.
Task 6's deficit emerges later through retention decay/cumulative state changes; task 9 loses at
acquisition. No single onset discontinuity explains all four losing tasks.

---

## 5. Stage E — feature norm growth

Raw query-feature median norms (saved validation features) grow from ~22.9 to P0 27.0 / P3 40.1
after onset; class-mean norms grow from 15.2→15.9 (P0) and 13.7→21.9 (P3). Because the canonical
evaluator L2-normalizes both query and mean, **magnitude cannot directly change the canonical
score**. Post-normalization nearest-mean cosine is ~0.63–0.71 with little protocol-specific
change (P0 0.709→0.633, P3 0.630→0.641). Raw and normalized score ranks correlate only
0.65–0.71 and predictions disagree 24–34%. Feature-norm growth may still affect training,
covariance estimation, adapter fitting or BN state indirectly; it is not a direct readout-scale
explanation.

---

## 6. Decision tree verdict

- **Outcome 1 confirmed:** raw-vs-canonical mismatch is real; normalized geometry is materially
  different; the raw old-prediction rates are not canonical errors.
- **Outcome 2 also holds:** the normalized readout has no taskwise geometry signature that
  reproduces R359's raw result; reject the raw-scale explanation. Prioritize LEBT/APG onset and
  H6 state-transition dynamics, with task 6 and task 7 kept separate.
- Outcome 3 partially holds for task 6 (loss accumulates after onset) and task 9 is an immediate
  acquisition loss; therefore no single-cause candidate is warranted.
- Outcome 4 applies to tasks 2 and 10 (seed-unstable): do not build a candidate from the 6/10
  threshold alone.

No algorithm modification is authorized by this stage. Return to Brain for selection of exactly
one H6-internal mathematical intervention, if any.

---

## 7. Deliverables

`research/r360_forensics/`: `R360_REPORT.md`, `R359_ERRATUM.md`,
`evaluator_path_audit.csv`, `r359_raw_vs_official_normalized.csv`,
`r359_per_class_official_normalized.csv`, `r359_official_normalized_cross_counterfactual.csv`,
`r359_official_evaluator_parity.csv`, `p0_taskwise_seed_deltas.csv`, `p0_taskwise_summary.csv`,
`p0_stagewise_transition_did.csv`, `onset_transition_summary.csv`, `p3_matched_control.csv`,
`canonical_metrics.csv`, `feature_norm_and_angular_diagnostics.csv`,
`source_identity_manifest.json`, and scripts (`build_evaluator_audit.py`,
`analyze_r359_official.py`, `analyze_p0_coverage.py`).

**Stop conditions respected:** no GPU/training, no source algorithm edit, no RAPG continuation,
no candidate or 200ep. All original R359 files immutable; erratum is append-only.
