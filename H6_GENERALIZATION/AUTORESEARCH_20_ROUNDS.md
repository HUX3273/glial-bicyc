# H6-Generalization autoresearch plan — prepared for executor, not yet authorized

> **Status (2026-12-10): SUPERSEDED / NOT AUTHORIZED.** This 20-round plan belongs to the earlier H6-TCR search framing. H6-TCR-v1 produced a same-path performance-neutral result on P1/P2/P3. Do not execute this plan or extend TCR tuning. The active research objective and next experiment are defined by H6_GENERALIZATION/H6_RAS_RESEARCH_DIRECTION.md and H6_GENERALIZATION/EXECUTOR_TASKBOOK_RAS_V1.md. H6 remains the base method; the next candidate only adapts H6's existing per-task L_bi multiplier.


## Research target

Modify H6 itself—only its existing LEBT/APG operators and their existing parameters—so one method is robust across the task protocols in the BiCyc paper. The final target is to beat frozen H6 and official BiCyc on A_last, A_inc and paper-matched F_last in every one of the eight benchmark cells.

No new architecture, controller, loss, replay buffer, optimizer, or mechanism family is in scope.

## Stage 0: one candidate implementation validation

The current implementation is H6-TCR v1. The executor taskbook authorizes only its paired CIFAR 30ep validation matrix and the focused tests. This must be completed before launching the 20-round search. This is an engineering/measurement handoff, not a result gate: mixed metrics should lead to a targeted H6-internal revision, not closure of the research direction.

## Search surface for the first 20 rounds

Search only the four existing task-conditioned APG allocation settings:

| Parameter | Search values |
|---|---|
| `GLIA_APG_TASK_K` | 4, 6, 8, 9, 12, 16 |
| `GLIA_APG_TASK_TEMP` | 0.05–0.40 |
| `GLIA_APG_TASK_MIX` | 0.25–1.00 |
| `GLIA_APG_TASK_BASE` | 0.35–1.00 |

The task basis rank is automatically capped by classes-per-task minus one. Keep the frozen H6 base profile, including LEBT/APG start task, task scales, APG blend, global old projection, old mix, lambda_bi, optimizer, data loader, augmentations, and training schedule unchanged. Fixed flags: `GLIA_H6_TCR=1`, `GLIA_APG_TASK_PROJ=1`.

Each candidate is a committed JSON profile under `H6_GENERALIZATION/profiles/autoresearch/`. The profile must be committed before the run so that the clean-tree check and candidate SHA256 remain reproducible. Never edit the candidate profile while its runs are in progress.

## 20-round CIFAR search

- R00 is H6-TCR-v1, already implemented.
- R01–R19 are chosen by the autoresearch skill from the search ranges above.
- Each round runs one seed (seed 0) at 30 epochs/task on P0, P1, P2 and P3.
- P0 = canonical CIFAR-100 T10; P1/P2 = the two fixed class-order permutations; P3 = canonical CIFAR-100 T20.
- P0/P3 are the paper's two CIFAR benchmark protocols. P1/P2 are robustness stress protocols, not paper benchmark cells.
- Run the four protocols concurrently where resources permit. Reuse all archived B0/H6 controls; never rerun them.
- Do not stop the 20 rounds because of a weak or negative candidate. Stop only for source/config/data identity failure or a runtime failure that prevents a valid metric.
- No 200ep run is included in the search loop.

### Primary objective

Use the paper-matched F_last for ranking: F10 for T10 and F20 for T20. Also retain old-task-only F9/F19 as a diagnostic, but do not rank candidates using an inconsistent F_old definition.

For each protocol p, define candidate-minus-H6 deltas and:

```text
J_p = 0.5 * delta_A_last,p
    + 0.5 * delta_A_inc,p
    - delta_F_last,p
J = 0.5 * mean(J_p over P0..P3) + 0.5 * min(J_p over P0..P3)
```

Higher is better. This objective balances average gain with the weakest protocol. Preserve the complete three-metric table; J is only a search-ranking aid. Also report candidate-minus-B0, paired-seed directions where available, and task-level deltas.

## Finalist follow-up

After 20 rounds:
1. Select the top two candidates by J.
2. Run both on P0/P1/P2/P3 with seeds 0,1,2 at 30ep/task. Reuse the archived B0/H6 controls.
3. Select one profile based on the complete paired metrics and task-level diagnosis; do not introduce additional arbitrary gates.
4. Validate the selected profile at the paper's 200ep/task budget on CIFAR-100 T10 and T20. Compare against the corresponding frozen H6 and official BiCyc baselines. Do not infer 200ep behavior from 30ep results.

## Cross-dataset expansion after CIFAR

Once the same H6 mapping is stable on CIFAR T10/T20, transfer—not retune per dataset—the selected mapping to the remaining six paper cells:
- TinyImageNet T10/T20
- ImageNet-100 T10/T20
- CUB-200 T10/T20

Use the exact [PAPER_PROTOCOL_LOCK.md](PAPER_PROTOCOL_LOCK.md). Before each dataset's first run, pre-register the data manifest, class order, seeds, transforms, optimizer/LR schedule, batch size, and effective H6 profile. For ImageNet-100 and CUB, the five seed IDs are not published by BiCyc; choose and record a deterministic five-seed set as our own reproduction protocol. Keep paper-stated facts distinct from inherited-code reconstructions.

Do not independently optimize a separate profile for each dataset/task split. The goal is one protocol-conditioned mapping from observable protocol descriptors to existing H6 parameters, not eight hand-tuned models.

## Iteration rule: keep moving within H6

A mixed result is not a NO-GO. Use the per-task and operator diagnostics to determine which existing H6 quantity is mis-scaled:
- task granularity / basis rank;
- task-overlap temperature and projection allocation;
- blend with the existing global APG old-class projector;
- H6's existing start-task and protection-strength schedule, but only in a later, separately identified H6-internal iteration.

Change one coherent part of the existing H6 operator per iteration. Keep the previous candidate and all raw results. Never add a parallel controller or a new loss to rescue a weak result.

## Explicit exclusions

- No new mechanism families, auxiliary losses, controller networks, replay, or oracle/test-data signals.
- No change to official `src/approach/bicyc.py`.
- No replacement of H6 baseline identities.
- No protocol-specific hand tuning in the final cross-dataset transfer.
- No claim of universal generalization until the same method has been tested on all eight paper cells at the paper training budget and beats both H6 and official BiCyc on all three paper metrics.
