# Executor taskbook — H6-EAPG v1

**Authorization:** pinned-environment preflight and non-training dry-runs, followed — only if all checks pass — by one CIFAR-100 30ep/task matrix: 12 same-commit H6 controls plus 12 H6-EAPG candidates (P0–P3 × seeds 0/1/2). Reuse audited official B0 references. No 200ep, autoresearch, parameter search, or other datasets.

## 1. Objective

Test one bounded change to H6: activate its existing APG plastic-channel gradient route from task 1 rather than the frozen H6 boundaries (task 6 for T10; task 12 for T20).

The hypothesis is that the earliest task-0 retention loss is partly caused by un-routed plastic/CE feature updates during the first incremental transitions. Unlike EWK, this candidate must leave the KD/transport channel unchanged.

Success requires, protocol by protocol, all three paper metrics to beat official B0:
- higher (A_{last});
- higher (A_{inc});
- lower paper (F_{last}).

A reduction in forgetting with lower accuracy, or higher accuracy with worse paper forgetting, is not success.

## 2. Source identity and scope

- Repository: `HUX3273/glial-bicyc`
- Branch: `h6-generalization-eapg-v1`
- Record exact 40-character HEAD, clean status, source manifest, candidate profile SHA and official-source digests.
- Candidate method: `H6-EAPG`
- Candidate profile: `H6_GENERALIZATION/profiles/h6_eapg_v1.json`
- Research note: `H6_GENERALIZATION/H6_EAPG_RESEARCH_DIRECTION.md`
- Implementation: `src/approach/bicyc_lebt_apg.py`, `src/approach/bicyc_h6_phase20.py`, `FSCCL76/run_protocol.py`
- Unit test: `tests/test_h6_early_apg_start.py`
- Official `src/approach/bicyc.py`, shared official loader/model/main sources and protocol JSONs must remain unchanged.
- Start from a clean worktree. Do not edit code after preflight.

## 3. Frozen H6-EAPG mapping

The candidate profile contains exactly one added environment key:

```text
GLIA_H6_EARLY_APG_START_TASK=1
```

The frozen H6 profiles and their hashes remain unchanged:
- P0/P1/P2 T10 base `GLIA_APG_START_TASK=6`;
- P3 T20 base `GLIA_APG_START_TASK=12`.

The H6 approach instance validates the single override and sets its effective `apg_start_task=1`. Do not modify `GLIA_APG_START_TASK` in the frozen environment or profile. The candidate run config hash includes the one candidate key; the base H6/PHASE20 profile hashes remain the frozen values.

Only the existing APG activation boundary changes:
- task 0 remains un-routed;
- every incremental task (t=1,ldots,T-1) routes the plastic/CE feature gradient through the existing H6 APG operator;
- KD/transport feature gradients remain identity-routed by the existing `lebt_apg_transport_aware` path.

Keep all of the following exactly at frozen H6 values:
- APG operator K, beta, refresh, top_k, free_gain and horizon;
- old-class projector rank=16, strength=0.5, mix=0.75;
- APG blend=0.10 and fusion mode;
- LEBT start (5 for T10, 10 for T20), lambda_bi=2.95 and every task scale;
- all other H6 settings, optimizer, loader, augmentation, batch size, epochs, classifier and evaluation.

RAS, RPB, EWK and TCR must be off. No other candidate environment keys are allowed.

## 4. Pinned environment preflight

Use the established `jittor_env` and matching `LD_LIBRARY_PATH`.

```bash
python -m py_compile src/approach/bicyc_lebt_apg.py src/approach/bicyc_h6_phase20.py src/approach/bicyc_apg.py FSCCL76/run_protocol.py
PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_early_apg_start.py' -v
PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_early_kd_schedule.py' -v
PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_retention_schedule.py' -v
PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_projection_budget.py' -v
PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_task_conditioned_projection.py' -v
python -m unittest FSCCL76.test_stage2r_forgetting_audit -v
```

Expected tests: **63/63** (EAPG 4 + EWK 5 + RAS 9 + RPB 6 + TCR 6 + Stage2R 33).

