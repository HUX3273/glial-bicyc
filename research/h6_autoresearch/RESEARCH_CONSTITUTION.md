# H6 Research Constitution

Permanent non-negotiable contract for autonomous H6 research.

## Research target
Develop H6 internal update and state-transition mechanisms whose
plasticity-stability trade-off remains effective under different task
granularities and accumulated task-boundary compositions.  The objective is
not to optimize a protocol-specific score, but protocol-invariant continual
learning across task splits and training budgets (Plasticity, Stability,
Protocol invariance, Long-horizon robustness).  The sole formal acceptance
baseline is **B0-H6WEIGHT** matched on protocol, budget, seed and evaluator.
B0-H6WEIGHT is the official BiCyc B0 after hyperparameter search and is the
better-performing version of Official-B0; the baseline identity question is
RESOLVED and CLOSED, with no separate Official-B0 comparison required.

## Registered protocols and seeds
- P0: T10 — 10 tasks x 10 classes; P3: T20 — 20 tasks x 5 classes (P1/P2 undefined).
- 10ep and 30ep: seed 0 only.  200ep: seeds [0, 1].  Seeds 2/3 are prohibited everywhere.
- Single-seed screening is never cross-seed robustness evidence.

## Gates (Controller-owned, sole authority)
All budgets, seeds, canonical metrics and Gate definitions are governed ONLY by
the current Controller configuration and deployed v4_dual_channel implementation
(stage_config.json / h6_rules.gate_policy_spec).  The Agent must never modify,
redefine, relax or substitute a Gate, and never declare a candidate accepted
before Controller adjudication.

## Hard algorithm constraints
Must remain H6-based.  Never introduce: task_id dependence, task-position
dependence, future information, old-sample replay/exemplars, protocol-specific
manually tuned parameters, changes to B0-H6WEIGHT, task split/order, canonical
evaluator (src/official_metrics.py), or edits to protected harness files.
Workers never run GPU training themselves; Controller schedules all experiments.

## Roles
- Research Agent (Worker): scientific reasoning, candidate design, implementation prep.
- Controller: state machine, Git identity, experiments, Gate, evidence, retries.
- Research Brain: higher-level scientific direction (HOLD/STOP authority).

## Historical evidence is immutable
Frozen historical results (e.g. C001-C005) stay unchanged and are never relabeled.
