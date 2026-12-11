# H6-EAPG v1 — Early Activation of the Existing APG Route

## Research decision

Keep H6 as the only base. The objective remains protocol-by-protocol improvement over official BiCyc on all three paper metrics: higher (A_{last}), higher (A_{inc}), and lower paper (F_{last}).

The next bounded hypothesis is that H6 begins routing plastic feature updates too late. H6 uses the existing APG route from task 6 in T10 and task 12 in T20. Before that boundary, the earliest stored classes receive no APG plastic-channel gradient protection, even though the APG state has already been initialized on task 0 and old-class means are available after the first task.

## Evidence motivating the test

Three H6-internal interventions have now failed to close the forgetting gap:

- RAS changed the later (L_{bi}) task multiplier; it did not produce all-three-metric improvement.
- RPB changed APG old-projector rank/strength while conserving trace, but its effect was near zero and did not generalize to T20.
- EWK raised only the early old-teacher KD coefficient from 2.95 to 5.0. It lowered (F_{last}) relative to H6 but also lowered both accuracy metrics, and task-0 final accuracy barely moved.

The EWK result is particularly informative: strengthening KD during tasks 1–4 (T10) / 1–9 (T20) is not enough. The unresolved asymmetry is that H6's existing APG protection is still dormant during those same early incremental tasks.

## Hypothesis

The earliest task-0 retention loss is partly caused by un-routed plastic/CE feature updates during the first incremental transitions. Activating the existing APG route from task 1 should constrain those plastic updates in the old-class geometry, while leaving the transport/KD gradient path untouched.

This is a timing test, not a new projection design:
- APG's operator, old-class basis construction, old-projector rank/strength, blend, mix, beta, refresh and top-k stay at frozen H6 values.
- The existing transport-aware fusion remains active: CE/plastic feature gradients are routed through the APG operator; KD/transport feature gradients retain the identity path.
- Task 0 remains unchanged because there are no old classes.
- Effective APG start becomes task 1 for both T10 and T20; the frozen base profiles remain APG_START_TASK=6 and 12 respectively, and their hashes are not rewritten.

This isolates the first point at which an old-class basis exists. It does not increase (L_{bi}), change APG capacity, or alter the optimizer/data path.

## Why this is distinct from RPB and EWK

- RPB retained the original APG start boundary and changed the projector's rank/strength later. EAPG retains every projector parameter and changes only the activation boundary.
- EWK changes the KD/transport coefficient and therefore trades accuracy for forgetting reduction. EAPG leaves KD untouched and routes only the plastic feature-gradient channel.
- No TCR, RAS, RPB, EWK, replay, new loss, controller, or extra parameter is combined with this candidate.

## Validation and acceptance

First validate CIFAR-100 P0/P1/P2 T10 and P3 T20, seeds 0/1/2, 30 epochs/task. Run 12 same-commit H6 controls and 12 H6-EAPG candidates; reuse the already audited official B0 references.

A candidate is not successful unless, protocol by protocol, it exceeds B0 on (A_{last}) and (A_{inc}), and is lower on paper (F_{last}). Report supplementary (F_{old}) separately. Also report per-seed paired deltas, per-task final accuracy/forgetting, and actual APG route calls per task.

No 200ep, autoresearch, parameter search, or other dataset is authorized by this first validation.