Also verify:
1. Official BiCyc source blob and shared official loader/model/main blobs match frozen identities.
2. T10 H6 and T20 PHASE20 base hashes remain exactly frozen.
3. H6 control has no candidate environment; H6-EAPG profile has exactly the one approved key.
4. H6-EAPG is accepted by `run_protocol.py --method`.
5. H6-EAPG runtime attribute resolves to APG start task 1; base profile env values remain 6/12.
6. No EWK/RAS/RPB/TCR schedule or task-conditioned projector is active.

Run eight non-training dry-runs, H6 and H6-EAPG for P0–P3:

```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_eapg_v1_preflight
PROFILE=H6_GENERALIZATION/profiles/h6_eapg_v1.json
for P in P0 P1 P2 P3; do
  GPU=1; [ "$P" = P1 ] && GPU=3; [ "$P" = P2 ] && GPU=4; [ "$P" = P3 ] && GPU=5
  python FSCCL76/run_protocol.py --protocol "$P" --method H6 --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-EAPG-v1-H6-dryrun --dry-run || exit 1
  python FSCCL76/run_protocol.py --protocol "$P" --method H6-EAPG --candidate-profile "$PROFILE" --seed 0 --gpu "$GPU" --nepochs 30 --stage validation --run-root "$ROOT" --tag H6-EAPG-v1-candidate-dryrun --dry-run || exit 1
done
```

If any test, source check or dry-run fails, stop and preserve evidence. Do not train until Brain reviews the failure and issues a repair instruction.

## 5. Registered experiment matrix

Root:

```bash
ROOT=/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_eapg_v1_20261211
PROFILE=H6_GENERALIZATION/profiles/h6_eapg_v1.json
```

Run 12 same-commit H6 controls first: P0/P1/P2/P3 × seeds 0/1/2, 30ep/task, no candidate profile and no H6-EAPG/EWK/RAS/RPB/TCR environment keys. Then run 12 H6-EAPG candidates with the same protocol/seed combinations.

- GPU mapping: P0=1, P1=3, P2=4, P3=5.
- GPUs 0 and 2 are prohibited.
- Within each seed wave, run four protocols concurrently; wait for all four to finish before advancing.
- Complete all three H6 control waves before starting candidate waves.
- Reuse the already audited official B0 references; do not rerun B0.
- No overlapping candidate and control runs on the same GPU.

## 6. Required runtime audit

For every H6-EAPG candidate:
- H6 base config hash and PHASE20 hash are unchanged.
- Base profile APG start remains 6/12 in the effective frozen profile; effective instance `apg_start_task` is exactly 1.
- Task 0 receives no APG gradient route.
- Every task 1 through T−1 has at least one active `_route_features` call and its plastic feature output is gradient-routed.
- Record route-call and active-route-call counts by task in `early_apg_runtime.json`.
- Fusion remains `lebt_apg_transport_aware`; KD/transport path is identity-routed.
- APG operator and old-projector parameters match frozen H6 values; no rank/strength schedule is active.
- LEBT coefficient and task scales remain unchanged.
- EWK/RAS/RPB/TCR are off; task_proj=0 and no task-conditioned basis builder calls.
- Candidate environment contains exactly `GLIA_H6_EARLY_APG_START_TASK=1`.
- Official source, data, loader, class-order and profile digests pass.

Any mismatch is an engineering failure: stop, preserve artifacts, and do not patch during the matrix.

## 7. Aggregation

For each protocol compare H6-EAPG, same-commit H6 and official B0:
- mean ± std and per-seed (A_{last}), (A_{inc}), paper (F_{last});
- supplementary F9/F19 as (F_{old}), never as a replacement for paper (F_{last});
- paired candidate−H6 and candidate−B0 deltas and seed directions;
- task-wise final accuracy and forgetting, especially tasks 0–5 (and T20 equivalents);
- per-task APG active route counts, effective start boundary and source/config/data/class-order identities.

Do not select on (F_{old}) instead of paper (F_{last}). Do not claim success from aggregate means across protocols.

## 8. Stop boundary

- No 200ep.
- No autoresearch, grid search or parameter sweep.
- No TinyImageNet, ImageNet-100 or CUB-200.
- No simultaneous RAS/RPB/EWK/TCR.
- No changes to APG rank, strength, mix, blend, beta, refresh or top_k.
- No new losses, modules, replay, controllers or data paths.
- Do not modify official BiCyc.
- Return the complete 24-run bundle and reused B0 references to Brain before any further work.
