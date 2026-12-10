# Executor taskbook — H6-RPB v1

**Authorization:** pinned-environment preflight and dry-runs, followed—only if all engineering checks pass—by one 30ep/task CIFAR-100 validation matrix: 12 H6 controls (P0-P3 × seeds 0/1/2) plus 12 H6-RPB candidates (same protocols/seeds). Reuse audited official B0 controls. No 200ep, autoresearch or other datasets.

## 1. Objective and decision rule

H6 remains the base method. Test whether a wider, ratio-conditioned APG old-class projection with a conserved total trace budget can reduce the H6 forgetting gap without sacrificing its accuracy advantage.

The research target remains, in every tested protocol:
- higher \(A_{last}\) than official B0;
- higher \(A_{inc}\) than official B0;
- lower paper-matched \(F_{last}\) than official B0.

Do not label accuracy-only gains as success. Report per-seed directions and complete all authorized runs unless there is an actual engineering failure.

## 2. Source identity

- Repository: HUX3273/glial-bicyc
- Branch: h6-generalization-rpb-v1
- Record the exact 40-character HEAD containing this taskbook.
- Candidate method: H6-RPB
- Candidate profile: H6_GENERALIZATION/profiles/h6_rpb_v1.json
- Research note: H6_GENERALIZATION/H6_RPB_RESEARCH_DIRECTION.md
- Implementation: src/approach/bicyc_lebt_apg.py
- Runner: FSCCL76/run_protocol.py
- Unit tests: tests/test_h6_projection_budget.py
- Official src/approach/bicyc.py and every shared official data/loader/model source must remain unchanged.
- Start from a clean worktree. Record HEAD, dirty status, source manifest and candidate profile SHA before preflight. Do not edit code after preflight.

## 3. Frozen H6-RPB mapping

The frozen H6 old-class projector is \(P_{old}=I-\lambda QQ^T\), with:
- base rank \(k_0=16\);
- base strength \(\lambda_0=0.5\);
- base trace budget \(B_0=k_0\lambda_0=8\);
- feature dimension \(S=64\);
- frozen GLIA_APG_OLD_MIX=0.75;
- frozen GLIA_APG_BLEND=0.10.

For each task use the true observed old/new counts:
\[
r_t=N_{old,t}/N_{new,t},\quad r_{ref}=6.0,
\]
\[
k_{req,t}=\max(16,\lfloor16r_t/6+0.5\rfloor),
\quad k_t=\min(64,N_{old,t}-1,k_{req,t}),
\]
\[
\lambda_t=\min(1,8/k_t).
\]

Before APG starts, retain the exact H6 base values \(k=16,\lambda=0.5\). On APG-active tasks, the CIFAR-100 schedule must be:

| Protocol | Active tasks | Rank | Strength |
|---|---|---|---|
| P0/P1/P2 T10 | 6–9 | 16, 19, 21, 24 | .5000, .4211, .3810, .3333 |
| P3 T20 | 12–19 | 32, 35, 37, 40, 43, 45, 48, 51 | .2500, .2286, .2162, .2000, .1860, .1778, .1667, .1569 |

For every APG-active task, verify both scheduled and realized \(\lambda_t\times\operatorname{rank}(Q_t)=8\) within 1e-8. The old-projector mix remains .75, so its nominal mixed trace contribution is 6.

Candidate profile environment must contain exactly:

    GLIA_APG_OLD_BUDGET_SCHEDULE=ratio_trace_v1
    GLIA_APG_OLD_BUDGET_REFERENCE_RATIO=6.0

No parameter or formula search is authorized. Do not modify H6 LEBT/L_bi, APG blend/mix, APG online operator, optimizer, data pipeline, classifier, or official BiCyc.

## 4. Pinned environment preflight

Use the established jittor_env and matching LD_LIBRARY_PATH.

Run:

    python -m py_compile src/approach/bicyc_lebt_apg.py FSCCL76/run_protocol.py
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_projection_budget.py' -v
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_retention_schedule.py' -v
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_task_conditioned_projection.py' -v
    python -m unittest FSCCL76.test_stage2r_forgetting_audit -v

Also verify:
1. the official BiCyc source blob and shared official loader/model/main blobs equal their frozen identities;
2. H6 default with the RPB schedule disabled is unchanged: h6_projection_budget_schedule=off, task scales are the original list, base apg_old_k=16, and apg_old_proj=0.5;
3. TCR task projection remains disabled and RAS keys are absent;
4. candidate profile has exactly the two approved environment keys and the SHA is recorded;
5. the runner accepts --method H6-RPB.

Run non-training dry-runs for both H6 and H6-RPB on all four protocols:

    ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_rpb_v1_preflight
    PROFILE=H6_GENERALIZATION/profiles/h6_rpb_v1.json
    for P in P0 P1 P2 P3; do
      GPU=1; [ "$P" = P1 ] && GPU=3; [ "$P" = P2 ] && GPU=4; [ "$P" = P3 ] && GPU=5
      python FSCCL76/run_protocol.py --protocol "$P" --method H6 --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RPB-v1-H6-dryrun --dry-run || exit 1
      python FSCCL76/run_protocol.py --protocol "$P" --method H6-RPB --candidate-profile "$PROFILE" --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RPB-v1-candidate-dryrun --dry-run || exit 1
    done

