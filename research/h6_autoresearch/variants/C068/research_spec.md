# C068 — IWO: Identity-structured Warm-start Operator

Candidate card body (C068, variant B of evolve_C067_01_ed5156cf):

- **cid**: C068
- **name**: IWO — Identity-structured Warm-start Operator
- **status**: IMPLEMENTATION_READY (engineering only; no formal experiment run by Worker)
- **worktree**: `autoresearch-lifecycle/worktrees/evolve_C067_01_ed5156cf_v2_g3`
  (base `c4f644e589caf1c29547f8d073640d67246279bf`)

## 1. Problem and hypothesis

### 1.1 Scientific problem

The C015 lineage's 10ep screening failure mode is terminal per-task coverage
(8/10 and 16/20 required; the parent passes at zero margin and every C016-C066
sibling fell to 5-7/10 and 12-15/20). The failing cells decompose into
acquisition-bound cells (P0 t9 -2.0, P3 t19 -2.6, P3 t14 birth deficits) and
retention-bound cells (P3 t8/t13). Every prior candidate either attacked the
retention side (mask/basis/transport/readout edits), the anchor dose (C063/C064),
the anchor gradient direction (C065), or the student's normalization frame
(C066). None addressed the **initialization transient of the deployed anchor
operator itself**.

### 1.2 Source-level mechanism analysis (what actually happens on the wire)

Every LEBT-active task builds two fresh companion MLPs at task onset in
`bicyc_apg.py::Appr.train_backbone`:

```
distiller = self._build_mlp()   # nn.Sequential(Linear(S, m*S), GELU(), Linear(m*S, S))
adapter   = self._build_mlp()
```

with `multiplier m = 32` (bicyc.py `--multiplier 32`). Both are initialized with
PyTorch's default Kaiming-uniform random weights — i.e. a **random projection**
as the starting operator. The routed anchor then reads:

```
L_new2old = F.mse_loss(D_g(z_new), z_old)      # D_g = wrapped fresh random distiller
L_old2new = F.mse_loss(A_g(z_old), z_new.detach())  # A_g = wrapped fresh random adapter
```

At the first batches of a task the anchor error is dominated by the random
operator: the gradient of `L_new2old` with respect to the shared feature tensor
`z_new` flows through the random MLP Jacobian `J_D`:

```
d L_new2old / d z_new = 2 J_D^T (D_g(z_new) - z_old),
```

which is a **random quadratic form** injected into the shared 64-d feature
tensor during the first epochs of every task. This random force is
isotropic-in-expectation, unrelated to the new task's class structure, and
therefore competes with the acquisition gradient `d(CE)/d z_new`. The
newest-task acquisition deficits (P0 t9, P3 t19) are exactly the cells where the
per-task acquisition budget is most exposed to this first-epoch transient (the
newest task has no forgetting component, so any acquisition tax shows directly).

This is a distinct causal story from every prior candidate: C064 weakened the
scalar dose (a magnitude change, the random operator still there), C065 removed
the conflicting gradient component (a direction change of the existing gradient),
C067 changes the teacher evaluation regime (the anchor target's frame), and
C066 changed the student's frame. **None changed the algebraic form of the
deployed anchor operator at initialization.**

### 1.3 Core hypothesis (falsifiable)

**H1**: A significant part of the persistent LEBT-era acquisition deficit is
caused by the random-direction amplification of the anchor operator at task onset:
the freshly initialized random companion MLPs inject a random projection into the
anchor's gradient through the shared feature tensor during the first epochs of
every task. Replacing the default random initialization with a **deterministic
identity-structured warm start** — block-replication first layer and block-mean
second layer so the fresh operator's forward equals the fixed GELU composition
of the identity map (`D(z) = GELU(z)`), a structure-preserving deterministic
operator instead of a random projection — removes the random quadratic form
from the anchor gradient at task start, so the first-epoch gradient budget is
spent on acquisition/representation rather than re-learning a random projection.
The operators then train from this deterministic start exactly as before.

### 1.4 Why the identity-structured warm start is well-defined for this architecture

The companion MLP is `S → mS → S` (m = 32) with GELU in between. Set

- first Linear weight `W1` (mS × S): `W1[j, i] = 1` for all hidden indices `j`
  in block `i` (block-replication: hidden block `i` receives `x_i`);
- first Linear bias: zero;
- second Linear weight `W2` (S × mS): `W2[i, j] = 1/m` for all hidden indices
  `j` in block `i` (block-mean);
- second Linear bias: zero.

Then for every input `z`:

```
h = GELU(W1 z)  (replicated),   D(z) = W2 h = GELU(z).
```

So the warm-started operator is the deterministic map `z ↦ GELU(z)`. The GELU
nonlinearity is a fixed, structure-preserving monotone map; the anchor error
`||GELU(z_new) - z_old||^2` is a systematic function of `z_new` aligned with
the identity geometry, not a random projection. The deviation from the identity
is bounded and deterministic (`E|GELU(x) - x| ≈ 0.17` for `x ~ N(0,1)`), versus
the random-init operator whose output deviation is O(1) and random in direction.

### 1.5 Historical mechanism-level dedup (7-field fingerprint check)

- C001-C004 (affine anchors): re-parameterized the A-map **target** via ridge
  regressions fit on current-task pairs; the operator initialization stayed
  random. Different object (target fitting vs operator initialization).
- C019: forced the APG plastic channel off (structural switch); unrelated to
  companion-operator initialization.
- C020/C025 (boundary momentum transport): carry SGD momentum buffers into the
  boundary adapter refit; the training-side fresh companion operators still start
  random. Different object (optimizer state vs parameter initialization).
- C037 (curvature-continuity SGD): changes the optimizer, not the initial
  operator.
- C045/C047/C051: anchor geometry edits (detached D_g, per-sample weights) on
  the same random-initialized operators.
- C052 (live-frame rotation): rotates the APG protection basis; unrelated.
- C063/C064/C065/C066/C067: parameter anchor / dose / gradient direction /
  student frame / teacher frame; none touches companion-operator initialization.

A targeted search of `mechanism_fingerprints.json` (C001-C066) finds no
candidate that initializes the fresh routed companion operators
deterministically. The mechanism space "companion-operator initialization
transient" is unexplored.

### 1.6 A/B independence (vs C067)

- Causal explanation: C067 explains the acquisition tax by the *teacher
  evaluation regime mismatch* in the anchor target; C068 explains it by the
  *random projection of the anchor operator itself* at task onset. Two
  different failure sources (target frame vs operator geometry).
- Math: C067 changes the evaluation regime of the frozen teacher (an
  inference-side re-parameterization); C068 changes the initialization of the
  companion operator's parameters (a training-side initialization
  re-parameterization). No shared equation.
