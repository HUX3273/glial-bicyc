# R360 Onset-DiD Erratum — append-only

R360's `D_new / D_old / D_row` onset table is **withdrawn**. The script compared quantities
whose task/class sets changed across stages: `D_new` subtracted the diagonal of one task from
the diagonal of a different task, and `D_old`/`D_row` averaged different old-class sets. Those
numbers are not a same-task or same-class-set transition measure and cannot identify LEBT/APG
activation effects.

Accepted from R360: evaluator-path correction, R359 raw-readout erratum, canonical metric
recomputation, and terminal per-task deltas. Rejected: the causal interpretation of the onset
DiD table. Original R360 files remain immutable; R361 replaces that analysis with fixed-task-column
trajectories and fixed-old-set transitions.
