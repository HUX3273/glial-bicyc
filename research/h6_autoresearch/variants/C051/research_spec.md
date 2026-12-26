# C051 — Support-Relevance–Weighted Anchor (SRWA) for the LEBT new→old distillation term

Candidate card marker: `C051` (variant A, worktree `evolve_C051_01_49d87307_g1`).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The LEBT new->old anchor spends an equal plasticity budget on every current-task sample even though its retention value is concentrated on samples whose frozen old-frame feature is aligned with a stored old-class prototype direction; re-allocating the same total anchor dose by old-support relevance preserves old-class readout geometry where it is exposed and frees plasticity on unsupported directions, improving LEBT-era terminal coverage without changing the anchor's mean strength.", "falsifier": "With the SRWA weights verified non-degenerate (per-task mean weight 1, weight std > 0, support cosine non-constant) on every routed task, 10ep seed0 fails the v3_strict gate: coverage P0 < 8/10 or P3 < 16/20, or any of the six signed deltas <= 0, or the weighted anchor degrades P3 d_F_last relative to the C015 parent.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## 1. Scientific problem and hypothesis

### 1.1 Problem

On the C015 lineage the H6-AR parent passes the 10ep seed0 gate exactly at the
threshold (P0 8/10, P3 16/20) and fails at 30ep (P0 5/10, P3 13/20).  The
per-task decomposition of the canonical evidence shows that the binding losses
of the lineage are **acquisition deficits of LEBT-era tasks**: the terminal
delta of the newest task is −2.0 (P0 t9) and −2.6 (P3 t19) with zero
forgetting, and the 30ep birth deltas of mid-chain tasks (P3 t4 −3.4, t10
−6.4, t12 −2.4) are already negative at birth.  R123's aligned control
(transport off, same lambda_bi) shows the LEBT-routed objective is what costs
late plasticity: the only backbone-gradient term of the distillation block is

```
L_new2old = mean_i || D_g(z_new_i) - z_old_i ||^2 ,   z_new = features_{t}(x_i),  z_old = old_model(x_i)
```

with `D_g(x) = x + (D(x) - x) P_D` and `P_D` having diagonal `M_D >= 0.15` in
the old-space LEBT basis, i.e. every mode carries at least 72 % of the direct
coordinate anchor.  The anchor is applied with the same weight to every sample
of the current-task minibatch.

### 1.2 Hypothesis (falsifiable)

The retention value of that anchor is **not uniform across samples**.  During
task `t >= 5` the stored old-class prototypes `means[:n_old]` and the frozen
previous-model features `z_old = old_model(x)` live in the *same* frame (the
boundary transport at `t-1` wrote the prototypes into the frame of the model
that becomes `old_model`).  A current-task sample whose `z_old` is strongly
aligned with some stored old-class prototype direction is a sample whose
feature motion under task-`t` training directly taxes an old-class decision
region; a sample whose `z_old` is near-orthogonal to all stored old-class
directions moves in directions the old readout barely uses.  Allocating the
same *total* anchor dose by this old-support relevance should keep the
old-class readout geometry where it is exposed and return plasticity to the
unsupported directions.

## 2. Historical grounding and novelty

- C015 (parent): passes 10ep (8/10, 16/20), fails 30ep; 10ep newest-task
  birth delta −2.0 (P0 t9) / −2.6 (P3 t19).  These numbers come from the
  canonical `acc_tag_matrix.json` evidence bundle of C015 (see
  `research_evidence.md`).
- C040 showed the measured 10ep/30ep plasticity cost comes from the LEBT
  transport channel rather than the distillation weight; C047 showed that
  relaxing the anchor (affine quotient) yields huge late-task acquisition
  gains but destroys P3 retention (d_F_last −3.83, coverage 12/20).
  Therefore the problem is *which part of the anchor* to keep, not its scalar
  strength.
- Historical candidates reweighted/global-gated the anchor or the APG channel
  globally (C008/C009 separability/drift gates, C030 identity-normalised
  map objective, C040 effective-rank decay, C013/C014/C015 support priors on
  P_old): all are one global scalar (or one global mask) shared by every
  sample.  No prior candidate allocates the anchor dose **per sample** by each
  sample's alignment with the stored old-class prototypes in the old frame.
- Mechanism-level fingerprint check (7 fields): failure_source = acquisition
  cost of LEBT-era tasks; core_hypothesis = sample-conditional anchor value;
  intervened_mechanism = `L_new2old` per-sample weighting in
  `_distill_routed`; key_math_change = `w_i = (s_i+eps)/mean(s+eps)` with
  `s_i = max_c cos(z_old_i, mu_c)`; expected_path = stronger old-class anchor
  on exposed samples / freed plasticity elsewhere; falsifier = non-degenerate
  weights with no coverage/delta gain; verification_result = pending Controller
  10ep/30ep/200ep.  None of C001–C050 shares this object.

## 3. Mathematical definition

Notation at a routed training minibatch of task `t >= 5`:

- `B` samples with old-frame frozen features `z_old_i in R^S`, `S = 64`;
- stored old-class prototypes `mu_c in R^S`, `c = 1..n_old`, `n_old =
  means.shape[0]`, expressed in the old frame;
- routed distiller output `u_i = D_g(z_new_i) = z_new_i + (D(z_new_i) -
  z_new_i) P_D`.

Define the old-support relevance