- Falsification: C067's observable is the measured frame-offset norm between
  eval-mode and train-mode teacher features; C068's observable is the measured
  identity-deviation of the initial operator (`||D(probe) - probe||`). Neither
  implies the other.
- Path: C067 acts through the distillation loss target; C068 acts through the
  companion operator construction at task onset. Disjoint mechanisms.

## 2. Mathematical derivation

### 2.1 Notation

Let the companion operator be `D(z) = W2 GELU(W1 z)` with `W1 ∈ R^{mS × S}`,
`W2 ∈ R^{S × mS}`, `m = 32`. The routed anchor is
`L_new2old = E ||D(z_new) - z_old||^2`; the gradient w.r.t. the shared feature
tensor is `g_anchor = 2 J_D(z_new)^T (D(z_new) - z_old)` where `J_D` is the
MLP Jacobian. The acquisition gradient is `g_acq = d(CE + α L_ac)/d z_new`.

### 2.2 Random-init transient

With PyTorch's default Kaiming-uniform initialization, `W1, W2` are random. At
task onset the operator's output `D(z_new)` is a random projection of `z_new`,
and the anchor error is dominated by `E||D(z_new) - z_old||^2 ≈ E||D(z_new)||^2`
(random, O(1) scale), independent of the new class structure. The anchor
gradient `g_anchor` is a random quadratic form in `z_new`: in expectation
isotropic, uncorrelated with `g_acq`. During the first epochs of every task this
random force competes with `g_acq` for the shared feature tensor, and since the
newest task has no forgetting component, the acquisition deficit on the newest
tasks (P0 t9, P3 t19) is the direct footprint of this transient.

### 2.3 Identity-structured warm start

Set `W1` to block-replication and `W2` to block-mean as in §1.4. Then
`D(z) = GELU(z)` for every `z`:

```
D(z_new) - z_old = GELU(z_new) - z_old = [z_new - z_old] + [GELU(z_new) - z_new].
```

The anchor error now decomposes into the genuine representation difference
`z_new - z_old` plus the fixed, structure-preserving GELU residual
`GELU(z_new) - z_new` (a deterministic function of `z_new` alone, bounded,
systematic). The anchor gradient becomes

```
g_anchor = 2 J_GELU(z_new)^T (GELU(z_new) - z_old),
```

where `J_GELU` is the (fixed, deterministic, near-identity) Jacobian of the
GELU map — aligned with the identity geometry instead of a random projection.
No random quadratic form remains in the initial anchor gradient.

### 2.4 Properties

1. **Deterministic, no RNG**: the warm start uses fixed block-replication /
   block-mean matrices; no new randomness, no seed dependence.
2. **Zero parameter growth**: no new module or learnable state; only the
   initial values of the existing companion MLP parameters change.
3. **Protocol-generic**: no task index, class count, or protocol literal; the
   warm start is defined for any task onset.
4. **Fail-closed**: if the companion module structure is not the expected
   `[Linear, GELU, Linear]` with matching dimensions, the warm start is skipped
   (operator stays at default init) and a counter records the skip.
5. **Boundary-safe**: only the training-side fresh companion operators in
   `train_backbone` are warm-started; the boundary adapter warm-start from
   backbone training (`bicyc.py::adapt_distributions`) and the deep-copied
   `distiller_module`/`adapter_module` are untouched.

