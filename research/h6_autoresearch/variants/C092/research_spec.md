# C092 — CMG: Old-Prototype Competition Margin on Current-Task Features

- **candidate_id**: `C092` (variant_key **B**, `variant_worktrees[1]`)
- **base commit**: `eb04bccd237c33d4325f4ee81015fb6b0e891713` (parent lineage C074 `3e2b5361`; harness sync only)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: candidate (autonomous round; no manual_research binding on this task)

---

## 1. Scientific question and hypothesis

### 1.1 The measured bottleneck (own diagnostic, raw evidence)

C074 (TTFC) passes 10ep exactly at the gate threshold: P0 8/10 (misses t5
−0.4, t9 −1.7), P3 16/20 (misses t8 −0.8, t13 −2.6, t14 −1.0, t19 −3.0).
Decomposing the C074 10ep `acc_tag` matrix against the matched B0-H6WEIGHT
into `acc_taw` (argmin restricted to the current task's classes) and
`acc_tag` (argmin over all seen classes), using the server run artifacts
(`ar_runs/3e2b536147e6/10ep/*/acc_taw-*.txt` and `runs/R351_B0_s0/*`):

- C074 `acc_taw` terminal deltas vs B0 are non-negative almost everywhere
  (P3: t8 +13.6, t19 +12.0, t5 +7.8, t11 +9.0, t9 +4.6, t10 +4.8, t12 +3.0,
  t3 +5.6, t7 +5.2, t14 +2.6, t16 +2.6, t15 +2.4, t18 +2.2, t17 +2.0, t1 +3.0,
  t4 +1.6, t2 +1.2, t13 0.0, only t0 −0.6; P0 all ≥ 0, t9 0.0, t5 +0.8);
- C074 `acc_tag` terminal deltas are negative exactly on the thin cells.
- Hence the deficit is **cross-task absorption**: queries whose own new
  class is nearest among the current task's classes, but a stored OLD-class
  prototype is closer in the full argmin.  The candidate absorbs more than
  B0: `taw − tag` gap difference +15.0pp on P3 t19, +14.4pp on P3 t8,
  +3.6pp on P3 t14, +2.6pp on P3 t13, +1.7pp on P0 t9 (terminal row).

### 1.2 Hypothesis (CMG)

During LEBT-active training the only terms touching the current-task feature
tensor are the APG-routed CE/AC channel and the new→old KD anchor
`L_new2old = ||D_g(z_new) − z_old||²`.  On the plastic modes of `P_D`
(`M_D` floor 0.15) the anchor degenerates into a raw coordinate pin toward
the previous frame (`D_g = x + (D(x) − x)P_D`).  Nothing in the objective
asks a current-task feature to be closer to its **own class centroid** than
to the nearest **stored old-class prototype** in the readout's own metric.

**Hypothesis.** Adding a one-sided hinge on the raw feature tensor that
penalises samples whose nearest stored old-class prototype is closer (in the
canonical readout geometry) than their own running class centroid will
reduce old-prototype absorption on the current task at the moment of
learning, lifting the terminal thin cells (P0 t9/t5, P3 t19/t14) without
touching the masks, transport or readout.

### 1.3 Why this is not a re-run of a falsified design

- C041 (XPAS) used a temperature-scaled **angular softmax over all old
  prototypes** `s_ic = u_i·m_c` (cosine, no precision matrices, no own-class
  anchor); failed P0 7/10, P3 15/20.  CMG uses the **exact canonical readout
  Mahalanobis geometry** (`normalize` features and means, `covs_inverted`
  per-class precision), a **sparse hinge on the nearest old prototype only**
  (violating samples only), and a **detached own-class running centroid** as
  the positive anchor under the mean old precision.
- C051 (SRWA) re-weighted the existing `L_new2old` per sample by old-support
  cosine; it does not add a new competition term or a positive anchor and
  uses Euclidean MSE (passed 10ep, failed 30ep).  CMG is an additive hinge in
  the readout metric.
- C087/C088/C089 modified the APG plastic-channel **operator**; C083/C081/
  C045/C047/C050 edited the **KD anchor** formula.  CMG leaves both formulas
  untouched and adds a new term on the raw feature tensor; flag off is
  bit-identical to the parent.
- h6_margin.py (R351) is an adapter-objective decision margin on old-Gaussian
  support (default-off diagnostic, different object: adapter refit loss).

### 1.4 Cross-protocol argument

The hinge is a pure function of the current batch's features/labels, the
stored old means/precisions and the running class centroids; no task index,
class count, protocol literal, temperature or tuned scalar enters (margin 0,
weight 1.0).  The same law applies to P0 (10 classes/task) and P3 (5
classes/task), at every LEBT-active task (t≥5 on both protocols).

---

## 2. Historical evidence basis

- C074 parent 10ep seed0 (STAGE_PASSED): P0 `+1.990/+0.767/+1.740` cov 8/10;
  P3 `+1.780/+0.924/+0.680` cov 16/20; 30ep FAILED (P0 7/10, P3 14/20);
  200ep FAILED (P3 second-half immediate collapse −10..−22 on LEBT tasks).
- C083–C090: all six signed deltas positive, all failed 10ep coverage on the
  same thin cells (P0 7–8/10, P3 13–15/20); C082/C085 passed 10ep, failed 30ep.
- Own taw/tag decomposition (this round, raw matrices) — see §1.1.
- Source facts (base `eb04bccd`): `bicyc.Appr.eval` (bicyc.py:682–742) scores
  `diff = normalize(features) − normalize(means)`, `dist = diff^T
  covs_inverted diff`, `argmin` (TTFC mean over two views when the C074 flag
  is on); `covs_inverted = inv(norm_cov(sym(shrink_cov(covs,3))))`
  (bicyc.py:359–366); `bicyc_apg.Appr.train_backbone` calls
  `distill_bidirectional(t, base_loss, features=features_kd, ...)` with
  `targets` local in `[0, n_new)`; `_distill_routed` (bicyc_lebt.py:1024+)
  receives `features` (raw feature tensor, attached) and `images`, no labels.
- `stage_config.json` / `task.gates`: v3_strict 10ep seed0 P0 ≥8/10, P3
  ≥16/20, six signed deltas > 0; 30ep seed0; 200ep seeds [0,1].
- Mechanism evidence contract: `activation_counts ⊆ {pgq,pgq_eval,lebt,apg}`;
  CMG emits `h6_c092_cmg` via `_apg_emit` (apg JSONL) →
  `activation_counts = ["apg"]`, `effect_counters = {}`.

---

## 3. Mathematical derivation

Notation: batch features `z_i ∈ R^S` (S=64, attached); labels `y_i ∈
{0..n_new−1}`; stored old means `μ_c` and precisions `P_c = covs_inverted[c]`
for `c = 1..n_old` (detached); `P̄ = (1/n_old) Σ_c P_c`; running class
centroid `s_c = Σ_{i: y_i=c} z_i / n_c` (detached, updated with the current
batch before the loss).

```
u_i     = z_i / ||z_i||                                     (differentiable)
m_c     = μ_c / ||μ_c|| ;  u_i, m_c unit norm
d_c(u_i)= (u_i - m_c)^T P_c (u_i - m_c)
d_old,i = min_{c=1..n_old} d_c(u_i)
m̂_{y_i} = s_{y_i} / ||s_{y_i}||  (valid only if n_{y_i} > 0)
d_own,i = (u_i - m̂_{y_i})^T P̄ (u_i - m̂_{y_i})
h_i     = relu( d_own,i - d_old,i )                         (margin = 0)
L_CMG   = Σ_i 1[valid_i] h_i / Σ_i 1[valid_i]
total_loss = parent_total_loss + 1.0 * L_CMG
```

Properties:
- `h_i = 0` whenever the sample is already closer to its own running centroid
  than to every stored old prototype in the readout metric → only violating
  samples carry gradient (sparse, self-limiting);
- gradient flows only through `u_i` (features); `m_c`, `P_c`, `P̄`, `m̂` are
  detached — no prototype/precision state is modified;
- scale-free in the feature norm (u normalised); no tuned scalar (margin 0,
  weight 1.0);
- defined only when `n_old ≥ 1`, `lebt_active`, and at least one current
  class has a running centroid; otherwise returns `None` (no term, no state);
- flag off → no term, bit-identical parent.

Expected path: penalising the current-task samples that the stored old
prototypes would steal pushes those features toward their own class centroid
and away from the competing old prototype during the task's own training →
`taw − tag` absorption shrinks at birth and downstream → terminal deltas on
thin cells (P0 t9/t5; P3 t19/t14) improve while aggregate signed deltas stay
positive.

---

## 4. Code mapping (variant worktree `candidate_C091_01_f05d43fc_v2_g1`)

| File | Change |
|---|---|
| `src/approach/h6_c092_cmg.py` (new) | `flag_enabled`, `update_running`, `running_directions`, `competition_margin_loss` (`MARGIN=0.0`, `MARGIN_WEIGHT=1.0`) |
| `src/approach/h6_invariant_ops.py` | appended-last dataclass field `use_competition_margin: bool = False` |
| `src/approach/glia61/config.py` | `use_competition_margin=True` on the `H6-AR` entry only |
| `src/approach/bicyc_lebt_apg.py` | `_c092_competition_margin(t, features, targets)` hook (flag/LEBT/old-class gates, per-task running centroids, telemetry counters) + `post_train_process` emits `h6_c092_cmg` via `_apg_emit` |
| `src/approach/bicyc_apg.py` | `train_backbone`: after `distill_bidirectional`, call the hook when present and add its loss to `total_loss`/`kd_loss` (inert when hook absent or flag off) |
| `tests/test_h6_c092_cmg.py` (new) | Verification Contract V1–V7 |

Untouched: masks `P_A/P_D/M_A/M_D`, basis, transport write, `L_new2old`/
`L_old2new`/cycle/pair formulas, APG operator, readout, `covs_inverted`,
frozen hyper-parameters (`FROZEN_H6_EFF` hash unchanged).

---

## 5. Invariants

1. Flag off (any variant other than H6-AR, or `GLIA_H6_C092=0`), or
   `lebt_active=False`, or no stored old classes → hook returns `(None, None)`;
   parent arithmetic bit-identical.
2. Gradient flows only through `u_i = normalize(features)`; prototypes,
   precisions and running centroids are detached.
3. Hinge is one-sided: `L_CMG = 0` when `d_own < d_old_min` on all valid
   samples; zero gradient in that case.
4. No task index, class count, protocol literal, future state or test label
   enters; running centroids reset at each task change (`_c092_task`).
5. Telemetry `h6_c092_cmg` per LEBT-active task: batches, samples,
   violations, hinge/d_own/d_old_min sums, violation_frac, hinge_mean,
   d_own_mean, d_old_min_mean, `c092_cmg_active=1`.

---

## 6. Verification Contract

- **V1** flag only on H6-AR config; dataclass default False; env kill switch.
- **V2** `update_running` accumulates detached per-class sums/counts exactly.
- **V3** `running_directions` unit-norm centroids + validity mask.
- **V4** `competition_margin_loss` arithmetic exact vs manual recomputation
  (d_old, d_own, hinge, valid-mean, stats).
- **V5** gradient only on violating samples; zero when margin holds; descent
  step reduces the loss.
- **V6** hook integration: inert when flag off / LEBT inactive; active with
  flag on (loss > 0, counters accumulate, task change resets state).
- **V7** source wiring (bicyc_apg call, bicyc_lebt_apg emit, config flag).
- Server CPU: fresh exact-named dir, payload SHA256 check, AST, new tests,
  related regression modules.

## 7. Failure / falsification conditions

- Inert: `c092_cmg_violation_frac == 0` (or hook never active) on all
  LEBT-active tasks.
- Active but non-binding: active telemetry yet any of the six P0/P3 10ep
  signed deltas ≤ 0 or coverage < 8/10 (P0) / < 16/20 (P3).
- Wrong direction: absorption not reduced / thin cells regress / coverage
  below the C074 parent profile.
- Harmful: aggregate regression with active telemetry.

## 8. Experiment plan (Controller-owned)

- 10ep seed0 P0/P3 screen (v3_strict); if passed, 30ep seed0; then 200ep
  seeds [0,1].  Observe first: `h6_c092_cmg` records (violation_frac,
  hinge_mean, d_own_mean, d_old_min_mean), per-task terminal deltas on P0
  t5/t9 and P3 t8/t13/t14/t19, six signed deltas.  No Worker GPU training.

## 9. Startup Read Manifest

| Path | Ref / snapshot | Use | Complete |
|---|---|---|---|
| `autoresearch-lifecycle/memory_snapshots/ms_b5429e9ed8e6dd2e/H6_CURRENT_ARCHITECTURE.md` | snapshot ms_b5429e9ed8e6dd2e | constraint/source nav | yes |
| `.../RESEARCH_KNOWLEDGE.md`, `mechanism_fingerprints.json`, `candidate_history.json`, `knowledge_archive/C076.md` | same snapshot | historical hypotheses | yes |
| `.../directions/INDEX.md`, `LONG_HORIZON_BRIEF.md` | same snapshot | direction clue (non-binding) | yes |
| `tools/autoresearch/stage_config.json`, `src/official_metrics.py` | worktree base `eb04bccd` | contract | yes |
| `src/approach/bicyc.py`, `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc_apg.py`, `lebt_controller.py`, `h6_invariant_ops.py`, `glia61/config.py`, `h6_margin.py`, `apg_geometry.py` | base `eb04bccd` | source facts | yes (relevant sections) |
| `evidence/C074/{10ep,30ep,200ep}`, `C083..C090/10ep` metrics/matrices | local lifecycle evidence | raw observations | yes |
| server `ar_runs/3e2b536147e6/10ep/*/acc_taw-*.txt`, `runs/R351_B0_s0/*/acc_taw-*.txt` | read-only SSH fetch | raw taw/tag diagnostic | yes |
| `task` JSON fields (gates, output_schema, parent, variant_worktrees) | claim result `_claim_C091_01.json` | contract | yes |
| `task.manual_research` | — | none present this round | n/a |

Missing/not read: direction brief B_ANCHOR body; no 30ep/200ep `acc_taw`.
