# Executor taskbook — H6-EWK v1

**Authorization:** pinned-environment preflight and dry-runs, followed — only if all checks pass — by one 30ep/task CIFAR-100 matrix: 12 same-commit H6 controls plus 12 H6-EWK candidates (P0–P3 × seeds 0/1/2). Reuse audited official B0 references. No 200ep, autoresearch or other datasets.

## 1. Objective

Test whether anchoring H6's existing bidirectional distillation coefficient to the official B0 coefficient during the earliest old-teacher transitions can reduce the early-task forgetting gap while retaining H6's accuracy advantage.

A result is successful only if, protocol by protocol, H6-EWK has higher \(A_{last}\), higher \(A_{inc}\), and lower paper \(F_{last}\) than official B0. Also report paired differences to same-commit H6. An accuracy gain with worse \(F_{last}\), or a forgetting reduction that loses the accuracy advantage, is not success.

## 2. Source identity

- Repository: HUX3273/glial-bicyc
- Branch: h6-generalization-ear-v1
- Record exact 40-character HEAD, dirty status, source manifest and profile SHA before preflight.
- Candidate method: H6-EWK
- Profile: H6_GENERALIZATION/profiles/h6_ewk_v1.json
- Research note: H6_GENERALIZATION/H6_EWK_RESEARCH_DIRECTION.md
- Implementation: src/approach/bicyc_lebt_apg.py
- Runner: FSCCL76/run_protocol.py
- Tests: tests/test_h6_early_kd_schedule.py
- Official src/approach/bicyc.py, shared official loader/model/main sources and protocol JSONs must remain unchanged.
- Start from a clean worktree. Do not edit code after preflight.

## 3. Frozen H6-EWK mapping

Frozen H6 coefficient: GLIA_LAMBDA_BI=2.95. Official B0 coefficient in the runner: lambda_bi=5.0.

For the frozen H6 base task scale \(s_t^{H6}\), coefficient \(\lambda_{H6}=2.95\), target \(\lambda_{B0}=5.0\), and frozen LEBT start \(T_{LEBT}\):

\[
s_t^{EWK} =
\begin{cases}
s_t^{H6}, & t=0,\\
s_t^{H6}\cdot(5.0/2.95), & 1\le t<T_{LEBT},\\
s_t^{H6}, & t\ge T_{LEBT}.
\end{cases}
\]

The effective coefficient is \(2.95\,s_t^{EWK}\). Task 0 remains unchanged because there is no old teacher. The schedule is installed only at each task's own pre_train_process boundary; future task scales must remain the frozen H6 values until then.

Expected unit-scale schedules:
- P0/P1/P2 T10, LEBT_START_TASK=5: [1.0, 1.6949152542372883, 1.6949152542372883, 1.6949152542372883, 1.6949152542372883, 1.0, 1.0, 1.0, 1.0, 1.0].
- P3 T20, LEBT_START_TASK=10: [1.0] + [1.6949152542372883] * 9 + [1.0] * 10.

Candidate profile must contain exactly:
- GLIA_H6_EARLY_KD_SCHEDULE=pre_lebt_b0_anchor_v1
- GLIA_H6_EARLY_KD_TARGET=5.0

RAS, RPB and TCR must all be off. No other H6 setting may change.

## 4. Pinned environment preflight

Use the established jittor_env and matching LD_LIBRARY_PATH.

    python -m py_compile src/approach/bicyc_lebt_apg.py src/approach/bicyc_h6_phase20.py FSCCL76/run_protocol.py
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_early_kd_schedule.py' -v
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_retention_schedule.py' -v
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_projection_budget.py' -v
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_task_conditioned_projection.py' -v
    python -m unittest FSCCL76.test_stage2r_forgetting_audit -v

Expected test count: 59/59 (EWK 5 + RAS 9 + RPB 6 + TCR 6 + Stage2R 33).

Also verify:
1. official BiCyc source blob and shared official loader/model/main blobs equal their frozen identities;
2. H6 constructor-visible config hashes remain exactly the T10 and PHASE20 frozen hashes;
3. before task 0, lebt_lambda_task_scales exactly equal the frozen H6 profile list;
4. RAS schedule is off, RPB schedule is off, task_proj=0, no TCR builder calls;
5. EWK profile has exactly the two approved environment keys and its SHA is recorded;
6. H6-EWK is accepted by run_protocol.py --method.

