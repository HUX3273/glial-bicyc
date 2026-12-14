"""C30: distillation dose as a function of how much of the label space is already stored.

Why this quantity
-----------------
The per-task table at 200ep P0 (R121) puts the whole remaining deficit on the tasks learned
late in the chain: their peak accuracy is 2-4 pp below the protocol-matched official baseline,
while the early tasks gain up to +8 pp.  The constraint does not know that, because the
distillation term acts on an old-class set that keeps growing while the new task's plasticity
budget stays fixed.

The observable that measures this without any protocol knowledge is the stored fraction of the
label space

    f = n_old / (n_old + n_new)

with n_old the number of class Gaussians the model already holds and n_new the size of the
current task's label set.  Both are known at training time from the model and the loader.
f is a property of the class split, not of the task count, so the same rule means the same
thing in T10 and T20 - which is exactly what the protocol-generalization requirement asks for.

Two monotone schedules, one strength:

    inv: gain = 1 / (1 + kappa f)      bounded, never reaches zero
    pow: gain = (1 - f) ** kappa       reaches zero at f -> 1

kappa = 0 (or mode "off") returns 1.0 exactly, so the reference arithmetic stays bit-identical
and a zero-dose control is available without a second code path.
"""

VALID_MODES = ("off", "inv", "pow")


def frac_dose(mode, kappa, n_old, n_new):
    """Dose multiplier.  Pure function of observable counts; no task index anywhere."""
    if mode not in VALID_MODES:
        raise ValueError("mode must be one of %s, got %r" % (VALID_MODES, mode))
    kappa = float(kappa)
    if mode == "off" or kappa <= 0.0:
        return 1.0
    n_old = int(n_old)
    n_new = int(n_new)
    if n_old <= 0 or n_new <= 0:
        return 1.0
    f = float(n_old) / float(n_old + n_new)
    if mode == "pow":
        return float(max(0.0, 1.0 - f) ** kappa)
    return float(1.0 / (1.0 + kappa * f))


def is_reference(mode, kappa):
    """True when the schedule must leave the reference run bit-identical."""
    return mode == "off" or float(kappa) <= 0.0
