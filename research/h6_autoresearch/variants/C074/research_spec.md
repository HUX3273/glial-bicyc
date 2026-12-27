# C074 — TTFC: Two-View Flip-Consistent Readout of the Canonical Classifier

- **candidate_id**: `C074` (variant_key **B**, `variant_worktrees[1]`)
- **base commit**: `a54895bb63837afa2679bf15f9859752460f2468` (parent lineage C015 `7dfec3241f23`; src/approach identical to C015)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: evolve (failed reference C071; sibling failure C072)

---

## 1. Scientific question and hypothesis

H6-AR's stored class prototypes are built by `bicyc.Appr.create_distributions`
from the **pooled two-view features** of each training image: `f(x)` and
`f(flip(x))` are both written into the same per-class buffer and the mean /
covariance are estimated over the pooled sample (C060's exact ANOVA
decomposition: `mu_pool = mu0 - d/2`, `cov_pool = [2(n-1)/(2n-1)] Cov_within +
[n/(2(2n-1))] d d^T`, `d = E[f(flip(x))] - E[f(x)]`).  The canonical readout
(`bicyc.Appr.eval` via `patch_eval_official`), however, classifies each query
image exactly **once, unflipped**: the query feature is a single-view draw
while every stored prototype is a two-view pooled mean.  Whenever the flip
moves features systematically (`d_c != 0`), query and prototype live in
**different view conventions**: the query never receives the `-d/2` centre
correction the prototypes carry, so the discriminant inherits a class-dependent
view offset (and the query keeps the full single-view variance).

**Hypothesis (TTFC).**  Aligning the *query's* view convention with the
*stored* prototype convention — scoring each query by the **mean of the parent
quadratic form over the query's two views** — removes a systematic per-class
offset from the cross-task decision boundary without touching any state:

```
parent:   s_c(x) = d_c(u_+(x))                       u_+ = normalize(f(x))
TTFC:     s_c(x) = 0.5 * [ d_c(u_+(x)) + d_c(u_-(x)) ]   u_- = normalize(f(flip(x)))
```

with the same stored prototypes `m_c`, the same metric matrices `P_c` and the
same quadratic form `d_c`.  This is exactly the readout of a two-view pooled
query — the same reduction that built the prototypes, applied on the query
side.  It is parameter-free, task/protocol agnostic, changes no training
path, no prototype, no transport, no covariance and no metric matrix; and it
reduces to the parent readout when `f(flip(x)) = f(x)` (`d = 0`).

**Why this is not a variant of an already-falsified family.**  C072 subtracted
the global prototype centroid from *both* the prototypes and the queries
(common-mode compression); C060 changed the *birth moment estimator*
(prototype side); C071 added a per-class additive log-volume bias;
C043/C046/C054 reshaped `P_c`.  TTFC touches none of these: `m_c` and `P_c`
are untouched, no additive bias and no origin shift is introduced; the object
is the **query-side estimator convention** (`f(x)` → two-view mean over the
same two views the prototypes pooled).  No candidate in C001–C072 scored a
query with the flipped view at evaluation time.

**Cross-protocol argument.**  Both protocols pool two views in
`create_distributions` and evaluate single-view queries in `bicyc.Appr.eval`;
the rule is identical for every class, stage and protocol (no task index, no
class count, no protocol literal, no scalar).  It acts at every stage —
including the pre-onset tasks (t0–t4) where the state has zero transports —
so it is orthogonal to the boundary-transport channel.

---

## 2. Historical evidence basis (facts, numbers, references)

- C015 parent 10ep seed0 (v3_strict PASS): P0 `+1.44/+0.469/+1.73`, coverage
  8/10; P3 `+1.94/+0.909/+0.74`, coverage 16/20; 30ep FAILED (P0 5/10; P3
  13/20).  Thin cells P0 t5/t9, P3 t8/t13/t14/t19 (C067/C069 archives).
- C060 VMWB (view-matched birth moments) 10ep: P0 `+1.37/+0.422/+1.74` cov
  7/10; P3 `+1.49/+0.855/+0.22` cov 14/20 — it verified the flip-pooling
  bias exists (`mu_pool = mu0 - d/2`, rank-1 phantom variance) but fixing the
  **prototype** side did not lift coverage.  C060's own open question remains:
  "does the pooled two-view convention carry usable query-side structure?" —
  TTFC answers it from the query side with the stored state unchanged.
- C071 LVC (log-volume readout bias) 10ep: catastrophic (P0 coverage 0/10,
  A_last 5.57 vs B0 17.53); C072 MCC (centroid-centred readout) 10ep: P0
  7/10, P3 15/20 (one cell short).  Readout edits have large leverage but
  any *additive per-class* prior can flip the market.
