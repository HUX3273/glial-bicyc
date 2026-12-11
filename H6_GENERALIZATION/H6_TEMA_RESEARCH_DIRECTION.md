# H6-TEMA v1 — task-horizon-normalized historical teacher averaging

## Research objective

Generalize H6 itself across incremental task protocols. Keep H6's LEBT/APG architecture, losses, coefficients, optimizers and data path. Change only the update rule of H6's existing `old_model` teacher.

The current BiCyc loop refreshes `old_model` at every task boundary by copying the immediately preceding student. H6's bidirectional feature distillation then uses that one-step teacher. This creates a recursive teacher chain: task-0 information can only reach later tasks through a succession of already-updated teachers.

The observed task-0 final-accuracy gap is large in the 30ep diagnostic matrix: H6 is about 8.27pp below B0 on P0/T10 and 14.07pp below the reused B0 reference on P3/T20. EWK and EAPG modified the strength or routing of student updates but left the teacher replacement rule unchanged; neither closed this gap.

## H6-internal modification

Use the existing `old_model` slot as a historical teacher whose weights are updated by an exponential moving average of the previous-task student. No second loss, adapter, replay, exemplar, controller, optimizer, or new trainable module is added.

At task 1, initialize the historical teacher from the task-0 checkpoint:

\[
\bar\theta_1 = \theta_0.
\]

At each later task boundary, before the first distillation batch, update:

\[
\bar\theta_t = \rho_T\bar\theta_{t-1} + (1-\rho_T)\theta_{t-1},
\qquad t\ge 2.
\]

Choose the decay from the known protocol length:

\[
\rho_T = \exp\left(-\frac{1}{T-2}\right), \qquad T\ge 3.
\]

There are exactly T-2 EMA updates after task 0 is first installed as teacher. Thus the task-0 checkpoint has coefficient

\[
\rho_T^{T-2}=e^{-1}
\]

in the final historical teacher, independent of whether the protocol has 10 or 20 tasks. This is a task-horizon normalization, not a searched hyperparameter. Floating model parameters and floating buffers are averaged; discrete buffers (e.g. BatchNorm counters) are copied from the latest checkpoint.

The candidate changes only the teacher refresh rule. H6's LEBT start, APG start/operator, lambda_bi, task scales, losses, optimizer, epochs, classifier, loader, augmentation and official BiCyc source remain frozen. T10 and T20 use the same dimensionless historical-teacher horizon.

## Why this is different from previous candidates

- RAS changed only the existing L_bi multiplier.
- RPB changed only the APG projector rank/strength budget.
- EWK changed only early L_bi strength.
- EAPG changed only the APG activation boundary.
- TEMA changes none of those. It changes which historical function supplies the already-existing old-feature target.

The intended effect is to reduce teacher drift without increasing KD loss magnitude. It is therefore a direct modification of H6's continual update rule, not another protection module.

## Important benchmark correction

The EAPG result's `runs.csv` shows that its B0 references for P1, P2 and P3 all point to the same official P0/T10 B0 runs. P1/P2 use different class permutations, and P3 is T20×5 rather than T10×10. Those are not protocol-matched official controls. Consequently, the EAPG-vs-H6 paired deltas remain valid, and P0-vs-B0 is matched, but the P1/P2/P3 comparisons to B0 must not be used as acceptance evidence until matched B0 runs are available.

H6-TEMA validation therefore includes fresh official B0 runs for P1/P2/P3 with the exact protocol class order, task count, seed and epoch budget. P0 may reuse the existing canonical T10 B0 only after its class-order hash is confirmed against P0.

## Validation scope

CIFAR-100, 30ep/task, P0/P1/P2 T10 and P3 T20, seeds 0/1/2.

- Reuse the 12 audited, protocol-matched official B0 references: P0 from the canonical official B0 runs; P1/P2/P3 from `runs_fsccl76/stage2_validation30_20261210` as recorded in the H6-RPB result archive. Verify each reference's class-order SHA, task count, seed, epoch budget and official-source identity.
- 12 same-commit H6 controls: P0–P3 × seeds 0/1/2.
- 12 H6-TEMA candidates: P0–P3 × seeds 0/1/2.
- Do not reuse EWK/EAPG P1/P2/P3 B0 rows, which point to P0/T10.

Primary outcome is protocol-by-protocol comparison of all three paper metrics: higher A_last, higher A_inc, lower paper F_last. Also report per-seed paired deltas, task-wise final accuracy/forgetting, and the task-0 final accuracy. F_old is supplementary only.

No 200ep, autoresearch, coefficient sweep, or other dataset is authorized by this validation.
