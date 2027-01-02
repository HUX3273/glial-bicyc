# C141 PRN — prototype-referenced precision normalization of the canonical readout

Task: `evolve_C141_01_6e41ccf1` (generation 1, variant A, candidate `C141`).
Worktree base: `worktree_base_sha = 6198a4ef5ca75677b5dd6cb88cc47279985b5a2e`
(= C120 `98630fa47` + harness sync `24678f06be47`).
Development parent ported verbatim from `ar/C131-10ep` (`32e8ad6e7`): C122 AVP
(`h6_c122_avp.py`) + C131 MGO (`h6_c131_mgo.py`) and their wiring/tests.  C131
(C120 + C122 + MGO) is the strongest 200ep base of the lineage: P0
`+1.377/+1.890/+1.810` coverage `[8,7]/10`, P3 `+0.796/+0.980/+6.045` coverage
`[13,11]/20`, 10ep and 30ep STAGE_PASSED.  The failed reference C140 is
C131 + VGR.

## 1. Problem and hypothesis

### 1.1 The 200ep failure is a newborn acquisition deficit concentrated at late hops

C140 200ep (ALGORITHM_GATE_FAILED, coverage only): P0 deltas
`+1.206/+1.195/+1.020` coverage `[7,7]/10`; P3 `+0.582/+0.110/+3.510` coverage
`[10,12]/20`.  Recomputing per-task terminal and diagonal deltas from the
immutable C140 matrices: early tasks gain `+8..+17 pp` (retention surplus),
while the late tasks lose at birth (P3 s0 diag deltas t13..t19
`-12.6/-10.2/-6.6/-13.6/-20.6/-11.0/-13.6`) and only partially recover later.
The same pattern holds for C131 (`[8,7]`, `[13,11]`) and for C137 (`[8,6]`,
`[13,11]`); the coverage gate needs every seed at `>= 8/10` P0 and `>= 16/20`
P3.

### 1.2 Where the newborn queries go

The C076 200ep full diagnostic dump (`_c076_diag200_wt`, P3 seed0, task 19,
95 old + 5 newborn classes) contains the deployed post-task state and the 250
held-out validation features of the newborn task.  Replaying the exact
deployed readout (L2-normalised features and prototypes, `covs_inverted`,
single view) on those features:

* deployed accuracy `0.488`; of the 128 wrong newborn queries **121 are
  predicted as OLD classes** (7 as another newborn class);
* every stored precision has `trace(P_c) ~ 66.8` (no trace bias), the
  prototype norm is `||mu|| ~ 18` for both cohorts, and the plain cosine
  readout gives `0.516` — so neither trace nor prototype-norm calibration is
  the defect;
* the decisive quantity is the **query-independent constant of the quadratic
  form**, `s_c = m_c^T P_c m_c`:

  | dump | s_c aged (mean) | s_c newborn (mean) | gap |
  | --- | --- | --- | --- |
  | P3 seed0 | 0.860 | 1.000 | +0.140 |
  | P3 seed1 | 0.836 | 0.996 | +0.160 |
  | P0 seed0 | 0.613 | 0.677 | +0.064 |
  | P0 seed1 | 0.674 | 0.718 | +0.044 |

* the wrong newborn predictions go to classes with `s_pred - s_true = -0.138`
  on average (median `-0.147`): the captures are exactly the classes with the
  smaller `s_c`;
* the decision margin (min other distance minus own distance) has quantiles
  `[-0.274, -0.151, -0.006, +0.180, +0.299]` — the `s_c` gap is the size of the
  whole margin.

### 1.3 Hypothesis C141 (PRN)

The deployed readout is `d_c(u) = (u - m_c)^T P_c (u - m_c) =
u^T P_c u - 2 u^T P_c m_c + s_c` with `u = normalize(f(x))`, `m_c =
normalize(mu_c)`, `P_c = inv(norm_cov(sym(shrink_cov(Sigma_c, 3))))`.  The
third term `s_c` is **query independent**; it would be a common constant (and
harmless) if all `P_c` were isotropic, but the stored precisions are not: the
aged cohort's transported covariance carries a larger radial variance along
its own mean direction than the newborn cohort's covariance (measured
radial/tangential variance ratio 2.14 aged vs 1.31 newborn on P3 seed0 200ep;
6.61 vs 5.16 on P0 seed0), so `s_c < 1` for aged classes and `s_c ~ 1` for
newborn classes.  `s_c` therefore acts as a **hidden class prior** in the
readout: the aged cohort receives a constant distance bonus equal to the
newborn cohort's penalty, and newborn queries whose true margin is smaller
than that bonus are captured by old prototypes.  **Hypothesis: removing the
class-constant `s_c` from the ranking restores the newborn/old competition at
long horizons and lifts the terminal coverage without touching training,
prototypes, transport or view convention.**