- Source facts (base `a54895bb`):
  - `bicyc.Appr.create_distributions` (bicyc.py:548-593): `class_features`
    holds both `f(images)` and `f(flip(images))` per class (`feats_flip =
    self.model(torch.flip(images, dims=(3,)))`), means/covs pooled over both.
  - `bicyc.Appr.eval` (bicyc.py:680-714): single forward
    `features = self.model(images)`, then `diff = normalize(features) -
    normalize(means)`, `dist = diff^T covs_inverted diff`, `argmin`.
  - `fsccl74/run_h6_reset.py:81-101` (`patch_eval_official`): LEBT-active
    stages evaluate with `bicyc.Appr.eval` — the canonical `acc_tag` path.
  - `bicyc.py:699-701` passes `--normalize` → `is_normalization=True`.
- Mechanism evidence contract: harness `diag_counts` has only the four keys
  `{pgq, pgq_eval, lebt, apg}`; TTFC emits its telemetry into the apg JSONL
  via `_apg_emit`, so `activation_counts = ["lebt", "apg"]`,
  `effect_counters = {}`.

---

## 3. Mathematical derivation

### 3.1 View-convention mismatch of the parent readout

Let `z_+ = f(x)`, `z_- = f(flip(x))` and `u_+ = z_+ / ||z_+||`,
`u_- = z_- / ||z_-||`.  The stored prototype of class `c` is
`mu_c = E_{pool}[z] = (mu0_c + mu1_c)/2 = mu0_c - d_c/2` with
`d_c = mu1_c - mu0_c`.  The parent readout compares `u_+` against
`m_c = normalize(mu_c)`: for a query from class `c`, the angular position of
`u_+` is centred at `mu0_c` while the prototype is centred at
`mu0_c - d_c/2`, i.e. a class-dependent angular offset of order
`||d_c|| / (2 ||mu_c||)` radians.  With the near-identity correlation metric
`P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))` this offset directly shifts the
decision score of every class.

### 3.2 The two-view readout

```
s_c^{TTFC}(x) = 0.5 * [ (u_+ - m_c)^T P_c (u_+ - m_c) + (u_- - m_c)^T P_c (u_- - m_c) ]
```

- **Linearity**: `s_c^{TTFC}(x) = mean_{v in {+,-}} d_c(u_v)`.  It is the
  parent readout applied to each view and averaged; it is *not* a distance of
  a fused vector (which would introduce a cross-term the pooled-moment
  prototype does not model).
- **Special case**: if `f(flip(x)) = f(x)` for the model, `u_- = u_+` and
  `s_c^{TTFC} = d_c(u_+)` — bit-identical argmin to the parent (V5).
- **Convention match**: under the two-view query, the expected direction of
  `0.5 * (normalize(z_+) + normalize(z_-))` (up to the normalisation) is the
  pooled prototype's direction, removing the `-d_c/2` offset.
- **No new parameter**: nothing is estimated, nothing is stored, no task
  index / class count / protocol literal enters; `m_c`, `P_c`, `means`,
  `covs`, `covs_raw`, `covs_inverted` are read-only.
- **Eval-only**: the forward `model(images)` is followed by one extra
  `model(torch.flip(images, dims=(3,)))` per eval batch (same object
  `create_distributions` flips); the training trajectory is bit-identical to
  the parent, so any gate change is attributable to the readout only.

### 3.3 Expected magnitude and sign

Per query the two-view readout changes the score by
`0.5 * (d_c(u_-) - d_c(u_+))`; the decision flips when this cancels the
between-class margin.  The telemetry directly measures:
`ttfc_flip_dist_mean` = mean `||u_- - u_+||` over eval queries,
`ttfc_changed_frac` = fraction of eval queries whose argmin changes vs the
single-view parent, `ttfc_changed_delta` = raw count.  If the flip
displacement is ~0 the mechanism is inert; if it is non-zero, the change
concentrates on the orders-of-magnitude-smallest margins (thin cells).
Because the effect is symmetric across classes and protocols, it cannot
selectively reward a cohort the way C071's log-volume bias did.

---

## 4. Mechanism path and code mapping

| Step | File | Symbol / insertion point | Change |
|---|---|---|---|
| 1 | `src/approach/h6_c074_ttfc.py` (new) | `flag_enabled`, `two_view_features`, `two_view_dist`, `flip_displacement_stats`, `decision_change_stats` | pure helpers (per-view quadratic form mean, shift/decision telemetry) |
| 2 | `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_two_view_flip_consistent_readout: bool = False` (appended last) | config flag, default off |
| 3 | `src/approach/glia61/config.py` | `candidate_h6_config("H6-AR")` entry | flag = True **only** on H6-AR |
| 4 | `src/approach/bicyc.py` | `Appr.eval`, bayes branch | import `from . import h6_c074_ttfc`; when `flag_enabled(self._h6_hooks.cfg)`: compute `z_neg = self.model(torch.flip(images, dims=(3,)))`, `dist = h6_c074_ttfc.two_view_dist(features, z_neg, self.means, self.covs_inverted, self.is_normalization)[0]`; accumulate query/changed/pair telemetry counters; parent path unchanged when flag off |
| 5 | `src/approach/bicyc_lebt_apg.py` | `post_train_process` after `super()` | import `h6_c074_ttfc`; emit one `h6_c074_ttfc` record per stage via `_apg_emit` with deltas since the previous report (`ttfc_queries_delta`, `ttfc_changed_delta`, `ttfc_changed_frac_delta`, `ttfc_flip_dist_mean_delta`, `ttfc_active`) |
| 6 | `tests/test_h6_c074_ttfc.py` (new) | V1–V7 | CPU contract tests (see §6) |

