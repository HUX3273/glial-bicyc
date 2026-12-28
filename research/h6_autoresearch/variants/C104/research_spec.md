# C104 Research Spec — Unrouted Anti-Collapse (UAC) for the KD-pulled feature tensor

Candidate: **C104** (variant B, worktree `evolve_C103_01_a56365a2_v2_g1`)
Parent: C074 (`3e2b5361`), worktree base `3a8ccf5b`
Task: `evolve_C103_01_a56365a2` (evolve of failed C101 / sibling C102)

## 1. Scientific problem

In H6-AR the shared feature tensor `z` is moved by three channels that operate
on **different views** of it:

- **CE + anti-collapse** act on the APG-routed view `features_cls = P z`
  (`bicyc_apg.train_backbone`: `cls_loss` on `features_cls`,
  `loss_ac(features_cls, beta)`);
- **the KD anchor** `L_new2old = || D_g(z_new) − z_old ||²` acts on the
  **unrouted** view `features_kd = z` (identity view, `bicyc_apg._route_features`
  plastic mode);
- the **readout** consumes the unrouted view `z` (canonical Bayes readout).

The retention objective (the KD anchor) and the plasticity regularizer
(anti-collapse) therefore act on different linearisations of the same tensor.
The APG operator `P` suppresses the old-class directions (`P_old` projection,
`GLIA_APG_OLD_PROJ=0.5`, `OLD_MIX=0.75`), i.e. precisely the directions in which
the KD anchor pulls `z` toward the old model's coordinates.  The routed view
`P z` is structurally **blind** to collapse occurring in those suppressed
directions: a rank collapse of the unrouted tensor inside the old-class subspace
is invisible to a regularizer computed on `P z`.  The side effect of the KD
objective — pulling the shared tensor toward the frozen old coordinates and
collapsing the acquisition directions — is therefore not limited by the
existing anti-collapse term, which is exactly the "one objective's correction
causing side effects in other learning stages" the manual research requirement
asks us to identify and limit.

**Core hypothesis (UAC):** Applying the same anti-collapse regularizer to the
**unrouted** feature tensor — the tensor the KD objective actually moves and
the tensor the readout consumes — makes the regularizer see and limit the
KD-induced collapse of the acquisition directions, without changing the CE
channel, the KD anchor, the APG operator, the readout or any stored state.
The regularizer keeps its frozen dose (`alpha = 1.0`, `beta = 1.0`, the same
`loss_ac` functional); only the viewpoint it acts on moves from the routed
proxy to the shared tensor itself.

## 2. Historical basis and distinction from close predecessors

- **The manual research requirement (MR-20261228T182246Z-fe351a)**: after C101
  (SCC) failed, stop fiddling with the shared gradient direction and examine
  whether H6's CE/KD objectives themselves represent real cross-task retention
  and new-task learning needs, and how to identify and limit the side effects
  of one objective's correction on other learning stages.  UAC is an
  objective-side mechanism: it does not change either objective's form; it
  moves the plasticity regularizer to the view the retention objective moves.
- **C099 (Pareto merge)** tried to reconcile the CE and KD *gradients* and
  failed; its telemetry showed the conflict premise was false.  UAC does not
  touch the gradient merge; it acts on the regularizer's viewpoint.
- **C019 (APG routing off)** and the APG-operator edits (C087/C088/C089) edited
  the routing operator itself and are on the do-not-repeat list.  UAC does not
  change `P`, the routing, or the CE channel's gradient; it changes which tensor
  the pre-existing anti-collapse term is computed on.
- **Anti-collapse is a pre-existing frozen term** (`alpha=1.0`, `beta=1.0`,
  `loss_ac` with Cholesky-diagonal clamp), not a new coefficient: UAC relocates
  it, it does not add or tune a loss weight.
- **C102 (WCA)** changed the KD anchor's metric and failed; **C101 (PVQ)**
  changed the readout and failed at 30ep.  UAC changes neither: it is a
  training-side regularizer relocation, orthogonal to both.

## 3. Mathematical derivation

