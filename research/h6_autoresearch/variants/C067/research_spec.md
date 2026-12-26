# C067 — FATD: Frame-Aligned Teacher Distillation

Candidate card body (C067, variant A of evolve_C067_01_ed5156cf):

- **cid**: C067
- **name**: FATD — Frame-Aligned Teacher Distillation
- **status**: IMPLEMENTATION_READY (engineering only; no formal experiment run by Worker)
- **worktree**: `autoresearch-lifecycle/worktrees/evolve_C067_01_ed5156cf_g3`
  (base `c4f644e589caf1c29547f8d073640d67246279bf`)

## 1. Problem and hypothesis

### 1.1 Scientific problem

The C015 lineage's 10ep screening failure mode is terminal per-task coverage
(8/10 and 16/20 are required; the parent passes at exactly zero margin and every
C016-C066 sibling fell to 5-7/10 and 12-15/20). The failing cells decompose into
two families (measured from the C015 10ep canonical acc_tag matrices vs B0):

1. **Acquisition-bound cells**: newest-task diag accuracy below B0 (P0 t9 -2.0,
   P3 t19 -2.6, P3 t14 birth deficits) with zero forgetting — the newest task
   cannot be forgotten, so these are taxes paid during learning, not retention
   losses.
2. **Retention-bound cells**: mid-chain tasks that peaked above B0 but were then
   forgotten (P3 t8 peak +3.2 then -17.4 vs B0 -13.4; P3 t13).

Every prior candidate attacked the retention side (mask/basis/transport/readout
edits) or the total anchor dose (C063/C064/C065), and each either kept or
worsened the acquisition-bound cells. The one candidate that touched a
frame-level channel (C066, cumulative BN running statistics) catastrophically
degraded BOTH families (P0 2/10, P3 1/20, all six deltas -4 to -16) — because it
changed the frame of the *student/current-task evaluation itself*.

### 1.2 Source-level mechanism analysis (what actually happens on the wire)

During every LEBT-active task (t >= GLIA_LEBT_START_TASK = 5), the routed
distillation `bicyc_lebt._distill_routed` computes, per batch:

```
with torch.no_grad():
    z_old = self.old_model(images)          # frozen teacher, eval-mode BN
z_new = features                             # current model, train-mode BN
...
L_new2old = F.mse_loss(z_old_hat, z_old)     # D-direction anchor
L_old2new = F.mse_loss(z_new_hat, z_new.detach())   # A-direction anchor
```

The ResNet18 backbone contains 20 BatchNorm2d layers. In **train mode** (used by
`bicyc_apg.train_backbone`: `self.model.train()` per epoch, then
`features = self.model(images)`) each BN layer normalizes activations with the
CURRENT batch's statistics. In **eval mode** (the frozen
`old_model = copy.deepcopy(self.model).eval()`, bicyc.py `train_loop`) each BN
layer normalizes with the running statistics accumulated through the end of the
previous task (momentum 0.1; 90 (P3) / 190 (P0) batches per task after task 0).

So the paired quantities `(z_old, z_new)` that define the anchor live in **two
different BatchNorm regimes**: the teacher's features are eval-mode
(running-statistic) features, the student's features are train-mode
(batch-statistic) features. The MSE anchor therefore cannot distinguish:

- (a) genuine representation drift the adapter should learn to invert, from
- (b) the systematic train/eval normalization-regime offset.

Component (b) is not a property the current task's backbone "did" — it is an
artifact of evaluation mode. Forcing the current features to reproduce the
teacher's eval-mode coordinates through `L_new2old = ||D_g(z_new) - z_old||^2`
spends acquisition gradient budget on reconciling the regime offset instead of
learning the new classes. This is a causal, mechanistic account of the
acquisition-bound cells that survives the falsification of every prior
explanation (scalar dose C064, parameter anchor C063, gradient-conflict removal
C065).

The boundary adapter refit (`_adapt_routed` / `_adapt_unrouted_quadrature`)
already calls `self.model.eval()` before the refit loop, so there both sides are
eval-mode — the old->new frame change the adapter must model is the real
running-statistic change. FATD deliberately does NOT touch the boundary path.