`bicyc.Appr.eval` is the canonical path that `patch_eval_official` routes
LEBT-active stages to; the LEBT raw readout (`_evaluate_raw_gate`), the
training losses, the prototype/transport/state writes and all hyper-parameters
are untouched.

---

## 5. Invariants

- Flag off (default config / any non-H6-AR variant / `GLIA_H6_TTFC=0`): the
  parent arithmetic runs bit-for-bit (no flip forward, no counter updates).
- Flag on: only the query scoring changes; `means`, `covs_inverted`,
  `classes_in_tasks`, `task_offset`, `tag_preds`/`taw_preds` semantics
  (argmin over all classes / over the task slice) unchanged; the linear
  classifier branch is untouched.
- No RNG draws (flip is deterministic); no state mutation; no new parameter.
- The flip uses `torch.flip(images, dims=(3,))`, identical to
  `create_distributions`.
- FROZEN_H6_EFF hash, protected files, identity pins, evaluator and B0
  untouched; no forbidden tokens in additions.

---

## 6. Verification contract (CPU, server independent copy)

- **V1** flag exists only on H6-AR; `GLIA_H6_TTFC=0` disables it; default /
  None / other variants report False.
- **V2** `two_view_dist` equals the exact per-view mean of the parent
  quadratic form (normalised and unnormalised paths), shapes `(B, C)`.
- **V3** `two_view_dist` reduces to the parent readout when `z_+ == z_-`
  (same argmin, same values up to fp tolerance).
- **V4** `flip_displacement_stats` exact on constructed tensors (pair
  distance mean/median, relative shift, zero for identical views, empty
  input); `decision_change_stats` counts argmin changes exactly.
- **V5** Integration through `bicyc.Appr.eval` on a flip-sensitive dummy
  model: flag ON equals the manually computed two-view argmin; flag OFF
  equals the parent single-view argmin; a flip-invariant model makes ON ==
  OFF bit-identical; the env kill switch restores the parent path; eval
  counters accumulate queries / changed counts.
- **V6** Flag off never calls the flip forward and leaves eval results equal
  to the parent arithmetic.
- **V7** Source wiring: `bicyc.Appr.eval` gates on
  `h6_c074_ttfc.flag_enabled` and calls `two_view_dist`; `bicyc_lebt_apg`
  emits the `h6_c074_ttfc` record; `glia61/config.py` enables the flag on
  H6-AR only.

---

## 7. Falsification conditions

1. **Inert**: `ttfc_flip_dist_mean_delta` ≈ 0 and `ttfc_changed_frac_delta`
   == 0 on all stages (features already flip-invariant).
2. **Active but non-binding**: verified active telemetry (nonzero displacement
   and changed decisions) yet any of the six P0/P3 10ep seed0 signed deltas
   ≤ 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3).
3. **Wrong-direction cohort effect**: the changed decisions systematically
   hurt the thin retention cells (P0 t5/t9, P3 t8/t13/t14/t19) or the
   acquisition cells (P0 t9, P3 t19), documented with per-stage counters.
4. **Harmful**: consistent regression relative to the C015 parent profile with
   active telemetry.

---

## 8. Experimental plan (Controller-owned)

- **Stage 1 (screening)**: 10ep, seed 0, P0 and P3, matched frozen B0, gate
  `v3_strict`: six signed deltas strictly > 0 and terminal coverage ≥ 8/10
  (P0) / ≥ 16/20 (P3).
- **Stage 2 (confirmation)**: 30ep seed 0 per `task.gates`; **Stage 3**: 200ep
  seeds `[0, 1]` per `task.gates` (real-time `stage_config.json` is
  authoritative).
- **Mechanism observables to read first**: per-stage `h6_c074_ttfc` records
  (`ttfc_queries_delta`, `ttfc_changed_frac_delta`, `ttfc_flip_dist_mean_delta`),
  the per-task terminal delta vector and the dtaw/dgap decomposition; then
  the six canonical deltas / coverage.
- **Promotion / stop**: promotion only by the Controller gate; stop and record
  a falsification if the 10ep screen reports inert telemetry or any negative
  signed delta / coverage shortfall with active telemetry.

---

## Candidate card body (marker for Controller)

`C074` (TTFC) aligns the query's view convention with the stored prototypes':
prototypes pool `f(x)` and `f(flip(x))`, the canonical eval uses only `f(x)`.
Scoring the mean of the parent quadratic form over both query views removes
the `-d/2` per-class view offset, readout-only, with the stored state and the
metric entirely untouched.
