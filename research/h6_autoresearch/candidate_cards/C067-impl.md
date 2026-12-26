# C067 — FATD: Frame-Aligned Teacher Distillation (implementation card)

- **cid**: C067
- **name**: FATD — Frame-Aligned Teacher Distillation
- **variant_key**: A
- **worktree**: `autoresearch-lifecycle/worktrees/evolve_C067_01_ed5156cf_g3`
- **base**: `c4f644e589caf1c29547f8d073640d67246279bf`
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

The routed KD anchor `L_new2old = ||D_g(z_new) - z_old||^2` compares the
student's train-mode (batch-statistic BatchNorm) features `z_new` against the
frozen `old_model` teacher's eval-mode (stale running-statistic BatchNorm)
features `z_old`. The systematic train/eval regime mismatch injects a
frame-offset component into the anchor error that is not representation drift,
taxing LEBT-era acquisition (newest-task diag deficits P0 t9, P3 t19, P3 t14).
FATD re-expresses the SAME frozen teacher under the SAME train-mode
batch-statistic regime as the student (BN buffers and flags restored
bit-identically in a finally block), removing the frame-offset component while
leaving the student path, masks, losses, transport, readout and the boundary
refit untouched.

## Mathematical mechanism

`z_old = z_old^{train} + delta_regime`; the anchor error
`D_g(z_new) - z_old = [D_g(z_new) - z_old^{train}] - delta_regime`. The FATD
anchor `L_new2old^FATD = E||D_g(z_new) - z_old^{train}||^2` removes the
`E||delta_regime||^2` term and its cross terms. The teacher is frozen and
detached as before; only the teacher's evaluation regime changes.

## Distinction from the nearest researched mechanism

C066 (BNC) shares the BatchNorm-frame diagnosis but intervened on the student's
own running-statistic estimator (catastrophic: P0 2/10, P3 1/20). C067 is the
inverse direction: it moves the frozen teacher's evaluation toward the live
student regime and leaves the student frame bit-identical. C045/C047/C051 edited
anchor geometry on the same eval-mode teacher; C001-C004 re-parameterized the
A-map target with the same stale teacher. No prior candidate
C001-C066 re-parameterized the frozen teacher evaluation regime.

## Why expected to generalize across protocols

The mechanism is protocol-generic: no task index, class count, or protocol
literal; it applies to every routed batch on every LEBT-active task of both P0
and P3, and its effect is invariant to the number of epochs per task.

## Changed files (relative to base)

- `src/approach/h6_c067_fatd.py` (new)
- `src/approach/bicyc_lebt.py` (wiring in `_distill_routed`)
- `src/approach/bicyc_lebt_apg.py` (tracker construction + task-end telemetry)
- `src/approach/glia61/config.py` (H6-AR flag on)
- `src/approach/h6_invariant_ops.py` (config field appended)
- `tests/test_h6_c067_fatd.py` (new)
- `research/h6_autoresearch/candidate_cards/C067-impl.md` (this card)
- `research/h6_autoresearch/variants/C067/research_spec.md`
- `research/h6_autoresearch/variants/C067/research_pseudocode.md`
- `research/h6_autoresearch/variants/C067/research_evidence.md`
- `research/h6_autoresearch/variants/C067/scientific_fields.json`

## Verification contract

Unit tests (`tests/test_h6_c067_fatd.py`): aligned teacher uses batch stats
(differs from eval when stats differ, equals when they match); BN buffers and
eval flags restored bit-identically; flag-off parent fallback verified
structurally; tracker counts/emits correctly and is inert when disabled; H6-AR
flag on, other variants off. Server CPU: AST check, new tests, related
regression modules, SHA256 payload manifest, remote cleanup.

## Formal experiment plan (Controller-owned)

10ep seed0 P0 + P3 (v3_strict screening), then 30ep seed0 confirmation, then
200ep seeds [0,1]. Read per-task terminal delta vectors before any aggregate
claim. Mechanism telemetry (`h6_c067_fatd` records: fatd_calls > 0,
fatd_offset_norm_mean > 0, fatd_restored_ok == fatd_calls on every routed task)
checked before reading accuracy. Falsify if telemetry is non-degenerate yet any
six signed delta <= 0 or coverage < 8/10 (P0) / 16/20 (P3), or offset ~0 with
unchanged metrics.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The routed KD anchor compares student train-mode batch-statistic BatchNorm features against a frozen teacher evaluated in eval mode with the previous task's stale BatchNorm running statistics; the frame-offset component of that mismatch taxes LEBT-era acquisition and is removed by re-expressing the same frozen teacher under the student's train-mode batch-statistic regime with the student path untouched.", "falsifier": "Verified non-degenerate frame-offset telemetry (fatd_calls>0, fatd_offset_norm_mean>0, fatd_restored_ok==fatd_calls) on every routed task yet the six P0/P3 signed deltas fail to stay strictly positive or terminal coverage stays below 8/10 and 16/20; or offset ~0 with unchanged metrics (mechanism inert).", "activation_counts": ["fatd_calls", "fatd_restored_ok", "fatd_offset_norm_mean"]} -->