### 1.3 Core hypothesis (falsifiable)

**H1**: A significant part of the persistent LEBT-era acquisition deficit is
caused by the train/eval BatchNorm regime mismatch between the frozen teacher's
evaluation (eval-mode, running statistics) and the current model's features
(train-mode, batch statistics) in the routed distillation anchor. Re-expressing
the SAME frozen teacher under the SAME regime as the student — evaluating the
teacher in train mode (batch statistics) with all BN buffers and module flags
restored bit-identically afterwards — removes the regime-offset component from
the anchor error, leaving only genuine representation drift, and thereby recovers
acquisition on LEBT-era/newest tasks (P0 t9, P3 t19/t14-class cells) without
weakening retention.

Crucially, unlike C066 (which changed the estimator of the running statistics
itself — thereby changing the frame in which the current task learns and
collapsing both protocols), C067 changes ONLY how the FROZEN TEACHER is
evaluated. The student path (z_new), the transport operators, the masks, the
readout, and the current model's own BN updates are all bit-identical. The
direction of the fix is "C066 inverted": C066 moved the student's frame toward
the frozen past; C067 moves the frozen teacher's evaluation toward the live
present.

### 1.4 Historical mechanism-level dedup (7-field fingerprint check)

- C065 (FGC): projected out the conflicting per-sample gradient component at the
  shared feature tensor. Different object (gradient geometry), did not touch the
  teacher regime. Failed coverage 6/10, 13/20.
- C066 (BNC): replaced the BN estimator (momentum=None cumulative). Different
  object (the estimator itself, changing the student's own frame). Catastrophic.
- C001-C004 (affine anchors): re-parameterized the A-map target via ridge
  regressions on current-task pairs; the teacher remained the same eval-mode
  `old_model` features; failed 30ep.
- C045 (bypass-detached D_g), C051 (SRWA per-sample anchor weights): anchor
  geometry edits on the same eval-mode teacher; coverage unchanged.
- C063/C064: parameter-space and temporal-dose anchors; no regime component.

No prior candidate C001-C066 re-parameterizes the frozen teacher evaluation
under the current model's live BN regime. The nearest mechanism is C066 (same BN
frame diagnosis, intervened on the estimator instead of the teacher's
evaluation regime), and its decisive failure is the exact a-priori falsifier
C067 was designed against: keep the student frame untouched.

### 1.5 A/B independence (vs C068)

- Causal explanation: C067 explains the acquisition tax by a *train/eval
  normalization-regime mismatch in the anchor target*; C068 explains a *different*
  acquisition tax by the *random-direction amplification of the anchor operator
  itself at task start* (fresh companion MLPs). Two different failure sources.
- Math: C067 changes where the teacher is evaluated (batch-statistic regime vs
  running-statistic regime); C068 changes the algebraic form of the deployed
  anchor operator at initialization (random projection vs deterministic
  identity-structured warm start). No shared equation.
- Falsification: C067's telemetry (regime-offset norm between eval-mode and
  train-mode teacher features) is a measured observable; C068's telemetry
  (initial anchor operator determinism / initial gradient alignment) is a
  different observable; neither can be derived from the other.
- Path: C067 acts through the distillation loss target; C068 acts through the
  companion operator construction at task onset. Disjoint mechanisms.

## 2. Mathematical derivation

### 2.1 Notation

Let `f_theta(x)` be the backbone with BatchNorm layers. For a given input `x`,
train-mode forward normalizes each BN layer with the per-batch statistics
`(mu_k^b, var_k^b)`; eval-mode forward uses running statistics `(r_k, s_k)`.

- `z_new = f_theta^{train}(x)` — live frame (batch statistics).
- `z_old^{eval} = f_{theta_prev}^{eval}(x)` — frozen teacher, running-statistic
  regime.
- `z_old^{train} = f_{theta_prev}^{train}(x)` — frozen teacher, batch-statistic
  regime (the FATD teacher).

The anchor is `L_new2old = E_x ||D_g(z_new) - z_old^{eval}||^2`.

### 2.2 The regime decomposition

Define the regime offset `delta_regime(x) := z_old^{eval}(x) - z_old^{train}(x)`.
Then

