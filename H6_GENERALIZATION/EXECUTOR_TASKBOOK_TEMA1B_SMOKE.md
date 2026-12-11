# Executor taskbook — H6-TEMA1B smoke only

**Authorization boundary:** run preflight, eight dry-runs, and up to four 30ep/task smoke runs only. This taskbook does **not** authorize the remaining seeds or a full 24-run matrix. Return results to Brain after the smoke.

## 1. Objective and source identity

- Repository: `HUX3273/glial-bicyc`
- Branch: `h6-generalization-tema-v1b`
- Candidate: `H6-TEMA1B`
- Profile: `H6_GENERALIZATION/profiles/h6_tema_v1b.json`
- Design: `H6_GENERALIZATION/H6_TEMA1B_RESEARCH_DIRECTION.md`
- Implementation: `src/approach/bicyc_lebt_apg.py`, `src/approach/bicyc_lebt.py`, `FSCCL76/run_protocol.py`
- Tests: `tests/test_h6_teacher_ema_v1b.py`

Record exact HEAD, clean worktree, environment identity and source hashes before starting. Do not edit `src/approach/bicyc.py`, the official loader, protocol manifests, model, or official BiCyc source.

Candidate environment must contain exactly:
```text
GLIA_H6_TEACHER_EMA_V1B=1
```
The legacy `GLIA_H6_TEACHER_EMA=1` key is retired and must not be present.

## 2. Preflight — pinned jittor_env

```bash
python -m py_compile \
  src/approach/bicyc_lebt_apg.py \
  src/approach/bicyc_lebt.py \
  src/approach/bicyc_h6_phase20.py \
  FSCCL76/run_protocol.py

PYTHONPATH=src python -m unittest discover \
  -s tests -p 'test_h6_teacher_ema_v1b.py' -v
```

Expected: compile passes; 8/8 tests pass.

Before training, inspect the source call sites:
- `src/approach/bicyc_lebt.py::_distill_routed` must use `_h6_get_kd_features` for KD old features.
- `src/approach/bicyc_lebt.py::_adapt_routed` must continue using `self.old_model(images)`.
- `src/approach/bicyc_lebt_apg.py::_h6_prepare_kd_teacher` must never assign to `self.old_model`.
- The legacy `GLIA_H6_TEACHER_EMA` path must raise, not silently activate.

If any compile/test/source check fails, stop. Do not dry-run or train.

## 3. Eight non-training dry-runs

GPU mapping: P0=1, P1=3, P2=4, P3=5. GPUs 0 and 2 are excluded.

```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tema_v1b_preflight
PROFILE=H6_GENERALIZATION/profiles/h6_tema_v1b.json

for P in P0 P1 P2 P3; do
  GPU=1
  [ "$P" = P1 ] && GPU=3
  [ "$P" = P2 ] && GPU=4
  [ "$P" = P3 ] && GPU=5
  python FSCCL76/run_protocol.py --protocol "$P" --method H6 --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TEMA1B-H6-dryrun --dry-run || exit 1
  python FSCCL76/run_protocol.py --protocol "$P" --method H6-TEMA1B --candidate-profile "$PROFILE" --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TEMA1B-candidate-dryrun --dry-run || exit 1
done
```

Expected: 8/8 dry-runs complete. Confirm candidate env exactly matches the one-key profile and H6 base hashes remain unchanged. If any dry-run fails, stop; do not train.

## 4. Smoke — four runs only

Root:
```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tema_v1b_smoke_20261211
PROFILE=H6_GENERALIZATION/profiles/h6_tema_v1b.json
```

Run in this order, one process per GPU at a time:

```bash
# Same-commit H6 controls first.
python FSCCL76/run_protocol.py --protocol P0 --method H6 --seed 0 --gpu 1 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TEMA1B-smoke-control
python FSCCL76/run_protocol.py --protocol P1 --method H6 --seed 0 --gpu 3 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TEMA1B-smoke-control

# Candidate P0 seed 0. Inspect its task-wise final row and runtime audit.
python FSCCL76/run_protocol.py --protocol P0 --method H6-TEMA1B --candidate-profile "$PROFILE" --seed 0 --gpu 1 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TEMA1B-smoke-candidate
```

Only if P0 completes, all runtime invariants pass, and its old-task final accuracies satisfy the non-collapse check in §6, run P1 candidate seed 0:

```bash
python FSCCL76/run_protocol.py --protocol P1 --method H6-TEMA1B --candidate-profile "$PROFILE" --seed 0 --gpu 3 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TEMA1B-smoke-candidate
```

Total maximum: 2 H6 controls + 2 H6-TEMA1B candidates. A P0 structural failure means stop after 3 runs. No P2/P3 training, no candidate seed 1/2.

Reuse only protocol-matched official B0 references from the audited H6-RPB archive:
- P0 canonical T10, same seed 0.
- P1 permutation T10, same seed 0.
Verify exact class-order SHA, task count, seed, 30ep budget and official-source identity before comparison. Do not use EWK/EAPG P1 references.

## 5. Required runtime invariants

For each candidate:
- `self.old_model` remains the task-boundary copy of the previous-task student.
- `self.kd_teacher` is a distinct frozen/eval model; it never aliases or replaces `old_model`.
- Teacher records cover tasks 1..T−1 exactly once; task 1 initializes from task 0, later tasks update from the immediately preceding student.
- T10 decay is `exp(-1/8)`; task-0 weight at the final task is `exp(-1)`.
- Task 1 alignment is identity.
- For tasks 2..T−1, alignment uses at least 2 and at most 1024 current-task training images; labels are ignored.
- Alignment rotation is orthogonal within numerical tolerance; scale is finite and positive; residual is finite.
- `adapt_distributions` and `_adapt_routed` still consume `old_model` features. Only KD consumes aligned EMA-teacher features.
- `audit/teacher_ema_runtime.json` must report `passed=true`.

## 6. Smoke decision and stop boundary

Read final `acc_tag` matrix and report the final row for each protocol.

A smoke is **structurally viable** only if:
1. All four runs are `COMPLETED` and all runtime invariants pass.
2. For each candidate, none of the old tasks (columns 0..T−2) has final accuracy ≤1.0%, and their mean final accuracy is >5.0%. This is only a catastrophic-collapse check, not a performance-success gate.
3. P0/P1 candidate outputs do not reproduce the TEMA-v1 signature of old-task rows collapsing to zero.

Report A_last, A_inc, paper F_last, F_old (supplementary), task-wise final accuracy/forgetting, task-0 accuracy, alignment residual/scale, and paired candidate−H6 deltas. Compare with matched B0 descriptively.

**After these four runs, STOP and return the full evidence to Brain.** Even if smoke is structurally viable, do not launch P0/P1 remaining seeds, P2/P3 candidates, a 24-run matrix, 200ep, autoresearch, parameter search or another dataset. Brain will review the alignment diagnostics and smoke performance before authorizing the next stage.
