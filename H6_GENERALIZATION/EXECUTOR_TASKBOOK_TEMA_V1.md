# Executor taskbook — H6-TEMA v1

**Authorization:** run the short preflight below, then one CIFAR-100 30ep/task matrix only if preflight passes. This matrix includes protocol-matched official B0 references, same-commit H6 controls, and H6-TEMA candidates. No 200ep, autoresearch, parameter search or other datasets.

## 1. Objective

Test one H6-internal change: replace the per-task immediate-copy refresh of H6's existing `old_model` teacher with a task-horizon-normalized EMA of previous-task model checkpoints.

Formula and rationale: `H6_GENERALIZATION/H6_TEMA_RESEARCH_DIRECTION.md`.

The candidate profile contains exactly one key:

```text
GLIA_H6_TEACHER_EMA=1
```

No other candidate key is permitted. H6's LEBT/APG math, losses, task starts, lambda_bi, task scales, optimizer, loader, augmentation, classifier, epochs and official BiCyc source stay unchanged.

## 2. Source identity

- Repository: `HUX3273/glial-bicyc`
- Branch: `h6-generalization-tema-v1`
- Record exact HEAD and clean worktree before execution.
- Candidate method: `H6-TEMA`
- Candidate profile: `H6_GENERALIZATION/profiles/h6_tema_v1.json`
- Implementation: `src/approach/bicyc_lebt_apg.py`, `FSCCL76/run_protocol.py`
- Unit test: `tests/test_h6_teacher_ema.py`
- Research note: `H6_GENERALIZATION/H6_TEMA_RESEARCH_DIRECTION.md`
- Do not edit the official `src/approach/bicyc.py`, loader, model, main loop or protocol JSONs.

## 3. Short preflight

Use the established pinned `jittor_env`.

```bash
python -m py_compile src/approach/bicyc_lebt_apg.py src/approach/bicyc_h6_phase20.py FSCCL76/run_protocol.py
PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_teacher_ema.py' -v
```

Expected: py_compile passes and 4/4 unit tests pass.

Then run non-training dry-runs. GPU mapping: P0=1, P1=3, P2=4, P3=5; GPUs 0 and 2 are excluded.

```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tema_v1_preflight
PROFILE=H6_GENERALIZATION/profiles/h6_tema_v1.json

# H6 and H6-TEMA for every protocol.
for P in P0 P1 P2 P3; do
  GPU=1; [ "$P" = P1 ] && GPU=3; [ "$P" = P2 ] && GPU=4; [ "$P" = P3 ] && GPU=5
  python FSCCL76/run_protocol.py --protocol "$P" --method H6 --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TEMA-v1-H6-dryrun --dry-run || exit 1
  python FSCCL76/run_protocol.py --protocol "$P" --method H6-TEMA --candidate-profile "$PROFILE" --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-TEMA-v1-candidate-dryrun --dry-run || exit 1
done

# Reuse the audited, protocol-matched B0 references listed below; no B0 dry-run is needed.
```

This is 8 dry-runs. Before training, verify the reused B0 references below have exact protocol task count, class-order SHA, seed and 30ep budget. If any compile, unit test, dry-run or identity check fails, stop and report; do not start training.

## 4. Formal 30ep/task matrix

Root:

```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tema_v1_20261211
PROFILE=H6_GENERALIZATION/profiles/h6_tema_v1.json
```

Run in this order:

1. **H6 controls:** P0/P1/P2/P3 × seeds 0/1/2 = 12 runs, no candidate profile and no H6 candidate environment keys.
2. **H6-TEMA:** P0/P1/P2/P3 × seeds 0/1/2 = 12 runs, using the single candidate profile.

Reuse protocol-matched official B0 references already audited in the H6 result archive:
- P0 canonical T10: `runs/cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{0,1,2}`.
- P1/P2 permutation T10 and P3 canonical T20: `runs_fsccl76/stage2_validation30_20261210`, as recorded in `H6_GENERALIZATION/RESULTS_H6_RPB_V1_20261211/runs.csv` and `RESULTS_H6_RPB_V1.md`.

Do **not** reuse the P1/P2/P3 B0 references from EWK/EAPG; those files point to P0 canonical T10 runs. For every reused B0 reference, confirm the run's protocol, class-order SHA, task count, seed, 30ep budget and official-source identity before aggregation.

Use the established GPU mapping P0=1, P1=3, P2=4, P3=5. Within each seed wave, run four protocols concurrently; finish the wave before advancing. Complete all H6 controls before candidates. No overlapping runs on the same GPU.

Total new runs: 24 (12 H6 + 12 H6-TEMA). All 12 matched B0 references are reused, not rerun.

## 5. Runtime and result reporting

For every H6-TEMA run, confirm:
- `GLIA_H6_TEACHER_EMA=1` is the only candidate environment key.
- Base H6/PHASE20 profile hash and all LEBT/APG attributes remain frozen.
- The historical teacher initializes from the task-0 model before task 1 distillation.
- Exactly one teacher update occurs at each task 1..T−1; no repeated per-batch update.
- For T10, `rho=exp(-1/8)`; for T20, `rho=exp(-1/18)`.
- The task-0 coefficient in the final teacher is `rho^(T−2)=exp(-1)` for both horizons.
- The final audit file `audit/teacher_ema_runtime.json` reports `passed=true`.

Report for each protocol and seed: A_last, A_inc, paper F_last, F_old (supplementary), task-wise final accuracy/forgetting, and task-0 final accuracy. Aggregate against:
- exact protocol/seed/epoch matched B0;
- same-commit H6 control.

Primary success is higher A_last, higher A_inc and lower paper F_last than matched official B0, protocol by protocol. Do not substitute F_old for paper F_last. Do not claim protocol generalization from a comparison to a different task count or class order.

No 200ep, autoresearch, hyperparameter sweep, new candidate combinations or other datasets are authorized by this taskbook.
