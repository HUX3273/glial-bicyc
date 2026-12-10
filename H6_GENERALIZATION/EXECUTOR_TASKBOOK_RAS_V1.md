# Executor taskbook — H6-RAS v1 (H6-Generalization)

**Authorization:** one 30ep/task validation matrix for the H6-RAS candidate: 12 candidate runs (P0-P3 × seeds 0/1/2) plus 3 same-commit P0 H6 controls. No 200ep training and no autoresearch sweep.

## 1. Research objective

Modify H6 itself so one generalized H6 method exceeds official BiCyc on all three official metrics under each tested protocol:
- higher A_last;
- higher A_inc;
- lower F_last.

The current failure to address is precise: H6 has accuracy gains over official B0 on altered P1/P2/P3, but forgetting is worse. H6-TCR-v1 is effectively neutral on P1/P2/P3. Do not revive TCR or add new modules.

## 2. Source identity

- Repository: HUX3273/glial-bicyc
- Branch: h6-generalization-v2
- Commit: record the full 40-character HEAD containing this taskbook.
- Candidate method: H6-RAS
- Candidate profile: H6_GENERALIZATION/profiles/h6_ras_v1.json
- Implementation: src/approach/bicyc_lebt_apg.py
- Runner: FSCCL76/run_protocol.py
- Unit test: tests/test_h6_retention_schedule.py
- Official BiCyc src/approach/bicyc.py must remain unchanged.
- Start from a clean worktree. Do not modify source after preflight.

## 3. Sole H6 modification

H6-RAS changes only H6's existing per-task multiplier on the existing bidirectional distillation term L_bi. The frozen H6 base profile, H6 lambda value (2.95), LEBT/APG starts, APG operator, adapter/distiller, cycle term, optimizer, loader, augmentation, batch size and classifier remain unchanged.

The actual task boundaries are read from task_offset. For each task:

    ratio_t = old_class_count_t / incoming_class_count_t
    gain_t = min(1.5, 1 + 0.35 * log(max(1, ratio_t / 5.0)))
    lambda_scale_t = frozen_h6_scale_t * gain_t

Profile environment (exactly these four keys):

    GLIA_H6_RETENTION_SCHEDULE=old_new_log_v1
    GLIA_H6_RETENTION_REFERENCE_RATIO=5.0
    GLIA_H6_RETENTION_ALPHA=0.35
    GLIA_H6_RETENTION_MAX_SCALE=1.5

No changes to the formula or parameters are authorized in this matrix.

## 4. Pinned environment preflight

Run in the established jittor_env with its matching LD_LIBRARY_PATH:

    python -m py_compile src/approach/bicyc_lebt_apg.py FSCCL76/run_protocol.py
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_retention_schedule.py' -v
    PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_task_conditioned_projection.py' -v
    python -m unittest FSCCL76.test_stage2r_forgetting_audit -v

Expected new schedule tests: 6/6. Also verify the H6-TCR projection tests still pass; do not run TCR. Confirm the official BiCyc source blob is unchanged and H6 default (GLIA_H6_RETENTION_SCHEDULE=off) keeps its original scale list unchanged.

Run non-training dry-run preflight for all four protocols:

    ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ras_v1_preflight
    for P in P0 P1 P2 P3; do
      GPU=1; [ "$P" = P1 ] && GPU=3; [ "$P" = P2 ] && GPU=4; [ "$P" = P3 ] && GPU=5
      python FSCCL76/run_protocol.py --protocol "$P" --method H6-RAS         --candidate-profile H6_GENERALIZATION/profiles/h6_ras_v1.json         --seed 0 --gpu "$GPU" --nepochs 30 --stage validation         --run-root "$ROOT" --tag H6-RAS-v1-preflight --dry-run || exit 1
    done

Dry-run must show the frozen H6 base profile plus the exact four-key candidate profile and the candidate profile SHA. If any engineering test or preflight fails, preserve output and report it; do not train until repaired.

## 5. P0 same-commit H6 controls (3 runs)

The previous P0 H6 30ep control was cross-build and diverged at task 5, before APG/TCR could act. Run three fresh H6 controls to make P0 interpretable:

- --protocol P0 --method H6 --seed 0/1/2 --nepochs 30
- same source commit, Python environment, data, protocol manifest, loader and batch size as H6-RAS;
- no candidate profile and no GLIA_H6_RETENTION_* environment keys;
- TCR disabled and H6 default task scales exactly ten 1.0 values;
- preserve per-task matrix, summary.json, acc_tag, run identity, effective config, source manifest and SHA256.

Use run root:

    /data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ras_v1_20261211

## 6. H6-RAS candidate matrix (12 runs)

Run all combinations:

| Protocol | Task structure | Seeds | Budget |
|---|---|---|---|
| P0 | CIFAR-100 canonical T10 | 0,1,2 | 30ep/task |
| P1 | CIFAR-100 permutation A T10 | 0,1,2 | 30ep/task |
| P2 | CIFAR-100 permutation B T10 | 0,1,2 | 30ep/task |
| P3 | CIFAR-100 canonical T20 (20×5) | 0,1,2 | 30ep/task |