If any test, source check or dry-run fails, stop and preserve all evidence. Do not train until Brain reviews the failure and issues a repair instruction.

## 5. Registered experiment matrix

Root:

    ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_rpb_v1_20261211
    PROFILE=H6_GENERALIZATION/profiles/h6_rpb_v1.json

Run same-commit H6 controls first: P0/P1/P2/P3 × seeds 0/1/2, 30ep/task, no candidate profile and no RPB/RAS/TCR environment keys. Then run H6-RPB candidates for the same 12 protocol/seed combinations. Use a seed-wave schedule: within each wave, run P0/P1/P2/P3 concurrently; wait for all four to finish before the next seed. GPU mapping is P0=1, P1=3, P2=4, P3=5. GPUs 0 and 2 are prohibited.

Example launch template for one control seed:

    SEED=0
    python FSCCL76/run_protocol.py --protocol P0 --method H6 --seed "$SEED" --gpu 1 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RPB-v1-H6-control &
    p0=$!
    python FSCCL76/run_protocol.py --protocol P1 --method H6 --seed "$SEED" --gpu 3 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RPB-v1-H6-control &
    p1=$!
    python FSCCL76/run_protocol.py --protocol P2 --method H6 --seed "$SEED" --gpu 4 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RPB-v1-H6-control &
    p2=$!
    python FSCCL76/run_protocol.py --protocol P3 --method H6 --seed "$SEED" --gpu 5 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RPB-v1-H6-control &
    p3=$!
    status=0
    for pid in "$p0" "$p1" "$p2" "$p3"; do wait "$pid" || status=1; done
    [ "$status" -eq 0 ] || exit "$status"

Repeat the control wave for seeds 1 and 2. After all 12 controls are complete, repeat the same three seed waves with:

    --method H6-RPB --candidate-profile "$PROFILE"

Do not overlap control and candidate waves on the same GPUs. Do not perform seed-performance early stopping. Do not rerun official B0; reuse the audited Stage2R-R1 official B0 controls and preserve exact source/run references.

## 6. Data, protocol and provenance invariants

- CIFAR-100 train MD5: 16019d7e3df5f24257cddd939b257f8d
- CIFAR-100 test MD5: f0ef6b0ae62326f3e7ffdfab6717acfc
- Use the frozen P0/P1/P2/P3 protocol JSONs and their class-order fingerprints; do not generate or permute orders from seeds.
- 30ep/task, batch size 256, official loader/augmentation, same classifier/evaluation definitions.
- Same source commit and pinned environment for each H6/RPB paired run.
- Preserve all run records, argv, logs, summaries, acc_tag matrices, per-task diagnostics, source manifests, config hashes and SHA256 checksums.

## 7. Required runtime audit

For every H6-RPB run, verify:
- actual old class count is the last observed task_offset prefix value;
- incoming class count is the unique labels in the current training task;
- exactly one schedule record is written per task, with no future task schedule applied early;
- APG start is task 6 for P0/P1/P2 and task 12 for P3;
- actual apg_old_k and apg_old_proj match the frozen formula at each task;
- actual SVD basis rank equals scheduled rank on every APG-active task;
- scheduled and realized old-projector trace budget are both 8.0 on every APG-active task;
- final h6_projection_budget_schedule.json exists, has complete=true, and exactly matches runtime records;
- H6-RAS is off, TCR task_proj=0, no task-conditioned projector builder calls occur;
- frozen H6 T10 / PHASE20 base config hashes remain unchanged;
- the standard five-stage configuration and official-source checks pass.

Any mismatch is an engineering failure: stop that run, preserve artifacts, and do not patch in the middle of the matrix.

## 8. Aggregation and decision

For each protocol show H6-RPB, same-commit H6 and official B0 side-by-side:
- A_last, A_inc, paper F_last;
- supplementary F9/F19 only as F_old;
- mean ± std, per-seed values, paired deltas and seed directions;
- per-task final accuracy and forgetting;
- actual rank/strength/basis-rank/trace-budget schedules;
- all source/config/data/class-order identities.

Use the same official metric implementation and definition as the audited B0 results. The primary interpretation is protocol-by-protocol all-three comparison. Explicitly show if any accuracy improvement comes with worse paper F_last.

## 9. Stop boundary

- No 200ep training.
- No 20-round autoresearch or grid search.
- No TinyImageNet, ImageNet-100 or CUB-200.
- No changes to the fixed H6-RPB formula/profile after preflight.
- No H6-TCR revival, no H6-RAS simultaneous activation, no new module/loss/replay/controller.
- Do not modify official BiCyc source.
- Return the full 24-run H6/RPB bundle and B0 references to Brain for review before any further work.