## 2. Mathematical derivation

### 2.1 Decomposition and the constant term

For unit vectors `u, m_c` and SPD `P_c`:

```
d_c(u) = (u - m_c)^T P_c (u - m_c)
       = u^T P_c u  -  2 u^T P_c m_c  +  m_c^T P_c m_c
       = q_c(u)     -  2 a_c(u)      +  s_c
```

`q_c(u)` is query dependent, `a_c(u)` is the class-query alignment, and
`s_c = m_c^T P_c m_c` depends only on the class.  Under the deployed
pipeline `P_c = inv(C_c)` with `C_c = D^{-1/2} (Sigma_c + 3 dbar_c I)
D^{-1/2}` (unit diagonal), `trace(P_c) ~ 64` for every class, but
`s_c = 1 + m_c^T (P_c - I) m_c` is *not* constant: it is smaller than 1
exactly when the stored covariance has excess variance along `m_c` (radial
inflation), because then `C_c` has a large eigenvalue along `m_c` and `P_c` a
small one.

### 2.2 Normalisation

```
s_c  = m_c^T P_c m_c            (> 0, finite)
P~_c = P_c / s_c
d~_c(u) = (u - m_c)^T P~_c (u - m_c) = d_c(u) / s_c
        = q_c(u)/s_c - 2 a_c(u)/s_c + 1
```

Properties:

1. **Zero level set preserved**: `d~_c(m_c) = 0`, and `m_c^T P~_c m_c = 1` for
   every class.
2. **Scale invariance**: `P_c -> alpha P_c` (`alpha > 0`) leaves `P~_c`
   unchanged; the score is invariant to a positive rescaling of `Sigma_c`.
3. **Eigen-structure preserved**: `P~_c` has the same eigenvectors and the
   same eigenvalue ratios as `P_c`; only the per-class scale changes.
4. **Removes the constant prior exactly**: `s_c` becomes `+1` for every class
   in the ranking, so the aged cohort's `s_c`-bonus disappears; the
   query-dependent terms are rescaled by the same `1/s_c`.
5. **No training/state/readout-rule change**: the transform is applied to the
   already-computed `covs_inverted` after the task state is written and before
   any evaluation of it; `means`, `covs`, `covs_raw`, the transport, the
   losses, the optimizer and the two-view (TTFC) query convention are
   untouched.  Under TTFC the score is `0.5 [d_c(u_+) + d_c(u_-)]`, whose
   constant term is again `s_c`, so the same normalisation applies verbatim.
6. **Budget monotonicity**: the radial anisotropy grows with the transport
   history, so the `s_c` spread (and therefore the correction) is small at
   short budgets and grows with the budget — the mechanism is near-no-op on
   the 10ep screen and acts on the 200ep failure.

### 2.3 Offline replay on the 200ep dumps

Replaying the deployed readout vs the normalised readout on the C076 200ep
newborn validation features (same stored state, single view):

| dump | deployed | PRN | error → old (deployed) | error → old (PRN) |
| --- | --- | --- | --- | --- |
| P3 seed0 | 0.488 | **0.740** | 121 | 50 |
| P3 seed1 | 0.500 | **0.696** | — | — |
| P0 seed0 | 0.562 | **0.672** | — | — |
| P0 seed1 | 0.646 | **0.706** | — | — |

(A partial correction `d_c - alpha s_c` sweeps monotonically: alpha =
0.25/0.5/0.75/1.0 gives 0.532/0.620/0.680/0.736 on P3 seed0.)

## 3. Mechanism path and code mapping

| step | location | content |
| --- | --- | --- |
| module | `src/approach/h6_c141_prn.py` (new) | `flag_enabled`, `prototype_referenced_precision`, `telemetry_record` |
| flag | `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_prototype_referenced_precision: bool = False` (appended last) |
| enable | `src/approach/glia61/config.py` | H6-AR only: `use_prototype_referenced_precision=True` |
| hook | `src/approach/bicyc_lebt_apg.py::Appr.post_train_process` | after `super().post_train_process(...)`: rescale `self.covs_inverted` by `1/s_c` (all classes, `m_c = normalize(means[c])` when `is_normalization`), emit one `h6_c141_prn` telemetry record via `_apg_emit` |
| tests | `tests/test_h6_c141_prn.py` (new, 10 tests) | flag, algebra, ranking flip, fail-closed, telemetry, wiring |

`post_train_process` runs once per task after `train_loop` (which writes the
task state and recomputes `covs_inverted`) and before the stage test loop
calls `Appr.eval` for every seen task; `covs_inverted` is recomputed from
scratch at the next task's `train_loop`, so the normalisation never leaks
across tasks.

## 4. Invariants

