# Executor Handoff — H6 Protocol-Generalization Autoresearch

This is an **active autoresearch authorization**, not a request for another passive audit. Executor should use the repository's historical code/results to discover, implement, test, and iteratively evaluate multiple H6-internal candidates.

Read first: `research/H6_AUTORESEARCH_FOUNDATION.md`. It contains the historical base selection, evidence ledger, ranked mechanism directions, and experiment contract.

## Immediate assignment

### A. Source and artifact reconstruction (do not stop at PR descriptions)

1. Check out the Brain handoff branch and record its base/head SHA.
2. Audit exact source and candidate identities for:
   - R344 QMC-GC and the R374 native-APG control;
   - R367/R368 fusion parents;
   - R369 QMC-GC+C003+C019;
   - R370 ODGP;
   - R371 SGCP including its separate 200ep×3 report;
   - R372 SBGCP;
   - R375/R376 C016/RMT/LBMT;
   - R358 offline boundary-dynamics report.
3. Resolve the actual clean source for **QMC-GC + C003 + native APG ON**. The PR #58 control is a diagnostic alias on top of R371; verify its ancestry and dispatch. If its parent includes SGCP, construct the exact clean control by reverting only the SGCP path, not by assuming the alias is clean.
4. Reconstruct P0–P3 definitions, official B0 matched cells, and exact canonical metric contracts. Reuse verified baselines/results; do not rerun them.
5. Produce `research/h6_autoresearch/BASE_FOUNDATION_AUDIT.md` and machine-readable manifest/ledger before launching training.

### B. Search program

Use the selected foundation:

```
QMC-GC Gaussian state closure
+ C003 class-centre discriminative LEBT basis
+ native APG ON
```

Retain separate controls for native H6, QMC-GC-only, C003-only, and APG-off. The main search budget should go to boundary-local A-map dynamics and support extrapolation (Directions A/B). Explore composition-aware state transport and discriminative basis geometry (C/D) as additional branches. APG exposure (E) is diagnostic/secondary. Gradient-conflict gates (F) are low priority due R371 200ep failure.

You are explicitly allowed to explore **multiple coordinated mechanisms** in one candidate when the mathematical roles complement each other. Do not constrain autoresearch to one small coefficient or one isolated switch. Keep parent/ablation candidates so contributions can be attributed. You may generate additional hypotheses beyond the listed directions if source evidence motivates them.

For every candidate, state:
- the observed failure mode it addresses;
- exact H6 function/code path changed;
- mathematical derivation and expected sign of effect;
- why it should generalize across task granularity (T10/T20);
- what result would falsify it;
- which ablation isolates its contribution.

Do not implement FAMe or revive failed methods under renamed labels.

### C. Iterative execution authority

- Stage 0 correctness/identity checks are authorized.
- Stage 1: 10ep, seed 0, P0–P3 for promising candidates.
- Stage 2: 30ep, seeds 0/1/2, P0–P3 for candidates with credible 10ep trajectories.
- Stage 3: 200ep, seeds 0/1/2, P0–P3 for the strongest 30ep candidates.
- The order 10→30→200 is mandatory. No 5-seed runs.
- Do not stop solely because a single 10ep metric narrowly misses by a few tenths of a point. Stop for real identity/implementation faults, inactive mechanism, catastrophic collapse, or consistent multi-metric regression.
- A 200ep run should follow only after the 30ep results are reviewed for all-protocol trend and task-level tail behavior. If ambiguous, return to Brain with the evidence before committing the long budget.

### D. Metrics and baseline contract

- Use official `official_metrics.py` over complete task-level `acc_tag` matrices.
- Compare candidate vs official BiCyc B0 with exact same protocol, budget, and seed.
- Primary: `A_last ↑`, `A_inc ↑`, `F_last ↓`.
- Include all per-task terminal deltas, stagewise matrices, seedwise results, and variance. Never select a best seed or hide early-task damage behind a mean.
- H6 is a research parent, not the acceptance baseline. Candidate does not need to beat H6 if it beats protocol-matched official B0 on the registered contract.
- Keep P0/P1/P2/P3 separate. No pooling protocols into a single score.

### E. Required telemetry for the leading H1/B hypotheses

Instrument at task boundaries and, where cheap, within A fitting:
- A optimizer/scheduler state reset vs carryover and effective step count;
- A parameter/update norm, current-pair fit residual, and held-out old-Gaussian support displacement (clearly distinguish source/provenance);
- old Gaussian mean/covariance changes before/after each boundary;
- QMC-GC closure residual, but do not assume it predicts accuracy;
- C003 basis rank/eigenvalues/rotation and actual routing exposure;
- APG actual routed batches, refreshes, state resets, plastic/KD gradient norms and route activation;
- per-task canonical old/new terminal accuracy deltas.

Do not store old images or introduce replay to obtain these measurements. Use current task data and existing Gaussian sufficient statistics. Any offline held-out evaluation may use the harness's separate audit data, but it must not enter learner state or training.

### F. Deliverables

Commit to the Executor branch:
1. `BASE_FOUNDATION_AUDIT.md` and exact source/result manifest.
2. Candidate cards/design notes with math, code path, falsifier, and parent/ablation links.
3. Each candidate's tests, source manifest, raw logs, official matrices, per-seed metric tables, and task-level tail analysis.
4. A running autoresearch ledger: hypothesis → implementation SHA → tests → runs → result → keep/reject/modify decision.
5. A concise final recommendation naming the best surviving H6 base and next experiment.

Keep all candidate code and outputs isolated; do not alter B0/evaluator/data/splits. Do not merge to the production/main branch. The Executor may continue searching without waiting for Brain between routine iterations, but must not silently advance an ambiguous candidate to the 200ep budget.
