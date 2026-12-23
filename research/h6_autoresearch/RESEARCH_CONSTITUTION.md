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

## Gates (Controller-owned; current policy is v3_strict; Agent cannot change them)
- 10ep screening (seed 0 only): both P0 and P3 must each have all three
  signed deltas strictly positive (A_last and A_inc higher; F_last lower),
  and terminal task coverage >=80% (P0 >=8/10; P3 >=16/20). Equality fails.
- 30ep confirmation (seed 0 only): the same six strict signed-delta
  conditions and the same >=80% per-protocol terminal coverage are required.
- 200ep final validation: run P0/P3 with seeds 0 and 1, paired to the matching
  B0 cells. Apply the exact per-seed/aggregate semantics implemented by the
  currently deployed v3_strict Controller. Do NOT fall back to the obsolete
  v2 two-seed-mean-only rule below; if the active Controller's 200ep rule
  cannot be read unambiguously, do not promote and request Brain clarification.
- A failed protocol, metric, coverage threshold, identity check or incomplete
  matrix blocks promotion. Infrastructure failure retries the same cell;
  it is not an algorithm verdict.
Report per-seed numbers, raw acc_tag matrices and task coverage; never
substitute F9/F10/F19/F20 for F_last. The Controller and its deployed policy
code are authoritative; this memory cannot relax or rewrite a Gate.
 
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
