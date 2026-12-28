# C104 Candidate Card — Unrouted Anti-Collapse (UAC)

- **Candidate ID:** C104 (variant B of `evolve_C103_01_a56365a2`)
- **Parent:** C074 (`3e2b5361`), worktree base `3a8ccf5b`
- **Status:** IMPLEMENTATION_READY (engineering verified; formal experiments are Controller-scheduled)
- **Direction key:** open_direction (worker-chosen; not the Controller's direction-B hint)

## Core hypothesis

In H6-AR the retention objective (the KD anchor `L_new2old`, which pulls the
**unrouted** feature tensor `z` toward the frozen old model's coordinates) and
the plasticity regularizer (the frozen anti-collapse `loss_ac`) act on
different views of the shared tensor: the regularizer is computed on the
APG-routed proxy view `features_cls = P z`, while the KD anchor moves the
unrouted tensor the readout consumes.  Because the APG operator suppresses the
old-class directions in which the KD pull acts, the routed regularizer is
structurally blind to the rank/scale collapse the KD objective induces in the
unrouted tensor.  Relocating the frozen anti-collapse functional to the
**unrouted** feature tensor makes the regularizer see and limit that side
effect at unchanged dose, without changing the CE channel, the KD anchor, the
APG operator, the readout or any stored state.

## Mathematical mechanism

Frozen functional: `loss_ac(v, beta) = −mean(clamp(diag(cholesky(cov(v) +
1e-6 I)), max=beta))` with the frozen `alpha = 1.0`, `beta = 1.0`.  Parent:
`ac = loss_ac(P z, beta)`; the KD gradient
`g_KD = ∂/∂z [lambda_bi · ||D_g(z) − z_old||²]` pulls `z` inside the span of
the stored old-class means, which `P` suppresses (`P Δ ≈ 0` for collapse `Δ`
in that span), so `loss_ac(P(z+Δ)) ≈ loss_ac(P z)` — the routed regularizer is
blind to the collapse.  UAC: `ac = loss_ac(z, beta)` — same functional, same
`alpha`/`beta`, same position in `total_loss`; only the viewpoint moves.  The
regularizer's restoring gradient is co-located with the KD gradient on the same
`z`; when routing is off (`features_cls == z`) UAC is bit-identical to the
parent.

## Distinction from the closest researched mechanisms

- **C099 (Pareto merge):** UAC does not merge or reweight the CE/KD feature
  gradients; it relocates a pre-existing regularizer to the other view.
- **C019 / C087–C089 (APG operator edits, do-not-repeat):** UAC does not change
  `P`, the routing, or the CE gradient channel; it changes which tensor the
  pre-existing anti-collapse term is computed on.
- **C102 (WCA):** C102 changed the KD anchor's metric and failed 10ep; UAC
  changes neither the KD anchor nor the readout — it is a training-side
  regularizer relocation, orthogonal to both.
- **C101 (PVQ):** eval-only readout change; UAC is training-side and does not
  touch the readout.
- No new loss coefficient is introduced: `alpha`, `beta` and the `loss_ac`
  form are the frozen ones.

## Why cross-protocol generalization is expected

The mechanism is a viewpoint relocation of a frozen, protocol-generic
functional; it introduces no protocol-specific parameter, no task index, and
no scale-sensitive quantity (the same `loss_ac` arithmetic on the unrouted
tensor on both protocols).  The blind spot it closes (`uac_gap =
unrouted_viol_frac − routed_viol_frac`) is a structural property of the
routing, not a protocol-tuned quantity.

## Side-effect analysis

- **New-knowledge acquisition:** limiting the KD-induced collapse of the
  shared tensor preserves the directions the newest tasks need (P0 t9, P3
  t14/t19).
- **Forgetting:** the decision/readout path is untouched; F_last is not
  directly affected, and the regularizer's dose is unchanged.
- **Optimization stability:** the regularizer's magnitude and gradient scale
  are the frozen ones; only the tensor it acts on changes; the global clip and
  optimizer are untouched.

## Source changes (relative to worktree base `3a8ccf5b`)

- `src/approach/h6_c104_uac.py` (new): `flag_enabled`,
  `unrouted_anti_collapse`, `UACStats`.
- `src/approach/bicyc_apg.py`: import; `train_backbone` anti-collapse call
  gates on `h6_c104_uac.flag_enabled` and calls `unrouted_anti_collapse`.
- `src/approach/bicyc_lebt_apg.py`: import; `_c104_acc` accumulator in
  `__init__`; `h6_c104_uac` telemetry record in `post_train_process`.
- `src/approach/h6_invariant_ops.py`: `use_unrouted_anti_collapse` config
  field (appended last).
- `src/approach/glia61/config.py`: `use_unrouted_anti_collapse=True` on the
  H6-AR entry; `FROZEN_H6_EFF` hash unchanged.
- `tests/test_h6_c104_uac.py` (new): 9 contract tests.

## Verification (CPU, this round)

- Local AST parse: all payload files rc=0.
- Local unit tests: `tests/test_h6_c104_uac.py` 9/9 OK.
- Server CPU (fresh precisely-named remote dir, payload SHA256 verified,
  remote AST rc=0): new tests + related regression modules — see the round's
  server-test evidence JSON.
- No GPU training was run by the Worker; formal 10ep/30ep/200ep experiments are
  Controller-scheduled.

## Formal experiment plan (Controller-scheduled)

- 10ep seed0 P0/P3 `v3_strict` screening: six signed deltas strictly > 0 and
  coverage P0 ≥ 8/10, P3 ≥ 16/20 vs matched B0.  Read
  `uac_unrouted_viol_frac` / `uac_gap` first, then per-task terminal matrices
  (P0 t5/t9; P3 t8/t13/t14/t19).
- 30ep seed0 only if 10ep passes; 200ep seeds [0,1] only if 30ep passes.
- Stop conditions: any 10ep gate failure stops the candidate (no coefficient
  tuning); a 30ep/200ep failure is long-horizon evidence, not a retune
  trigger.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The KD anchor L_new2old pulls the unrouted feature tensor toward the frozen old model's coordinates while the frozen anti-collapse regularizer loss_ac is computed on the APG-routed proxy view features_cls = P z; because P suppresses the old-class directions in which the KD pull acts, the routed regularizer is structurally blind to the rank/scale collapse the KD objective induces in the unrouted tensor. Relocating the frozen anti-collapse functional to the unrouted feature tensor - the tensor the KD objective actually moves and the readout consumes - makes the regularizer see and limit that side effect at unchanged dose (same alpha/beta, same loss_ac form, same position in total_loss).", "falsifier": "uac_unrouted_viol_frac ~ 0 on real batches (no collapse to limit), retention/coverage damage vs parent C074 10ep (P0 8/10, P3 16/20), or a pure dose confound indistinguishable from the collapse signal in the routed-vs-unrouted telemetry.", "activation_counts": ["apg", "lebt"], "effect_counters": {"c104_uac_batches": 1, "c104_uac_gap": 1.0}} -->
