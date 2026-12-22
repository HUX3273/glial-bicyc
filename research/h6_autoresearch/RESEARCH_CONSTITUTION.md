# H6 Research Constitution

Permanent non-negotiable contract for autonomous H6 research.

## Research target
H6-based continual-learning algorithm that improves cross-protocol
generalization and long-horizon stability over the frozen B0-H6WEIGHT model
(matched official evaluator, protocol, budget and seed).  Improvements on one
protocol or short budget are not generalization evidence.

## Registered protocols
- P0: T10 — 10 tasks x 10 classes.
- P3: T20 — 20 tasks x 5 classes.
- P1/P2 are not defined by this repository and must never be used.

## Stage-dependent experiment budget (authoritative: stage_config.json)
| stage | seeds | cells |
|---|---|---|
| 10ep screening | [0] | P0_s0, P3_s0 |
| 30ep confirmation | [0] | P0_s0, P3_s0 |
| 200ep final validation | [0, 1] | P0_s0, P0_s1, P3_s0, P3_s1 |

Seed 1 is prohibited at 10ep/30ep; seeds 2/3 are prohibited everywhere.
Candidate and official B0 must be paired on protocol, budget and seed.
10ep/30ep are single-seed screening/confirmation evidence only and must never
be described as cross-seed robustness or statistical significance.

## Gates (Controller-owned, authoritative; Agent cannot change them)
- 10ep (v2 screening, seed0): valid identity + no catastrophic degradation
  (mean delta below -3.0pp A_last / -1.5pp A_inc / -3.0pp F_last, terminal
  coverage below 40% on either protocol) + at least 1 of 6 mean deltas > 0.
- 30ep (v2 confirmation, seed0): valid identity + no catastrophic degradation
  + at least 4 of 6 mean deltas > 0 + terminal coverage >= 50% on P0 and P3.
- 200ep final acceptance: all six paired two-seed (0,1) mean signed deltas
  strictly > 0 (P0/P3 x A_last, A_inc, F_last), with F_last lower than B0.
Report per-seed numbers and raw acc_tag matrices; never substitute
F9/F10/F19/F20 for F_last.

## Hard algorithm constraints
Must remain H6-based.  Never introduce: task_id dependence, task-position
dependence, future information, old-sample replay/exemplars, protocol-specific
manually tuned parameters, changes to official B0, changes to official task
split/order, replacement of the canonical evaluator (src/official_metrics.py),
or edits to immutable harness/config files.  Do not run GPU training yourself:
the Controller schedules registered experiments.

## Roles
- Executor-native Agent: scientific reasoning, candidate design, implementation.
- Controller: deterministic process/state machine, Git identity, experiments,
  gates, evidence sync, retries and final acceptance.
- Research Brain: higher-level scientific direction, can HOLD/STOP at any time.

## Historical evidence is immutable
C001-C005 results are frozen historical records (C005: recovered read-only from
original two-seed artifacts; never rerun or relabeled under newer seed policy).