Run non-training dry-runs for H6 and H6-EWK on all four protocols:

    ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ewk_v1_preflight
    PROFILE=H6_GENERALIZATION/profiles/h6_ewk_v1.json
    for P in P0 P1 P2 P3; do
      GPU=1; [ "$P" = P1 ] && GPU=3; [ "$P" = P2 ] && GPU=4; [ "$P" = P3 ] && GPU=5
      python FSCCL76/run_protocol.py --protocol "$P" --method H6 --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-EWK-v1-H6-dryrun --dry-run || exit 1
      python FSCCL76/run_protocol.py --protocol "$P" --method H6-EWK --candidate-profile "$PROFILE" --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-EWK-v1-candidate-dryrun --dry-run || exit 1
    done

If any test, source check or dry-run fails, stop and preserve evidence. Do not train until Brain reviews the failure and issues a repair instruction.

## 5. Registered experiment matrix

Root:

    ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ewk_v1_20261211
    PROFILE=H6_GENERALIZATION/profiles/h6_ewk_v1.json

Run 12 same-commit H6 controls first: P0/P1/P2/P3 × seeds 0/1/2, 30ep/task, no candidate profile and no EWK/RAS/RPB/TCR environment keys. Then run 12 H6-EWK candidates with the same protocol/seed combinations.

Seed-wave execution:
- GPU mapping P0=1, P1=3, P2=4, P3=5.
- GPUs 0 and 2 are prohibited.
- Within each seed wave, run four protocols concurrently; wait for all four to finish before advancing to the next seed.
- Complete all three control waves before starting candidate waves. Do not overlap control and candidate runs on the same GPUs.
- Reuse the audited official B0 controls. Do not rerun B0.

## 6. Data, protocol and provenance invariants

- CIFAR-100 train MD5: 16019d7e3df5f24257cddd939b257f8d
- CIFAR-100 test MD5: f0ef6b0ae62326f3e7ffdfab6717acfc
- Frozen P0/P1/P2/P3 protocol JSONs and class-order fingerprints; never generate or permute class orders from seeds.
- 30ep/task, batch size 256, official loader/augmentation, same classifier and official metric implementation.
- Same source commit and pinned environment for each H6/EWK paired run.
- Preserve argv, logs, run records, summaries, acc_tag matrices, per-task diagnostics, source manifests, config hashes and SHA256 checksums.

## 7. Required runtime audit

For every H6-EWK run verify:
- frozen H6 base config hash and PHASE20 hash remain unchanged;
- task 0 scale is exactly the frozen H6 scale;
- for each task 1 <= t < LEBT_START_TASK, effective lambda_bi equals 5.0 × frozen H6 task scale;
- at and after LEBT_START_TASK, effective lambda_bi returns to 2.95 × frozen H6 task scale;
- exactly one runtime record exists per task, with no future task scale changed before its boundary;
- h6_early_kd_schedule.json exists, is complete=true, and matches live runtime records exactly;
- GLIA_H6_RETENTION_SCHEDULE=off, GLIA_APG_OLD_BUDGET_SCHEDULE=off, task_proj=0, no task-conditioned projector builder calls;
- all other H6 profile fields and official source checks pass.

Any mismatch is an engineering failure: stop, preserve artifacts, and do not patch during the matrix.

## 8. Aggregation

For each protocol compare H6-EWK, same-commit H6 and official B0:
- mean ± std and per-seed A_last, A_inc, paper F_last;
- supplementary F9/F19 as F_old, never as a replacement for F_last;
- paired candidate−H6 and candidate−B0 deltas and seed directions;
- task-wise final accuracy and forgetting, especially tasks 0–5;
- effective lambda_bi schedule, task-boundary audit and source/config/data/class-order identities.

No early stopping based on performance. Complete all 24 runs unless an actual engineering failure occurs.

## 9. Stop boundary

- No 200ep.
- No autoresearch, grid search or coefficient sweep.
- No TinyImageNet, ImageNet-100 or CUB-200.
- No simultaneous RAS/RPB/TCR.
- No additional H6 parameter changes, modules, losses, replay or controllers.
- Do not modify official BiCyc.
- Return the complete 24-run bundle and B0 references to Brain before any further work.