### 2.5 Expected effects

- **P0**: first-epoch random transient removed → newest-task t9 acquisition
  deficit shrinks (from -2.0 toward >= 0); coverage >= 8/10 with six positive
  deltas.
- **P3**: P3 t19/t14-class acquisition deficits shrink; coverage >= 16/20.
- **long_horizon**: the per-task first-epoch random transient does not compound
  across the chain; 30ep/200ep LEBT-era acquisition deficits soften.
- Falsifier: telemetry confirms the warm start is active and deterministic
  (identity-deviation bounded and small) yet the six deltas or coverage do not
  improve.

## 3. Mechanism design (code mapping)

New module `src/approach/h6_c068_iwo.py`:

- `warm_start_mlp(mlp, multiplier)` — validates the module is a
  `nn.Sequential[Linear(S, m*S), GELU, Linear(m*S, S)]`, then sets the
  block-replication / block-mean weights and zero biases described in §1.4.
  Returns True on success, False (no-op) on structure mismatch.
- `identity_deviation(mlp, probe)` — deterministic observable:
  `mean ||D(probe) - probe||` for a fixed seeded probe, computed under no_grad.
- `IWOTracker` — per-task counters `iwo_calls` (operators warm-started),
  `iwo_skipped` (structure mismatches), and `iwo_identity_deviation_mean /
  _max` over the warm-started operators, emitted as an `h6_c068_iwo` JSONL
  record via `_apg_emit`.

Wiring (all in worktree B only):

1. `bicyc_apg.py::Appr.train_backbone`: immediately after
   `distiller = self._build_mlp()` and `adapter = self._build_mlp()` (lines
   ~854-855), when the H6-AR config flag `use_identity_warm_start_operator` is
   on, call `warm_start_mlp` on both operators (multiplier = `self.multiplier`)
   and feed the tracker. Flag off / tracker missing → operators keep default
   random init.
2. `bicyc_lebt_apg.py::__init__`: build the IWOTracker when the flag is on.
3. `bicyc_lebt_apg.py::post_train_process`: emit the per-task `h6_c068_iwo`
   record and reset the per-task counters.
4. `glia61/config.py`: H6-AR entry gains `use_identity_warm_start_operator =
   True` (H6-AR only).
5. `h6_invariant_ops.py`: `H6InvariantConfig` appended field
   `use_identity_warm_start_operator: bool = False`.

Telemetry counters (candidate-specific, surviving evidence):
`iwo_calls`, `iwo_skipped`, `iwo_identity_deviation_mean`,
`iwo_identity_deviation_max`, per task, via `_apg_emit`.

## 4. Verification contract

1. **Unit tests** (`tests/test_h6_c068_iwo.py`):
   - `warm_start_mlp` sets the block-replication/block-mean structure: for a
     fixture with known S and multiplier, the warm-started operator's forward
     equals `GELU(z)` for random inputs (verified numerically).
   - The warm start is deterministic: two calls produce identical weights.
   - The warm-started operator's identity-deviation is bounded and smaller than
     a default-initialized operator's (on the same probe).
   - Structure mismatch (wrong Sequential layout / dimensions) → no-op,
     returns False, weights unchanged.
   - With the flag off, the training path is bit-identical to the parent
     (structural AST check + guard check).
   - Legacy variant and non-H6-AR variants keep the flag False in
     `candidate_h6_config`.
2. **Server CPU**: AST check, new tests, related regression modules, SHA256
   manifest of the payload, remote cleanup.
3. **Formal experiments (Controller)**: standard v3_strict 10ep seed0 P0/P3,
   then 30ep, then 200ep seeds 0/1. Read the per-task terminal delta vector
   BEFORE any aggregate claim.

## 5. Failure / falsification conditions

- Telemetry shows `iwo_identity_deviation_mean` near the GELU residual (small,
  bounded) yet the six deltas or coverage do not improve → the random-operator
  transient is not the binding acquisition tax.
- The warm start is skipped (`iwo_skipped > 0`) because the companion structure
  changed → mechanism inert; investigate the structure mismatch before
  concluding.
- Any 10ep retention-side regression vs C015 (P3 t8/t13-class cells) → the
  deterministic operator start interferes with the anchor's retention role;
  falsifies the "pure transient removal" decomposition.
- If the operators converge within the first epoch anyway (initial anchor error
  already small in the parent), the transient is not binding → mechanism inert
  for this regime.

## 6. Experiment plan (Controller-owned)

- 10ep seed0 P0 + P3 (screening; per-task terminal vectors required).
- If pass: 30ep seed0 P0 + P3; if pass: 200ep seeds [0,1] P0 + P3.
- Mechanism telemetry checked on every LEBT-active task before reading accuracy
  (iwo_calls = 2 per task, iwo_skipped = 0, identity-deviation bounded and
  small).
- Comparison set: C015 parent (8/10, 16/20, +1.44/+0.469/+1.73 P0;
  +1.94/+0.909/+0.74 P3), C067 (teacher-frame alignment), C064/C065 (dose /
  gradient-direction anchors).
