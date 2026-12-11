# H6-EWK v1 — Early-Window Knowledge Retention

## 1. Research decision

Keep H6 as the only base method. The objective is unchanged: in every registered protocol, beat official BiCyc on all three paper metrics — higher \(A_{last}\), higher \(A_{inc}\), and lower paper-matched \(F_{last}\).

The next bounded candidate is H6-EWK (Early-Window KD anchoring). It changes only the task scale on H6's existing bidirectional distillation coefficient during the pre-LEBT transition window. It adds no loss, module, parameter, replay, controller or new data path.

## 2. What the two failed candidates actually tested

### H6-RAS v1

RAS changed only the existing \(L_{bi}\) task multiplier as the old/new ratio crossed its reference threshold. In T10, tasks 0–5 remained exactly H6; in T20, tasks 0–5 also remained H6 and the first increased multipliers appeared from task 6. Its mean \(F_{last}\) was worse than B0 in all four protocols (+1.17, +0.44, +0.71, +2.02 pp). Relative to H6, the changes were near zero and accuracy was slightly lower.

The important omission: it did not strengthen the first few old-teacher transitions where the earliest task begins to lose its representation.

### H6-RPB v1

RPB changed only APG old-projector rank/strength from the frozen APG start boundary: task 6 for T10 and task 12 for T20. Before those boundaries the H6 projector was unchanged. Its schedule entered training exactly as designed and conserved trace=8, but the effects were near zero: T10 \(\Delta A_{last}\) only +0.05 to +0.08 pp and \(\Delta F_{last}\) only -0.04 to -0.05 pp; P3/T20 was -0.03 pp \(A_{last}\) and +0.08 pp \(F_{last}\). This is not a stable T20 reversal; it is a near-zero effect with the wrong mean sign.

### Shared failure signature

The per-task paired evidence localizes the dominant 30ep forgetting gap to the earliest task, not to the late tasks where RAS/RPB concentrated their changes. H6's task-0 final accuracy minus B0 is approximately:
- P0: -8.27 pp
- P1: -9.13 pp
- P2: -6.57 pp
- P3: -14.07 pp

P3 also has task-1 at -4.53 pp and task-5 at -2.40 pp, while many later tasks are above B0. Thus H6 can acquire later classes well enough to raise \(A_{last}\)/\(A_{inc}\), yet the early task retention deficit keeps paper \(F_{last}\) worse. RPB's task-0 final change relative to H6 is only -0.03/-0.10/+0.13/-0.07 pp across P0–P3. RAS also did not provide a stable rescue of the early task.

The common mistake was treating the aggregate old/new ratio as the timing signal. The evidence says the first old-teacher transitions deserve attention before the later ratio-driven schedules begin.

## 3. H6-EWK hypothesis

Frozen H6 uses \(\lambda_{bi}=2.95\), while the official B0 runner uses \(\lambda_{bi}=5.0\). H6-EWK uses that existing official coefficient as a fixed early-window anchor, not as a global H6 replacement:

- Task 0 is unchanged because there is no old teacher.
- For tasks \(1 \le t < T_{LEBT}\), set the existing task multiplier to \(5.0/2.95\) times its frozen H6 value. The effective coefficient is therefore \(5.0\) times the frozen task scale.
- At and after the frozen LEBT start, return exactly to the original H6 task scales and \(\lambda_{bi}=2.95\).

This is the earliest transition window in which the official bidirectional teacher exists but H6 has not yet entered its LEBT route. It tests a precise causal proposition: the 30ep forgetting gap is partly created by under-protecting the first old-teacher transitions, rather than by insufficient late-task protection.

Frozen schedules for unit H6 scales:
- P0/P1/P2 T10, LEBT start 5: task 0 = 1.0; tasks 1–4 = \(5/2.95=1.6949152542\); tasks 5–9 = 1.0.
- P3 T20, LEBT start 10: task 0 = 1.0; tasks 1–9 = \(5/2.95\); tasks 10–19 = 1.0.

The runner installs only the current task's scale at that task's pre_train_process boundary; future scales remain the frozen H6 values until their own task. This preserves H6's constructor-visible profile identity and the PHASE20 wrapper's profile check.

## 4. Why this is not another RAS search

RAS was a monotone old/new-ratio schedule that raised the later-task distillation budget. EWK is a fixed, bounded early-window correction anchored to the official B0 coefficient, and returns to H6 at the pre-registered LEBT boundary. It has no alpha, reference-ratio search, max-scale search or per-task tuning. The single coefficient is frozen at 5.0 from the official B0 runner.

It also leaves the APG old projector untouched. No RPB, RAS or TCR environment may be active in an EWK run.

## 5. Interpretation and risk

This hypothesis may reduce forgetting but lower plasticity in early tasks. H6 currently has a meaningful \(A_{last}\)/\(A_{inc}\) advantage over B0, so the candidate must preserve that advantage while lowering \(F_{last}\). A forgetting reduction bought by losing the accuracy advantage is not success.

The 30ep P0–P3 matrix is only a validation screen. The historical P0 200ep result does not establish cross-protocol long-budget behaviour, and no 200ep claim is authorized by this design.

## 6. Validation

The first validation is CIFAR-100 P0/P1/P2 T10 and P3 T20, seeds 0/1/2, 30ep/task. Run 12 same-commit H6 controls and 12 H6-EWK candidates; reuse the already audited official B0 references.

Report \(A_{last}\), \(A_{inc}\), paper \(F_{last}\), supplementary \(F_{old}\), per-seed paired deltas, per-task final accuracy and forgetting, and the exact per-task effective \(\lambda_{bi}\). The target is protocol-by-protocol all-three improvement over B0, not merely an average improvement.

No 200ep, autoresearch, parameter search or other dataset is authorized by this first validation.