* Flag off (legacy, or `GLIA_H6_PRN=0`) -> the block is skipped; `covs_inverted`
  is bit-identical to the parent.
* Only `covs_inverted` is rewritten; `means`, `covs`, `covs_raw`, the APG
  state, the distiller/adapter, the transport write and all losses are
  untouched.
* Fail-closed per class: a class with non-finite or `<= 1e-8` `s_c` keeps its
  parent precision bit-for-bit.
* No task index, class count, protocol literal, test split or fitted constant
  enters the rule; the normalisation is equivariant to any positive rescaling
  of `P_c`.
* dtype/device/shape of `covs_inverted` preserved (float64 computation of
  `s_c`, cast back).

## 5. Verification contract

* `tests/test_h6_c141_prn.py` (10 tests): flag/env; algebra (`m^T P~ m == 1`,
  `d~ == d/s`, zero level set, scale invariance); synthetic ranking flip from
  the measured `s_c` asymmetry; fail-closed NaN/zero cases; unnormalised
  path; cohort telemetry (`prn_old_scale_mean`, `prn_new_scale_mean`,
  `prn_scale_gap`, `prn_scale_dev_max`); source wiring.
* Related regression on an independent server CPU copy: the 20-module set
  used by the lineage (C122/C131 ports, TTFC, VPL, invariant ops, PGQ,
  scope-inert, capsules, readout parity/scope, stage-1 wiring, official
  metrics, APG onset/refresh/subspace, lamb inert, C015/C009 support).
* Formal stages 10ep seed0, 30ep seed0, 200ep seeds [0,1] under the live
  `task.gates`; Controller-owned.

## 6. Falsification conditions

1. **Premise rejected**: at 200ep `prn_scale_gap <= 1e-3` (aged and newborn
   `s_c` coincide) or `prn_scale_dev_max <= 1e-4` on every cell.
2. **Inert**: `prn_active == 0` or `prn_applied == 0` or `prn_classes == 0` on
   any cell; or the flag-off path differs from the parent.
3. **Active but ineffective**: `prn_scale_dev_max > 1e-3` at 200ep without any
   late-task diagonal/terminal improvement relative to C131/C140 200ep, or
   with the old-class capture share of newborn errors unchanged.
4. **Harmful**: any 10ep signed delta `<= 0` or coverage shortfall
   (`P0 < 8/10`, `P3 < 16/20`); or `d_F_last <= 0` at 30ep/200ep without a
   coverage gain; or old-class terminal accuracy collapse.
5. **Invariant violation**: `means/covs/covs_raw` or any training path changed
   by the flag.

## 7. Experiment plan (Controller-owned)

10ep seed0 -> 30ep seed0 -> 200ep seeds [0,1] on the live `task.gates`
(`v4_dual_channel`), P0/P3, matched B0 per seed.  Observe the six canonical
deltas, per-seed terminal coverage, the per-task diagonal/terminal profile
(late P3 tasks t12..t19), and the `h6_c141_prn` counters (`prn_scale_*`,
`prn_scale_gap`, `prn_classes`).  Promotion requires the live gate; stop and
report on any 10ep/30ep regression.

## 8. Novelty (7-field comparison with prior readout/anchor candidates)

* C071 added the Gaussian log-det constant `log det C_c` (Bayes normalising
  constant; measured effect ~0.2-0.4 vs distances ~100, offline replay shows
  no change) — a different term, failed 10ep.
* C046 equalised `trace(P_c)`; measured traces are already 66.4-67.2 (no
  premise); failed 10ep.
* C036 calibrated the per-class self-distance `tr(P_c Sigma_c)/D`; C124
  subtracted prototype-cloud centrality; C072 centred features before
  normalisation; C054/C130/C126/C137/C138/C140 changed the state/training.
* None normalises the quadratic form by the prototype's own Mahalanobis norm
  `s_c = m_c^T P_c m_c`; the measured `s_c` cohort gap and its match to the
  capture direction (`s_pred - s_true = -0.14`) are new.

## 9. Candidate card (body marker)

`research/h6_autoresearch/candidate_cards/C141-impl.md` carries

```
<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The deployed normalised readout d_c(u)=(u-m_c)^T P_c (u-m_c) contains the query-independent class constant s_c=m_c^T P_c m_c; aged classes have s_c<1 (radial covariance inflation) and newborn classes s_c~1, so s_c acts as a hidden class prior of size ~0.14 (P3) / ~0.05 (P0) equal to the decision margin. Rescaling P_c -> P_c/s_c removes the constant exactly (zero level set, eigen-structure and scale equivariance preserved).", "falsifier": "...", "activation_counts": ["lebt", "pgq", "apg", "prn_active"], "effect_counters": {"prn_classes": 1.0, "prn_applied": 1.0, "prn_scale_dev_max": 1e-4}} -->
```