```
D_g(z_new) - z_old^{eval} = [D_g(z_new) - z_old^{train}] - delta_regime(x).
```

The original anchor error contains `E||delta_regime||^2` plus cross terms that
scale with the regime-offset magnitude and are systematic within a task (the
running statistics move slowly, so delta_regime is nearly constant across the
task's batches) and independent of the new class structure. The FATD anchor is

```
L_new2old^FATD = E_x ||D_g(z_new) - z_old^{train}||^2.
```

Because the teacher is frozen (`requires_grad=False` in effect under no_grad, and
the module is never trained), `z_old^{train}` is a constant with respect to the
backbone and distiller parameters — the same property as the parent's `z_old`.
The gradient of the anchor with respect to `z_new` and the distiller parameters
therefore differs only through the removal of the `delta_regime` term.

Note that train-mode BN normalizes with the current batch's statistics, which are
a deterministic function of the input batch alone at each layer. Both the student
(`z_new`) and the aligned teacher (`z_old^{train}`) therefore live in the *same*
regime: the anchor now compares two batch-statistic-normalized features, and the
only remaining difference is the genuine representation difference between the
current backbone and the frozen previous backbone.

### 2.3 Boundary to C066 and why the student frame must stay

C066 set `momentum=None` on the current model's BN layers, making the student's
running statistics a cumulative average of ALL batches (observed catastrophe:
P0 2/10, P3 1/20, d_F_last -8.9/-15.7). C067 keeps `momentum=0.1` everywhere and
only re-evaluates the frozen teacher. Formally:

```
C066: z_new -> z_new' (changed)   C067: z_old -> z_old^{train} (changed), z_new unchanged
```

The falsifier asymmetry is built in: if the regime mismatch hypothesis is right,
removing the teacher-side offset must HELP; if student-side frame movement is what
matters, C067 shows no improvement, cleanly separating the two directions.

### 2.4 Properties

1. **Zero parameter growth**: no new module, no new learnable state. The teacher
   re-evaluation uses only the existing forward pass in train mode with buffers
   restored.
2. **Protocol-generic**: no task index, no class count, no protocol literal. The
   mechanism is defined for any task, any split.
3. **Boundary-safe**: at the boundary, `adapt_distributions` runs
   `self.model.eval()` and refits the adapter on eval-mode `(z_old, z_new)`
   pairs; that path is left untouched, so the transported Gaussian state stays in
   the same eval-mode frame as the parent.
4. **Numerical safety**: the re-evaluation is a plain forward pass under no_grad;
   every BN buffer (running_mean, running_var, num_batches_tracked, eps) and the
   module eval flag are restored bit-identically in a finally block. Fail-closed:
   if any needed module is missing (non-BN backbone), the mechanism returns None
   and the anchor is bit-identical to the parent.

### 2.5 Expected effects

- **P0**: newest-task t9 diag delta should recover toward B0 (from -2.0 toward
  >= 0); mid-chain cells t5/t7 should stabilize; coverage >= 8/10 with all six
  deltas positive.
- **P3**: t19 (newest) and t14-class thin cells recover; t8/t13 retention
  unchanged or improved (anchor no longer wastes gradient on the regime offset);
  coverage >= 16/20.
- **long_horizon**: at 30ep/200ep the per-task acquisition tax should not
  compound (removing the regime offset prevents the accumulated over-constraining
  that C051 30ep showed on P0 LEBT-era tasks).
- Falsifier: with verified non-degenerate regime-offset telemetry
  (`fatd_offset_norm_mean > 0` on every routed task) the six deltas or coverage
  fail to improve.

## 3. Mechanism design (code mapping)

New module `src/approach/h6_c067_fatd.py`:

- `collect_bn_state(model)` — snapshot (module, running_mean, running_var,
  num_batches_tracked, eps) for all BatchNorm layers, detached clones.
- `teacher_features_aligned(appr, images)` — switch ONLY the BatchNorm layers of
  `old_model` to train mode (batch statistics), run `old_model(images)` under
  `torch.no_grad()`, and in a finally block restore all BN buffers and set the
  layers back to eval mode. Returns the teacher feature tensor (or None when the
  mechanism cannot be applied, in which case the caller falls back to the parent
  expression).
- `FATDTracker` — per-task counters `fatd_calls`, `fatd_restored_ok`, sampled
  `fatd_offset_norm_mean` / `fatd_offset_cos_mean` (relative difference between
  the eval-mode and train-mode teacher features, sampled every 20th call), and
  `record(appr, t)` which emits an `h6_c067_fatd` JSONL record via `_apg_emit`.

Wiring (all in worktree A only):

1. `bicyc_lebt.py::_distill_routed`: at the top of the routed path, when the
   tracker is present and enabled, compute the aligned teacher features; the
   rest of the routed path (z_old_hat, losses, cycle terms, engram terms)
   consumes the aligned `z_old` unchanged. Flag off / tracker missing → the
   exact parent expression.
2. `bicyc_lebt_apg.py::__init__`: build the FATDTracker when the H6-AR config
   flag `use_frame_aligned_teacher` is on (after `_h6_hooks` is constructed).
3. `bicyc_lebt_apg.py::post_train_process`: emit the per-task `h6_c067_fatd`
   record and reset the per-task counters.
4. `glia61/config.py`: H6-AR entry gains `use_frame_aligned_teacher = True`
   (H6-AR only; every other variant stays bit-identical).
5. `h6_invariant_ops.py`: `H6InvariantConfig` appended field
   `use_frame_aligned_teacher: bool = False`.

Telemetry counters (candidate-specific, surviving evidence):
`fatd_calls`, `fatd_restored_ok`, `fatd_offset_norm_mean`,
`fatd_offset_cos_mean`, per task, written to the apg JSONL via `_apg_emit`.

## 4. Verification contract

1. **Unit tests** (`tests/test_h6_c067_fatd.py`):
   - The aligned teacher evaluates with batch statistics: on a fixture with BN
     layers whose running stats differ from batch stats, the aligned output
     differs from the eval-mode output; with identical stats they coincide.
   - All BN buffers (running_mean, running_var, num_batches_tracked) and the
     eval flag are restored bit-identically after the aligned forward.
   - With the flag off, the routed path is bit-identical to the parent
     (structural AST check + guard check).
   - The tracker counts calls, records non-negative offsets, and emits a record
     with the expected fields; `record` returns None when disabled.
   - Legacy variant and non-H6-AR variants keep the flag False in
     `candidate_h6_config`.
2. **Server CPU**: AST check, new tests, related regression modules, SHA256
   manifest of the payload, remote cleanup.
3. **Formal experiments (Controller)**: standard v3_strict 10ep seed0 P0/P3,
   then 30ep, then 200ep seeds 0/1. Read the per-task terminal delta vector
   BEFORE any aggregate claim.

## 5. Failure / falsification conditions

- Telemetry shows `fatd_offset_norm_mean ~ 0` (the regimes were already aligned;
  mechanism inert) AND the metrics do not move -> H1 not supported in this
  regime.
- Telemetry shows non-degenerate regime-offset removal, yet P0 t9 / P3 t19
  newest-task cells remain negative, or coverage stays < 8/10, 16/20 -> the
  regime-mismatch component is not the binding acquisition tax (remaining
  candidates: companion-operator transient C068, head-geometry channels).
- Any 10ep regression relative to C015 on the retention side (t8/t13-class
  cells) -> the eval-mode teacher frame carries retention-relevant information
  (old-class prototypes live in that frame) — falsifies the "pure offset"
  decomposition.

## 6. Experiment plan (Controller-owned)

- 10ep seed0 P0 + P3 (screening; per-task terminal vectors required).
- If pass: 30ep seed0 P0 + P3; if pass: 200ep seeds [0,1] P0 + P3.
- Mechanism telemetry checked on every LEBT-active task before reading accuracy
  (fatd_calls > 0, offset non-degenerate, restore counter OK).
- Comparison set: C015 parent (8/10, 16/20, +1.44/+0.469/+1.73 P0;
  +1.94/+0.909/+0.74 P3), C066 (catastrophic student-frame change), C065
  (6/10, 13/20 gradient-conflict removal).