Use --method H6-RAS --candidate-profile H6_GENERALIZATION/profiles/h6_ras_v1.json. GPU mapping: P0=1, P1=3, P2=4, P3=5; GPUs 0 and 2 are prohibited. Additional free GPUs 6/7 may be used for parallel seeds, subject to the server's normal scheduling rules.

Reuse the audited Stage2 B0 controls and the P1/P2/P3 H6 controls already used in the TCR-v1 same-path comparison. For P0, use the three new same-commit H6 controls from Section 5. Do not rerun B0. Preserve exact official B0 run references.

Data identity must remain:
- train MD5 16019d7e3df5f24257cddd939b257f8d;
- test MD5 f0ef6b0ae62326f3e7ffdfab6717acfc;
- frozen P0-P3 class-order hashes in the protocol JSON.

The runtime audit must verify:
- task offsets are the actual protocol offsets;
- schedule is updated exactly once at each task boundary using the observed task_offset prefix;
- scale list length equals the protocol task count, with only the observed prefix updated at each boundary;
- every per-task scale equals the formula above;
- TCR remains disabled (task_proj=0, no task projector calls);
- H6 base config hash remains the frozen T10 or PHASE20 hash;
- the final h6_retention_schedule.json exists, has complete=true, and matches the full runtime scale list;

No seed-performance early stopping. Complete all 15 runs unless a run has an actual engineering failure; preserve all partial evidence if interrupted.

### Exact launch commands

Run the three P0 H6 controls first, on the same commit:

    ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ras_v1_20261211
    pids=()
    python FSCCL76/run_protocol.py --protocol P0 --method H6 --seed 0 --gpu 1 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RAS-v1-P0-H6-control &
    pids+=("$!")
    python FSCCL76/run_protocol.py --protocol P0 --method H6 --seed 1 --gpu 3 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RAS-v1-P0-H6-control &
    pids+=("$!")
    python FSCCL76/run_protocol.py --protocol P0 --method H6 --seed 2 --gpu 4 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RAS-v1-P0-H6-control &
    pids+=("$!")
    status=0
    for pid in "${pids[@]}"; do wait "$pid" || status=1; done
    [ "$status" -eq 0 ] || exit "$status"

Then run the 12 candidate runs. Each seed wave runs four protocols concurrently; wait for the full wave before starting the next seed:

    ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ras_v1_20261211
    PROFILE=H6_GENERALIZATION/profiles/h6_ras_v1.json
    for SEED in 0 1 2; do
      pids=()
      python FSCCL76/run_protocol.py --protocol P0 --method H6-RAS --candidate-profile "$PROFILE" --seed "$SEED" --gpu 1 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RAS-v1 &
      pids+=("$!")
      python FSCCL76/run_protocol.py --protocol P1 --method H6-RAS --candidate-profile "$PROFILE" --seed "$SEED" --gpu 3 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RAS-v1 &
      pids+=("$!")
      python FSCCL76/run_protocol.py --protocol P2 --method H6-RAS --candidate-profile "$PROFILE" --seed "$SEED" --gpu 4 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RAS-v1 &
      pids+=("$!")
      python FSCCL76/run_protocol.py --protocol P3 --method H6-RAS --candidate-profile "$PROFILE" --seed "$SEED" --gpu 5 --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-RAS-v1 &
      pids+=("$!")
      status=0
      for pid in "${pids[@]}"; do wait "$pid" || status=1; done
      [ "$status" -eq 0 ] || exit "$status"
    done

Do not run H6 controls and candidate waves simultaneously on the same GPUs. Preserve stdout/stderr per run or through the executor's standard run wrapper.

## 7. Required aggregation

For every protocol compare H6-RAS, H6 and official B0:

- A_last, A_inc, paper-matched class-weighted F_last;
- supplementary F_old (F9 for T10, F19 for T20);
- per-seed values and paired deltas;
- per-task final accuracy and forgetting;
- actual H6-RAS per-task lambda_bi,t scale schedule;
- run/source/config/data/class-order identities.

The main research target is all three metrics better than official B0 in every protocol. Also show whether the candidate closes the H6-vs-B0 forgetting gap without surrendering H6's accuracy gains. Do not declare success if only A_last/A_inc improve.

Use mean-level three-metric comparison as the primary validation readout and report seed directions transparently. This is not a maze of extra pass/fail gates.

## 8. Stop boundary and handoff

- Do not run 200ep.
- Do not start the 20-round autoresearch plan.
- Do not expand to TinyImageNet/ImageNet-100/CUB yet.
- Do not change any other H6 parameter.
- Do not revive H6-TCR or add new mechanisms.
- Do not modify official BiCyc source.

Return the complete 15-run result bundle, aggregate table, per-task matrices, runtime schedule JSONs, all run identities and SHA256 manifest to Brain. Brain will inspect the results and then authorize the next H6-internal iteration or the full-budget generalization validation.
