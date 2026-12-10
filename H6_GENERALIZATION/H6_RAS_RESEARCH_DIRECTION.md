# H6-Generalization research direction — protocol-normalized H6

## The actual research objective

H6 is already a strong method on its original CIFAR-100 T10 protocol. The objective is not to invent a new continual-learning architecture and not merely to beat H6 on one altered protocol. The objective is to modify H6 itself so that the resulting single method generalizes across task protocols and reliably exceeds official BiCyc on all three paper metrics:

1. higher A_last;
2. higher A_inc;
3. lower F_last.

The comparison must be made protocol by protocol, using the same official BiCyc implementation, data, task stream, training budget and evaluation definition. The target eventually covers all eight BiCyc paper cells (CIFAR-100, TinyImageNet, ImageNet-100, CUB-200 × T10/T20), and further continual-learning protocols after that. No finite matrix can prove "every possible protocol"; the research claim must grow with the tested protocol coverage.

## What the current evidence says

- On original CIFAR-100 T10, H6-RESET beats official B0 on all three metrics.
- On the altered P1/P2 permutation T10 and P3 canonical T20 protocols, H6 improves both accuracy metrics over B0 but has worse forgetting.
- The key defect is therefore not that H6 cannot learn new tasks. It is that the stability/plasticity balance selected by the original H6 settings is not invariant to the old/new class ratio and task partition.
- H6-TCR v1 did execute, but its same-path P1/P2/P3 deltas were effectively zero. Its task-similarity allocation was too flat to materially alter H6's update trajectory. P0 is cross-build and descriptive only.
- Do not continue tuning TCR's task similarity weights. Do not add another controller, loss, replay store, branch, or network.

## H6-RAS: the next H6-internal adaptation

H6 already has a task-wise multiplier on its bidirectional distillation coefficient, GLIA_LEBT_LAMBDA_TASK_SCALES. The frozen H6 profile currently sets every multiplier to 1.0. The current mapping ignores the fact that the ratio of stored old classes to incoming new classes changes substantially with the task protocol.

H6-RAS changes only this existing multiplier. It uses the actual task boundaries (task_offset) and scales the existing L_bi coefficient according to the old/new class ratio:

r_t = N_old,t / N_new,t

g_t = min(g_max, 1 + alpha * log(max(1, (r_t / r_ref))))

lambda_bi,t = lambda_bi^H6 * s_t^H6 * g_t

where:
- r_ref=5, the old/new ratio at H6's original T10 LEBT onset (50 old / 10 new);
- alpha=0.35, a conservative initial slope to test;
- g_max=1.5;
- s_t^H6 is the frozen H6 per-task multiplier (currently 1.0).

Consequences:
- For T10, tasks at or before the original H6 reference ratio are unchanged; later tasks receive a smooth, bounded increase.
- For T20, where each task introduces fewer classes and the old/new ratio grows faster, the existing H6 bidirectional-distillation term receives proportionally more weight as old knowledge accumulates.
- For unequal task sizes, the same formula uses actual class counts rather than task indices or a hard-coded 10/20 task assumption.
- No change is made to L_cycle, APG, LEBT routing, adapter/distiller architecture, optimizer, data pipeline, classifier, or official BiCyc source.

This is a hypothesis, not a claimed improvement. It deliberately targets the measured failure mode: H6 already has plasticity and accuracy advantages, but loses too much old-task accuracy under protocols with a larger cumulative old/new burden.

## Why this is still H6

The candidate does not add a new objective or learning subsystem. It only replaces H6's constant per-task coefficient mapping with a protocol-derived schedule for the same L_bi term already present in H6. With the schedule disabled, H6 remains unchanged. The implementation lives in the existing H6 bicyc_lebt_apg.Appr path and uses the already-existing task-scale hook in bicyc_lebt.py.

## Evaluation objective and metric policy

For every protocol report candidate, H6 and official B0 side by side:

- A_last: class-weighted final accuracy;
- A_inc: mean of cumulative class-weighted accuracy over incremental steps;
- F_last: class-weighted forgetting including the final task's zero term, matching BiCyc paper;
- also report F_old (F9/F19) only as a supplementary continuity metric.

The research target is that the same H6-Generalized method has a better mean on all three paper metrics than official B0 in every tested protocol, with consistent seed-level direction. Do not call a method successful based on accuracy alone, and do not call a lower F_old a lower paper F_last.

## Iteration philosophy

- No maze of performance gates. Every planned matrix should return a complete, interpretable comparison.
- Engineering checks are limited to source/data/protocol identity, correct runtime schedule, and valid metrics.
- If a candidate improves two metrics but not the third, inspect the task-wise trajectory and make one H6-internal adjustment to the same coefficient mapping.
- Do not switch mechanism families after one mixed result.
- First validate the H6-RAS mapping on CIFAR-100 P0-P3 at 30ep/task. If it moves the three metrics in the intended direction, extend to the official 200ep budget and then the remaining six paper cells. If it does not, revise the H6 schedule using the per-task evidence; do not introduce a separate module.

## Result of the first validation (2026-12-11)

The 15-run matrix (12 H6-RAS + 3 same-commit P0 H6 controls) completed at commit `0f12790`. Full report: `H6_GENERALIZATION/RESULTS_H6_RAS_V1_20261211/RESULTS_H6_RAS_V1.md`.

The schedule executed as designed (T10 final gain 1.2057, T20 final gain 1.4673; 12/12 complete schedules), but the performance result is null-to-slightly-negative:

- vs H6: `A_last` −0.02/−0.02/−0.11/−0.26 pp and `A_inc` −0.05/−0.09/−0.12/−0.33 pp for P0/P1/P2/P3; `F_last` only −0.03/−0.07/−0.00/−0.07 pp, improving in only 2/3 seeds.
- vs official B0: `A_last` and `A_inc` are higher in all four protocols, but `F_last` is worse in all four by +1.17/+0.44/+0.71/+2.02 pp.

This falsifies the practical version of the “just increase the existing L_bi budget” hypothesis at this gain scale. The next H6-internal iteration should operate on the APG old-class projection budget, where the old/new ratio changes the rank/capacity allocation directly, rather than only on the scalar L_bi multiplier. No 200ep or autoresearch run is authorized by this result.
