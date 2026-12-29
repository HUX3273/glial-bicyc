# -*- coding: utf-8 -*-
"""C115 SGAT — stored-class-state gated activation of LEBT and APG.

Scientific object
-----------------
The H6-AR arm opens its two stability mechanisms with hard-coded *task
indices*: the LEBT transport router is active for ``t >= GLIA_LEBT_START_TASK``
(5) and the APG plastic-channel protection for ``t >= GLIA_APG_START_TASK``
(6).  Those two integers are protocol-dependent constants: at the same index
the two registered protocols hold completely different amounts of stored
memory,

    P0 (10 tasks x 10 classes):  t=5 -> 50 stored classes, t=6 -> 60
    P3 (20 tasks x  5 classes):  t=5 -> 25 stored classes, t=6 -> 30

so the same mechanism acts on a different stored-state object and for a
different fraction of the chain (P0: 50%/40% of tasks; P3: 75%/70% of tasks).
The state-estimated pieces of H6-AR inherit that mismatch:

  * the LEBT old-space basis is the within-class-whitened Fisher basis of the
    stored class centres.  Its rank is ``min(n_old - 1, S)``; at n_old = 25
    (P3 onset) 40 of the 64 eigen-directions are exactly zero, at n_old = 50
    (P0 onset) 14 are, and the cumulative-energy rank selector
    (``fisher_cover = 0.90``, ``max_rank = 12``) saturates its cap;
  * the APG old-class protection basis Q is the top-16 right singular
    directions of the centred stored class means, whose rank is
    ``min(n_old - 1, S)``.  The protected subspace covers 16/24 = 67% of the
    achievable between-class subspace at n_old = 25 and 16/49 = 33% at
    n_old = 50, and the support-confidence weights c_j = b_j/(b_j + w_j) are
    estimated from that same low-rank cloud.

Mechanism
---------
Replace the task-index indicator with a stored-state indicator that reads the
observable number of stored old-class prototypes ``n_old``:

    lebt_active(t) = lebt_mode and (n_old(t) >= N_lebt),   N_lebt = 50
    apg_gate(t)    = (n_old(t) >= N_apg) and (t <= end),    N_apg  = 60

The thresholds are exactly the stored-class counts at the verified P0
reference onset (t=5 x 10 = 50 and t=6 x 10 = 60), so P0 reproduces the frozen
reference arithmetic bit-for-bit (the gate is the identity on every P0 task),
while P3 opens the same mechanisms at the same stored-class state (tasks 10
and 12).  No task index, task count, protocol label or future information
enters: ``n_old`` is the number of class Gaussians the model already holds,
which is defined for any task granularity and any chain length.

The module is pure arithmetic so the gate is testable without a model; the
callers in ``bicyc_lebt`` and ``bicyc_lebt_apg`` consult ``flag_enabled`` so
the flag can be disabled in tests through ``GLIA_H6_C115=0``.
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

ENV_FLAG = "GLIA_H6_C115"

# Stored old-class counts at the verified P0 reference onset (t=5, t=6 with
# 10 classes per task).  These are state counts, not task indices.
LEBT_STATE_THRESHOLD = 50
APG_STATE_THRESHOLD = 60


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the C115 flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_state_gated_activation", False))


def thresholds(cfg) -> Tuple[int, int]:
    """Return ``(N_lebt, N_apg)`` stored-class thresholds from the config."""
    lebt = int(getattr(cfg, "state_gate_lebt_classes", LEBT_STATE_THRESHOLD))
    apg = int(getattr(cfg, "state_gate_apg_classes", APG_STATE_THRESHOLD))
    return lebt, apg


def lebt_active_by_state(n_old: int, lebt_mode: bool, threshold: int) -> bool:
    """Stored-state LEBT activation: active iff the stored class count reaches
    the reference state.  ``n_old`` is the number of stored old-class
    Gaussians before the current task is trained."""
    return bool(lebt_mode and int(n_old) >= int(threshold))


def apg_gate_by_state(n_old: int, threshold: int, t: int, end_task: int) -> bool:
    """Stored-state APG routing gate (upper task bound preserved)."""
    return bool(int(n_old) >= int(threshold) and int(t) <= int(end_task))


def gate_record(t: int, n_old: int, lebt_on: bool, apg_on: bool,
                lebt_threshold: int, apg_threshold: int,
                lebt_fixed_start: int, apg_fixed_start: int) -> Dict[str, object]:
    """Telemetry record (numeric fields are aggregated by the Controller's
    ``diag_counts`` as maxima; event name starts with ``h6_``)."""
    return {
        "event": "h6_c115_state_gate",
        "phase": "task_start",
        "task": int(t),
        "c115_gate_active": 1,
        "c115_n_old": int(n_old),
        "c115_lebt_on": int(bool(lebt_on)),
        "c115_apg_on": int(bool(apg_on)),
        "c115_lebt_state_threshold": int(lebt_threshold),
        "c115_apg_state_threshold": int(apg_threshold),
        # 1 on tasks that the fixed-index rule would have activated but the
        # stored-state rule keeps closed (P3 tasks 5..9 / 6..11; always 0 on P0).
        "c115_lebt_deferred": int(bool((not lebt_on) and int(t) >= int(lebt_fixed_start))),
        "c115_apg_deferred": int(bool((not apg_on) and int(t) >= int(apg_fixed_start))),
    }