The frozen anti-collapse regularizer (`bicyc.py:32–38`):

    cov = cov(features),  L = cholesky(cov + 1e-6 I),
    loss_ac(features, beta) = − mean( clamp( diag(L), max=beta ) ).

It penalises feature-covariance Cholesky diagonals above `beta` (it pushes
large per-coordinate variances down, i.e. it is an anti-collapse / scale
regulator on the *view it is computed on*).  In the parent the view is the
routed tensor:

    ac_parent = loss_ac( P z , beta ),      total_loss += alpha * ac_parent.

The KD anchor pulls the unrouted tensor `z` toward the old coordinates:

    g_KD = ∂/∂z [ lambda_bi * || D_g(z) − z_old ||² ].

The routed view `P z` suppresses the old-class directions (the span of the
stored old-class means, rank ≤ 16–24), so for any collapse `Δ` of `z` inside
that span, `P Δ ≈ 0` and `loss_ac(P(z+Δ)) ≈ loss_ac(P z)`: the routed
regularizer is first-order blind to the collapse the KD pull induces.  The
unrouted regularizer sees it directly:

    ac_UAC = loss_ac( z , beta ).

**UAC definition:** when the flag is on, the anti-collapse term applied to the
training loss is computed on the unrouted feature tensor:

    ac = loss_ac( features , beta )        (instead of loss_ac(features_cls, beta)),
    total_loss = ... + alpha * ac.

Properties:

1. **Same functional, same dose, new viewpoint.**  `alpha`, `beta` and the
   `loss_ac` form are the frozen ones; the total regularizer budget is
   unchanged, only the tensor it acts on changes.
2. **Directly counteracts the KD-induced collapse.**  The KD gradient moves
   `z`; the unrouted anti-collapse gradient acts on the same `z`, so the
   regularizer's restoring force is co-located with the side effect it must
   limit.
3. **CE channel untouched.**  The CE loss, its routing, and the KD anchor are
   unchanged; the backbone still receives `P^T g_CE + g_KD` before the global
   clip.
4. **Degenerate reduction.**  When APG routing is off (`features_cls = z`) or
   `P = I`, the unrouted and routed views coincide and UAC is bit-identical to
   the parent.
5. **Readout alignment.**  The readout consumes the unrouted `z`; regularizing
   the unrouted tensor regularizes the exact object the readout scores.

## 4. Mechanism path and code mapping

- `src/approach/h6_c104_uac.py` (new): `flag_enabled(cfg)` (config flag
  `use_unrouted_anti_collapse` + `GLIA_H6_UAC=0` kill switch);
  `unrouted_anti_collapse(features_cls, features, beta)` → `(loss, stats)`
  (returns the parent routed term when the flag is off, the unrouted term when
  on); `UACStats` accumulator + `task_record(t)`.
- `src/approach/bicyc_apg.py` — `train_backbone`: the anti-collapse call
  `ac, _ = loss_ac(features_cls, self.beta)` is replaced by the UAC helper
  when the flag is on; the returned `ac` enters `total_loss` with the frozen
  `alpha` exactly as before.  No other line of `train_backbone` changes.
- `src/approach/bicyc_lebt_apg.py` — `__init__` creates the `UACStats`
  accumulator when the flag is on; `post_train_process` emits the per-task
  `h6_c104_uac` telemetry record through `_apg_emit` (telemetry only).
- `src/approach/h6_invariant_ops.py` — new config field
  `use_unrouted_anti_collapse: bool = False` (appended last).
- `src/approach/glia61/config.py` — the `H6-AR` entry gains
  `use_unrouted_anti_collapse=True`; `FROZEN_H6_EFF` and its hash are untouched.

Invariants preserved: no task index / task-position / future information; no
replay; no change to B0, the evaluator, the readout, the stored state, the
transport, the adapters, the KD anchor, the CE loss, `lambda_bi`, `alpha`,
`beta` or the optimizer/clip; the anti-collapse functional and dose are the
frozen ones.  Flag off (or legacy variant) → parent arithmetic bit-for-bit.

## 5. Verification contract

Local/server CPU unit tests (`tests/test_h6_c104_uac.py`) must show:

