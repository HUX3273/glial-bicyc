# R361 — Fixed-Task-Column H6-Base Analysis

**Status:** `COMPLETE`. Offline only; no GPU/training/algorithm change. R360 evaluator correction
and terminal task diagnostics are accepted; R360's onset DiD is withdrawn (append-only erratum).

## 1. Definitions

From R344 QMC-GC H6-base and R330 B0-H6WEIGHT canonical matrices, seeds 0/1/2, P0/P3:

\[
d_t(j) = \text{H6-base}_{t,j} - \text{B0}_{t,j}\quad(\text{pp}),
\]

where `t` is the stage after training task `t` (0-based) and `j` is a task column.

- **Task-column trajectory**: for fixed `j`, report `d_t(j)` for all `t≥j`; increments are
  `d_t(j)−d_{t−1}(j)`.
- **Fixed-old-set transition**: for transition `t`, average over the *same* columns `j<t`:

\[
\Delta_{\rm old}(t)=\frac{1}{t}\sum_{j<t}\big(d_t(j)-d_{t-1}(j)\big).
\]

- **New-task acquisition** is reported separately as `d_t(t)`, the diagonal at its own
  acquisition stage; it is never subtracted from another task's diagonal.

LEBT first activates at 0-based task 5 (sixth task); APG first activates at task 6 (seventh task).

---

## 2. Corrected onset results (per seed, pp)

| protocol | transition | event | Δ_old fixed set | new acquisition |
|---|---|---|---|---|
| P0 | task 6 (t=5) | LEBT first | −0.04 / −0.22 / +0.76 | +1.0 / −1.1 / −0.9 |
| P0 | task 7 (t=6) | APG first | +0.37 / +0.92 / +0.02 | −3.7 / −2.6 / −1.7 |
| P3 | task 6 (t=5) | LEBT first | +0.76 / +2.32 / +0.92 | −3.2 / −1.4 / −3.4 |
| P3 | task 7 (t=6) | APG first | +1.20 / +0.10 / 0.00 | −2.0 / −3.2 / −0.8 |

**修正结论（VERIFIED）:** No consistent immediate LEBT harm to the fixed old-task set in either
protocol. APG-first acquisition is weak in both protocols, so it is not P0-specific; moreover
P0 task 7's terminal delta later recovers to +0.43 pp, so acquisition dip and final retention
are distinct outcomes. The earlier claim "LEBT effect small, APG effect large" is withdrawn.

---

## 3. Task 6 retention vs Task 9 acquisition

**Task 6 (P0, first LEBT-active task) trajectory, per seed:**

| seed | acquisition | task 7 | task 8 | task 9 | final |
|---|---:|---:|---:|---:|---:|
| 0 | +1.0 | +3.5 | −0.3 | +0.9 | −0.2 |
| 1 | −1.1 | +1.4 | +0.6 | −0.2 | −1.2 |
| 2 | −0.9 | +0.1 | −1.7 | −1.5 | −3.5 |

Increments at the task-8 boundary are negative in all three seeds (−3.8 / −0.8 / −1.8).
Task 6 therefore shows **unstable retention decay after the APG-first stage**, not a first-acquisition
failure and not an immediate APG-start discontinuity.

**Task 9 (P0) acquisition delta:** −2.5 / −1.0 / −1.7 pp (all negative), with trajectories
[−2.5,−1.6], [−1.0,−0.7], [−1.7,−0.5]. This is an **acquisition-stage weakness** followed by
partial recovery; it is distinct from Task 6's later retention drift.

Other P0 transitions are seed-variable (e.g. task 2 terminal −0.43 with 1/3 positive seeds;
task 10 −0.50 with 1/3 positive), so the 6/10 gate must not be treated as a uniform mechanism.

---

## 4. P0 / P3 matched by old-class count

P0 task `t` and P3 task `2t` have the same number of old classes (`10t`).

| old classes | P0 Δ_old / P3 Δ_old | P0 new / P3 new |
|---:|---:|---:|
| 20 | −0.92 / −0.08 | +0.50 / −3.20 |
| 30 | −0.37 / +0.43 | +0.20 / −2.00 |
| 40 | +0.41 / +1.04 | −0.07 / −2.47 |
| 50 | +0.17 / +0.79 | −0.33 / −5.53 |
| 60 | +0.43 / +0.47 | −2.67 / +1.13 |
| 70 | +0.70 / −0.11 | −1.40 / +0.20 |
| 80 | −0.75 / −0.37 | −1.73 / +3.73 |
| 90 | +0.65 / +0.13 | −0.50 / +1.33 |

Interpretation: neither fixed-old-set drift nor acquisition weakness is uniformly P0-specific at
matched old-class counts. P3 has much worse acquisition at C=20–50; P0 is worse at C=60–90.
Protocol granularity and task difficulty interact with stage; a P0-only explanation would be
premature.

---

## 5. Verdict and next research boundary

- **Accepted:** R360 evaluator correction, terminal task deltas, task 6/9 as stable weak points.
- **Withdrawn:** R360 onset DiD and the LEBT/APG causal framing.
- **New research statement:** H6 base shows (i) P0 task 6 **post-acquisition retention drift** and
  (ii) P0 task 9 **acquisition weakness**, plus seed-unstable task 2/10; P3 matched controls show
  the same quantities are not protocol-invariant.
- **Candidate prioritization (not authorization):** examine shared internal state variables across
  `distill_bidirectional()` (training-time representation constraint), `_adapt_routed()`
  (task-end Gaussian/prototype transport), and APG gradient routing — but keep them distinct.
  Do not infer causality from a single onset index.

No new algorithm modification or GPU experiment is authorized by this stage.

## 6. Deliverables

`research/r361_fixed_queue/`: `R361_FIXED_QUEUE_REPORT.md`, `R360_ONSET_ERRATUM.md`,
`outputs/task_column_trajectories.csv`, `fixed_old_set_transitions.csv`,
`p0_task6_retention.csv`, `p0_task9_acquisition.csv`, `p0_other_transitions.csv`,
`p0_p3_matched_old_class_count.csv`, `analysis_manifest.json`, and
`scripts/analyze_fixed_queue.py`. All matrices reused immutable; no files overwritten.