```
s_i = max(0, max_c  < z_old_i , mu_c > / (||z_old_i|| ||mu_c||))  in [0, 1]
r_i = s_i + eps,                 eps = 0.1  (numerical floor, no zero weight)
w_i = clip( r_i / mean_j r_j , 0, Wmax ),  Wmax = 4.0
w_i <- w_i / mean_j w_j          (exact unit mean: sum_i w_i = B)
```

Then the candidate replaces only the default new→old term

```
L_new2old^SRWA = (1/B) sum_i w_i * (1/S) sum_s ( u_is - z_old_is )^2
```

and everything else (`L_old2new`, cycle terms, pair term, P_A/P_D routing,
QMC transport, adapter fit, readout state) is bit-identical to the parent.

Properties:
1. `mean_i w_i = 1` exactly → the aggregate anchor dose is unchanged; the
   mechanism is a *re-allocation*, not a dose change (falsifies "it just scales
   lambda_bi").
2. If all `s_i` coincide, `w_i = 1` and `L_new2old^SRWA = F.mse_loss` (identity
   check in tests, tolerance 1e-6).
3. `w` is bounded: `w_i > 0` and `w_i <= Wmax / min_j (w_j)` which is finite;
   after clipping and renormalising the weights stay in a bounded range
   (observed `Wmax` cap 4.0).
4. Fail-closed: empty `means`, `z_old` with no overlap dimension, or any
   non-finite value returns `(None, None)` and the parent `F.mse_loss` is used.
5. Protocol/task-invariant: only `z_old`, the current minibatch and the
   model's own stored prototypes enter; no task index, protocol label, future
   information or labels of the current task are read.

## 4. Mechanism path and code mapping

| file | change |
| --- | --- |
| `src/approach/h6_c051_srwa.py` | new: `support_relevance_weights`, `weighted_anchor_loss` |
| `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_support_relevance_anchor = False` (appended field) |
| `src/approach/glia61/config.py` | H6-AR enables `use_support_relevance_anchor=True` (candidate worktree only) |
| `src/approach/bicyc_lebt.py` | `_distill_routed` default `elif _w is None:` branch uses the weighted anchor when the flag is on; `_c051_accumulate` telemetry helper |
| `src/approach/bicyc_lebt_apg.py` | `pre_train_process` resets the accumulator; `post_train_process` emits one `c051_srwa_anchor` record per task into the APG diagnostic JSONL |
| `tests/test_h6_c051_srwa.py` | 9 CPU contract tests |

Mechanism path: the anchored quantity is the feature gradient of the backbone
through `D_g` inside `L_new2old`; the weighting changes the relative
contribution of each sample's anchor residual.  The plastic-channel operator
`P` (CE + anti-collapse) is untouched.

## 5. Invariants / safety

- Flag off ⇒ bit-identical parent path (`use_support_relevance_anchor=False` is
  the dataclass default and every other variant config leaves it off).
- No RNG consumption; no new parameters; no change to optimizer, RNG, seed.
- Never raises: any exception in the candidate block is caught and the parent
  MSE is used (mechanism can only be inert, never crash a run).
- The dataclass field is appended last, preserving existing positional layout.

## 6. Verification contract (local + server CPU)

1. AST parse of every changed Python file (no bytecode written).
2. Unit tests `tests/test_h6_c051_srwa.py` (9): weight normalisation, bounds,
   monotonicity in support, uniform-support identity, fail-closed degenerate
   inputs, dtype/device preservation, weighted-loss identity at w=1 and
   re-allocation, `_distill_routed` wiring with flag off (parent MSE) and flag
   on (weighted formula + telemetry counters), fallback without old means, and
   H6-AR-only config enablement.
3. Targeted regression modules on the server: C015 support prior calibration,
   h6_invariant_ops, R341 PGQ, scope_inert, h6_affine_support, C009 exposure,
   R346 capsules, R342 readout parity, R352 readout scope, official_metrics.
4. Evidence that the mechanism runs: one `c051_srwa_anchor` JSONL record per
   routed task with `anchored_batches > 0`, `weight_std_mean > 0`,
   `weight_mean ≈ 1`, `degenerate_batches == 0`.

## 7. Falsification conditions and experiment plan

- **Activation falsifier**: if every routed task lacks `c051_srwa_anchor`
  records, or `anchored_batches == 0`, or `weight_std_mean == 0` on every task
  (degenerate weights), the mechanism is an empty op and the hypothesis is not
  tested.
- **Screening falsifier (10ep seed0, v3_strict, Controller)**: any of the six
  signed deltas ≤ 0, P0 coverage < 8/10, or P3 coverage < 16/20 while the
  mechanism is verified active ⇒ falsified at screening.
- **Confirmation falsifier (30ep seed0)**: coverage P0 < 8/10 or P3 < 16/20 or
  any signed delta ≤ 0 ⇒ the sample-conditional anchor hypothesis does not fix
  the 30ep acquisition-limited collapse.
- **Predicted effects**: P0 terminal coverage ↑ (the LEBT-era acquisition thin
  tasks t5/t9 are the target); P3 d_F_last ≥ C015's +0.74 and coverage ≥ 16/20;
  A_last/A_inc aggregates preserved (dose unchanged); long horizon: the freed
  plasticity should show up first in the birth delta of LEBT-era tasks while
  early-task retention (F_last) stays ≤ B0.
- Formal 10ep → 30ep → 200ep scheduling is Controller-owned; this task only
  delivers code, tests, files and the bundle.