- V1 flag exists only on the H6-AR config entry, honours the kill switch, and
  `FROZEN_H6_EFF` hash is intact (`2d93f81d…b287`);
- V2 flag off: the helper returns exactly the parent routed term
  `loss_ac(features_cls, beta)` (bit-for-bit);
- V3 flag on: the helper returns exactly `loss_ac(features, beta)`
  (independent float64 reference of the Cholesky-diagonal clamp);
- V4 the unrouted term penalises collapse: features with a small-rank /
  small-variance construction produce a strictly larger loss than spread
  features, and the gradient pushes the Cholesky diagonal down toward `beta`;
- V5 gradient flows to the backbone through the unrouted features (the
  returned loss depends on `features`, not on `features_cls`, when the flag
  is on);
- V6 degenerate case: when `features_cls` is an identity view of `features`
  (routing off), UAC equals the parent term;
- V7 fail-closed on non-finite inputs / shape mismatch;
- V8 `UACStats` accumulator and `task_record` fields;
- V9 source wiring: `bicyc_apg.train_backbone` gates the anti-collapse call on
  `h6_c104_uac.flag_enabled`; `bicyc_lebt_apg` initialises and emits the
  `h6_c104_uac` record; `glia61/config.py` enables the flag on H6-AR only.

Server CPU regression: the related modules listed in the round's test plan
(LEBT/APG/QMC/readout/identity suites) must stay green (the single
pre-existing `test_h6_ar_foundation` failure on the pristine base is
acknowledged and not caused by this change).

## 6. Falsification conditions

The hypothesis is falsified if any of the following holds at 10ep seed0
(P0/P3, v3_strict screening):

- **No collapse to limit:** telemetry shows the unrouted tensor's Cholesky
  diagonal is already at/below `beta` on real batches (`uac_unrouted_viol_frac
  ≈ 0`), i.e. the KD pull does not induce the collapse the mechanism targets;
- **Retention damage:** F_last or the P3 t8/t13 relative-retention cells
  degrade vs the parent C074 10ep baseline (P0 8/10, P3 16/20), showing the
  routed-view regularization was load-bearing;
- **Acquisition damage:** coverage falls below the parent's on either protocol
  (P0 < 8/10 or P3 < 16/20) with no corresponding F_last improvement;
- **Dose confound:** the change acts only through an effective dose change
  (the unrouted tensor's regularizer magnitude differs from the routed one by
  more than the collapse signal it is meant to limit), which the telemetry
  (routed vs unrouted viol fractions) must be able to distinguish.

Distinguishing observations: `uac_active` (batches), `uac_routed_ch_diag_mean`
/ `uac_unrouted_ch_diag_mean` (mean Cholesky diagonal of the two views),
`uac_routed_viol_frac` / `uac_unrouted_viol_frac` (fraction of coordinates
above `beta` in each view), `uac_gap` (unrouted minus routed viol fraction —
the blind spot the mechanism closes).

## 7. Experiment plan (Controller-scheduled; Worker does not run GPU training)

- **10ep seed0 P0/P3** (`v3_strict` screening): six signed deltas strictly > 0
  and coverage P0 ≥ 8/10, P3 ≥ 16/20 vs matched B0.  Read
  `uac_unrouted_viol_frac` / `uac_gap` first, then per-task terminal matrices
  (P0 t5/t9; P3 t8/t13/t14/t19).
- **30ep seed0** only if 10ep passes; **200ep seeds [0,1]** only if 30ep
  passes.
- Promotion/stop conditions: any 10ep gate failure stops the candidate (no
  coefficient tuning); a 30ep/200ep failure is recorded as long-horizon
  evidence, not as a reason to retune.
- Mechanism diagnostics to observe: per-task `uac_gap` trajectory (the
  routed-vs-unrouted blind spot), `uac_unrouted_viol_frac` (the collapse the
  KD pull induces), and the acquisition cells P0 t9 / P3 t14/t19.

## 8. Candidate card marker

Candidate card: `research/h6_autoresearch/candidate_cards/C104-impl.md`
(contains the `<!-- H6_MECHANISM_EVIDENCE ... -->` block with hypothesis,
falsifier and activation counts `["uac"]`).
